"""
core/detector.py
─────────────────
Detects which job board platform a URL belongs to.
Returns a string: "greenhouse" | "lever" | "workday" | "unknown"

No LLM needed here. URL pattern matching is fast and reliable.
"""

from utils import logger

# --- PLATFORM SIGNATURES ---
# Each platform has URL patterns AND page source markers as fallback

PLATFORMS = {
    "greenhouse": {
        "url_patterns": [
            "greenhouse.io",
            "greenhouse.com",
            "lever.co/greenhouse"   # some companies use this hybrid
        ],
        "source_markers": [
            "greenhouse.io",
            "data-greenhouse",
            "greenhouse-widget"
        ]
    },
    "lever": {
        "url_patterns": [
            "lever.co",
            "lever.com"
        ],
        "source_markers": [
            "lever.co",
            "data-lever",
            "lever-application"
        ]
    },
    "workday": {
        "url_patterns": [
            "workday.com",
            "myworkday.com",
            "workdayjobs.com"
        ],
        "source_markers": [
            "workday.com",
            "workdayapps",
            "wd-Recruiting"
        ]
    }
}


def detect_from_url(url: str) -> str:
    """
    Fast detection: just checks the URL string.
    Returns platform name or None if no match.
    """
    url_lower = url.lower()
    for platform, signatures in PLATFORMS.items():
        for pattern in signatures["url_patterns"]:
            if pattern in url_lower:
                return platform
    return None


def detect_from_source(page_source: str) -> str:
    """
    Fallback detection: scans the actual page HTML.
    Use this if URL detection fails (e.g., company careers page
    that embeds a Greenhouse widget but doesn't have greenhouse.io in the URL).
    """
    source_lower = page_source.lower()
    for platform, signatures in PLATFORMS.items():
        for marker in signatures["source_markers"]:
            if marker in source_lower:
                return platform
    return None


def detect(url: str, page_source: str = None) -> str:
    """
    Main entry point. Tries URL first, then source if provided.
    Returns: "greenhouse" | "lever" | "workday" | "unknown"
    """
    # Step 1: Fast URL check
    platform = detect_from_url(url)
    if platform:
        logger.success(f"Detected platform: {platform} (from URL)")
        return platform

    # Step 2: Fallback to page source scan
    if page_source:
        platform = detect_from_source(page_source)
        if platform:
            logger.success(f"Detected platform: {platform} (from page source)")
            return platform

    # Step 3: Nothing matched
    logger.warn(f"Could not detect platform for: {url}")
    logger.warn("Returning 'unknown' — no specialist agent available.")
    return "unknown"
