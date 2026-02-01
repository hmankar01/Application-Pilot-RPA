"""
core/resume_matcher.py
──────────────────────
Uses the LLM to pick the best resume from your collection based on the JD.

Input:  JD text + resume metadata from portfolio.json
Output: { "chosen_resume": "AI", "filename": "Harsh_Mankar_AI.pdf", "reason": "..." }

This is one of only 3 places we use the LLM. Everything else is rule-based.
"""

import json
from groq import Groq
from config import GROQ_API_KEY, LLM_MODEL, LLM_TEMPERATURE, PORTFOLIO_PATH
from utils import logger


client = Groq(api_key=GROQ_API_KEY)


def _load_resume_metadata() -> dict:
    """Loads just the resume section from portfolio.json."""
    with open(PORTFOLIO_PATH, 'r') as f:
        portfolio = json.load(f)
    return portfolio.get("resumes", {})


def match_resume(jd_text: str, job_title: str = "") -> dict:
    """
    Sends JD + resume summaries to the LLM and gets back the best match.
    
    Args:
        jd_text: Full job description text
        job_title: Job title (helps the LLM)
        
    Returns:
        {
            "chosen_key": str,      - e.g. "AI", "SWE", "ANALYST"
            "filename": str,        - e.g. "Harsh_Mankar_AI.pdf"  
            "reason": str           - Why this resume was chosen
        }
    """
    logger.section("RESUME MATCHING")

    resumes = _load_resume_metadata()
    if not resumes:
        logger.error("No resumes found in portfolio.json")
        return None

    # Build a clean summary of each resume for the LLM
    resume_options = []
    for key, data in resumes.items():
        resume_options.append(
            f"RESUME [{key}] — File: {data['filename']}\n"
            f"  Target Roles: {', '.join(data['target_roles'])}\n"
            f"  Focus: {data['focus']}\n"
            f"  Keywords: {', '.join(data['keywords'])}"
        )

    resume_list_text = "\n\n".join(resume_options)

    prompt = f"""You are a resume matching expert. Pick the SINGLE best resume for this job posting.

JOB TITLE: {job_title}

JOB DESCRIPTION:
{jd_text[:4000]}

AVAILABLE RESUMES:
{resume_list_text}

RULES:
1. Pick exactly ONE resume key (e.g. "AI", "SWE", "ANALYST", "DATA_SCIENCE", "OPERATIONS", "AI_ENGINEER")
2. Pick the resume whose target roles and keywords best match what the JD is actually asking for
3. If the JD is for a pure AI/ML role, prefer AI_ENGINEER over AI (it's more specialized)
4. If the JD mixes engineering + data science, pick the one that matches the PRIMARY requirement

RESPOND WITH JSON ONLY — no extra text, no markdown:
{{
    "chosen_key": "KEY_NAME",
    "reason": "One sentence explaining why this resume is the best match"
}}"""

    try:
        logger.info("Asking LLM to match resume...")
        completion = client.chat.completions.create(
            model=LLM_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=LLM_TEMPERATURE,
            response_format={"type": "json_object"}
        )

        result = json.loads(completion.choices[0].message.content)
        chosen_key = result.get("chosen_key")
        reason = result.get("reason", "No reason provided")

        # Validate the chosen key exists
        if chosen_key not in resumes:
            logger.error(f"LLM returned invalid key: '{chosen_key}'. Defaulting to first resume.")
            chosen_key = list(resumes.keys())[0]

        filename = resumes[chosen_key]["filename"]

        logger.success(f"Matched: [{chosen_key}] → {filename}")
        logger.result("Why", reason)

        return {
            "chosen_key": chosen_key,
            "filename": filename,
            "reason": reason
        }

    except Exception as e:
        logger.error(f"Resume matching failed: {e}")
        # Fallback: return the first resume
        first_key = list(resumes.keys())[0]
        logger.warn(f"Falling back to: [{first_key}] → {resumes[first_key]['filename']}")
        return {
            "chosen_key": first_key,
            "filename": resumes[first_key]["filename"],
            "reason": "Fallback — LLM matching failed"
        }
