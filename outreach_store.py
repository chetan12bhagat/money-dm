"""
Thread-safe persistence and safety/rate-limit helpers for Recruiter Outreach.
Stores records in DATA_DIR/outreach.json.
"""

import os
import json
import uuid
import threading
from datetime import datetime, timedelta
from typing import Dict, List, Optional

_LOCK = threading.Lock()


def get_outreach_file(data_dir: Optional[str] = None) -> str:
    base = data_dir or os.environ.get("DATA_DIR", os.path.dirname(os.path.abspath(__file__)))
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, "outreach.json")


def load_outreach(data_dir: Optional[str] = None) -> List[dict]:
    path = get_outreach_file(data_dir)
    with _LOCK:
        if not os.path.exists(path):
            return []
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except Exception:
            return []


def save_outreach(records: List[dict], data_dir: Optional[str] = None) -> None:
    path = get_outreach_file(data_dir)
    with _LOCK:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(records, f, indent=2)


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _today_start() -> datetime:
    now = datetime.now()
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def normalize_profile_url(url: str) -> str:
    if not url:
        return ""
    return url.split("?")[0].rstrip("/").lower()


def is_person_contacted(profile_url: str, data_dir: Optional[str] = None) -> bool:
    norm = normalize_profile_url(profile_url)
    if not norm:
        return False
    for r in load_outreach(data_dir):
        if normalize_profile_url(r.get("profile_url", "")) == norm:
            if r.get("status") not in ("skipped", "failed"):
                return True
            # Even if skipped/failed, avoid re-contacting the exact same person
            return True
    return False


def company_contact_count_this_week(company: str, data_dir: Optional[str] = None) -> int:
    if not company:
        return 0
    comp_norm = company.strip().lower()
    cutoff = datetime.now() - timedelta(days=7)
    count = 0
    for r in load_outreach(data_dir):
        if (r.get("company") or "").strip().lower() == comp_norm:
            if r.get("status") in ("request_sent", "request_pending", "connected", "dm_sent", "note_unavailable", "found"):
                ts_str = r.get("created_at") or ""
                try:
                    if datetime.fromisoformat(ts_str) >= cutoff:
                        count += 1
                except Exception:
                    count += 1
    return count


def get_daily_counts(data_dir: Optional[str] = None) -> Dict[str, int]:
    today = _today_start()
    requests_today = 0
    messages_today = 0
    for r in load_outreach(data_dir):
        req_ts = r.get("request_sent_at")
        if req_ts:
            try:
                if datetime.fromisoformat(req_ts) >= today:
                    requests_today += 1
            except Exception:
                pass
        dm_ts = r.get("dm_sent_at")
        if dm_ts:
            try:
                if datetime.fromisoformat(dm_ts) >= today:
                    messages_today += 1
            except Exception:
                pass
    return {"requests_today": requests_today, "messages_today": messages_today}


def add_outreach_record(record: dict, data_dir: Optional[str] = None) -> dict:
    records = load_outreach(data_dir)
    now = _now_iso()
    new_rec = {
        "id": record.get("id") or str(uuid.uuid4())[:8],
        "profile_id": record.get("profile_id", ""),
        "profile_url": record.get("profile_url", ""),
        "name": record.get("name", ""),
        "first_name": record.get("first_name", ""),
        "headline": record.get("headline", ""),
        "degree": record.get("degree", ""),
        "company": record.get("company", ""),
        "role": record.get("role", ""),
        "job_id": record.get("job_id", ""),
        "status": record.get("status", "found"),
        "reason": record.get("reason", ""),
        "connection_note": record.get("connection_note", ""),
        "dm_text": record.get("dm_text", ""),
        "created_at": now,
        "updated_at": now,
        "request_sent_at": record.get("request_sent_at", ""),
        "dm_sent_at": record.get("dm_sent_at", ""),
    }
    records.insert(0, new_rec)
    save_outreach(records, data_dir)
    return new_rec


def update_outreach_record(record_id: str, updates: dict, data_dir: Optional[str] = None) -> Optional[dict]:
    records = load_outreach(data_dir)
    for r in records:
        if r.get("id") == record_id:
            r.update(updates)
            r["updated_at"] = _now_iso()
            save_outreach(records, data_dir)
            return r
    return None


def get_pending_followups(min_age_days: int = 1, max_age_days: int = 14, data_dir: Optional[str] = None) -> List[dict]:
    now = datetime.now()
    due = []
    expired_ids = []
    records = load_outreach(data_dir)
    for r in records:
        if r.get("status") in ("request_sent", "request_pending", "note_unavailable"):
            ts_str = r.get("request_sent_at") or r.get("created_at")
            if not ts_str:
                continue
            try:
                sent_dt = datetime.fromisoformat(ts_str)
            except Exception:
                continue
            age = now - sent_dt
            if age >= timedelta(days=max_age_days):
                expired_ids.append(r["id"])
            elif age >= timedelta(days=min_age_days):
                due.append(r)
    if expired_ids:
        for r in records:
            if r["id"] in expired_ids:
                r["status"] = "expired"
                r["reason"] = f"Still pending after {max_age_days} days"
                r["updated_at"] = _now_iso()
        save_outreach(records, data_dir)
    return due


def get_outreach_stats(data_dir: Optional[str] = None) -> Dict[str, int]:
    records = load_outreach(data_dir)
    stats = {
        "found": 0,
        "requests_sent": 0,
        "accepted": 0,
        "dm_sent": 0,
        "skipped": 0,
        "failed": 0,
    }
    for r in records:
        st = r.get("status", "")
        if st == "found":
            stats["found"] += 1
        elif st in ("request_sent", "request_pending", "note_unavailable"):
            stats["requests_sent"] += 1
        elif st == "connected":
            stats["accepted"] += 1
        elif st == "dm_sent":
            stats["dm_sent"] += 1
        elif st == "skipped":
            stats["skipped"] += 1
        elif st == "failed":
            stats["failed"] += 1
    return stats
