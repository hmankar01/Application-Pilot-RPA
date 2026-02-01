"""
core/jd_scraper.py
──────────────────
Extracts the Job Title and Job Description text from a job posting URL.
Uses Playwright because most career pages render content via JavaScript.

Returns a dict: { "title": "...", "description": "...", "source_html": "..." }
"""

import time
from playwright.sync_api import sync_playwright
from utils import logger
from config import PAGE_LOAD_TIMEOUT


def scrape_jd(url: str) -> dict:
    """
    Opens the URL, waits for content to load, then pulls out the JD text.
    Returns:
        {
            "title": str,           - Job title if found
            "description": str,     - Full JD text
            "source_html": str      - Raw page HTML (for detector fallback)
        }
    """
    logger.section("SCRAPING JOB DESCRIPTION")
    logger.info(f"Opening: {url}")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)  # No need to show browser for scraping
        page = browser.new_page()

        try:
            page.goto(url, timeout=PAGE_LOAD_TIMEOUT * 1000)
            # Wait for the page body to actually have content
            page.wait_for_load_state("networkidle", timeout=PAGE_LOAD_TIMEOUT * 1000)
            time.sleep(2)  # Extra buffer for dynamic content

            # --- EXTRACT TITLE ---
            # Try multiple common patterns job boards use
            title = None
            title_selectors = [
                "h1",                                          # Most common
                "[data-automation-id='jobTitle']",             # Workday
                ".job-title",                                  # Generic class
                "[class*='title']"                             # Any class with 'title'
            ]
            for sel in title_selectors:
                el = page.query_selector(sel)
                if el and el.inner_text().strip():
                    title = el.inner_text().strip()
                    break

            # --- EXTRACT DESCRIPTION ---
            # Pull ALL visible text from the page, then let the filter/matcher work with it
            # This is more reliable than trying to target a specific container
            full_text = page.evaluate("""() => {
                // Get the main content area if possible, otherwise full body
                const main = document.querySelector('main') 
                    || document.querySelector('[role="main"]') 
                    || document.querySelector('.job-description')
                    || document.querySelector('[class*="description"]')
                    || document.body;
                return main.innerText;
            }""")

            # Also grab raw HTML for the detector fallback
            source_html = page.content()

            browser.close()

            # --- VALIDATION ---
            if not full_text or len(full_text.strip()) < 100:
                logger.error("Page text is too short — the page may not have loaded properly.")
                return {"title": title or "Unknown", "description": "", "source_html": source_html}

            logger.success(f"Title: {title or 'Not found'}")
            logger.success(f"Description extracted: {len(full_text)} characters")

            return {
                "title": title or "Unknown Job",
                "description": full_text.strip(),
                "source_html": source_html
            }

        except Exception as e:
            logger.error(f"Scraping failed: {e}")
            try:
                browser.close()
            except:
                pass
            return {"title": "Unknown", "description": "", "source_html": ""}
