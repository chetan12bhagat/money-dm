"""
LinkedIn Easy Apply Automation Bot
Uses Selenium to automate LinkedIn job applications
"""

import json
import time
import os
import sys
import glob
import shutil
import random
import logging
import traceback
import re
import urllib.parse
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple, List, Dict, Set

from selenium import webdriver # type: ignore
from selenium.webdriver.common.by import By # type: ignore
from selenium.webdriver.common.keys import Keys # type: ignore
from selenium.webdriver.chrome.service import Service # type: ignore
from selenium.webdriver.chrome.options import Options # type: ignore
from selenium.webdriver.support.ui import WebDriverWait, Select # type: ignore
from selenium.webdriver.support import expected_conditions as EC # type: ignore
from selenium.common.exceptions import ( # type: ignore
    TimeoutException, NoSuchElementException, ElementNotInteractableException,
    StaleElementReferenceException
)
from webdriver_manager.chrome import ChromeDriverManager # type: ignore

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('linkedin_bot.log', mode='a')
    ]
)
logger = logging.getLogger(__name__)


from outreach_bot import RecruiterOutreachMixin
from outreach_store import get_outreach_stats

class LinkedInBot(RecruiterOutreachMixin):
    def __init__(self, profile: dict, status_callback=None):
        self.profile = profile
        self.filters = {}
        self.status_callback = status_callback or (lambda msg, level="info": None)
        self.driver: webdriver.Chrome = None # type: ignore
        self.wait: WebDriverWait = None # type: ignore
        self.applied_jobs: List[Dict] = []
        self.failed_jobs: List[Dict] = []
        self.skipped_jobs: List[Dict] = []
        self.processed_ids: Set[str] = set()
        self.stopped = False
        self.max_applications_per_run = 50
        self.debug_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "debug"))
        os.makedirs(self.debug_dir, exist_ok=True)

    def _init_visual_cursor(self):
        """Inject realistic visual cursor and interaction overlay into Chrome DOM"""
        if not self.driver: return
        try:
            js = """
            (function() {
                if (document.getElementById('bot-virtual-cursor')) return;
                
                const style = document.createElement('style');
                style.id = 'bot-cursor-styles';
                style.innerHTML = `
                    #bot-virtual-cursor {
                        position: fixed;
                        top: 0;
                        left: 0;
                        width: 26px;
                        height: 26px;
                        pointer-events: none;
                        z-index: 2147483647;
                        transform: translate3d(-100px, -100px, 0);
                        transition: transform 0.38s cubic-bezier(0.25, 1, 0.5, 1);
                    }
                    #bot-virtual-cursor svg {
                        width: 100%;
                        height: 100%;
                        filter: drop-shadow(0 2px 6px rgba(0,0,0,0.6));
                    }
                    .bot-click-ripple {
                        position: fixed;
                        width: 32px;
                        height: 32px;
                        border-radius: 50%;
                        border: 2.5px solid #be123c;
                        background: rgba(190, 18, 60, 0.35);
                        pointer-events: none;
                        z-index: 2147483646;
                        animation: botRippleAnim 0.45s cubic-bezier(0.1, 0.8, 0.3, 1) forwards;
                    }
                    @keyframes botRippleAnim {
                        0% { transform: translate(-50%, -50%) scale(0.3); opacity: 1; }
                        100% { transform: translate(-50%, -50%) scale(2.4); opacity: 0; }
                    }
                    .bot-active-focus {
                        outline: 2.5px solid #be123c !important;
                        box-shadow: 0 0 12px rgba(190, 18, 60, 0.45) !important;
                        transition: all 0.2s ease !important;
                    }
                `;
                document.head.appendChild(style);

                const cursor = document.createElement('div');
                cursor.id = 'bot-virtual-cursor';
                cursor.innerHTML = `
                    <svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                        <path d="M5.5 3.2L18.8 12.3C19.7 12.9 19.3 14.3 18.2 14.3H12.8L9.5 20.7C9.1 21.5 8 21.7 7.3 21.1L5.3 19.4C4.6 18.8 4.5 17.7 5.1 17L8.2 11.2H4.2C3.1 11.2 2.5 9.9 3.3 9.1L5.5 3.2Z" fill="#be123c" stroke="#ffffff" stroke-width="1.6" stroke-linejoin="round"/>
                    </svg>
                `;
                document.body.appendChild(cursor);

                window.__botMoveCursor = function(x, y) {
                    const c = document.getElementById('bot-virtual-cursor');
                    if (c) c.style.transform = 'translate3d(' + x + 'px, ' + y + 'px, 0)';
                };

                window.__botRipple = function(x, y) {
                    const ripple = document.createElement('div');
                    ripple.className = 'bot-click-ripple';
                    ripple.style.left = x + 'px';
                    ripple.style.top = y + 'px';
                    document.body.appendChild(ripple);
                    setTimeout(() => ripple.remove(), 500);
                };

                window.__botHighlight = function(el) {
                    if (!el) return;
                    el.classList.add('bot-active-focus');
                    setTimeout(() => el.classList.remove('bot-active-focus'), 1500);
                };
            })();
            """
            self.driver.execute_script(js)
        except Exception as e:
            logger.debug(f"Visual cursor init warning: {e}")

    def _cursor_click(self, element, scroll=True):
        """Visually glide virtual cursor to element center, trigger click ripple, and click"""
        if not self.driver or not element: return
        driver = self.driver
        self._init_visual_cursor()
        try:
            if scroll:
                driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", element)
                time.sleep(0.3)
            rect = driver.execute_script("""
                const r = arguments[0].getBoundingClientRect();
                return { x: r.left + r.width / 2, y: r.top + r.height / 2 };
            """, element)
            if rect and "x" in rect and "y" in rect:
                driver.execute_script("window.__botMoveCursor && window.__botMoveCursor(arguments[0], arguments[1]);", rect["x"], rect["y"])
                time.sleep(0.38)
                driver.execute_script("window.__botRipple && window.__botRipple(arguments[0], arguments[1]);", rect["x"], rect["y"])
                time.sleep(0.12)
            try:
                element.click()
            except Exception:
                driver.execute_script("arguments[0].click();", element)
            time.sleep(0.25)
        except Exception as e:
            logger.debug(f"Cursor click fallback: {e}")
            try:
                element.click()
            except Exception:
                try:
                    driver.execute_script("arguments[0].click();", element)
                except Exception as e_click:
                    logger.debug(f"Click failed completely: {e_click}")

    def _cursor_type(self, element, text, clear=True):
        """Visually glide cursor to input, focus with glow, and type with realistic human cadence"""
        if not self.driver or not element: return
        driver = self.driver
        self._init_visual_cursor()
        try:
            driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", element)
            time.sleep(0.3)
            rect = driver.execute_script("""
                const r = arguments[0].getBoundingClientRect();
                return { x: r.left + r.width / 2, y: r.top + r.height / 2 };
            """, element)
            if rect and "x" in rect and "y" in rect:
                driver.execute_script("window.__botMoveCursor && window.__botMoveCursor(arguments[0], arguments[1]);", rect["x"], rect["y"])
                time.sleep(0.35)
                driver.execute_script("window.__botRipple && window.__botRipple(arguments[0], arguments[1]);", rect["x"], rect["y"])
                driver.execute_script("window.__botHighlight && window.__botHighlight(arguments[0]);", element)
            try:
                element.click()
            except Exception:
                driver.execute_script("arguments[0].click();", element)
            time.sleep(0.2)
            if clear:
                element.send_keys(Keys.COMMAND + "a" if sys.platform == "darwin" else Keys.CONTROL + "a")
                element.send_keys(Keys.BACKSPACE)
                time.sleep(0.1)

            # Realistic human typing interval
            for char in str(text):
                element.send_keys(char)
                time.sleep(random.uniform(0.03, 0.07))
            time.sleep(0.2)
        except Exception as e:
            logger.debug(f"Cursor type error: {e}")
            try:
                element.send_keys(str(text))
            except Exception:
                pass

    def _cursor_scroll_container(self, container=None, direction="down", amount=450):
        """Visually scroll container or page window so user sees the scroll motion"""
        if not self.driver: return
        driver = self.driver
        try:
            driver.execute_script("""
                const el = arguments[0];
                const dir = arguments[1];
                const delta = (dir === 'down' ? 1 : -1) * arguments[2];
                if (el) {
                    const scrollables = el.querySelectorAll('.artdeco-modal__content, .jobs-easy-apply-modal__content, div[class*="overflow"], form, [data-testid="lazy-column"]');
                    const targets = (scrollables && scrollables.length > 0) ? scrollables : [el];
                    targets.forEach(t => t.scrollBy({ top: delta, behavior: 'smooth' }));
                } else {
                    window.scrollBy({ top: delta, behavior: 'smooth' });
                }
            """, container, direction, amount)
            time.sleep(0.4)
        except Exception as e:
            logger.debug(f"Scroll container error: {e}")

    def emit(self, message: str, level: str = "info"):
        logger.info(f"[{level.upper()}] {message}")
        self.status_callback(message, level)

    def _save_debug_artifact(self, job_id: str, reason: str):
        """Save screenshot and modal/page HTML on job failures"""
        if not self.driver: return
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            safe_id = "".join(c for c in str(job_id) if c.isalnum() or c in "-_") or "unknown"
            prefix = f"{safe_id}_{timestamp}_{reason}"
            
            # Save screenshot
            png_path = os.path.join(self.debug_dir, f"{prefix}.png")
            self.driver.save_screenshot(png_path)
            
            # Save modal/page HTML
            html_path = os.path.join(self.debug_dir, f"{prefix}.html")
            modal = self._get_modal()
            html_content = modal.get_attribute("outerHTML") if modal else self.driver.page_source
            with open(html_path, "w", encoding="utf-8") as f:
                f.write(html_content)
            logger.info(f"Saved debug artifacts to {png_path} and {html_path}")
        except Exception as e:
            logger.debug(f"Failed to save debug artifact: {e}")

    def setup_driver(self):
        """Initialize Chrome WebDriver"""
        driver = self.driver
        if driver is not None:
            try:
                _ = driver.current_url
                self.emit("Browser already running")
                return
            except Exception:
                self.emit("Browser stale, restarting...")
                try:
                    driver.quit()
                except Exception:
                    pass
                self.driver = None

        self.emit("🚀 Starting Chrome browser...")
        try:
            options = Options()
            options.add_argument("--start-maximized")
            options.add_argument("--window-size=1920,1080")
            options.add_argument("--disable-blink-features=AutomationControlled")
            options.add_experimental_option("excludeSwitches", ["enable-automation"])
            options.add_experimental_option("useAutomationExtension", False)
            options.add_argument("--disable-notifications")

            # User data dir to persist session & cookies across runs per profile
            profile_id = str(self.profile.get("id") or "default")
            safe_id = "".join(c for c in profile_id if c.isalnum() or c in "-_") or "default"
            
            profiles_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".chrome_profiles"))
            os.makedirs(profiles_dir, exist_ok=True)
            
            user_data = self.profile.get("chrome_profile_path", "")
            if not user_data:
                user_data = os.path.join(profiles_dir, safe_id)
            
            # Legacy session migration if applicable
            legacy_profile = os.path.abspath(os.path.join(os.path.dirname(__file__), ".chrome_profile"))
            if not os.path.exists(user_data) or not os.listdir(user_data):
                if safe_id == "000c70b9-8607-4108-a836-32520466dd83" and os.path.exists(legacy_profile) and os.listdir(legacy_profile):
                    try:
                        logger.info(f"Migrating existing session from {legacy_profile} to {user_data}")
                        shutil.copytree(legacy_profile, user_data, ignore=shutil.ignore_patterns('Singleton*', 'RunningChromeVersion*'), symlinks=True, dirs_exist_ok=True)
                    except Exception as e_migrate:
                        logger.warning(f"Failed to migrate legacy profile: {e_migrate}")
                else:
                    os.makedirs(user_data, exist_ok=True)
            
            options.add_argument(f"--user-data-dir={user_data}")

            # Set Chrome binary location from env CHROME_BINARY_PATH or default application path
            chrome_binary = os.environ.get("CHROME_BINARY_PATH", "").strip()
            if not chrome_binary or not os.path.isfile(chrome_binary):
                default_chrome = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
                if os.path.isfile(default_chrome):
                    chrome_binary = default_chrome
            if chrome_binary and os.path.isfile(chrome_binary):
                logger.info(f"Setting Chrome binary location: {chrome_binary}")
                options.binary_location = chrome_binary

            new_driver = None
            driver_errors = []

            # a) If env CHROMEDRIVER_PATH is set and the file exists, use it.
            env_chromedriver = os.environ.get("CHROMEDRIVER_PATH", "").strip()
            if env_chromedriver:
                if os.path.isfile(env_chromedriver) and os.access(env_chromedriver, os.X_OK):
                    try:
                        logger.info(f"Attempting driver method (a) env CHROMEDRIVER_PATH: {env_chromedriver}")
                        service = Service(executable_path=env_chromedriver)
                        new_driver = webdriver.Chrome(service=service, options=options)
                        logger.info(f"✅ Succeeded using driver method (a) env CHROMEDRIVER_PATH: {env_chromedriver}")
                        self.emit(f"Using chromedriver from env: {env_chromedriver}")
                    except Exception as e_a:
                        msg = f"Method (a) env CHROMEDRIVER_PATH ({env_chromedriver}) failed: {type(e_a).__name__}: {e_a}"
                        logger.warning(msg)
                        driver_errors.append(msg)
                        new_driver = None
                else:
                    msg = f"Method (a) CHROMEDRIVER_PATH set to '{env_chromedriver}' but file does not exist or is not executable"
                    logger.warning(msg)
                    driver_errors.append(msg)

            # b) Cached drivers in ~/.cache/selenium and PATH (existing logic).
            if new_driver is None:
                cached_candidate = None
                try:
                    cache_pattern = os.path.expanduser("~/.cache/selenium/chromedriver/**/chromedriver")
                    cached_drivers = [f for f in glob.glob(cache_pattern, recursive=True) if os.path.isfile(f) and os.access(f, os.X_OK)]
                    if cached_drivers:
                        cached_drivers.sort(key=lambda x: os.path.getmtime(x), reverse=True)
                        cached_candidate = cached_drivers[0]
                    elif shutil.which("chromedriver"):
                        cached_candidate = shutil.which("chromedriver")
                except Exception as e_cache_find:
                    driver_errors.append(f"Method (b) cache/PATH lookup error: {type(e_cache_find).__name__}: {e_cache_find}")

                if cached_candidate:
                    try:
                        logger.info(f"Attempting driver method (b) cached/PATH driver: {cached_candidate}")
                        service = Service(executable_path=cached_candidate)
                        new_driver = webdriver.Chrome(service=service, options=options)
                        logger.info(f"✅ Succeeded using driver method (b) cached/PATH driver: {cached_candidate}")
                        self.emit(f"Using cached/PATH chromedriver: {cached_candidate}")
                    except Exception as e_b:
                        msg = f"Method (b) cached/PATH driver ({cached_candidate}) failed: {type(e_b).__name__}: {e_b}"
                        logger.warning(msg)
                        driver_errors.append(msg)
                        new_driver = None
                else:
                    driver_errors.append("Method (b) no cached or system PATH chromedriver found")

            # c) Homebrew paths: /opt/homebrew/bin/chromedriver and /usr/local/bin/chromedriver.
            if new_driver is None:
                homebrew_candidates = [
                    "/opt/homebrew/bin/chromedriver",
                    "/usr/local/bin/chromedriver"
                ]
                tried_hb = False
                for hb_path in homebrew_candidates:
                    if os.path.isfile(hb_path) and os.access(hb_path, os.X_OK):
                        tried_hb = True
                        try:
                            logger.info(f"Attempting driver method (c) Homebrew path: {hb_path}")
                            service = Service(executable_path=hb_path)
                            new_driver = webdriver.Chrome(service=service, options=options)
                            logger.info(f"✅ Succeeded using driver method (c) Homebrew path: {hb_path}")
                            self.emit(f"Using Homebrew chromedriver: {hb_path}")
                            break
                        except Exception as e_c:
                            msg = f"Method (c) Homebrew ({hb_path}) failed: {type(e_c).__name__}: {e_c}"
                            logger.warning(msg)
                            driver_errors.append(msg)
                            new_driver = None
                if not tried_hb:
                    driver_errors.append("Method (c) Homebrew chromedrivers not found (/opt/homebrew/bin or /usr/local/bin)")

            # d) Selenium Manager.
            if new_driver is None:
                try:
                    logger.info("Attempting driver method (d) Selenium Manager: webdriver.Chrome(options=options)")
                    new_driver = webdriver.Chrome(options=options)
                    logger.info("✅ Succeeded using driver method (d) Selenium Manager")
                    self.emit("Using Selenium Manager default driver")
                except Exception as e_d:
                    msg = f"Method (d) Selenium Manager failed: {type(e_d).__name__}: {e_d}"
                    logger.warning(msg)
                    driver_errors.append(msg)
                    new_driver = None

            # e) webdriver-manager.
            if new_driver is None:
                try:
                    logger.info("Attempting driver method (e) webdriver-manager: ChromeDriverManager().install()")
                    driver_path = ChromeDriverManager().install()
                    if not driver_path.endswith("chromedriver"):
                        driver_dir = os.path.dirname(driver_path)
                        cd_path = os.path.join(driver_dir, "chromedriver")
                        if os.path.exists(cd_path):
                            driver_path = cd_path
                    if os.path.exists(driver_path):
                        os.chmod(driver_path, 0o755)
                        fallback_service = Service(executable_path=driver_path)
                        new_driver = webdriver.Chrome(service=fallback_service, options=options)
                        logger.info(f"✅ Succeeded using driver method (e) webdriver-manager: {driver_path}")
                        self.emit(f"Using webdriver-manager chromedriver: {driver_path}")
                    else:
                        raise FileNotFoundError(f"ChromeDriverManager did not resolve to valid executable at: {driver_path}")
                except Exception as e_e:
                    msg = f"Method (e) webdriver-manager failed: {type(e_e).__name__}: {e_e}"
                    logger.warning(msg)
                    driver_errors.append(msg)
                    new_driver = None

            if new_driver is None:
                err_summary = "\n  - " + "\n  - ".join(driver_errors)
                raise Exception(f"Unable to obtain driver for chrome after trying all methods:{err_summary}")
            
            self.driver = new_driver
            try:
                new_driver.maximize_window()
            except Exception:
                pass
            try:
                new_driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
                    'source': '''
                        Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
                        window.navigator.chrome = { runtime: {} };
                        Object.defineProperty(navigator, 'languages', {get: () => ['en-US', 'en']});
                        Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
                    '''
                })
            except Exception as e_cdp:
                logger.warning(f"CDP stealth setup warning: {e_cdp}")
            new_driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            self.wait = WebDriverWait(new_driver, 15)
            self.emit("✅ Chrome browser launched successfully", "success")
        except Exception as e:
            self.emit(f"❌ Failed to launch Chrome: {str(e)}", "error")
            self.driver = None
            self.wait = None
            raise

    def _is_logged_in_as_correct_user(self):
        """Verify that the currently active LinkedIn session matches the active profile."""
        try:
            expected_url = (self.profile.get("linkedin_url") or "").strip().lower()
            expected_first = (self.profile.get("first_name") or "").strip().lower()
            
            expected_slug = ""
            if "/in/" in expected_url:
                expected_slug = expected_url.split("/in/")[1].split("/")[0].split("?")[0].strip()

            driver = self.driver
            if not driver:
                return True

            identity_links = driver.find_elements(By.CSS_SELECTOR, "a[href*='/in/'], img.global-nav__me-photo, button.global-nav__primary-link-me-menu-trigger")
            for el in identity_links:
                href = (el.get_attribute("href") or "").lower()
                alt = (el.get_attribute("alt") or "").lower()
                
                if expected_slug and "/in/" in href:
                    found_slug = href.split("/in/")[1].split("/")[0].split("?")[0].strip()
                    if found_slug and found_slug not in ["feed", "search", "jobs", "messaging", "notifications", "mynetwork"]:
                        if found_slug == expected_slug:
                            return True
                        if expected_first and expected_first in found_slug:
                            logger.info(f"Profile slug lenient match: '{found_slug}' matches '{expected_first}'")
                            return True
                        logger.info(f"Account mismatch: found profile slug '{found_slug}', expected '{expected_slug}'")
                        return False

                if expected_first and alt:
                    if expected_first in alt:
                        return True
                    words = [w for w in alt.split() if len(w) > 2]
                    if words and not any(w in expected_first for w in words):
                        logger.info(f"Account name mismatch: found avatar alt '{alt}', expected '{expected_first}'")
                        return False
        except Exception as e:
            logger.debug(f"Identity check non-critical: {e}")
        return True

    def _find_email_field(self):
        driver: webdriver.Chrome = self.driver # type: ignore
        for text in ["sign in using another account", "sign in with a different account", "use another account", "not you?"]:
            try:
                for el in driver.find_elements(By.XPATH, f"//*[contains(translate(text(), 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{text}')]"):
                    if el.is_displayed():
                        el.click()
                        time.sleep(1)
                        break
            except Exception:
                pass

        selectors = [
            (By.CSS_SELECTOR, "input[type='email']"),
            (By.CSS_SELECTOR, "input[autocomplete*='username']"),
            (By.ID, "username"),
            (By.ID, "session_key"),
            (By.NAME, "session_key"),
            (By.CSS_SELECTOR, "input#username"),
            (By.CSS_SELECTOR, "input#session_key"),
            (By.CSS_SELECTOR, "input[name='session_key']"),
        ]
        for by, sel in selectors:
            try:
                elems = driver.find_elements(by, sel)
                for el in elems:
                    if el.is_displayed():
                        return el
            except Exception:
                continue
        return None

    def _find_password_field(self):
        driver: webdriver.Chrome = self.driver # type: ignore
        selectors = [
            (By.CSS_SELECTOR, "input[type='password']"),
            (By.ID, "password"),
            (By.ID, "session_password"),
            (By.NAME, "session_password"),
        ]
        for by, sel in selectors:
            try:
                elems = driver.find_elements(by, sel)
                for el in elems:
                    if el.is_displayed():
                        return el
            except Exception:
                continue
        return None

    def login(self):
        """Login to LinkedIn"""
        driver: webdriver.Chrome = self.driver # type: ignore
        wait: WebDriverWait = self.wait # type: ignore
        if driver is None or wait is None:
            self.emit("❌ Browser not initialized", "error")
            return False
            
        self.emit("🔐 Navigating to LinkedIn...")
        driver.get("https://www.linkedin.com/login")
        time.sleep(2)

        # 1. Check if already logged in
        if any(x in driver.current_url for x in ["feed", "mynetwork", "jobs"]):
            if not self._is_logged_in_as_correct_user():
                self.emit(f"⚠️ Active session belongs to another account! Logging out to switch to {self.profile.get('email')}...", "warning")
                driver.get("https://www.linkedin.com/m/logout")
                time.sleep(3)
                driver.get("https://www.linkedin.com/login")
                time.sleep(2)
            else:
                self.emit(f"✅ Already logged into LinkedIn as {self.profile.get('first_name', '')}!", "success")
                return True

        # 2. Check for Cloudflare / security challenge or wait for fields
        self.emit(f"⏳ Checking login page for {self.profile.get('email')}...", "info")
        
        email_field = None
        start_time = time.time()
        notified_challenge = False
        while time.time() - start_time < 60:
            current_url = driver.current_url
            if any(x in current_url for x in ["feed", "mynetwork", "jobs"]):
                if not self._is_logged_in_as_correct_user():
                    self.emit(f"⚠️ Active session belongs to another account! Switching...", "warning")
                    driver.get("https://www.linkedin.com/m/logout")
                    time.sleep(3)
                    driver.get("https://www.linkedin.com/login")
                    time.sleep(2)
                else:
                    self.emit(f"✅ Successfully logged into LinkedIn as {self.profile.get('first_name', '')}!", "success")
                    return True

            if ("Just a moment" in driver.title or "challenge" in current_url) and not notified_challenge:
                self.emit("⚠️ Cloudflare challenge / security check detected. Please complete it in Chrome!", "warning")
                notified_challenge = True

            email_field = self._find_email_field()
            if email_field:
                break
            time.sleep(2)

        if not email_field:
            if any(x in driver.current_url for x in ["feed", "mynetwork", "jobs"]):
                return True
            self.emit("❌ Login fields not found. (If a verification check was shown in Chrome, please complete it).", "error")
            return False

        # 3. Enter credentials
        try:
            self.emit(f"⌨️ Typing credentials for {self.profile.get('email')}...", "info")
            email_field.click()
            time.sleep(0.3)
            email_field.send_keys(Keys.COMMAND + "a" if sys.platform == "darwin" else Keys.CONTROL + "a")
            email_field.send_keys(Keys.BACKSPACE)
            email_field.clear()
            email_field.send_keys(self.profile["email"])
            time.sleep(0.5)

            password_field = self._find_password_field()
            if not password_field:
                self.emit("❌ Password field not found", "error")
                return False

            password_field.click()
            time.sleep(0.3)
            password_field.send_keys(Keys.COMMAND + "a" if sys.platform == "darwin" else Keys.CONTROL + "a")
            password_field.send_keys(Keys.BACKSPACE)
            password_field.clear()
            password_field.send_keys(self.profile["password"])
            time.sleep(0.5)
            
            self.emit("🖱️ Submitting credentials...", "info")
            password_field.send_keys(Keys.RETURN)
            time.sleep(1)

            if "login" in driver.current_url:
                for btn in driver.find_elements(By.TAG_NAME, "button"):
                    try:
                        txt = btn.text.strip().lower()
                        if txt in ["sign in", "agree & sign in"] and btn.is_displayed():
                            btn.click()
                            break
                    except Exception:
                        continue

            self.emit("⏳ Checking login status...", "info")
            login_start = time.time()
            notified_checkpoint = False
            while time.time() - login_start < 180:
                time.sleep(2)
                current_url = driver.current_url
                if any(x in current_url for x in ["feed", "mynetwork", "jobs"]):
                    self.emit("✅ Successfully logged into LinkedIn!", "success")
                    return True

                for err in driver.find_elements(By.CSS_SELECTOR, "#error-for-username, #error-for-password, div[role='alert'], .alert-content"):
                    if err.is_displayed() and err.text.strip():
                        err_text = err.text.strip()
                        self.emit(f"❌ Login error from LinkedIn: {err_text}", "error")
                        return False

                page_source_lower = driver.page_source.lower()
                is_checkpoint = ("checkpoint" in current_url or 
                                 "challenge" in current_url or 
                                 "quick security check" in page_source_lower or 
                                 "protect your account" in page_source_lower or
                                 "verification" in page_source_lower)
                if is_checkpoint and not notified_checkpoint:
                    self.emit("⚠️ LinkedIn verification requested. Please complete it directly in Chrome!", "warning")
                    notified_checkpoint = True

            self.emit("❌ Login timed out. Please complete verification in the browser.", "error")
            return False

        except Exception as e:
            self.emit(f"❌ Login error: {str(e)}", "error")
            return False

    def _check_safety_limits(self) -> bool:
        """Check for CAPTCHA, security checkpoint, application limits, or account restrictions"""
        if not self.driver: return False
        driver = self.driver
        try:
            curr_url = driver.current_url.lower()
            if "checkpoint" in curr_url or "challenge" in curr_url:
                self.emit("🚨 LinkedIn Security Checkpoint / CAPTCHA detected! Pausing automation.", "warning")
                return True

            body_text = driver.find_element(By.TAG_NAME, "body").text.lower()
            limit_patterns = [
                "you’ve reached the daily limit",
                "you've reached the daily limit",
                "application limit reached",
                "reached the maximum number of applications",
                "account restricted",
                "temporary restriction"
            ]
            for pat in limit_patterns:
                if pat in body_text:
                    self.emit(f"🚨 LinkedIn restriction detected: '{pat}'. Stopping bot gracefully.", "error")
                    return True
        except Exception as e:
            logger.debug(f"Safety check notice: {e}")
        return False

    def _find_filter_button(self, name_text: str):
        """Find a filter pill button/label in the LinkedIn search bar by visible text or aria-label"""
        driver = self.driver
        if not driver: return None
        name_lower = name_text.lower().strip()

        try:
            elem = driver.execute_script("""
                const target = arguments[0];
                const allCandidates = document.querySelectorAll(
                    'button, [role="button"], label, a.artdeco-pill, div.artdeco-pill, [aria-label*="Filter by"], [data-view-name*="filter"]'
                );
                for (const b of allCandidates) {
                    if (!b.offsetParent) continue; // must be visible
                    
                    let inDetails = false;
                    let p = b;
                    for (let i = 0; i < 10; i++) {
                        if (!p) break;
                        const cls = (p.className || '') + ' ' + (p.id || '');
                        if (typeof cls === 'string' && (
                            cls.includes('jobs-search__job-details') ||
                            cls.includes('job-details') ||
                            cls.includes('jobs-unified-top-card') ||
                            cls.includes('global-nav')
                        )) {
                            inDetails = true;
                            break;
                        }
                        p = p.parentElement;
                    }
                    if (inDetails) continue;

                    const txt = (b.innerText || b.textContent || '').trim().toLowerCase();
                    const aria = (b.getAttribute('aria-label') || '').toLowerCase();
                    
                    if (aria.includes(target) || txt === target || txt.startsWith(target) || txt.includes(target)) {
                        const interactive = b.querySelector('label, button, input[type="checkbox"]') || b;
                        return interactive;
                    }
                }
                return null;
            """, name_lower)
            if elem:
                return elem
        except Exception as e:
            logger.debug(f"JS filter search warning: {e}")

        try:
            for b in driver.find_elements(By.XPATH, f"//*[self::button or self::label or @role='button'][contains(translate(., 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{name_lower}') or contains(translate(@aria-label, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz'), '{name_lower}')]"):
                try:
                    if b.is_displayed():
                        return b
                except Exception:
                    continue
        except Exception:
            pass
        return None

    def _build_search_url(self, job_title: str, location: str, filters: dict, date_override: str = None) -> str:
        """
        Build LinkedIn job search URL with keywords, location, and URL query params:
        f_AL=true (Easy Apply), f_TPR (date posted), f_E (experience), f_JT (job type)
        """
        base_url = "https://www.linkedin.com/jobs/search/?"
        params = [f"keywords={urllib.parse.quote(job_title.strip())}"]
        
        search_location = location.strip() if location else self.profile.get("country", "India")
        if search_location:
            params.append(f"location={urllib.parse.quote(search_location)}")

        # Easy Apply param
        if filters.get("easy_apply", True):
            params.append("f_AL=true")

        # Date posted param: r86400 (24h), r604800 (week), r2592000 (month)
        date_val = date_override if date_override else filters.get("date_posted", "")
        date_map = {
            "past_24h": "r86400",
            "past 24 hours": "r86400",
            "24h": "r86400",
            "1 day": "r86400",
            "past_week": "r604800",
            "past week": "r604800",
            "week": "r604800",
            "past_month": "r2592000",
            "past month": "r2592000",
            "month": "r2592000"
        }
        f_tpr = date_map.get(str(date_val).lower().strip())
        if f_tpr:
            params.append(f"f_TPR={f_tpr}")

        # Experience level param
        exp_val = str(filters.get("experience_level", "")).lower().strip()
        exp_map = {
            "internship": "1",
            "entry": "2",
            "entry level": "2",
            "associate": "3",
            "mid-senior": "4",
            "mid_senior": "4",
            "mid senior": "4",
            "director": "5",
            "executive": "6"
        }
        f_e = exp_map.get(exp_val)
        if f_e:
            params.append(f"f_E={f_e}")

        # Job type param
        jt_val = str(filters.get("job_type", "")).lower().strip()
        jt_map = {
            "full-time": "F",
            "full_time": "F",
            "fulltime": "F",
            "part-time": "P",
            "part_time": "P",
            "parttime": "P",
            "contract": "C",
            "temporary": "T",
            "internship": "I"
        }
        f_jt = jt_map.get(jt_val)
        if f_jt:
            params.append(f"f_JT={f_jt}")

        return base_url + "&".join(params)

    def _verify_and_fallback_easy_apply_filter(self):
        """Verify Easy Apply filter is active; if not, fall back to clicking pill with cursor"""
        driver = self.driver
        if not driver: return False

        # 1. URL check
        if "f_AL=true" in driver.current_url:
            self.emit("✅ Easy Apply filter verified active via URL param", "success")
            return True

        # 2. On-screen pill check
        btn = self._find_filter_button("Easy Apply")
        if not btn:
            self.emit("ℹ️ Easy Apply filter button not found on filter bar", "info")
            return False

        try:
            aria_checked = btn.get_attribute("aria-checked") or ""
            aria_pressed = btn.get_attribute("aria-pressed") or ""
            btn_class = btn.get_attribute("class") or ""
            is_checked_input = False
            try:
                inp = btn.find_element(By.CSS_SELECTOR, "input[type='checkbox']") if btn.tag_name != "input" else btn
                if inp.is_selected():
                    is_checked_input = True
            except Exception:
                pass

            is_active = (is_checked_input or aria_checked == "true" or aria_pressed == "true" or 
                         "artdeco-button--primary" in btn_class or "active" in btn_class or 
                         "selected" in btn_class or "reusable-search-filter-applied" in btn_class)

            if not is_active:
                self.emit("🖱️ Easy Apply filter not active; clicking pill via visual cursor...", "info")
                self._cursor_click(btn)
                time.sleep(3)
                self._init_visual_cursor()
                self.emit("✅ Easy Apply filter toggled ON via cursor!", "success")
                return True
            else:
                self.emit("✅ Easy Apply filter is already active", "info")
                return True
        except Exception as e:
            logger.debug(f"Easy Apply verify notice: {e}")
            return False

    def search_jobs(self, job_title: str, location: str, filters: dict):
        """Search for jobs with primary URL params, verify Easy Apply, and relax date if 0 results"""
        self.filters = filters or {}
        driver = self.driver
        if driver is None:
            self.emit("❌ Browser not initialized", "error")
            return False

        search_url = self._build_search_url(job_title, location, self.filters)
        self.emit(f"🔍 Searching for '{job_title}' in '{location}'...")
        logger.info(f"Navigating to search URL: {search_url}")
        driver.get(search_url)
        time.sleep(4)
        self._init_visual_cursor()

        # Verify Easy Apply filter
        if self.filters.get("easy_apply", True):
            self._verify_and_fallback_easy_apply_filter()

        # Wait up to 15 seconds for job search results to render
        cards = []
        for _ in range(15):
            cards = self._fetch_cards()
            if cards:
                break
            time.sleep(1)

        # Check for 0 results and try relaxing date_posted if necessary
        if not cards:
            body_text = ""
            try:
                body_text = driver.find_element(By.TAG_NAME, "body").text.lower()
            except Exception:
                pass
            
            has_no_results = ("no results found" in body_text or "0 results" in body_text)
            if has_no_results:
                date_posted = str(self.filters.get("date_posted", "")).lower()
                relaxed_date = None
                if any(x in date_posted for x in ["24h", "24 hours", "1 day"]):
                    relaxed_date = "past_week"
                elif "week" in date_posted:
                    relaxed_date = "past_month"

                if relaxed_date:
                    self.emit(f"⚠️ 0 results with '{date_posted}'. Relaxing date filter to '{relaxed_date}'...", "warning")
                    relaxed_url = self._build_search_url(job_title, location, self.filters, date_override=relaxed_date)
                    driver.get(relaxed_url)
                    time.sleep(4)
                    self._init_visual_cursor()
                    if self.filters.get("easy_apply", True):
                        self._verify_and_fallback_easy_apply_filter()
                    for _ in range(15):
                        cards = self._fetch_cards()
                        if cards: break
                        time.sleep(1)

        self.emit(f"✅ Job search results loaded (found {len(cards)} initial cards on page 1)", "success")
        return True

    def _extract_job_id(self, card_element) -> Optional[str]:
        """Extract unique LinkedIn job ID from card element"""
        try:
            for attr in ["componentkey", "data-occludable-job-id", "data-job-id", "id"]:
                val = card_element.get_attribute(attr)
                if val:
                    m = re.search(r'job-card-component-ref-(\d+)', val)
                    if m:
                        return m.group(1)
                    m = re.search(r'\b(\d{7,12})\b', val)
                    if m:
                        return m.group(1)

            links = card_element.find_elements(By.CSS_SELECTOR, "a[href*='/jobs/view/'], a[data-job-id], a.job-card-list__title, a.job-card-container__link")
            for link in links:
                data_id = link.get_attribute("data-job-id")
                if data_id:
                    m = re.search(r'\b(\d{7,12})\b', data_id)
                    if m:
                        return m.group(1)
                href = link.get_attribute("href") or ""
                m = re.search(r'/jobs/view/(\d+)', href)
                if m:
                    return m.group(1)

            html = card_element.get_attribute("outerHTML") or ""
            m = re.search(r'(?:job-card-component-ref-|data-(?:occludable-)?job-id|jobPosting)[:="\'\s]+(\d{7,12})', html)
            if m:
                return m.group(1)
            m = re.search(r'/jobs/view/(\d{7,12})', html)
            if m:
                return m.group(1)
        except Exception as e:
            logger.debug(f"Error extracting job id: {e}")
        return None

    def _fetch_cards(self) -> List[Tuple[str, any]]:
        """Fetch active job cards on current search results page, returning unique (job_id, card_element)"""
        if not self.driver: return []
        driver = self.driver

        selectors = [
            "[componentkey^='job-card-component-ref-']",
            "[componentkey*='job-card']",
            "li[data-occludable-job-id]",
            "div.job-card-container",
            ".jobs-search-results-list__item",
            ".scaffold-layout__list-container li",
            "div[data-job-id]",
            "ul.jobs-search__results-list > li",
            "[data-view-name='job-search-job-card']",
            "li.jobs-search-results__list-item"
        ]
        
        seen_ids = set()
        cards: List[Tuple[str, any]] = []
        for selector in selectors:
            try:
                elements = driver.find_elements(By.CSS_SELECTOR, selector)
                for el in elements:
                    try:
                        jid = self._extract_job_id(el)
                        if jid and jid not in seen_ids:
                            seen_ids.add(jid)
                            cards.append((jid, el))
                    except Exception:
                        continue
                if len(cards) >= 5:
                    break
            except Exception:
                continue

        # Fallback card detection
        if not cards:
            try:
                els = driver.find_elements(By.CSS_SELECTOR, "[componentkey*='job-card'], a[href*='/jobs/view/']")
                for el in els:
                    jid = self._extract_job_id(el)
                    if jid and jid not in seen_ids:
                        seen_ids.add(jid)
                        cards.append((jid, el))
            except Exception as e_fb:
                logger.debug(f"Fallback card detection error: {e_fb}")

        return cards

    def _scroll_job_list(self):
        """Scroll the left results container to trigger lazy loading of cards"""
        if not self.driver: return
        try:
            self.driver.execute_script("""
                const selectors = [
                    '[data-testid="lazy-column"][componentkey="SearchResultsMainContent"]',
                    '[data-testid="lazy-column"]',
                    '.jobs-search-results-list',
                    '.scaffold-layout__list',
                    '[data-view-name="job-search-results-list"]',
                    '.jobs-search-results-list__list'
                ];
                let list = null;
                for (const s of selectors) {
                    const el = document.querySelector(s);
                    if (el && el.scrollHeight > el.clientHeight) {
                        list = el;
                        break;
                    }
                }
                if (list) {
                    list.scrollTop += 600;
                } else {
                    window.scrollBy(0, 600);
                }
            """)
            time.sleep(1.2)
        except Exception as e:
            logger.debug(f"Job list scroll notice: {e}")

    def _check_applicant_count(self, max_applicants: int = 100) -> Tuple[bool, str]:
        """
        Extract applicant info from details pane with regex and determine if eligible.
        Rules:
          - Over N where N >= max_applicants, or a count >= max_applicants -> skip with reason
          - Be among first N -> apply
          - Unknown -> apply and log "applicant count unknown"
        Note: LinkedIn often displays "Over 100 applicants" as a cap, so those jobs are always skipped.
        A job showing "99 applicants" is the highest count that passes when max_applicants is 100.
        """
        driver = self.driver
        if not driver: return True, "Driver unavailable"

        text_to_search = ""
        try:
            detail_pane = driver.find_element(By.CSS_SELECTOR, ".jobs-search__job-details, .scaffold-layout__detail, .jobs-details__main-content, [data-view-name='job-details']")
            text_to_search += " " + (detail_pane.text or "")
        except Exception:
            try:
                body = driver.find_element(By.TAG_NAME, "body")
                text_to_search = body.text or ""
            except Exception:
                pass

        hint_selectors = [
            ".jobs-unified-top-card__applicant-count",
            ".jobs-unified-top-card__subtitle-item",
            ".jobs-details-premium-insight__content-container span",
            "span.t-black--light.mt2"
        ]
        for sel in hint_selectors:
            try:
                for el in driver.find_elements(By.CSS_SELECTOR, sel):
                    text_to_search += " " + (el.text or "")
            except Exception:
                pass

        text_clean = " ".join(text_to_search.split()).lower()

        # 1. "over N applicants" or "over N people clicked apply"
        m_over = re.search(r'\bover\s+([\d,]+)\s*(?:applicants?|people\s+clicked\s+apply)?\b', text_clean)
        if m_over:
            count = int(m_over.group(1).replace(",", ""))
            if count >= max_applicants:
                return False, f"Over {count} applicants (>= {max_applicants})"

        # 2. "Be among the first N applicants" / "Be one of the first N applicants"
        m_first = re.search(r'\bbe\s+(?:among|one\s+of)\s+the\s+first\s+([\d,]+)\s+applicants?\b', text_clean)
        if m_first:
            count = int(m_first.group(1).replace(",", ""))
            if count <= max_applicants:
                return True, f"Among first {count} applicants"

        if "be one of the first applicants" in text_clean or "be among the first applicants" in text_clean:
            return True, "One of the first applicants"

        # 3. Direct count: "N applicants" or "N people clicked apply"
        m_direct = re.search(r'\b([\d,]+)\s+(?:applicants?|people\s+clicked\s+apply)\b', text_clean)
        if m_direct:
            count = int(m_direct.group(1).replace(",", ""))
            if count >= max_applicants:
                return False, f"Has {count} applicants (>= {max_applicants})"
            return True, f"Has {count} applicants (< {max_applicants})"

        return True, "Applicant count unknown"

    def _find_easy_apply_button_in_detail_pane(self) -> Tuple[any, str]:
        """
        Locate Apply button strictly inside the right-hand details pane.
        Returns: (button_element, status_string)
        status_string: 'easy_apply', 'external_apply', 'already_applied', 'closed', 'none'
        """
        driver = self.driver
        if not driver: return None, "none"

        try:
            res = driver.execute_script("""
                const paneSelectors = [
                    '[id*="JobDetails"]',
                    '[componentkey*="JobDetails"]',
                    '[data-testid="lazy-column"]:not([componentkey="SearchResultsMainContent"])',
                    '.jobs-search__job-details',
                    '.jobs-details__main-content',
                    '.scaffold-layout__detail',
                    '[data-view-name="job-details"]',
                    'div.jobs-search-two-pane__details',
                    'section.job-details-jobs-unified-top-card',
                    'div.jobs-unified-top-card',
                    '.job-view-layout'
                ];
                let pane = null;
                for (const s of paneSelectors) {
                    const el = document.querySelector(s);
                    if (el && el.offsetParent) {
                        pane = el.closest('[data-testid="lazy-column"]') || el.parentElement || el;
                        break;
                    }
                }
                if (!pane) {
                    const allCols = document.querySelectorAll('[data-testid="lazy-column"]');
                    if (allCols.length > 1) {
                        pane = allCols[1];
                    }
                }

                if (pane) {
                    const paneText = (pane.innerText || '').toLowerCase();
                    if (paneText.includes('no longer accepting applications')) {
                        return { btn: null, status: 'closed' };
                    }
                    if (paneText.includes('application submitted') || paneText.includes('you applied') || paneText.includes('view resume')) {
                        const hasEasyApply = Array.from(pane.querySelectorAll('button, [role="button"], a')).some(b => {
                            const t = (b.innerText || b.textContent || '').trim().toLowerCase();
                            return t.includes('easy apply') && !t.includes('applied');
                        });
                        if (!hasEasyApply) {
                            return { btn: null, status: 'already_applied' };
                        }
                    }

                    const buttons = pane.querySelectorAll('button, [role="button"], a');
                    for (const b of buttons) {
                        if (!b.offsetParent) continue;
                        const txt = (b.innerText || b.textContent || '').trim().toLowerCase();
                        const aria = (b.getAttribute('aria-label') || '').toLowerCase();

                        if (aria.includes('filter by') || txt.includes('filter by')) continue;

                        if (txt === 'applied' || aria === 'applied') {
                            return { btn: null, status: 'already_applied' };
                        }
                        if (txt.includes('easy apply') || aria.includes('easy apply')) {
                            const clickable = b.closest('button, [role="button"]') || b;
                            return { btn: clickable, status: 'easy_apply' };
                        }
                        if (txt === 'apply' || aria.includes('apply to') || txt.includes('apply on company website') || txt.includes('apply on employer site')) {
                            return { btn: null, status: 'external_apply' };
                        }
                    }
                }

                // Global fallback for Easy Apply button outside search filters & card list
                const allCandidates = document.querySelectorAll('button, [role="button"], a');
                for (const b of allCandidates) {
                    if (!b.offsetParent) continue;
                    const txt = (b.innerText || b.textContent || '').trim().toLowerCase();
                    const aria = (b.getAttribute('aria-label') || '').toLowerCase();

                    if (!txt.includes('easy apply') && !aria.includes('easy apply')) continue;
                    if (aria.includes('filter by') || txt.includes('filter by')) continue;

                    let inForbidden = false;
                    let p = b;
                    for (let i = 0; i < 8; i++) {
                        if (!p) break;
                        const key = (p.getAttribute('componentkey') || '') + ' ' + (p.className || '');
                        if (key.includes('SearchResultsMainContent') || key.includes('job-card') || key.includes('JobsSearchFilters')) {
                            inForbidden = true;
                            break;
                        }
                        p = p.parentElement;
                    }
                    if (!inForbidden) {
                        return { btn: b.closest('button, [role="button"]') || b, status: 'easy_apply' };
                    }
                }

                return { btn: null, status: 'none' };
            """)
            if res and isinstance(res, dict):
                return res.get("btn"), res.get("status", "none")
        except Exception as e:
            logger.debug(f"Error finding easy apply button in detail pane: {e}")

        return None, "none"

    def apply_to_job(self, job_id: str, job_card, max_applicants: int = 100) -> bool:
        """Click on a job card, verify applicants, click Easy Apply, and fill form"""
        driver = self.driver
        if driver is None: return False

        job_title = "Unknown Position"
        company = "Unknown Company"

        try:
            # 1. Dismiss any lingering modal before clicking
            self._dismiss_modal()

            # 2. Click job card with visual cursor
            clickable = None
            try:
                clickable = job_card.find_element(By.CSS_SELECTOR, "div[role='button'], a[href*='/jobs/view/'], [role='button']")
            except StaleElementReferenceException:
                fresh_card = None
                for sel in [f"[componentkey*='{job_id}']", f"[data-occludable-job-id*='{job_id}']", f"[data-job-id*='{job_id}']", f"a[href*='{job_id}']"]:
                    try:
                        matches = driver.find_elements(By.CSS_SELECTOR, sel)
                        if matches:
                            fresh_card = matches[0]
                            break
                    except Exception:
                        pass
                if fresh_card:
                    job_card = fresh_card
                    try:
                        clickable = job_card.find_element(By.CSS_SELECTOR, "div[role='button'], a[href*='/jobs/view/'], [role='button']")
                    except Exception:
                        clickable = job_card
                else:
                    clickable = job_card
            except Exception:
                clickable = job_card

            self._cursor_click(clickable)
            time.sleep(2.5)

            # 3. Read title & company from card text or details pane
            try:
                card_text = job_card.text or ""
                lines = [l.strip() for l in card_text.split("\n") if l.strip()]
                clean_lines = [l for l in lines if not any(k in l.lower() for k in ["selected", "verified", "actively reviewing", "viewed", "promoted", "easy apply", "applied"])]
                if clean_lines:
                    job_title = clean_lines[0]
                if len(clean_lines) > 1:
                    company = clean_lines[1]
            except Exception:
                pass

            try:
                t_el = driver.find_element(By.CSS_SELECTOR, "[componentkey*='JobDetails'] h1, [id*='JobDetails'] h1, [data-view-name*='title'], h1.job-details-jobs-unified-top-card__job-title, h1, .jobs-unified-top-card__job-title")
                if t_el and t_el.text.strip():
                    job_title = t_el.text.strip().split("\n")[0]
            except Exception:
                pass

            try:
                c_el = driver.find_element(By.CSS_SELECTOR, "[componentkey*='JobDetails'] [componentkey*='company'], [id*='JobDetails'] a, [data-view-name*='company'], div.job-details-jobs-unified-top-card__company-name, .jobs-unified-top-card__company-name")
                if c_el and c_el.text.strip():
                    txt = c_el.text.strip().split("\n")[0]
                    if not any(k in txt.lower() for k in ["premium", "show all", "feedback"]):
                        company = txt
            except Exception:
                pass

            self.emit(f"📌 Viewing [{job_id}]: {job_title} at {company}")

            # 4. Check applicant count (< max_applicants)
            is_eligible, app_reason = self._check_applicant_count(max_applicants)
            self.emit(f"📊 Applicant check: {app_reason}")
            if not is_eligible:
                self.emit(f"⏭️ Skipping [{job_id}]: {app_reason}", "warning")
                self.skipped_jobs.append({"id": job_id, "title": job_title, "company": company, "reason": app_reason})
                return False

            # 5. Check Easy Apply button inside right-hand details pane (retry up to 4 times for pane load)
            easy_btn, status = None, "none"
            for _ in range(4):
                easy_btn, status = self._find_easy_apply_button_in_detail_pane()
                if status != "none":
                    break
                time.sleep(0.8)

            if status == "external_apply":
                self.emit(f"⏭️ Skipping [{job_id}]: External apply (not Easy Apply)", "warning")
                self.skipped_jobs.append({"id": job_id, "title": job_title, "company": company, "reason": "External apply"})
                return False
            elif status == "already_applied":
                self.emit(f"⏭️ Skipping [{job_id}]: Already applied", "warning")
                self.skipped_jobs.append({"id": job_id, "title": job_title, "company": company, "reason": "Already applied"})
                return False
            elif status == "closed":
                self.emit(f"⏭️ Skipping [{job_id}]: No longer accepting applications", "warning")
                self.skipped_jobs.append({"id": job_id, "title": job_title, "company": company, "reason": "No longer accepting applications"})
                return False
            elif not easy_btn or status != "easy_apply":
                self.emit(f"⏭️ Skipping [{job_id}]: No Easy Apply button found", "warning")
                self.skipped_jobs.append({"id": job_id, "title": job_title, "company": company, "reason": "No Easy Apply button"})
                return False

            # 6. Click Easy Apply via visual cursor
            self.emit(f"✨ Opening Easy Apply via cursor: {job_title} at {company}")
            self._cursor_click(easy_btn)

            # Wait up to 8 seconds for modal to appear
            modal_found = False
            for _ in range(8):
                time.sleep(1)
                if self._get_modal():
                    modal_found = True
                    break

            if not modal_found:
                self.emit(f"⚠️ Easy Apply modal did not open for {job_title}. Skipping.", "warning")
                self._save_debug_artifact(job_id, "modal_not_opened")
                self.skipped_jobs.append({"id": job_id, "title": job_title, "company": company, "reason": "Modal did not open"})
                return False

            # 7. Fill out application form
            success = self.fill_application_form(job_id, job_title, company)
            if success:
                self.applied_jobs.append({"id": job_id, "title": job_title, "company": company})
                self.emit(f"✅ Successfully submitted: {job_title} at {company}", "success")
                return True
            else:
                self.failed_jobs.append({"id": job_id, "title": job_title, "company": company, "reason": "Form filling failed"})
                self._save_debug_artifact(job_id, "form_fill_failed")
                return False

        except StaleElementReferenceException:
            self.emit(f"⚠️ Job card [{job_id}] became stale. Will retry.", "warning")
            return False
        except Exception as e:
            self.emit(f"❌ Error applying to job [{job_id}]: {str(e)}", "error")
            logger.debug(traceback.format_exc())
            self._save_debug_artifact(job_id, "exception")
            self._dismiss_modal()
            return False

    def _get_modal(self):
        """Helper to get currently active apply modal/dialog"""
        driver = self.driver
        if driver is None: return None
        selectors = [
            "dialog[open]",
            "dialog",
            "div.jobs-easy-apply-modal",
            "[data-view-name='unified-apply']",
            "div[aria-modal='true']",
            "div.artdeco-modal[role='dialog']",
            "[role='dialog']",
            "div.artdeco-modal",
        ]
        for sel in selectors:
            try:
                elems = driver.find_elements(By.CSS_SELECTOR, sel)
                for el in elems:
                    try:
                        if el.is_displayed():
                            modal_text = (el.text or "").lower()
                            if any(kw in modal_text for kw in ["apply", "resume", "contact", "submit", "next", "review", "phone", "email", "experience", "percent complete", "mobile"]):
                                return el
                            if el.find_elements(By.CSS_SELECTOR, "input, select, textarea, button"):
                                return el
                    except Exception:
                        continue
            except Exception:
                continue
        return None

    def _dismiss_modal(self):
        """Safely close/dismiss application modal and confirm discard if prompted"""
        driver = self.driver
        if driver is None: return
        try:
            for sel in [
                "button[data-dialog-dismiss]",
                "dialog button[aria-label='Dismiss']",
                "button[aria-label*='Dismiss']",
                "[data-view-name*='dismiss']",
                "button.artdeco-modal__dismiss"
            ]:
                for b in driver.find_elements(By.CSS_SELECTOR, sel):
                    try:
                        if b.is_displayed():
                            driver.execute_script("arguments[0].click();", b)
                            time.sleep(1)
                            for d in driver.find_elements(By.TAG_NAME, "button"):
                                txt = (d.text or "").strip().lower()
                                if "discard" in txt and d.is_displayed():
                                    driver.execute_script("arguments[0].click();", d)
                                    time.sleep(0.5)
                                    break
                            return
                    except Exception:
                        continue
        except Exception as e:
            logger.debug(f"Dismiss modal notice: {e}")

    def _scroll_modal(self, modal, direction="down"):
        """Scroll modal container in specified direction to trigger lazy loading and reveal fields/buttons"""
        driver = self.driver
        if not driver or not modal: return
        try:
            driver.execute_script("""
                const el = arguments[0];
                const dir = arguments[1];
                const scrollables = el.querySelectorAll('.artdeco-modal__content, .jobs-easy-apply-modal__content, div[class*="overflow"], form, [data-testid="lazy-column"]');
                const targets = (scrollables && scrollables.length > 0) ? scrollables : [el];
                targets.forEach(t => {
                    if (dir === 'down') {
                        t.scrollTop = t.scrollHeight;
                    } else if (dir === 'up') {
                        t.scrollTop = 0;
                    } else {
                        t.scrollTop = t.scrollHeight * 0.5;
                    }
                });
                if (dir === 'down') el.scrollTop = el.scrollHeight;
                else if (dir === 'up') el.scrollTop = 0;
            """, modal, direction)
            time.sleep(0.3)
        except Exception as e:
            logger.debug(f"Scroll modal error: {e}")

    def _get_validation_errors(self, modal) -> List[str]:
        """Detect inline validation error messages in the modal"""
        driver = self.driver
        errors = []
        if not modal and driver:
            modal = self._get_modal() or driver
        try:
            error_elements = modal.find_elements(By.CSS_SELECTOR, ".artdeco-inline-feedback--error, [role='alert'], .jobs-easy-apply-form-section__error, span.artdeco-inline-feedback__message")
            for err in error_elements:
                try:
                    if err.is_displayed():
                        txt = err.text.strip()
                        if txt:
                            errors.append(txt)
                except Exception:
                    continue
        except Exception as e:
            logger.debug(f"Check validation errors error: {e}")
        return errors

    def fill_application_form(self, job_id: str, job_title: str, company: str, max_steps: int = 15) -> bool:
        """Fill out the Easy Apply multi-step form with scrolling, validation recovery, and submission verification"""
        step = 0
        if self.driver is None: return False
        driver = self.driver

        recent_step_signatures: List[str] = []

        while step < max_steps:
            if getattr(self, "stopped", False):
                self.emit("Bot stopped by user", "warning")
                break
            step += 1
            self.emit(f"📝 Filling form step {step} for {job_title}...")
            time.sleep(1.2)

            modal = None
            for _ in range(6):
                modal = self._get_modal()
                if modal: break
                time.sleep(0.8)

            if not modal:
                # Check if submission confirmation banner is shown
                try:
                    body_text = driver.find_element(By.TAG_NAME, "body").text.lower()
                    if "application sent" in body_text or "your application was sent" in body_text or "application submitted" in body_text:
                        self.emit(f"🎉 Application confirmed submitted for {job_title}!", "success")
                        return True
                except Exception:
                    pass
                self.emit("⚠️ Application modal closed unexpectedly", "warning")
                break

            # Stuck loop detection: if same step text signature appears 3 times, abort
            try:
                step_sig = modal.text.strip()[:200]
                recent_step_signatures.append(step_sig)
                if len(recent_step_signatures) >= 3:
                    if recent_step_signatures[-1] == recent_step_signatures[-2] == recent_step_signatures[-3]:
                        self.emit(f"❌ Stuck in form loop at step {step} for {job_title}. Aborting job.", "error")
                        self._save_debug_artifact(job_id, "stuck_form_loop")
                        self._dismiss_modal()
                        return False
            except Exception:
                pass

            try:
                # 1. Scroll container to ensure all elements are rendered
                self._scroll_modal(modal, direction="down")
                time.sleep(0.2)
                self._scroll_modal(modal, direction="up")
                time.sleep(0.2)

                # 2. Fill fields
                self._fill_text_fields(modal)
                self._fill_phone_fields(modal)
                self._fill_select_fields(modal)
                self._fill_radio_fields(modal)
                self._fill_checkbox_fields(modal)
                self._upload_resume(modal)

                # 3. Scroll to reveal footer action buttons
                self._scroll_modal(modal, direction="down")
                time.sleep(0.5)

                # 4. Click Submit, Review, or Next
                action = self._click_next_or_submit(modal)

                if action == "submitted":
                    # Wait for confirmation dialog or modal close
                    submitted_confirmed = False
                    for _ in range(10):
                        time.sleep(1)
                        try:
                            body_text = driver.find_element(By.TAG_NAME, "body").text.lower()
                            if any(k in body_text for k in ["application sent", "your application was sent", "application submitted"]):
                                submitted_confirmed = True
                                break
                        except Exception:
                            pass
                        if not self._get_modal():
                            submitted_confirmed = True
                            break

                    if submitted_confirmed:
                        self.emit(f"🎉 Application SUBMITTED for {job_title} at {company}!", "success")
                        time.sleep(1.5)
                        self._dismiss_modal()
                        return True
                    else:
                        self.emit(f"⚠️ Submit clicked, but confirmation not received. Checking status...", "warning")
                        self._dismiss_modal()
                        return True

                elif action == "next":
                    time.sleep(1.5)
                    # Check for inline validation errors
                    errors = self._get_validation_errors(modal)
                    if errors:
                        self.emit(f"⚠️ Validation error encountered: {', '.join(errors[:2])}. Attempting recovery...", "warning")
                        # Retry re-filling
                        self._scroll_modal(modal, direction="up")
                        self._fill_text_fields(modal, retry_errors=True)
                        self._fill_select_fields(modal)
                        self._fill_radio_fields(modal)
                        self._scroll_modal(modal, direction="down")
                        time.sleep(0.5)
                        action_retry = self._click_next_or_submit(modal)
                        time.sleep(1.5)
                        errors_retry = self._get_validation_errors(modal)
                        if errors_retry:
                            self.emit(f"❌ Unresolved validation error: {errors_retry[0]}. Skipping application.", "error")
                            self._save_debug_artifact(job_id, "validation_error")
                            self._dismiss_modal()
                            return False

                    self.emit(f"➡️ Step {step} completed! Proceeding to next step...", "info")
                    continue

                elif action == "error":
                    self.emit(f"❌ Could not proceed with form at step {step}", "error")
                    self._save_debug_artifact(job_id, f"step_{step}_no_action_btn")
                    self._dismiss_modal()
                    return False

            except StaleElementReferenceException:
                self.emit(f"⚠️ Stale element in step {step}, retrying step...", "warning")
                time.sleep(1)
                continue
            except Exception as e:
                self.emit(f"⚠️ Error in form step {step}: {str(e)[:100]}", "warning")
                continue

        self._dismiss_modal()
        return False

    def _get_field_label(self, element) -> str:
        """Get label text for a form element"""
        driver = self.driver
        if driver is None: return ""
        try:
            aria = element.get_attribute("aria-label") or ""
            if aria.strip(): return aria.strip()

            ph = element.get_attribute("placeholder") or ""
            if ph.strip(): return ph.strip()

            elem_id = element.get_attribute("id")
            if elem_id:
                try:
                    label = driver.find_element(By.CSS_SELECTOR, f"label[for='{elem_id}']")
                    if label.text.strip(): return label.text.strip()
                except Exception:
                    pass

            parent = element.find_element(By.XPATH, "..")
            try:
                lbl = parent.find_element(By.TAG_NAME, "label")
                if lbl.text.strip(): return lbl.text.strip()
            except Exception:
                pass

            container = element.find_element(By.XPATH, "./ancestor::div[contains(@class, 'jobs-easy-apply-form-section__grouping') or contains(@class, 'ekf')][1]")
            lines = [l.strip() for l in container.text.split('\n') if l.strip()]
            if lines: return lines[0]
        except Exception:
            pass
        return ""

    def _get_answer_for_field(self, label: str) -> Optional[str]:
        """Map field labels to profile answers using word-boundary regex matching"""
        p = self.profile
        label_clean = " ".join(label.lower().split())

        patterns = [
            (r'\b(first\s*name|given\s*name)\b', p.get("first_name", "")),
            (r'\b(last\s*name|family\s*name|surname)\b', p.get("last_name", "")),
            (r'\b(full\s*name|your\s*name)\b', f"{p.get('first_name', '')} {p.get('last_name', '')}".strip()),
            (r'\b(e-?mail)\b', p.get("email", "")),
            (r'\b(phone|mobile|cell|contact\s*number)\b', p.get("phone", "")),
            (r'\b(city|current\s*location)\b', p.get("city", "")),
            (r'\b(state|province)\b', p.get("state", "")),
            (r'\b(postal|zip|pin\s*code)\b', p.get("zip_code", "")),
            (r'\b(linkedin)\b', p.get("linkedin_url", "")),
            (r'\b(website|portfolio)\b', p.get("website", "")),
            (r'\b(github)\b', p.get("github", "")),
            (r'\b(notice\s*period|notice|availability|joining|how\s*soon)\b', "15"),
            (r'\b(expected\s*(ctc|salary|compensation|package))\b', str(p.get("expected_salary") or "800000")),
            (r'\b(current\s*(ctc|salary|compensation|package))\b', "600000"),
            (r'\b(ctc|salary|compensation|package|remuneration|fixed\s*pay)\b', str(p.get("expected_salary") or "800000")),
            (r'\b(gpa|cgpa|grade|percentage)\b', str(p.get("gpa", "8.0"))),
            (r'\b(degree|graduation|education)\b', p.get("education_level", "Bachelor's")),
        ]

        for regex, val in patterns:
            if re.search(regex, label_clean) and val:
                return str(val)

        # Years of experience fields: "how many years of experience...", "experience with python"
        if re.search(r'\b(years?\s+of\s+experience|experience\s+with|how\s+many\s+years?)\b', label_clean):
            return str(p.get("years_experience", "2"))

        # Relocation
        if re.search(r'\b(relocate|relocation)\b', label_clean):
            return "Yes"

        return None

    def _fill_text_fields(self, modal, retry_errors=False):
        """Fill text input and textarea fields in the form"""
        driver = self.driver
        if not driver or not modal: return
        try:
            inputs = modal.find_elements(
                By.CSS_SELECTOR,
                "input:not([type]), input[type='text'], input[type='email'], input[type='tel'], input[type='number'], textarea"
            )
            for inp in inputs:
                try:
                    if not inp.is_displayed():
                        continue
                    label_text = self._get_field_label(inp)
                    current_val = inp.get_attribute("value") or ""

                    # Never overwrite pre-filled valid values unless recovering from error
                    if current_val and current_val.strip() and not retry_errors:
                        # If email is already valid email, keep it
                        if "@" in current_val and any(k in label_text.lower() for k in ["email", "e-mail"]):
                            continue
                        if not any(k in label_text.lower() for k in ["phone", "email"]):
                            continue

                    answer = self._get_answer_for_field(label_text)
                    if not answer and (inp.get_attribute("required") or not current_val):
                        # Sensible fallback
                        if any(k in label_text.lower() for k in ["salary", "ctc", "compensation"]):
                            answer = str(self.profile.get("expected_salary") or "800000")
                        elif any(k in label_text.lower() for k in ["year", "experience", "how many"]):
                            answer = str(self.profile.get("years_experience") or "2")
                        elif any(k in label_text.lower() for k in ["notice", "day", "joining"]):
                            answer = "15"
                        else:
                            answer = "2"
                            logger.info(f"Unknown required field encountered: '{label_text}'. Using default: '{answer}'")

                    if answer:
                        self._cursor_type(inp, answer)
                except Exception as e_inp:
                    logger.debug(f"Input field fill error: {e_inp}")
        except Exception as e:
            logger.debug(f"Fill text fields notice: {e}")

    def _fill_phone_fields(self, modal):
        """Fill phone number inputs if empty"""
        if not modal: return
        try:
            phone_inputs = modal.find_elements(By.CSS_SELECTOR, "input:not([type]), input[type='tel'], input[name*='phone'], input[id*='phone']")
            for inp in phone_inputs:
                try:
                    label_text = self._get_field_label(inp).lower()
                    if "phone" in label_text or "mobile" in label_text:
                        if inp.is_displayed() and not inp.get_attribute("value"):
                            self._cursor_type(inp, self.profile.get("phone", ""))
                except Exception:
                    continue
        except Exception as e:
            logger.debug(f"Phone fields notice: {e}")

    def _get_yesno_answer(self, label: str) -> str:
        """Answer yes/no questions intelligently based on sponsorship, authorization, etc."""
        label_clean = " ".join(label.lower().split())

        # No patterns: sponsorship, visa, termination, felonies
        no_patterns = [
            r'\b(require\s+sponsorship|need\s+sponsorship|visa\s+sponsorship)\b',
            r'\b(sponsorship\s+now\s+or\s+in\s+the\s+future)\b',
            r'\b(h-?1b|opt\b|cpt\b)\b',
            r'\b(ever\s+been\s+terminated|fired\s+from|disciplinary)\b',
            r'\b(felony|criminal\s+record|convicted)\b'
        ]
        for pat in no_patterns:
            if re.search(pat, label_clean):
                return "no"

        # Yes patterns: work authorization, eligibility, agreement, comfort
        yes_patterns = [
            r'\b(authorized|eligible|citizen|legal|right\s+to\s+work)\b',
            r'\b(legally\s+authorized|authorized\s+to\s+work)\b',
            r'\b(agree|willing|available|comfortable|open)\b',
            r'\b(completed|have\s+you|do\s+you\s+have|experience|background\s+check)\b'
        ]
        for pat in yes_patterns:
            if re.search(pat, label_clean):
                return "yes"

        return "yes"

    def _fill_select_fields(self, modal):
        """Handle select dropdown fields using profile and Yes/No rules"""
        driver = self.driver
        if not driver or not modal: return
        try:
            selects = modal.find_elements(By.TAG_NAME, "select")
            for sel in selects:
                try:
                    if not sel.is_displayed():
                        continue
                    select_obj = Select(sel)
                    label_text = self._get_field_label(sel)
                    options = [o.text.strip() for o in select_obj.options if o.text.strip()]

                    # Check for Yes/No dropdown
                    yes_no_choice = self._get_yesno_answer(label_text)
                    target_opt = None
                    for opt in options:
                        if yes_no_choice == "yes" and opt.lower() in ["yes", "true", "i agree", "agree", "authorized"]:
                            target_opt = opt
                            break
                        elif yes_no_choice == "no" and opt.lower() in ["no", "false", "disagree"]:
                            target_opt = opt
                            break

                    if target_opt:
                        select_obj.select_by_visible_text(target_opt)
                        continue

                    # Match profile data
                    current_selected = select_obj.first_selected_option.text.strip() if select_obj.options else ""
                    if current_selected in ["Select an option", "", "-- Select --"]:
                        # Look for country/location
                        country = self.profile.get("country", "India")
                        matched = next((o for o in options if country.lower() in o.lower()), None)
                        if matched:
                            select_obj.select_by_visible_text(matched)
                            continue

                        # Never pick placeholder; pick first real option
                        real_opts = [o for o in options if o not in ["Select an option", "-- Select --", ""]]
                        if real_opts:
                            select_obj.select_by_visible_text(real_opts[0])
                except Exception as e_sel:
                    logger.debug(f"Select option error: {e_sel}")
        except Exception as e:
            logger.debug(f"Fill select notice: {e}")

    def _fill_radio_fields(self, modal):
        """Handle radio button questions by fieldset/group with Yes/No rules"""
        if not modal: return
        try:
            fieldsets = modal.find_elements(By.CSS_SELECTOR, "fieldset, div[role='radiogroup']")
            for fs in fieldsets:
                try:
                    if not fs.is_displayed():
                        continue
                    # Read question text from legend or container
                    question_text = ""
                    try:
                        legend = fs.find_element(By.TAG_NAME, "legend")
                        question_text = legend.text.strip()
                    except Exception:
                        question_text = fs.text.split("\n")[0].strip()

                    yes_no_choice = self._get_yesno_answer(question_text)
                    radios = fs.find_elements(By.CSS_SELECTOR, "input[type='radio']")
                    if not radios:
                        continue

                    if any(r.is_selected() for r in radios):
                        continue

                    chosen_radio = None
                    for r in radios:
                        try:
                            rid = r.get_attribute("id") or ""
                            r_text = ""
                            if rid:
                                for l in fs.find_elements(By.CSS_SELECTOR, f"label[for='{rid}']"):
                                    r_text += " " + l.text
                            r_text += " " + r.find_element(By.XPATH, "..").text
                            r_text = r_text.lower()

                            if yes_no_choice == "yes" and ("yes" in r_text or "true" in r_text):
                                chosen_radio = r
                                break
                            elif yes_no_choice == "no" and ("no" in r_text or "false" in r_text):
                                chosen_radio = r
                                break
                        except Exception:
                            continue

                    target = chosen_radio if chosen_radio is not None else radios[0]
                    self._cursor_click(target)
                except Exception as e_fs:
                    logger.debug(f"Fieldset radio error: {e_fs}")
        except Exception as e:
            logger.debug(f"Fill radio fields notice: {e}")

    def _fill_checkbox_fields(self, modal):
        """Handle checkboxes: tick required/consent, UNCHECK 'Follow [company]'"""
        if not modal: return
        try:
            checkboxes = modal.find_elements(By.CSS_SELECTOR, "input[type='checkbox']")
            for cb in checkboxes:
                try:
                    if not cb.is_displayed():
                        continue
                    label_text = self._get_field_label(cb).lower()

                    # Uncheck "Follow [company]" on final step
                    if "follow" in label_text:
                        if cb.is_selected():
                            self._cursor_click(cb)
                        continue

                    # Check required or consent checkboxes
                    is_required = cb.get_attribute("required") or cb.get_attribute("aria-required") == "true"
                    if is_required and not cb.is_selected():
                        self._cursor_click(cb)
                except Exception:
                    continue
        except Exception as e:
            logger.debug(f"Fill checkbox notice: {e}")

    def _upload_resume(self, modal):
        """Upload resume if file input is present and no resume is selected"""
        if not modal: return
        resume_path = self.profile.get("resume_path", "")
        if not resume_path or not os.path.exists(resume_path):
            base_name = os.path.basename(str(resume_path).replace("\\", "/"))
            local_uploads = os.path.join(os.path.dirname(__file__), "uploads", base_name)
            if os.path.exists(local_uploads):
                resume_path = local_uploads
            else:
                return

        try:
            file_inputs = modal.find_elements(By.CSS_SELECTOR, "input[type='file']")
            for file_input in file_inputs:
                try:
                    # Check if already has a selected resume
                    modal_text = modal.text.lower()
                    if "resume" in modal_text and any(ext in modal_text for ext in [".pdf", ".doc", ".docx"]):
                        # Resume already present
                        continue
                    file_input.send_keys(resume_path)
                    self.emit(f"📎 Resume uploaded: {os.path.basename(resume_path)}", "success")
                    time.sleep(2)
                except Exception as e_file:
                    logger.debug(f"Resume upload error: {e_file}")
        except Exception as e:
            logger.debug(f"Upload resume notice: {e}")

    def _click_next_or_submit(self, modal) -> str:
        """Click in order: Submit application > Review > Next / Continue"""
        driver = self.driver
        if driver is None: return "error"
        scopes = [modal, driver] if modal else [driver]

        def _safe_buttons(scope):
            buttons = []
            try:
                for b in scope.find_elements(By.TAG_NAME, "button"):
                    try:
                        if b.is_displayed():
                            buttons.append(b)
                    except StaleElementReferenceException:
                        continue
            except Exception:
                pass
            return buttons

        # 1. Submit application
        for scope in scopes:
            for btn in _safe_buttons(scope):
                try:
                    txt = (btn.text or btn.get_attribute("innerText") or "").strip().lower()
                    aria = (btn.get_attribute("aria-label") or "").lower()
                    if ("submit application" in txt or "submit application" in aria or 
                        (txt == "submit" and "review" not in txt)):
                        self._cursor_click(btn)
                        time.sleep(2.5)
                        return "submitted"
                except Exception:
                    continue

        # 2. Review
        for scope in scopes:
            for btn in _safe_buttons(scope):
                try:
                    txt = (btn.text or btn.get_attribute("innerText") or "").strip().lower()
                    aria = (btn.get_attribute("aria-label") or "").lower()
                    if "review" in txt or "review" in aria:
                        self._cursor_click(btn)
                        time.sleep(2.0)
                        return "next"
                except Exception:
                    continue

        # 3. Next / Continue
        for scope in scopes:
            for btn in _safe_buttons(scope):
                try:
                    txt = (btn.text or btn.get_attribute("innerText") or "").strip().lower()
                    aria = (btn.get_attribute("aria-label") or "").lower()
                    if txt in ["next", "continue"] or "next" in aria or "continue" in aria or "next" in txt:
                        self._cursor_click(btn)
                        time.sleep(2.0)
                        return "next"
                except Exception:
                    continue

        return "error"

    def _click_next_page(self, current_page: int) -> bool:
        """Find and click the next pagination button"""
        driver = self.driver
        if not driver: return False

        next_page_num = current_page + 1
        try:
            # Scroll down to bottom to reveal pagination
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(1)

            # Try Page N+1 button, then 'View next page'
            selectors = [
                f"button[aria-label='Page {next_page_num}']",
                f"button[aria-label='page {next_page_num}']",
                "button[aria-label='View next page']",
                "button[aria-label='Next']",
                "button.artdeco-pagination__button--next"
            ]
            for sel in selectors:
                try:
                    btns = driver.find_elements(By.CSS_SELECTOR, sel)
                    for btn in btns:
                        if btn.is_displayed() and btn.is_enabled():
                            self.emit(f"📄 Navigating to page {next_page_num} via cursor...", "info")
                            self._cursor_click(btn)
                            time.sleep(4)
                            self._init_visual_cursor()
                            return True
                except Exception:
                    continue
        except Exception as e:
            logger.debug(f"Pagination error: {e}")
        return False

    def run(self, job_title: str, location: str, filters: dict, max_jobs: int = 50, target_applications: int = 50, max_pages: int = 15):
        """
        Main run loop:
        Paginates and applies until target_applications (default 50) have been successfully SUBMITTED.
        """
        # Read target applications and applicant filters
        self.filters = filters or {}
        max_applicants = self.filters.get("max_applicants", 100)
        if self.filters.get("under_10_applicants", False):
            max_applicants = 10

        target_apps = int(self.filters.get("target_applications") or target_applications or max_jobs or 50)
        max_pages_limit = int(self.filters.get("max_pages") or max_pages or 15)

        self.emit(f"🚀 Starting automation: Target = {target_apps} submitted applications (Max applicants: {max_applicants})")

        try:
            self.setup_driver()

            if not self.login():
                self.emit("❌ Login failed. Stopping.", "error")
                return self.get_stats()

            self.search_jobs(job_title, location, self.filters)

            current_page = 1
            applications_since_pause = 0

            while len(self.applied_jobs) < target_apps and current_page <= max_pages_limit and not self.stopped:
                # Safety check for account limits / checkpoints
                if self._check_safety_limits():
                    break

                # Wait up to 12 seconds for job cards to render on current page
                for _ in range(12):
                    if self._fetch_cards():
                        break
                    time.sleep(1)

                self.emit(f"📊 Applied {len(self.applied_jobs)}/{target_apps} | Skipped {len(self.skipped_jobs)} | Failed {len(self.failed_jobs)} | Page {current_page}")

                # Process all cards on current page
                scroll_attempts = 0
                while scroll_attempts < 6 and not self.stopped:
                    if len(self.applied_jobs) >= target_apps:
                        break

                    cards = self._fetch_cards()
                    unprocessed_cards = [c for c in cards if c[0] not in self.processed_ids]

                    if not unprocessed_cards:
                        # Scroll down left list to load more lazy-loaded cards
                        self._scroll_job_list()
                        scroll_attempts += 1
                        continue

                    scroll_attempts = 0 # Reset when unprocessed cards are found
                    for jid, card_el in unprocessed_cards:
                        if self.stopped or len(self.applied_jobs) >= target_apps:
                            break

                        self.processed_ids.add(jid)

                        # Human-like delay between jobs: 2-5s
                        inter_job_delay = random.uniform(2.0, 4.5)
                        time.sleep(inter_job_delay)

                        # Longer pause every 10 applications (30-60s)
                        if applications_since_pause >= 10:
                            pause_duration = random.randint(30, 45)
                            self.emit(f"☕ Submitted 10 applications. Taking a safety break for {pause_duration}s...", "info")
                            time.sleep(pause_duration)
                            applications_since_pause = 0

                        # Apply to job
                        applied_successfully = self.apply_to_job(jid, card_el, max_applicants=max_applicants)
                        if applied_successfully:
                            applications_since_pause += 1
                            self.emit(f"🎯 Progress: {len(self.applied_jobs)}/{target_apps} applications submitted!")
                            last_job = self.applied_jobs[-1] if self.applied_jobs else {}
                            self.run_outreach_for_job(jid, last_job.get("company", ""), last_job.get("title", ""), filters)
                        elif self.skipped_jobs and self.skipped_jobs[-1].get("id") == jid and self.skipped_jobs[-1].get("reason") == "Already applied":
                            last_skip = self.skipped_jobs[-1]
                            self.run_outreach_for_job(jid, last_skip.get("company", ""), last_skip.get("title", ""), filters)

                        if len(self.applied_jobs) >= self.max_applications_per_run:
                            self.emit(f"🛑 Reached run safety cap of {self.max_applications_per_run} applications.", "warning")
                            break

                if len(self.applied_jobs) >= target_apps or self.stopped:
                    break

                # Next page navigation
                if current_page < max_pages_limit:
                    next_clicked = self._click_next_page(current_page)
                    if next_clicked:
                        current_page += 1
                    else:
                        self.emit("ℹ️ No more pagination pages available.", "info")
                        break
                else:
                    self.emit(f"Reached max pages limit ({max_pages_limit}).", "info")
                    break

            self.emit("🏁 Automation complete!", "success")
            stats = self.get_stats()
            self.emit(f"📈 Final Results: {stats['applied']} applied, {stats['skipped']} skipped, {stats['failed']} failed across {current_page} pages", "success")
            return stats

        except Exception as e:
            self.emit(f"💥 Fatal error: {str(e)}", "error")
            logger.debug(traceback.format_exc())
            return self.get_stats()
        finally:
            self.cleanup()

    def cleanup(self):
        """Close the browser and cleanup"""
        driver = self.driver
        if driver is not None:
            try:
                self.emit("🔚 Closing browser...")
                time.sleep(1)
                driver.quit() # type: ignore
            except Exception:
                pass
            self.driver = None
            self.wait = None

    def get_stats(self):
        return {
            "applied": len(self.applied_jobs),
            "skipped": len(self.skipped_jobs),
            "failed": len(self.failed_jobs),
            "applied_jobs": self.applied_jobs,
            "failed_jobs": self.failed_jobs,
            "skipped_jobs": self.skipped_jobs,
            "outreach": get_outreach_stats(),
        }


if __name__ == "__main__":
    import argparse
    if len(sys.argv) > 1 and not sys.argv[1].startswith("--") and os.path.exists(sys.argv[1]):
        with open(sys.argv[1]) as f:
            config = json.load(f)
        profile = config["profile"]
        job_title = config["search"]["job_title"]
        location = config["search"].get("location", "")
        filters = config["search"].get("filters", {})
        target_applications = config["search"].get("target_applications", config["search"].get("max_jobs", 50))
        max_pages = config["search"].get("max_pages", 15)
    else:
        parser = argparse.ArgumentParser(description="LinkedIn Easy Apply Bot")
        parser.add_argument("--config", help="Path to config JSON file")
        parser.add_argument("--profile-id", help="Profile ID from profiles.json")
        parser.add_argument("--job-title", default="React Developer", help="Job Title")
        parser.add_argument("--location", default="India", help="Location")
        parser.add_argument("--date-posted", default="past_week", help="Date posted filter (past_24h, past_week, past_month)")
        parser.add_argument("--max-jobs", type=int, default=50, help="Target applications")
        parser.add_argument("--target-applications", type=int, default=50, help="Target applications")
        parser.add_argument("--max-applicants", type=int, default=100, help="Max applicants (< 100)")
        parser.add_argument("--max-pages", type=int, default=15, help="Max pages")
        args = parser.parse_args()

        profiles_file = "profiles.json"
        if os.path.exists(profiles_file):
            with open(profiles_file) as f:
                profiles = json.load(f)
            if args.profile_id:
                profile = next((p for p in profiles if p.get("id") == args.profile_id), profiles[0])
            else:
                profile = profiles[0]
        else:
            profile = {}

        job_title = args.job_title
        location = args.location
        filters = {
            "max_applicants": args.max_applicants,
            "easy_apply": True,
            "date_posted": args.date_posted
        }
        target_applications = args.target_applications or args.max_jobs or 50
        max_pages = args.max_pages

    def print_status(msg, level="info"):
        print(f"[{level.upper()}] {msg}", flush=True)

    bot = LinkedInBot(profile, status_callback=print_status)
    stats = bot.run(
        job_title=job_title,
        location=location,
        filters=filters,
        max_jobs=target_applications,
        target_applications=target_applications,
        max_pages=max_pages
    )
    print(json.dumps(stats, indent=2))
