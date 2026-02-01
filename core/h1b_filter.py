"""
core/h1b_filter.py
──────────────────
Scans the Job Description text for H1B / work authorization signals.

Logic:
  - If the JD says "will not sponsor" or similar → BLOCKED
  - If the JD says "will sponsor" or "H1B welcome" → ALLOWED  
  - If the JD says nothing about sponsorship → ALLOWED (assume ok, user can override)

Returns: { "allowed": bool, "reason": str, "trigger_sentence": str }
"""

from utils import logger

# --- BLOCK PHRASES (if any of these appear, skip the posting) ---
BLOCK_PHRASES = [
    "will not sponsor",
    "won't sponsor",
    "does not sponsor",
    "doesn't sponsor",
    "no sponsorship",
    "not sponsoring",
    "sponsorship is not",
    "sponsorship will not",
    "must be authorized to work",
    "must already be authorized",
    "must have work authorization",
    "must be eligible to work in the u.s",
    "must be eligible to work in the united states",
    "us work permit required",
    "u.s. work permit required",
    "citizen or permanent resident",
    "citizens or permanent residents only",
    "not available for this position",          # often follows "visa sponsorship"
    "unable to sponsor",
    "cannot sponsor",
]

# --- ALLOW PHRASES (explicit green light — override any ambiguity) ---
ALLOW_PHRASES = [
    "will sponsor",
    "sponsorship available",
    "visa sponsorship",                         # just mentioning it often means they do
    "h1b",
    "h-1b",
    "work visa",
    "open to sponsorship",
    "willing to sponsor",
    "sponsor work visa",
    "we sponsor",
    "company sponsors",
]


def _find_trigger_sentence(text: str, phrases: list) -> tuple:
    """
    Finds which sentence in the text contains a matching phrase.
    Returns (matched_phrase, sentence) or (None, None).
    """
    text_lower = text.lower()

    for phrase in phrases:
        if phrase in text_lower:
            # Find the sentence containing this phrase
            idx = text_lower.find(phrase)
            # Walk backwards to find sentence start
            start = text_lower.rfind('.', 0, idx)
            start = start + 1 if start != -1 else 0
            # Walk forward to find sentence end
            end = text_lower.find('.', idx)
            end = end + 1 if end != -1 else len(text)

            sentence = text[start:end].strip()
            return phrase, sentence

    return None, None


def check_h1b(jd_text: str) -> dict:
    """
    Main entry point.
    
    Args:
        jd_text: The full job description text
        
    Returns:
        {
            "allowed": bool,
            "reason": str,
            "trigger_phrase": str or None,
            "trigger_sentence": str or None
        }
    """
    logger.section("H1B SPONSORSHIP CHECK")

    if not jd_text:
        logger.warn("No JD text provided — skipping H1B check, allowing by default.")
        return {"allowed": True, "reason": "No JD text to analyze.", "trigger_phrase": None, "trigger_sentence": None}

    # --- CHECK BLOCK PHRASES FIRST ---
    block_phrase, block_sentence = _find_trigger_sentence(jd_text, BLOCK_PHRASES)
    
    # --- CHECK ALLOW PHRASES ---
    allow_phrase, allow_sentence = _find_trigger_sentence(jd_text, ALLOW_PHRASES)

    # --- DECISION LOGIC ---

    # Case 1: Explicit block found AND no explicit allow to override it
    if block_phrase and not allow_phrase:
        logger.error(f"BLOCKED — '{block_phrase}'")
        logger.result("Trigger", block_sentence)
        return {
            "allowed": False,
            "reason": f"JD contains blocking phrase: '{block_phrase}'",
            "trigger_phrase": block_phrase,
            "trigger_sentence": block_sentence
        }

    # Case 2: Explicit allow found (even if block also present, allow wins)
    if allow_phrase:
        logger.success(f"ALLOWED — '{allow_phrase}'")
        logger.result("Trigger", allow_sentence)
        return {
            "allowed": True,
            "reason": f"JD contains sponsorship-positive signal: '{allow_phrase}'",
            "trigger_phrase": allow_phrase,
            "trigger_sentence": allow_sentence
        }

    # Case 3: Nothing mentioned — assume ok
    logger.success("ALLOWED — No sponsorship mention found (assuming open)")
    return {
        "allowed": True,
        "reason": "No sponsorship language detected. Assuming open.",
        "trigger_phrase": None,
        "trigger_sentence": None
    }
