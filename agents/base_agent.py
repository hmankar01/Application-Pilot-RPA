"""
agents/base_agent.py
────────────────────
Shared base class for all specialist agents.

Handles:
  - Browser launch with stealth (bypasses bot detection)
  - Login flow (if the page requires sign-in)
  - Action execution with retry logic
  - Resume file upload
  - Page scanning (readable element dump for debugging)

Specialists inherit this and just define their field_map + run logic.
"""

import os
import time
import json
from playwright.sync_api import sync_playwright, Page, BrowserContext
from config import (
    EMAIL, PASSWORD, SELECTOR_TIMEOUT, STEP_DELAY,
    PAGE_LOAD_TIMEOUT, RESUMES_DIR, MAX_STEPS
)
from utils import logger


class BaseAgent:
    def __init__(self, url: str, jd_text: str, portfolio: dict, resume_filename: str):
        """
        Args:
            url:               The job posting URL
            jd_text:           Full JD text (for essay generation)
            portfolio:         Full portfolio.json data
            resume_filename:   Which resume PDF to upload (e.g. "Harsh_Mankar_AI.pdf")
        """
        self.url = url
        self.jd_text = jd_text
        self.portfolio = portfolio
        self.resume_filename = resume_filename
        self.resume_path = os.path.join(RESUMES_DIR, resume_filename)

        # Playwright references (set during run)
        self.browser = None
        self.context = None
        self.page = None

    # ─────────────────────────────────────────────
    # BROWSER SETUP
    # ─────────────────────────────────────────────

    def launch_browser(self):
        """Launches Chrome with stealth settings to avoid bot detection."""
        logger.info("Launching browser (stealth mode)...")

        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(
            channel="chrome",
            headless=False,                 # Visible so you can watch + intervene if needed
            args=[
                "--start-maximized",
                "--disable-blink-features=AutomationControlled",
                "--disable-features=Translate",
                "--no-default-browser-check",
            ]
        )
        self.context = self.browser.new_context(no_viewport=True)

        # Fake user agent to look like a real browser
        self.context.set_extra_http_headers({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        })

        self.page = self.context.new_page()
        logger.success("Browser ready.")

    def close_browser(self):
        """Closes everything cleanly."""
        try:
            if self.browser:
                self.browser.close()
            if hasattr(self, 'playwright') and self.playwright:
                self.playwright.stop()
        except:
            pass

    # ─────────────────────────────────────────────
    # PAGE NAVIGATION
    # ─────────────────────────────────────────────

    def navigate(self, url: str = None):
        """Opens the target URL and waits for it to load."""
        target = url or self.url
        logger.info(f"Navigating to: {target}")
        self.page.goto(target, timeout=PAGE_LOAD_TIMEOUT * 1000)
        self.page.wait_for_load_state("networkidle", timeout=PAGE_LOAD_TIMEOUT * 1000)
        time.sleep(2)
        logger.success("Page loaded.")

    def get_page_source(self) -> str:
        """Returns raw HTML of current page."""
        return self.page.content()

    # ─────────────────────────────────────────────
    # LOGIN HANDLING
    # ─────────────────────────────────────────────

    def detect_login_page(self) -> bool:
        """
        Checks if the current page has a login form.
        Looks for email + password fields together.
        """
        has_email = self.page.query_selector(
            'input[type="email"], input[name="email"], input[placeholder*="email" i]'
        )
        has_password = self.page.query_selector(
            'input[type="password"], input[name="password"]'
        )
        return bool(has_email and has_password)

    def login(self):
        """
        Fills in email + password and clicks sign in.
        Works generically across most login forms.
        """
        logger.section("LOGIN")

        if not self.detect_login_page():
            logger.info("No login form detected — skipping.")
            return

        logger.info("Login form detected. Filling credentials...")

        # Fill email
        email_field = self.page.query_selector(
            'input[type="email"], input[name="email"], input[placeholder*="email" i]'
        )
        if email_field:
            email_field.fill(EMAIL)
            logger.success("Email filled.")

        # Fill password
        password_field = self.page.query_selector(
            'input[type="password"], input[name="password"]'
        )
        if password_field:
            password_field.fill(PASSWORD)
            logger.success("Password filled.")

        time.sleep(0.5)

        # Click sign in button
        signin_selectors = [
            'button[type="submit"]',
            'button:has-text("Sign In")',
            'button:has-text("Sign in")',
            'button:has-text("Log In")',
            'button:has-text("Log in")',
            'button:has-text("Login")',
            'input[type="submit"]',
        ]

        for sel in signin_selectors:
            btn = self.page.query_selector(sel)
            if btn:
                btn.click()
                logger.success("Clicked sign in.")
                time.sleep(3)  # Wait for post-login redirect
                return

        logger.warn("Could not find a sign-in button.")

    # ─────────────────────────────────────────────
    # ACTION EXECUTION (with retry)
    # ─────────────────────────────────────────────

    def click(self, selector: str, label: str = "") -> bool:
        """
        Clicks an element. Tries the selector, retries once if it fails.
        
        Args:
            selector: Playwright-compatible CSS or text selector
            label:    Human-readable label for logging
        """
        display = label or selector
        try:
            element = self.page.wait_for_selector(selector, state="visible", timeout=SELECTOR_TIMEOUT * 1000)
            if element:
                element.click()
                logger.success(f"Clicked: {display}")
                time.sleep(STEP_DELAY)
                return True
        except Exception as e:
            logger.warn(f"Click failed on '{display}': {e}")
        return False

    def fill(self, selector: str, value: str, label: str = "") -> bool:
        """
        Fills a text input field. Clears it first, then types the value.
        
        Uses page-level methods (not ElementHandle) because triple_click
        and type() need to go through page to work reliably.
        
        Args:
            selector: Playwright-compatible CSS selector for the input
            value:    Text to type
            label:    Human-readable label for logging
        """
        display = label or selector
        try:
            # Wait for element to be visible first
            self.page.wait_for_selector(selector, state="visible", timeout=SELECTOR_TIMEOUT * 1000)

            # Use page-level methods — ElementHandle doesn't support triple_click
            self.page.triple_click(selector)            # Select all existing text
            time.sleep(0.1)
            self.page.type(selector, value, delay=30)   # Type with slight delay (looks human)

            logger.success(f"Filled [{display}]: {value[:50]}{'...' if len(value) > 50 else ''}")
            time.sleep(0.5)
            return True
        except Exception as e:
            logger.warn(f"Fill failed on '{display}': {e}")

            # --- FALLBACK: use page.fill() which works on most input types ---
            # .fill() doesn't simulate keystrokes but is more reliable for
            # inputs that block typing (e.g. React controlled components)
            try:
                self.page.fill(selector, value)
                logger.success(f"Filled [{display}] (via fallback .fill()): {value[:50]}{'...' if len(value) > 50 else ''}")
                time.sleep(0.5)
                return True
            except Exception as e2:
                logger.warn(f"Fallback fill also failed on '{display}': {e2}")

        return False

    def select_option(self, selector: str, value: str, label: str = "") -> bool:
        """Selects an option from a dropdown/select element."""
        display = label or selector
        try:
            element = self.page.wait_for_selector(selector, state="visible", timeout=SELECTOR_TIMEOUT * 1000)
            if element:
                element.select_option(value)
                logger.success(f"Selected [{display}]: {value}")
                time.sleep(0.5)
                return True
        except Exception as e:
            logger.warn(f"Select failed on '{display}': {e}")
        return False

    # ─────────────────────────────────────────────
    # RESUME UPLOAD
    # ─────────────────────────────────────────────

    def upload_resume(self) -> bool:
        """
        Finds the file upload input and uploads the matched resume.
        Tries common selectors for resume upload fields.
        """
        logger.info(f"Uploading resume: {self.resume_filename}")

        if not os.path.exists(self.resume_path):
            logger.error(f"Resume file not found: {self.resume_path}")
            logger.error("Make sure your PDFs are in the /resumes/ folder.")
            return False

        upload_selectors = [
            'input[type="file"]',
            'input[name*="resume" i]',
            'input[name*="cv" i]',
            'input[name*="upload" i]',
            '[data-automation-id*="upload"]',
        ]

        for sel in upload_selectors:
            element = self.page.query_selector(sel)
            if element:
                element.set_input_files(self.resume_path)
                logger.success(f"Resume uploaded: {self.resume_filename}")
                time.sleep(2)  # Wait for upload to process
                return True

        # Fallback: sometimes the upload button needs to be clicked first
        # to reveal the file input
        click_selectors = [
            'button:has-text("Upload")',
            'button:has-text("Attach")',
            'button:has-text("Browse")',
            '[class*="upload"]',
            'label[for*="file"]',
        ]

        for sel in click_selectors:
            btn = self.page.query_selector(sel)
            if btn:
                # Use set_input_files on any file input that appears after click
                with self.page.expect_file_chooser() as fc_info:
                    btn.click()
                file_chooser = fc_info.value
                file_chooser.set_input_files(self.resume_path)
                logger.success(f"Resume uploaded (via chooser): {self.resume_filename}")
                time.sleep(2)
                return True

        logger.warn("Could not find a resume upload field.")
        return False

    # ─────────────────────────────────────────────
    # PAGE SCANNING (for debugging)
    # ─────────────────────────────────────────────

    def scan_page(self) -> str:
        """
        Dumps all visible interactive elements on the page.
        Useful for debugging when a form field isn't being found.
        """
        return self.page.evaluate("""() => {
            const items = [];
            document.querySelectorAll('button, a, input, select, textarea, [role="button"], [contenteditable]').forEach(el => {
                if (el.offsetParent === null) return;  // Skip hidden elements

                const tag = el.tagName.toLowerCase();
                const type = el.type || "";
                const id = el.id || "";
                const name = el.name || "";
                const label = (el.innerText || el.placeholder || el.ariaLabel || el.value || "")
                    .replace(/\\n/g, " ").substring(0, 60);
                const dataAttrs = Array.from(el.attributes)
                    .filter(a => a.name.startsWith('data-'))
                    .map(a => `${a.name}="${a.value}"`)
                    .join(' ');

                if (label.length < 2 && tag !== 'input' && tag !== 'select' && tag !== 'textarea') return;

                items.push(`<${tag}> | type="${type}" | id="${id}" | name="${name}" | label="${label}" | ${dataAttrs}`);
            });
            return items.join("\\n");
        }""")

    # ─────────────────────────────────────────────
    # SUBMIT
    # ─────────────────────────────────────────────

    def submit_application(self) -> bool:
        """Finds and clicks the submit button."""
        logger.section("SUBMITTING APPLICATION")

        submit_selectors = [
            'button[type="submit"]',
            'button:has-text("Submit")',
            'button:has-text("Apply")',
            'button:has-text("Submit Application")',
            'button:has-text("Send Application")',
            'input[type="submit"]',
            'button:has-text("Complete Application")',
        ]

        for sel in submit_selectors:
            btn = self.page.query_selector(sel)
            if btn and btn.is_visible():
                btn.click()
                logger.success("Application submitted!")
                time.sleep(3)
                return True

        logger.warn("Could not find a submit button.")
        return False
