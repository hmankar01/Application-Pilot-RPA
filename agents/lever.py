"""
agents/lever.py
───────────────
Specialist agent for Lever job application forms.

WHY Lever is slightly different from Greenhouse:
  - Uses name attributes instead of static IDs: [name="name"], [name="email"]
  - Sometimes has a multi-step form (page 1 → Next → page 2)
  - May require creating an account before applying

This agent:
  1. Navigates to the application page
  2. Handles login/account creation if needed
  3. Fills fields using name-attribute selectors
  4. Detects and fills essay fields via LLM
  5. Uploads the matched resume
  6. Handles multi-step navigation if present
  7. Submits the application
"""

import time
import json
from agents.base_agent import BaseAgent
from core.essay_generator import generate_essay, is_essay_field
from config import PORTFOLIO_PATH
from utils import logger


class LeverAgent(BaseAgent):

    # ─────────────────────────────────────────────
    # FIELD MAP: Lever name attributes → portfolio values
    # ─────────────────────────────────────────────
    # Lever uses [name="..."] attributes consistently.
    # ─────────────────────────────────────────────

    STATIC_FIELDS = {
        '[name="name"]':            lambda p: p["personal"]["full_name"],
        '[name="first_name"]':      lambda p: p["personal"]["first_name"],
        '[name="last_name"]':       lambda p: p["personal"]["last_name"],
        '[name="email"]':           lambda p: p["personal"]["email"],
        '[name="phone"]':           lambda p: p["personal"]["phone"],
        '[name="phone_number"]':    lambda p: p["personal"]["phone"],
        '[name="city"]':            lambda p: p["personal"]["city"],
        '[name="location"]':        lambda p: p["personal"]["location_line"],
        '[name="linkedin"]':        lambda p: p["personal"]["linkedin"],
        '[name="github"]':          lambda p: p["personal"]["github"],
        '[name="portfolio"]':       lambda p: p["personal"]["github"],  # fallback to github
        '[name="website"]':         lambda p: p["personal"]["github"],
    }

    def __init__(self, url, jd_text, portfolio, resume_filename, job_title=""):
        super().__init__(url, jd_text, portfolio, resume_filename)
        self.job_title = job_title

    def run(self):
        """Main execution flow for Lever applications."""
        logger.section("LEVER AGENT — STARTING")

        try:
            # 1. Launch browser and navigate
            self.launch_browser()
            self.navigate()

            # 2. Check for login / account creation
            self.login()
            time.sleep(2)

            # 3. Look for "Apply" or "Apply Now" button (Lever often has a landing page first)
            self._click_apply_button()
            time.sleep(2)

            # 4. Fill static fields
            self._fill_static_fields()

            # 5. Fill essay fields
            self._fill_essay_fields()

            # 6. Upload resume
            self.upload_resume()

            # 7. Handle multi-step: click Next if present
            self._click_next_if_present()

            # 8. If there's a second page, fill any remaining fields there
            time.sleep(2)
            self._fill_static_fields()       # Try again in case new fields appeared
            self._fill_essay_fields()        # Same here

            # 9. Submit
            submitted = self.submit_application()

            if submitted:
                logger.section("✓ APPLICATION SUBMITTED SUCCESSFULLY")
            else:
                logger.section("✗ SUBMISSION FAILED — check browser for errors")
                logger.warn("Browser kept open for manual review. Press Ctrl+C to exit.")
                time.sleep(60)

            return submitted

        except Exception as e:
            logger.error(f"Lever agent crashed: {e}")
            logger.warn("Browser kept open for manual review.")
            time.sleep(60)
            return False

        finally:
            self.close_browser()

    # ─────────────────────────────────────────────
    # INTERNAL METHODS
    # ─────────────────────────────────────────────

    def _click_apply_button(self):
        """
        Lever often has a job detail page with an 'Apply' button
        before showing the actual form. Click it if present.
        """
        apply_selectors = [
            'button:has-text("Apply Now")',
            'button:has-text("Apply")',
            'a:has-text("Apply Now")',
            'a:has-text("Apply")',
            '[class*="apply-button"]',
            '[data-lever-btn="apply"]',
        ]

        for sel in apply_selectors:
            btn = self.page.query_selector(sel)
            if btn and btn.is_visible():
                btn.click()
                logger.success("Clicked Apply button.")
                time.sleep(3)
                return

        logger.info("No Apply button found — assuming we're already on the form.")

    def _fill_static_fields(self):
        """Fills all known static fields using the Lever field map."""
        logger.section("FILLING STATIC FIELDS (Lever)")

        for selector, value_fn in self.STATIC_FIELDS.items():
            try:
                value = value_fn(self.portfolio)
                if not value:
                    continue

                element = self.page.query_selector(selector)
                if element and element.is_visible():
                    self.fill(selector, value, label=selector)
                    time.sleep(0.3)
            except Exception as e:
                logger.warn(f"Skipped {selector}: {e}")

    def _fill_essay_fields(self):
        """
        Same logic as Greenhouse — scans for textareas and contenteditable
        fields that look like open-ended questions.
        """
        logger.section("DETECTING ESSAY FIELDS (Lever)")

        essay_candidates = self.page.evaluate("""() => {
            const fields = [];
            document.querySelectorAll('textarea, [contenteditable="true"]').forEach(el => {
                if (el.offsetParent === null) return;

                let label = "";
                const id = el.id || "";
                if (id) {
                    const labelEl = document.querySelector(`label[for="${id}"]`);
                    if (labelEl) label = labelEl.innerText;
                }
                if (!label) label = el.placeholder || el.ariaLabel || el.name || "";
                if (!label && el.previousElementSibling) {
                    label = el.previousElementSibling.innerText || "";
                }
                // Lever sometimes puts the question in a parent div
                if (!label && el.parentElement) {
                    const parentText = el.parentElement.querySelector('label, p, h3, h4, span');
                    if (parentText) label = parentText.innerText || "";
                }

                let selector = "";
                if (el.id) selector = `#${el.id}`;
                else if (el.name) selector = `[name="${el.name}"]`;
                else {
                    // For contenteditable or unnamed textareas, use a positional approach
                    const allTextareas = Array.from(document.querySelectorAll('textarea, [contenteditable="true"]'));
                    const idx = allTextareas.indexOf(el);
                    selector = `textarea:nth-of-type(${idx + 1})`;
                }

                if (selector) {
                    fields.push({
                        selector: selector,
                        label: label.trim().substring(0, 100),
                        tag: el.tagName.toLowerCase()
                    });
                }
            });
            return fields;
        }""")

        if not essay_candidates:
            logger.info("No essay/textarea fields found.")
            return

        for field in essay_candidates:
            label = field["label"]
            selector = field["selector"]

            if not label:
                logger.warn(f"Skipping unlabeled textarea: {selector}")
                continue

            if is_essay_field(label):
                logger.info(f"Essay field detected: \"{label}\"")
                answer = generate_essay(
                    question=label,
                    jd_text=self.jd_text,
                    job_title=self.job_title
                )
                self.fill(selector, answer, label=label)
                time.sleep(1)
            else:
                logger.info(f"Skipping non-essay textarea: \"{label}\"")

    def _click_next_if_present(self):
        """
        Lever sometimes has a multi-step form.
        Click 'Next' or 'Continue' if present.
        """
        next_selectors = [
            'button:has-text("Next")',
            'button:has-text("Continue")',
            'button:has-text("Next Step")',
            'button[type="button"]:has-text("Next")',
        ]

        for sel in next_selectors:
            btn = self.page.query_selector(sel)
            if btn and btn.is_visible():
                btn.click()
                logger.success("Clicked Next — moving to next step.")
                time.sleep(3)
                return

        logger.info("No Next button found — assuming single-step form.")
