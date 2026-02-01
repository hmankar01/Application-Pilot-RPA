"""
main.py
───────
THE ENTRY POINT. The only file you run.

Usage:
    python main.py

Flow:
    1. You paste a job posting URL
    2. Detect which platform it is (Greenhouse / Lever / Workday)
    3. Scrape the job description text
    4. H1B filter — skip if no sponsorship
    5. Match the best resume from your collection
    6. Launch the specialist agent to fill and submit the form

This file has NO logic of its own — it just orchestrates the pipeline.
"""

import json
import sys
import os

# Make sure imports work from project root
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import validate_config, PORTFOLIO_PATH
from utils import logger
from core.detector import detect
from core.jd_scraper import scrape_jd
from core.h1b_filter import check_h1b
from core.resume_matcher import match_resume


def load_portfolio() -> dict:
    """Loads the full portfolio.json."""
    with open(PORTFOLIO_PATH, 'r') as f:
        return json.load(f)


def get_url_from_user() -> str:
    """Gets the job posting URL from terminal input."""
    logger.section("JOB APPLICATION AGENT")
    print()
    print("  Paste a job posting URL and press Enter.")
    print("  The agent will handle everything from here.")
    print()

    url = input("  URL: ").strip()

    if not url:
        logger.error("No URL provided. Exiting.")
        sys.exit(1)

    # Basic validation
    if not url.startswith("http"):
        url = "https://" + url
        logger.info(f"Added https:// → {url}")

    return url


def route_to_agent(platform: str, url: str, jd_data: dict, portfolio: dict, resume_match: dict) -> bool:
    """
    Calls the correct specialist agent based on detected platform.
    
    Returns True if application was submitted successfully.
    """
    job_title = jd_data.get("title", "")
    jd_text = jd_data.get("description", "")
    resume_filename = resume_match["filename"]

    if platform == "greenhouse":
        from agents.greenhouse import GreenhouseAgent
        agent = GreenhouseAgent(
            url=url,
            jd_text=jd_text,
            portfolio=portfolio,
            resume_filename=resume_filename,
            job_title=job_title
        )
        return agent.run()

    elif platform == "lever":
        from agents.lever import LeverAgent
        agent = LeverAgent(
            url=url,
            jd_text=jd_text,
            portfolio=portfolio,
            resume_filename=resume_filename,
            job_title=job_title
        )
        return agent.run()

    elif platform == "workday":
        logger.warn("Workday agent not yet built. Coming soon.")
        logger.warn("For now, you'll need to apply manually.")
        return False

    else:
        logger.error(f"No specialist agent for platform: '{platform}'")
        logger.error("Supported platforms: greenhouse, lever")
        logger.error("Workday is coming next.")
        return False


def main():
    # ─── STEP 0: Validate config ───
    logger.section("STARTUP CHECK")
    if not validate_config():
        logger.error("Fix your .env file and try again.")
        sys.exit(1)
    logger.success("Config OK — all secrets loaded.")

    # ─── STEP 1: Get URL from user ───
    url = get_url_from_user()

    # ─── STEP 2: Scrape the JD ───
    jd_data = scrape_jd(url)
    if not jd_data["description"]:
        logger.error("Could not extract job description. The page may have blocked us.")
        logger.error("Try opening the URL manually to check if it works.")
        sys.exit(1)

    logger.result("Job Title", jd_data["title"])
    logger.result("JD Length", f"{len(jd_data['description'])} characters")

    # ─── STEP 3: Detect platform ───
    # First try URL, then fall back to page source
    platform = detect(url, page_source=jd_data.get("source_html", ""))

    if platform == "unknown":
        logger.error("Could not detect the job board platform.")
        logger.error("Supported: Greenhouse, Lever (Workday coming soon)")
        sys.exit(1)

    # ─── STEP 4: H1B filter ───
    h1b_result = check_h1b(jd_data["description"])
    if not h1b_result["allowed"]:
        logger.section("✗ POSTING SKIPPED")
        logger.error(f"Reason: {h1b_result['reason']}")
        logger.result("Trigger", h1b_result["trigger_sentence"])
        logger.info("This posting does not sponsor H1B. Exiting.")
        sys.exit(0)

    # ─── STEP 5: Match resume ───
    resume_match = match_resume(
        jd_text=jd_data["description"],
        job_title=jd_data["title"]
    )
    if not resume_match:
        logger.error("Resume matching failed. Exiting.")
        sys.exit(1)

    # ─── STEP 6: Confirm with user before applying ───
    logger.section("READY TO APPLY")
    logger.result("Job",      jd_data["title"])
    logger.result("Platform", platform.upper())
    logger.result("Resume",   f"[{resume_match['chosen_key']}] {resume_match['filename']}")
    logger.result("Why",      resume_match["reason"])
    print()

    confirm = input("  Proceed with application? (y/n): ").strip().lower()
    if confirm != 'y':
        logger.info("Aborted by user.")
        sys.exit(0)

    # ─── STEP 7: Load portfolio and route to agent ───
    portfolio = load_portfolio()
    success = route_to_agent(platform, url, jd_data, portfolio, resume_match)

    if success:
        logger.section("🎉 DONE — Application submitted successfully!")
    else:
        logger.section("⚠ Application may not have completed. Check the browser.")


if __name__ == "__main__":
    main()
