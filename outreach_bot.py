"""
Recruiter Outreach Mixin for LinkedInBot.
Handles recruiter discovery, scoring, template rendering, connection requests,
DMs with resume attachment, follow-ups, and safety checks.
"""

import os
import re
import time
import random
from urllib.parse import quote_plus
from typing import List, Dict, Optional, Tuple

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from outreach_store import (
    is_person_contacted,
    company_contact_count_this_week,
    get_daily_counts,
    add_outreach_record,
    update_outreach_record,
    get_pending_followups,
    normalize_profile_url,
)

DEFAULT_CONNECTION_NOTES = [
    "Hi {first_name}, I'm looking for {role} opportunities at {company}. I've applied and would value a chance to connect. Portfolio: {portfolio_url}",
    "Hello {first_name}, I recently applied for the {role} role at {company} and would love to connect. You can view my work at {portfolio_url}.",
    "Hi {first_name}, I'm a {role} with {years_experience} yrs experience interested in {company}. Applied on LinkedIn—would love to connect! {portfolio_url}",
]

DEFAULT_DMS = [
    "Hi {first_name},\n\nThanks for connecting. I'm {my_name}, a {role} with {years_experience} years of experience in {skills}. I'm looking for a {role} opportunity at {company} and have applied through LinkedIn. I've attached my resume for your reference, and my portfolio is here: {portfolio_url}\n\nIf there's a suitable opening or you could point me to the right person, I'd really appreciate it. Thank you for your time.\n\nBest regards,\n{my_name}",
    "Hello {first_name},\n\nAppreciate you connecting! I'm {my_name} ({years_experience} yrs in {skills}) and I've applied for the {role} opening at {company}. I've attached my resume and you can check my portfolio at {portfolio_url}.\n\nWould love to be considered or pointed to the hiring team. Thanks!\n\nBest,\n{my_name}",
    "Hi {first_name},\n\nThank you for accepting my connection request. I'm {my_name}, specializing in {skills} with {years_experience} years of experience. I've applied for {role} at {company} and attached my resume here (portfolio: {portfolio_url}).\n\nAny guidance or referral to the right person would mean a lot. Thank you!\n\nRegards,\n{my_name}",
]


class RecruiterOutreachMixin:
    """Mixin providing recruiter discovery and outreach capabilities."""

    def _clean_company_name(self, company: str) -> str:
        if not company:
            return ""
        cleaned = re.sub(r"\s*\(.*?\)\s*", " ", company).strip()
        cleaned = re.sub(
            r",?\s*\b(Pvt\.?\s*Ltd\.?|Private\s+Limited|Limited|Ltd\.?|Inc\.?|LLC|Corp\.?|Corporation)\b\.?$",
            "",
            cleaned,
            flags=re.IGNORECASE,
        ).strip()
        return cleaned or company.strip()

    def _clean_role_title(self, role: str) -> str:
        if not role:
            return ""
        cleaned = re.sub(r"\s*\((Remote|Hybrid|On-site|Onsite|Contract|Full-time|Part-time)\)\s*", " ", role, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*[-–|]\s*[A-Z]{1,5}-?\d{2,}.*$", "", cleaned)
        return re.sub(r"\s+", " ", cleaned).strip()

    def _clean_first_name(self, full_name: str) -> str:
        if not full_name:
            return "there"
        # Strip emojis and non-ASCII symbols
        text = re.sub(r"[^\w\s.\-']", " ", full_name, flags=re.UNICODE).strip()
        # Strip common titles
        text = re.sub(r"^(Dr\.?|Mr\.?|Ms\.?|Mrs\.?|Prof\.?)\s+", "", text, flags=re.IGNORECASE).strip()
        parts = [p for p in text.split() if p and not p.endswith(",")]
        return parts[0] if parts else "there"

    def _render_outreach_messages(self, first_name: str, company: str, role: str) -> Tuple[str, str]:
        templates = self.profile.get("message_templates") or {}
        notes = templates.get("connection_notes") or DEFAULT_CONNECTION_NOTES
        dms = templates.get("dms") or DEFAULT_DMS

        note_tpl = random.choice(notes) if notes else DEFAULT_CONNECTION_NOTES[0]
        dm_tpl = random.choice(dms) if dms else DEFAULT_DMS[0]

        my_name = f"{self.profile.get('first_name', '')} {self.profile.get('last_name', '')}".strip() or "Candidate"
        portfolio = self.profile.get("portfolio_url") or self.profile.get("website") or ""
        years_exp = str(self.profile.get("years_experience") or "2+")
        skills = self.profile.get("headline") or "software development"

        ctx = {
            "first_name": first_name or "there",
            "company": company,
            "role": role,
            "my_name": my_name,
            "portfolio_url": portfolio,
            "years_experience": years_exp,
            "skills": skills,
        }

        try:
            note = note_tpl.format(**ctx)
        except Exception as e:
            self.emit(f"Template render warning (note): {e}", "warning")
            note = DEFAULT_CONNECTION_NOTES[0].format(**ctx)

        if len(note) > 300:
            note = note[:297].rstrip() + "..."

        try:
            dm = dm_tpl.format(**ctx)
        except Exception as e:
            self.emit(f"Template render warning (DM): {e}", "warning")
            dm = DEFAULT_DMS[0].format(**ctx)

        return note, dm

    def _check_outreach_security_alerts(self) -> Optional[str]:
        try:
            src = (self.driver.page_source or "").lower()
            alerts = [
                ("weekly invitation limit", "You've reached the weekly invitation limit"),
                ("temporarily restricted", "Your account has been temporarily restricted"),
                ("unusual activity", "Unusual activity detected by LinkedIn"),
                ("security check", "LinkedIn security checkpoint / CAPTCHA detected"),
                ("let's do a quick security check", "LinkedIn security checkpoint / CAPTCHA detected"),
            ]
            for needle, msg in alerts:
                if needle in src:
                    return msg
        except Exception as e:
            self.emit(f"Security check error: {e}", "warning")
        return None

    def _outreach_delay(self, filters: dict, action_count: int):
        delay_range = filters.get("outreach_delay_range") or [45, 120]
        low = int(delay_range[0]) if len(delay_range) >= 1 else 45
        high = int(delay_range[1]) if len(delay_range) >= 2 else 120
        wait_s = random.uniform(low, max(low + 1, high))
        if action_count > 0 and action_count % 5 == 0:
            wait_s += random.uniform(60, 120)
            self.emit(f"⏳ Outreach: taking a longer break ({wait_s:.0f}s) after 5 actions...", "info")
        else:
            self.emit(f"⏳ Outreach: waiting {wait_s:.0f}s before next action...", "info")
        time.sleep(wait_s)

    def _score_candidate(self, name: str, headline: str, company: str, job_in_india: bool, location_text: str = "") -> int:
        if not name or not name.strip():
            return -100
        hl = (headline or "").lower()
        comp_low = (company or "").lower()
        if "ex-" in hl or "former " in hl:
            return -100
        score = 0
        keywords = ["recruiter", "talent acquisition", "hr", "human resources", "hiring", "people operations", "talent"]
        for kw in keywords:
            if kw in hl:
                score += 20
        if comp_low and comp_low in hl:
            score += 30
        if job_in_india and "india" in (location_text or "").lower():
            score += 10
        return score

    def _discover_recruiters_for_job(self, job_id: str, company: str, role: str, max_count: int = 2) -> List[dict]:
        candidates: List[dict] = []
        seen_urls = set()

        # 1. Check "Meet the hiring team" on the current job page
        try:
            hiring_cards = self.driver.find_elements(
                By.CSS_SELECTOR,
                ".hirer-card__container, .jobs-poster__details, [data-view-name='job-details-hiring-team'] a[href*='/in/']",
            )
            for card in hiring_cards:
                try:
                    links = card.find_elements(By.CSS_SELECTOR, "a[href*='/in/']") if card.tag_name != "a" else [card]
                    if not links:
                        continue
                    url = normalize_profile_url(links[0].get_attribute("href") or "")
                    if not url or url in seen_urls:
                        continue
                    text_lines = [t.strip() for t in (card.text or "").split("\n") if t.strip()]
                    name = text_lines[0] if text_lines else ""
                    headline = text_lines[1] if len(text_lines) > 1 else "Hiring Team"
                    degree = "1st" if "1st" in (card.text or "") else ("2nd" if "2nd" in (card.text or "") else "3rd+")
                    if name:
                        seen_urls.add(url)
                        candidates.append({
                            "name": name,
                            "first_name": self._clean_first_name(name),
                            "profile_url": url,
                            "headline": headline,
                            "degree": degree,
                            "company": company,
                            "score": 100,
                        })
                except Exception as e:
                    self.emit(f"Hiring team parse warning: {e}", "warning")
        except Exception as e:
            self.emit(f"Hiring team lookup warning: {e}", "warning")

        if len(candidates) >= max_count:
            return candidates[:max_count]

        # 2. Fallback to People Search
        try:
            kw = quote_plus(f'{company} recruiter OR "talent acquisition" OR HR OR "human resources" OR "technical recruiter"')
            search_url = f"https://www.linkedin.com/search/results/people/?keywords={kw}"
            self.driver.get(search_url)
            time.sleep(random.uniform(3.0, 5.0))

            alert = self._check_outreach_security_alerts()
            if alert:
                self.emit(f"🛑 Outreach stopped: {alert}", "error")
                return []

            cards = self.driver.find_elements(By.CSS_SELECTOR, ".reusable-search__result-container, li.reusable-search__result-container")
            for card in cards[:10]:
                try:
                    links = card.find_elements(By.CSS_SELECTOR, "a[href*='/in/']")
                    if not links:
                        continue
                    url = normalize_profile_url(links[0].get_attribute("href") or "")
                    if not url or url in seen_urls:
                        continue
                    lines = [l.strip() for l in (card.text or "").split("\n") if l.strip()]
                    name = lines[0] if lines else ""
                    # Remove "View ... profile" noise
                    if "LinkedIn Member" in name:
                        continue
                    headline = ""
                    degree = "3rd+"
                    for l in lines[1:]:
                        if l in ("• 1st", "1st"):
                            degree = "1st"
                        elif l in ("• 2nd", "2nd"):
                            degree = "2nd"
                        elif l in ("• 3rd+", "3rd+"):
                            degree = "3rd+"
                        elif not headline and len(l) > 4:
                            headline = l
                    sc = self._score_candidate(name, headline, company, job_in_india=True)
                    if sc <= 0:
                        continue
                    seen_urls.add(url)
                    candidates.append({
                        "name": name,
                        "first_name": self._clean_first_name(name),
                        "profile_url": url,
                        "headline": headline,
                        "degree": degree,
                        "company": company,
                        "score": sc,
                    })
                except Exception as e:
                    self.emit(f"People search card parse warning: {e}", "warning")
        except Exception as e:
            self.emit(f"People search error: {e}", "error")
            self._save_debug_artifact(job_id, "outreach_search_error")

        candidates.sort(key=lambda c: c.get("score", 0), reverse=True)
        return candidates[:max_count]

    def _send_dm_with_attachment(self, profile_url: str, dm_text: str, resume_path: str, require_attachment: bool = True) -> Tuple[bool, str]:
        try:
            self.driver.get(profile_url)
            time.sleep(random.uniform(2.5, 4.0))

            alert = self._check_outreach_security_alerts()
            if alert:
                return False, alert

            msg_btns = self.driver.find_elements(By.XPATH, "//button[contains(., 'Message')]")
            if not msg_btns:
                return False, "Message button not found"
            self._cursor_click(msg_btns[0])
            time.sleep(random.uniform(1.5, 2.5))

            # Type message
            boxes = self.driver.find_elements(By.CSS_SELECTOR, "div.msg-form__contenteditable[contenteditable='true']")
            if not boxes:
                return False, "Message composer not found"
            self._cursor_type(boxes[0], dm_text, clear=False)
            time.sleep(random.uniform(0.8, 1.5))

            # Attach resume if provided
            if resume_path and os.path.exists(resume_path):
                try:
                    file_inputs = self.driver.find_elements(By.CSS_SELECTOR, "input[type='file']")
                    if not file_inputs:
                        if require_attachment:
                            return False, "Attachment input not found"
                    else:
                        file_inputs[0].send_keys(os.path.abspath(resume_path))
                        time.sleep(3.0)
                except Exception as e:
                    if require_attachment:
                        return False, f"Attachment failed: {e}"
                    self.emit(f"Attachment warning (continuing without attachment): {e}", "warning")
            elif require_attachment:
                return False, "Resume file missing for attachment"

            send_btns = self.driver.find_elements(By.CSS_SELECTOR, "button.msg-form__send-button")
            if not send_btns:
                return False, "Send button not found"
            self._cursor_click(send_btns[0])
            time.sleep(2.0)
            return True, "dm_sent"
        except Exception as e:
            self._save_debug_artifact("dm", "outreach_dm_error")
            return False, str(e)

    def _connect_and_note(self, profile_url: str, note_text: str) -> Tuple[str, str]:
        try:
            self.driver.get(profile_url)
            time.sleep(random.uniform(2.5, 4.0))

            alert = self._check_outreach_security_alerts()
            if alert:
                return "failed", alert

            # Check if Pending
            if self.driver.find_elements(By.XPATH, "//button[contains(., 'Pending')]"):
                return "skipped", "Connection already pending"

            connect_btn = None
            btns = self.driver.find_elements(By.XPATH, "//main//button[contains(., 'Connect')]")
            if btns:
                connect_btn = btns[0]
            else:
                more_btns = self.driver.find_elements(By.XPATH, "//main//button[contains(., 'More')]")
                if more_btns:
                    self._cursor_click(more_btns[0])
                    time.sleep(1.0)
                    menu_connect = self.driver.find_elements(By.XPATH, "//div[contains(@class,'artdeco-dropdown__content')]//*[contains(., 'Connect')]")
                    if menu_connect:
                        connect_btn = menu_connect[0]

            if not connect_btn:
                return "skipped", "Connect button unavailable (Follow-only or InMail)"

            self._cursor_click(connect_btn)
            time.sleep(random.uniform(1.2, 2.0))

            # Check email required
            if self.driver.find_elements(By.CSS_SELECTOR, "input[name='email']"):
                return "skipped", "Email required to connect"

            add_note_btns = self.driver.find_elements(By.XPATH, "//button[contains(., 'Add a note')]")
            if add_note_btns:
                self._cursor_click(add_note_btns[0])
                time.sleep(1.0)
                textarea = self.driver.find_elements(By.CSS_SELECTOR, "textarea[name='message'], textarea#custom-message")
                if textarea:
                    self._cursor_type(textarea[0], note_text[:300], clear=True)
                    time.sleep(0.8)
                    send_btn = self.driver.find_elements(By.XPATH, "//button[contains(., 'Send')]")
                    if send_btn:
                        self._cursor_click(send_btn[0])
                        time.sleep(1.5)
                        return "request_sent", "Connection request with note sent"

            # Fallback: send without note
            send_without = self.driver.find_elements(By.XPATH, "//button[contains(., 'Send without a note') or contains(., 'Send')]")
            if send_without:
                self._cursor_click(send_without[0])
                time.sleep(1.5)
                return "note_unavailable", "Sent without note (note option unavailable)"

            return "failed", "Could not complete connection modal"
        except Exception as e:
            self._save_debug_artifact("connect", "outreach_connect_error")
            return "failed", str(e)

    def run_outreach_for_job(self, job_id: str, company: str, role: str, filters: dict):
        if not self.profile.get("outreach_enabled"):
            return
        clean_comp = self._clean_company_name(company)
        clean_role = self._clean_role_title(role)
        if not clean_comp or clean_comp.lower() == "unknown company" or not clean_role:
            self.emit(f"⏭️ Outreach skipped for [{job_id}]: missing company or role", "warning")
            return

        max_per_job = int(filters.get("max_outreach_per_job") or 2)
        if company_contact_count_this_week(clean_comp) >= max_per_job:
            self.emit(f"⏭️ Outreach skipped for {clean_comp}: weekly limit ({max_per_job}) reached", "info")
            return

        mode = self.profile.get("outreach_mode") or "dry_run"
        max_req_day = int(filters.get("max_connection_requests_per_day") or 15)
        max_msg_day = int(filters.get("max_messages_per_day") or 20)

        self.emit(f"🔍 Outreach: searching recruiters for {clean_comp} ({clean_role})...", "info")
        candidates = self._discover_recruiters_for_job(job_id, clean_comp, clean_role, max_count=max_per_job)
        if not candidates:
            self.emit(f"ℹ️ Outreach: no matching recruiters found for {clean_comp}", "info")
            return

        action_count = 0
        for cand in candidates:
            if is_person_contacted(cand["profile_url"]):
                self.emit(f"⏭️ Outreach: already contacted {cand['name']}", "info")
                continue

            note, dm = self._render_outreach_messages(cand["first_name"], clean_comp, clean_role)

            if mode == "dry_run":
                add_outreach_record({
                    "profile_id": self.profile.get("id", ""),
                    "profile_url": cand["profile_url"],
                    "name": cand["name"],
                    "first_name": cand["first_name"],
                    "headline": cand["headline"],
                    "degree": cand["degree"],
                    "company": clean_comp,
                    "role": clean_role,
                    "job_id": job_id,
                    "status": "found",
                    "reason": "Dry run — awaiting approval",
                    "connection_note": note,
                    "dm_text": dm,
                })
                self.emit(f"📝 [DRY RUN] Found {cand['name']} ({cand['degree']}) at {clean_comp}", "success")
                continue

            counts = get_daily_counts()
            if cand["degree"] == "1st" and mode == "connect_and_message":
                if counts["messages_today"] >= max_msg_day:
                    self.emit("🛑 Daily outreach message cap reached.", "warning")
                    break
                resume_path = self.profile.get("outreach_resume_path") or self.profile.get("resume_path") or ""
                ok, reason = self._send_dm_with_attachment(
                    cand["profile_url"], dm, resume_path, require_attachment=bool(filters.get("require_attachment", True))
                )
                status = "dm_sent" if ok else "failed"
                add_outreach_record({
                    "profile_id": self.profile.get("id", ""),
                    "profile_url": cand["profile_url"],
                    "name": cand["name"],
                    "first_name": cand["first_name"],
                    "headline": cand["headline"],
                    "degree": cand["degree"],
                    "company": clean_comp,
                    "role": clean_role,
                    "job_id": job_id,
                    "status": status,
                    "reason": reason,
                    "connection_note": note,
                    "dm_text": dm,
                    "dm_sent_at": self._now_iso_safe() if ok else "",
                })
                self.emit(f"{'✅' if ok else '❌'} Outreach DM to {cand['name']}: {reason}", "success" if ok else "error")
            else:
                if counts["requests_today"] >= max_req_day:
                    self.emit("🛑 Daily connection request cap reached.", "warning")
                    break
                status, reason = self._connect_and_note(cand["profile_url"], note)
                add_outreach_record({
                    "profile_id": self.profile.get("id", ""),
                    "profile_url": cand["profile_url"],
                    "name": cand["name"],
                    "first_name": cand["first_name"],
                    "headline": cand["headline"],
                    "degree": cand["degree"],
                    "company": clean_comp,
                    "role": clean_role,
                    "job_id": job_id,
                    "status": status,
                    "reason": reason,
                    "connection_note": note,
                    "dm_text": dm,
                    "request_sent_at": self._now_iso_safe() if status in ("request_sent", "note_unavailable") else "",
                })
                self.emit(f"{'✅' if status in ('request_sent', 'note_unavailable') else '⏭️'} Connect {cand['name']}: {reason}", "info")

            action_count += 1
            self._outreach_delay(filters, action_count)

    def _now_iso_safe(self) -> str:
        from datetime import datetime
        return datetime.now().isoformat(timespec="seconds")

    def check_pending_outreach_followups(self, filters: dict):
        if not self.profile.get("outreach_enabled") or self.profile.get("outreach_mode") != "connect_and_message":
            return
        due = get_pending_followups(min_age_days=1, max_age_days=14)
        if not due:
            return
        max_msg_day = int(filters.get("max_messages_per_day") or 20)
        resume_path = self.profile.get("outreach_resume_path") or self.profile.get("resume_path") or ""
        for item in due:
            if get_daily_counts()["messages_today"] >= max_msg_day:
                self.emit("🛑 Daily outreach message cap reached during follow-ups.", "warning")
                break
            try:
                self.driver.get(item["profile_url"])
                time.sleep(random.uniform(2.5, 4.0))
                if self.driver.find_elements(By.XPATH, "//main//button[contains(., 'Message')]"):
                    ok, reason = self._send_dm_with_attachment(
                        item["profile_url"],
                        item.get("dm_text", ""),
                        resume_path,
                        require_attachment=bool(filters.get("require_attachment", True)),
                    )
                    update_outreach_record(
                        item["id"],
                        {
                            "status": "dm_sent" if ok else "failed",
                            "reason": reason,
                            "dm_sent_at": self._now_iso_safe() if ok else "",
                        },
                    )
                    self.emit(f"{'✅' if ok else '❌'} Follow-up DM to {item.get('name')}: {reason}", "success" if ok else "error")
            except Exception as e:
                self.emit(f"Follow-up check error for {item.get('name')}: {e}", "warning")

    def run_standalone_outreach(self, job_titles: List[str], location: str = "India", filters: Optional[dict] = None):
        """Run Recruiter Outreach & DMs independently of Easy Apply."""
        filters = filters or {}
        self.stopped = False
        try:
            self.emit("🚀 Starting standalone DM / Recruiter Outreach automation...", "info")
            self.setup_driver()
            if not self.login():
                self.emit("❌ LinkedIn login failed. Stopping outreach.", "error")
                return self.get_stats()

            # 1. Check pending follow-ups first
            self.check_pending_outreach_followups(filters)

            # 2. Search jobs and run outreach per job
            roles = [r.strip() for r in (job_titles or []) if r.strip()]
            if not roles:
                roles = self.profile.get("outreach_target_roles") or ["Software Engineer"]
            max_jobs = int(filters.get("max_jobs_per_run") or 10)
            processed = 0

            for role_query in roles:
                if self.stopped or processed >= max_jobs:
                    break
                self.emit(f"🔎 Searching jobs for '{role_query}' in '{location}'...", "info")
                self.search_jobs(role_query, location, filters)
                cards = self._fetch_cards()
                for jid, card_el in cards:
                    if self.stopped or processed >= max_jobs:
                        break
                    try:
                        self._cursor_click(card_el)
                        time.sleep(random.uniform(1.5, 2.5))
                        title_el = self.driver.find_elements(By.CSS_SELECTOR, ".job-details-jobs-unified-top-card__job-title, h1")
                        comp_el = self.driver.find_elements(By.CSS_SELECTOR, ".job-details-jobs-unified-top-card__company-name, .jobs-unified-top-card__company-name")
                        job_title = title_el[0].text.strip() if title_el else role_query
                        company = comp_el[0].text.strip() if comp_el else ""
                        self.run_outreach_for_job(jid, company, job_title, filters)
                        processed += 1
                    except Exception as e:
                        self.emit(f"Outreach job card error [{jid}]: {e}", "warning")

            self.emit("🏁 Standalone DM / Recruiter Outreach complete!", "success")
            return self.get_stats()
        except Exception as e:
            self.emit(f"💥 Standalone outreach error: {e}", "error")
            return self.get_stats()
        finally:
            self.cleanup()
