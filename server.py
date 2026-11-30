"""
Flask API Server for LinkedIn Automation Bot
Handles profile management and bot execution with authentication, CORS, and graceful shutdown.
"""

import json
import os
import sys
import uuid
import signal
import threading
import time
from pathlib import Path
from datetime import datetime
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import werkzeug.utils
from dotenv import load_dotenv

# Load local environment variables from .env
load_dotenv()

# Read & validate environment variables
PORT = int(os.environ.get("PORT", 5001))
HOST = os.environ.get("HOST", "127.0.0.1")
API_KEY = os.environ.get("API_KEY", "").strip()
raw_origins = os.environ.get("ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").strip()
ALLOWED_ORIGINS = [o.strip() for o in raw_origins.split(",") if o.strip()]

if not API_KEY:
    print("❌ FATAL: API_KEY environment variable is not set. Refusing to start.", file=sys.stderr)
    sys.exit(1)

app = Flask(__name__)

# Configure CORS
CORS(
    app,
    resources={r"/*": {"origins": ALLOWED_ORIGINS if "*" not in ALLOWED_ORIGINS else "*"}},
    supports_credentials=True,
    allow_headers=["Content-Type", "X-API-Key", "Authorization"],
    methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"]
)

# Storage
PROFILES_FILE = "profiles.json"
SESSIONS_DIR = "sessions"
UPLOADS_DIR = "uploads"

os.makedirs(SESSIONS_DIR, exist_ok=True)
os.makedirs(UPLOADS_DIR, exist_ok=True)

# Active sessions & bot instance
active_sessions = {}
active_bot_instance = None
session_lock = threading.Lock()


def mask_profile(p: dict) -> dict:
    """Return a profile dictionary with password masked."""
    safe = dict(p)
    if "password" in safe and safe["password"]:
        safe["password"] = "••••••••"
    return safe


def load_profiles():
    if os.path.exists(PROFILES_FILE):
        try:
            with open(PROFILES_FILE, "r") as f:
                return json.load(f)
        except Exception:
            return []
    return []


def save_profiles(profiles):
    with open(PROFILES_FILE, "w") as f:
        json.dump(profiles, f, indent=2)


def get_session(session_id):
    session_file = os.path.join(SESSIONS_DIR, f"{session_id}.json")
    if os.path.exists(session_file):
        try:
            with open(session_file, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return active_sessions.get(session_id)


def save_session(session_id, data):
    with session_lock:
        active_sessions[session_id] = data
        session_file = os.path.join(SESSIONS_DIR, f"{session_id}.json")
        try:
            with open(session_file, "w") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"Error saving session {session_id}: {e}", file=sys.stderr)


# ---- Authentication & Security Hooks ----

@app.before_request
def authenticate_request():
    # Allow CORS preflight requests
    if request.method == "OPTIONS":
        return None

    # Unauthenticated health check
    if request.path == "/health":
        return None

    # Static assets / root
    if not request.path.startswith("/api/"):
        return None

    # Check X-API-Key header for all /api routes
    client_key = request.headers.get("X-API-Key", "").strip()
    if not client_key or client_key != API_KEY:
        return jsonify({"error": "Unauthorized: Missing or invalid X-API-Key"}), 401


# ---- Health Endpoint ----

@app.route("/health", methods=["GET"])
def health_check():
    return jsonify({
        "status": "ok",
        "service": "linkedin-automator-backend",
        "timestamp": datetime.now().isoformat(),
        "active_bot": active_bot_instance is not None
    })


# ---- Profile Endpoints ----

@app.route("/api/profiles", methods=["GET"])
def get_profiles():
    profiles = load_profiles()
    return jsonify([mask_profile(p) for p in profiles])


@app.route("/api/profiles", methods=["POST"])
def create_profile():
    data = request.json or {}
    profiles = load_profiles()
    data["id"] = str(uuid.uuid4())
    data["created_at"] = datetime.now().isoformat()
    profiles.append(data)
    save_profiles(profiles)
    return jsonify({"success": True, "id": data["id"], "profile": mask_profile(data)})


@app.route("/api/profiles/<profile_id>", methods=["PUT"])
def update_profile(profile_id):
    data = request.json or {}
    profiles = load_profiles()
    for i, p in enumerate(profiles):
        if p.get("id") == profile_id:
            # If incoming password is empty or masked, retain existing password
            incoming_pw = data.get("password")
            if not incoming_pw or incoming_pw == "••••••••":
                data["password"] = p.get("password", "")
            data["id"] = profile_id
            data["updated_at"] = datetime.now().isoformat()
            profiles[i] = data
            save_profiles(profiles)
            return jsonify({"success": True, "profile": mask_profile(data)})
    return jsonify({"error": "Profile not found"}), 404


@app.route("/api/profiles/<profile_id>", methods=["DELETE"])
def delete_profile(profile_id):
    profiles = load_profiles()
    profiles = [p for p in profiles if p.get("id") != profile_id]
    save_profiles(profiles)
    return jsonify({"success": True})


@app.route("/api/profiles/<profile_id>/upload-resume", methods=["POST"])
def upload_resume(profile_id):
    if "resume" not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file = request.files["resume"]
    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400

    filename = werkzeug.utils.secure_filename(f"{profile_id}_{file.filename}")
    filepath = os.path.join(UPLOADS_DIR, filename)
    file.save(filepath)

    profiles = load_profiles()
    for p in profiles:
        if p.get("id") == profile_id:
            p["resume_path"] = os.path.abspath(filepath)
            p["resume_name"] = file.filename
            save_profiles(profiles)
            break

    return jsonify({"success": True, "resume_path": filepath, "resume_name": file.filename})


# ---- Bot Execution & Control Endpoints ----

@app.route("/api/start-bot", methods=["POST"])
def start_bot():
    data = request.json or {}
    profile_id = data.get("profile_id")
    job_title = data.get("job_title", "")
    location = data.get("location", "")
    filters = data.get("filters", {})
    target_applications = int(data.get("target_applications") or data.get("max_jobs") or 50)
    max_applicants = int(data.get("max_applicants") or filters.get("max_applicants") or 100)
    filters["max_applicants"] = max_applicants
    filters["target_applications"] = target_applications

    if not profile_id or not job_title:
        return jsonify({"error": "profile_id and job_title are required"}), 400

    profiles = load_profiles()
    profile = next((p for p in profiles if p.get("id") == profile_id), None)
    if not profile:
        return jsonify({"error": "Profile not found"}), 404

    session_id = str(uuid.uuid4())
    session_data = {
        "id": session_id,
        "status": "running",
        "started_at": datetime.now().isoformat(),
        "job_title": job_title,
        "location": location,
        "target_applications": target_applications,
        "max_jobs": target_applications,
        "logs": [],
        "stats": {"applied": 0, "skipped": 0, "failed": 0},
        "applied_jobs": [],
        "progress": 0
    }
    save_session(session_id, session_data)

    def run_bot():
        global active_bot_instance
        try:
            sys.path.insert(0, os.path.dirname(__file__))
            from linkedin_bot import LinkedInBot

            def status_callback(message, level="info"):
                s = get_session(session_id) or {}
                logs = s.get("logs", [])
                logs.append({
                    "timestamp": datetime.now().isoformat(),
                    "message": message,
                    "level": level
                })
                s["logs"] = logs[-200:]
                save_session(session_id, s)

            bot = LinkedInBot(profile, status_callback=status_callback)
            active_bot_instance = bot
            stats = bot.run(
                job_title=job_title,
                location=location,
                filters=filters,
                max_jobs=target_applications,
                target_applications=target_applications,
                max_pages=int(filters.get("max_pages", 15))
            )

            s = get_session(session_id) or {}
            s["status"] = "completed"
            s["completed_at"] = datetime.now().isoformat()
            s["stats"] = {
                "applied": stats.get("applied", 0),
                "skipped": stats.get("skipped", 0),
                "failed": stats.get("failed", 0)
            }
            s["applied_jobs"] = stats.get("applied_jobs", [])
            s["progress"] = 100
            save_session(session_id, s)

        except Exception as e:
            s = get_session(session_id) or {}
            s["status"] = "error"
            s["error"] = str(e)
            logs = s.get("logs", [])
            logs.append({
                "timestamp": datetime.now().isoformat(),
                "message": f"Fatal error: {str(e)}",
                "level": "error"
            })
            s["logs"] = logs
            save_session(session_id, s)
        finally:
            active_bot_instance = None

    thread = threading.Thread(target=run_bot, daemon=True)
    thread.start()

    return jsonify({"success": True, "session_id": session_id})


@app.route("/api/stop-bot", methods=["POST", "GET"])
def stop_bot():
    global active_bot_instance
    if active_bot_instance:
        try:
            active_bot_instance.stopped = True
            active_bot_instance.cleanup()
        except Exception as e:
            print(f"Error stopping bot instance: {e}", file=sys.stderr)
        active_bot_instance = None
        return jsonify({"success": True, "message": "Bot stopping signal sent"})
    return jsonify({"success": True, "message": "No active bot instance running"})


@app.route("/api/sessions/<session_id>", methods=["GET"])
def get_session_status(session_id):
    session = get_session(session_id)
    if not session:
        return jsonify({"error": "Session not found"}), 404
    return jsonify(session)


@app.route("/api/sessions", methods=["GET"])
def list_sessions():
    sessions = []
    if os.path.exists(SESSIONS_DIR):
        for f in sorted(os.listdir(SESSIONS_DIR), reverse=True):
            if f.endswith(".json"):
                try:
                    with open(os.path.join(SESSIONS_DIR, f), "r") as file:
                        s = json.load(file)
                        sessions.append({
                            "id": s.get("id"),
                            "status": s.get("status"),
                            "job_title": s.get("job_title"),
                            "location": s.get("location"),
                            "started_at": s.get("started_at"),
                            "stats": s.get("stats", {})
                        })
                except Exception:
                    pass
    return jsonify(sessions[:50])


@app.route("/api/sessions/<session_id>/logs", methods=["GET"])
def get_session_logs(session_id):
    session = get_session(session_id)
    if not session:
        return jsonify({"error": "Session not found"}), 404
    return jsonify(session.get("logs", []))


# ---- Static Frontend Serving (local fallback) ----

@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve_ui(path):
    dist_dir = os.path.join(os.path.dirname(__file__), "ui", "dist")
    if os.path.exists(dist_dir):
        if path != "" and os.path.exists(os.path.join(dist_dir, path)):
            return send_from_directory(dist_dir, path)
        return send_from_directory(dist_dir, "index.html")
    return jsonify({"status": "LinkedIn Bot API Running"})


# ---- Graceful Shutdown Handlers ----

def handle_shutdown(signum, frame):
    global active_bot_instance
    print(f"\n🛑 Signal {signum} received. Cleaning up bot and shutting down...", flush=True)
    if active_bot_instance:
        try:
            active_bot_instance.stopped = True
            active_bot_instance.cleanup()
        except Exception as e:
            print(f"Shutdown cleanup error: {e}", file=sys.stderr)
        active_bot_instance = None
    sys.exit(0)

signal.signal(signal.SIGTERM, handle_shutdown)
signal.signal(signal.SIGINT, handle_shutdown)


if __name__ == "__main__":
    print(f"🚀 LinkedIn Automation API running on http://{HOST}:{PORT}")
    print(f"🔒 API Authentication enabled (X-API-Key required for /api routes)")
    print(f"🌐 Allowed CORS Origins: {ALLOWED_ORIGINS}")
    app.run(debug=False, host=HOST, port=PORT)
