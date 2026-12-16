"""
Flask API Server for LinkedIn Automation Bot
Handles profile management, bot execution, PIN-based token authentication,
rate-limiting, CORS, and graceful shutdown.
"""

import json
import os
import sys
import uuid
import signal
import base64
import hashlib
import hmac
import secrets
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
APP_PIN_HASH = os.environ.get("APP_PIN_HASH", "").strip()
APP_SECRET = os.environ.get("APP_SECRET", "").strip()
raw_origins = os.environ.get("ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").strip()
ALLOWED_ORIGINS = [o.strip() for o in raw_origins.split(",") if o.strip()]

if not APP_PIN_HASH or not APP_SECRET:
    print("❌ FATAL: APP_PIN_HASH and APP_SECRET must be configured in .env. Run set_pin.py first.", file=sys.stderr)
    sys.exit(1)

app = Flask(__name__)

# Configure CORS
CORS(
    app,
    resources={r"/*": {"origins": ALLOWED_ORIGINS if "*" not in ALLOWED_ORIGINS else "*"}},
    supports_credentials=True,
    allow_headers=["Content-Type", "Authorization", "X-API-Key"],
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

# Rate limiting for PIN authentication
rate_limit_lock = threading.Lock()
failed_attempts = {}  # ip -> {"count": int, "lockout_until": float, "lockout_level": int}


# ─── Security & Token Helpers ────────────────────────────────────────────────

def get_client_ip() -> str:
    """Extract real client IP, prioritizing X-Forwarded-For when behind Tailscale Funnel/proxy."""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.remote_addr or "127.0.0.1"


def verify_pin(pin: str, stored_hash: str) -> bool:
    """Verify 5-digit PIN against stored salted PBKDF2 hash using constant-time comparison."""
    if not (pin.isdigit() and len(pin) == 5):
        return False
    if not stored_hash or not stored_hash.startswith("pbkdf2:sha256:"):
        return False
    try:
        header, salt, hash_hex = stored_hash.split("$")
        iterations = int(header.split(":")[-1])
        calculated = hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt.encode("utf-8"), iterations).hex()
        return hmac.compare_digest(calculated, hash_hex)
    except Exception:
        return False


def generate_auth_token(secret: str, hours: int = 12) -> str:
    """Generate a signed HMAC-SHA256 session token with expiration."""
    exp = int(time.time()) + (hours * 3600)
    nonce = secrets.token_hex(8)
    payload_dict = {"exp": exp, "nonce": nonce}
    payload_json = json.dumps(payload_dict, separators=(",", ":"))
    payload_b64 = base64.urlsafe_b64encode(payload_json.encode("utf-8")).decode("utf-8").rstrip("=")
    sig = hmac.new(secret.encode("utf-8"), payload_b64.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{payload_b64}.{sig}"


def verify_auth_token(token: str, secret: str) -> bool:
    """Verify signed token signature and expiration timestamp in constant time."""
    if not token or "." not in token:
        return False
    parts = token.split(".", 1)
    if len(parts) != 2:
        return False
    payload_b64, sig = parts
    expected_sig = hmac.new(secret.encode("utf-8"), payload_b64.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        return False
    try:
        padding = 4 - (len(payload_b64) % 4)
        if padding != 4:
            payload_b64 += "=" * padding
        payload_json = base64.urlsafe_b64decode(payload_b64.encode("utf-8")).decode("utf-8")
        payload = json.loads(payload_json)
        if time.time() > payload.get("exp", 0):
            return False
        return True
    except Exception:
        return False


def check_rate_limit(ip: str) -> int:
    """Returns seconds remaining if currently locked out, 0 otherwise."""
    now = time.time()
    with rate_limit_lock:
        data = failed_attempts.get(ip)
        if not data:
            return 0
        if now < data.get("lockout_until", 0):
            return max(1, int(data["lockout_until"] - now))
    return 0


def record_failed_attempt(ip: str) -> dict:
    """Record a failed login attempt with artificial delay and progressive lockout."""
    now = time.time()
    time.sleep(1)  # ~1 second delay on failed attempt
    with rate_limit_lock:
        data = failed_attempts.get(ip, {"count": 0, "lockout_level": 0, "lockout_until": 0})
        data["count"] += 1
        print(f"[{datetime.now().isoformat()}] Failed PIN attempt from IP {ip} ({data['count']}/5)", file=sys.stderr)
        if data["count"] >= 5:
            # Lockout: 15 min base (900s), doubling up to 24 hours (86400s)
            duration = min(86400, 900 * (2 ** data["lockout_level"]))
            data["lockout_until"] = now + duration
            data["lockout_level"] += 1
            data["count"] = 0
            failed_attempts[ip] = data
            print(f"[{datetime.now().isoformat()}] IP {ip} locked out for {int(duration)} seconds.", file=sys.stderr)
            return {"locked": True, "seconds": int(duration), "attempts_left": 0}
        else:
            failed_attempts[ip] = data
            return {"locked": False, "seconds": 0, "attempts_left": 5 - data["count"]}


def record_successful_login(ip: str):
    """Clear rate limiting counter on successful authentication."""
    with rate_limit_lock:
        if ip in failed_attempts:
            del failed_attempts[ip]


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


# ─── Authentication & Security Hooks ─────────────────────────────────────────

@app.before_request
def authenticate_request():
    # Allow CORS preflight requests
    if request.method == "OPTIONS":
        return None

    # Unauthenticated endpoints
    if request.path == "/health":
        return None

    if request.path == "/api/auth/login":
        return None

    # Static assets / root
    if not request.path.startswith("/api/"):
        return None

    # Require Authorization: Bearer <token>
    auth_header = request.headers.get("Authorization", "")
    token = ""
    if auth_header.startswith("Bearer "):
        token = auth_header[7:].strip()

    if token and verify_auth_token(token, APP_SECRET):
        return None

    # Fallback to API_KEY if provided (for local testing/CLI scripts)
    api_key_header = request.headers.get("X-API-Key", "").strip()
    if api_key_header and API_KEY and api_key_header == API_KEY:
        return None

    return jsonify({"error": "Unauthorized: Missing or invalid token"}), 401


# ─── Auth Endpoints ──────────────────────────────────────────────────────────

@app.route("/api/auth/login", methods=["POST"])
def auth_login():
    ip = get_client_ip()

    # Check if currently locked out
    remaining = check_rate_limit(ip)
    if remaining > 0:
        resp = jsonify({
            "error": f"Too many failed attempts. Try again in {remaining} seconds.",
            "retry_after": remaining
        })
        resp.status_code = 429
        resp.headers["Retry-After"] = str(remaining)
        return resp

    data = request.get_json(force=True, silent=True) or {}
    pin = str(data.get("pin", "")).strip()

    # Only accept exactly 5 digits
    if not (pin.isdigit() and len(pin) == 5):
        res = record_failed_attempt(ip)
        if res["locked"]:
            resp = jsonify({
                "error": f"Too many failed attempts. Locked out for {res['seconds']} seconds.",
                "retry_after": res["seconds"]
            })
            resp.status_code = 429
            resp.headers["Retry-After"] = str(res["seconds"])
            return resp
        return jsonify({"error": "Invalid PIN", "attempts_left": res["attempts_left"]}), 401

    if not verify_pin(pin, APP_PIN_HASH):
        res = record_failed_attempt(ip)
        if res["locked"]:
            resp = jsonify({
                "error": f"Too many failed attempts. Locked out for {res['seconds']} seconds.",
                "retry_after": res["seconds"]
            })
            resp.status_code = 429
            resp.headers["Retry-After"] = str(res["seconds"])
            return resp
        return jsonify({"error": "Invalid PIN", "attempts_left": res["attempts_left"]}), 401

    # Authentication successful
    record_successful_login(ip)
    token = generate_auth_token(APP_SECRET, hours=12)
    return jsonify({
        "success": True,
        "token": token,
        "expires_in": 12 * 3600
    })


@app.route("/api/auth/logout", methods=["POST"])
def auth_logout():
    return jsonify({"success": True, "message": "Logged out"})


@app.route("/api/auth/check", methods=["GET"])
def auth_check():
    return jsonify({"valid": True})


# ─── Health Endpoint ─────────────────────────────────────────────────────────

@app.route("/health", methods=["GET"])
def health_check():
    return jsonify({
        "status": "ok",
        "service": "linkedin-automator-backend",
        "timestamp": datetime.now().isoformat(),
        "active_bot": active_bot_instance is not None
    })


# ─── Profile Endpoints ───────────────────────────────────────────────────────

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


# ─── Bot Execution & Control Endpoints ───────────────────────────────────────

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


# ─── Static Frontend Serving (local fallback) ────────────────────────────────

@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve_ui(path):
    dist_dir = os.path.join(os.path.dirname(__file__), "ui", "dist")
    if os.path.exists(dist_dir):
        if path != "" and os.path.exists(os.path.join(dist_dir, path)):
            return send_from_directory(dist_dir, path)
        return send_from_directory(dist_dir, "index.html")
    return jsonify({"status": "LinkedIn Bot API Running"})


# ─── Recruiter Outreach Endpoints ─────────────────────────────────────────────

from outreach_store import (
    load_outreach,
    update_outreach_record,
    get_outreach_stats,
)


@app.route("/api/outreach", methods=["GET"])
def list_outreach():
    records = load_outreach()
    status_filter = request.args.get("status", "").strip().lower()
    company_filter = request.args.get("company", "").strip().lower()
    profile_filter = request.args.get("profile_id", "").strip()
    if status_filter:
        records = [r for r in records if (r.get("status") or "").lower() == status_filter]
    if company_filter:
        records = [r for r in records if company_filter in (r.get("company") or "").lower()]
    if profile_filter:
        records = [r for r in records if r.get("profile_id") == profile_filter]
    return jsonify({"records": records, "stats": get_outreach_stats()})


@app.route("/api/outreach/<record_id>/approve", methods=["POST"])
def approve_outreach(record_id):
    updated = update_outreach_record(
        record_id,
        {"status": "approved", "reason": "Approved by user for sending"},
    )
    if not updated:
        return jsonify({"error": "Outreach record not found"}), 404
    return jsonify(updated)


@app.route("/api/outreach/<record_id>/skip", methods=["POST"])
def skip_outreach(record_id):
    updated = update_outreach_record(
        record_id,
        {"status": "skipped", "reason": "Skipped by user"},
    )
    if not updated:
        return jsonify({"error": "Outreach record not found"}), 404
    return jsonify(updated)


@app.route("/api/outreach/settings", methods=["GET", "PUT"])
def outreach_settings():
    profiles = load_profiles()
    profile_id = request.args.get("profile_id") or (request.json or {}).get("profile_id") if request.is_json else request.args.get("profile_id")
    target = next((p for p in profiles if p.get("id") == profile_id), profiles[0] if profiles else None)
    if not target:
        return jsonify({"error": "No profile found"}), 404

    if request.method == "GET":
        return jsonify({
            "profile_id": target.get("id"),
            "outreach_enabled": target.get("outreach_enabled", False),
            "outreach_mode": target.get("outreach_mode", "dry_run"),
            "portfolio_url": target.get("portfolio_url", ""),
            "outreach_resume_path": target.get("outreach_resume_path", ""),
            "outreach_target_roles": target.get("outreach_target_roles", []),
            "message_templates": target.get("message_templates", {}),
        })

    data = request.json or {}
    for key in ["outreach_enabled", "outreach_mode", "portfolio_url", "outreach_resume_path", "outreach_target_roles", "message_templates"]:
        if key in data:
            target[key] = data[key]
    save_profiles(profiles)
    return jsonify({"status": "saved", "profile_id": target.get("id")})


@app.route("/api/outreach/start", methods=["POST"])
def start_outreach_bot():
    global active_bot_instance
    if active_bot_instance and not getattr(active_bot_instance, "stopped", True):
        return jsonify({"error": "A bot is already running. Stop it first."}), 409

    data = request.json or {}
    profile_id = data.get("profile_id")
    profiles = load_profiles()
    profile = next((p for p in profiles if p.get("id") == profile_id), profiles[0] if profiles else None)
    if not profile:
        return jsonify({"error": "Profile not found"}), 404

    # Ensure outreach is enabled for standalone run
    profile_copy = dict(profile)
    profile_copy["outreach_enabled"] = True

    job_titles = data.get("job_titles") or profile_copy.get("outreach_target_roles") or ["Software Engineer"]
    if isinstance(job_titles, str):
        job_titles = [t.strip() for t in job_titles.split(",") if t.strip()]
    location = data.get("location") or "India"
    filters = data.get("filters") or {}

    session_id = str(uuid.uuid4())[:8]
    save_session(session_id, {
        "id": session_id,
        "profile_id": profile_copy.get("id"),
        "status": "running",
        "type": "outreach",
        "logs": [],
        "started_at": datetime.now().isoformat(),
    })

    def run_outreach():
        global active_bot_instance
        from linkedin_bot import LinkedInBot
        def status_callback(message, level="info"):
            sess = get_session(session_id) or {"logs": []}
            sess.setdefault("logs", []).append({"time": datetime.now().strftime("%H:%M:%S"), "level": level, "message": message})
            save_session(session_id, sess)

        bot = LinkedInBot(profile_copy, status_callback=status_callback)
        active_bot_instance = bot
        try:
            stats = bot.run_standalone_outreach(job_titles, location=location, filters=filters)
            sess = get_session(session_id) or {}
            sess["status"] = "completed"
            sess["stats"] = stats
            save_session(session_id, sess)
        except Exception as e:
            sess = get_session(session_id) or {}
            sess["status"] = "error"
            sess["error"] = str(e)
            save_session(session_id, sess)
        finally:
            active_bot_instance = None

    threading.Thread(target=run_outreach, daemon=True).start()
    return jsonify({"status": "started", "session_id": session_id})


@app.route("/api/outreach/stop", methods=["POST"])
def stop_outreach_bot():
    global active_bot_instance
    if active_bot_instance:
        active_bot_instance.stopped = True
        return jsonify({"status": "stopping"})
    return jsonify({"status": "not_running"})


# ─── Graceful Shutdown Handlers ──────────────────────────────────────────────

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
    print(f"🔒 PIN & Token Authentication enabled")
    print(f"🌐 Allowed CORS Origins: {ALLOWED_ORIGINS}")
    app.run(debug=False, host=HOST, port=PORT)
