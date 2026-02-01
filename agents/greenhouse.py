"""
agents/greenhouse.py
────────────────────
Specialist agent for Greenhouse job application forms.

WHY Greenhouse is easy:
  - Uses static, predictable element IDs: #first_name, #last_name, #email, etc.
  - Form structure is consistent across all companies using Greenhouse
  - No login wall on the application form itself (usually)

This agent:
  1. Navigates to the application page
  2. Fills static fields using portfolio data
  3. Detects essay fields and generates answers via LLM
  4. Uploads the matched resume
  5. Submits the application
"""

import time
import json
from agents.base_agent import BaseAgent
from core.essay_generator import generate_essay, is_essay_field
from config import PORTFOLIO_PATH
from utils import logger


class GreenhouseAgent(BaseAgent):

    # ─────────────────────────────────────────────
    # FIELD MAP: Greenhouse static IDs → portfolio values
    # ─────────────────────────────────────────────
    # These IDs are used by Greenhouse across ALL companies.
    # Format: { css_selector: portfolio_value_or_key }
    # ─────────────────────────────────────────────

    STATIC_FIELDS = {
        "#first_name":              lambda p: p["personal"]["first_name"],
        "#last_name":               lambda p: p["personal"]["last_name"],
        "#email":                   lambda p: p["personal"]["email"],
        "#phone":                   lambda p: p["personal"]["phone"],
        "#city":                    lambda p: p["personal"]["city"],
        "#state":                   lambda p: p["personal"]["state"],
        "#zip":                     lambda p: p["personal"]["zip"],
        "#linkedin":                lambda p: p["personal"]["linkedin"],
        "#github":                  lambda p: p["personal"]["github"],
    }

    def __init__(self, url, jd_text, portfolio, resume_filename, job_title=""):
        super().__init__(url, jd_text, portfolio, resume_filename)
        self.job_title = job_title

    def run(self):
        """Main execution flow for Greenhouse applications."""
        logger.section("GREENHOUSE AGENT — STARTING")

        try:
            # 1. Launch browser and navigate
            self.launch_browser()
            self.navigate()

            # 2. Check if login is needed
            self.login()

            # 3. Wait a moment for any post-login redirects
            time.sleep(2)

            # 4. Fill all static fields
            self._fill_static_fields()

            # 5. Detect and fill essay/open-ended fields
            self._fill_essay_fields()

            # 6. Upload resume
            self.upload_resume()

            # 7. Submit
            submitted = self.submit_application()

            if submitted:
                logger.section("✓ APPLICATION SUBMITTED SUCCESSFULLY")
            else:
                logger.section("✗ SUBMISSION FAILED — check browser for errors")
                logger.warn("Browser kept open for manual review. Press Ctrl+C to exit.")
                time.sleep(60)  # Keep browser open for user to check

            return submitted

        except Exception as e:
            logger.error(f"Greenhouse agent crashed: {e}")
            logger.warn("Browser kept open for manual review.")
            time.sleep(60)
            return False

        finally:
            self.close_browser()

    # ─────────────────────────────────────────────
    # INTERNAL METHODS
    # ─────────────────────────────────────────────

    def _fill_static_fields(self):
        """Fills all known static fields using the field map."""
        logger.section("FILLING STATIC FIELDS")

        for selector, value_fn in self.STATIC_FIELDS.items():
            try:
                value = value_fn(self.portfolio)
                if not value:
                    continue

                # Only try to fill if the element actually exists on this page
                element = self.page.query_selector(selector)
                if element and element.is_visible():
                    self.fill(selector, value, label=selector)
                    time.sleep(0.3)
            except Exception as e:
                logger.warn(f"Skipped {selector}: {e}")

    def _fill_essay_fields(self):
        """
        Scans the page for textarea / contenteditable fields that look like
        open-ended questions. Generates LLM answers for each one.
        """
        logger.section("DETECTING ESSAY FIELDS")

        # Find all textareas and contenteditable divs
        essay_candidates = self.page.evaluate("""() => {
            const fields = [];
            document.querySelectorAll('textarea, [contenteditable="true"]').forEach(el => {
                if (el.offsetParent === null) return;  // skip hidden

                // Get the label — look for associated <label> or nearby text
                let label = "";
                const id = el.id || "";
                if (id) {
                    const labelEl = document.querySelector(`label[for="${id}"]`);
                    if (labelEl) label = labelEl.innerText;
                }
                // Fallback: check placeholder or aria-label
                if (!label) label = el.placeholder || el.ariaLabel || el.name || "";
                // Fallback: check the previous sibling or parent text
                if (!label && el.previousElementSibling) {
                    label = el.previousElementSibling.innerText || "";
                }

                // Build selector
                let selector = "";
                if (el.id) selector = `#${el.id}`;
                else if (el.name) selector = `[name="${el.name}"]`;
                else if (el.getAttribute('contenteditable')) {
                    // Use a more specific selector for contenteditable
                    const classes = el.className ? `.${el.className.split(' ').join('.')}` : '';
                    selector = `textarea${classes}, [contenteditable]`;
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

            # Check if this looks like an essay question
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
