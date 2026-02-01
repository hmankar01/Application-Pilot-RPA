"""
core/essay_generator.py
───────────────────────
Generates tailored answers for open-ended form fields.

When a form has questions like:
  - "Tell me about yourself"
  - "Why do you want to work here?"
  - "Describe a project you're proud of"
  - "Describe a time you overcame a challenge"

This module takes the question + JD + your portfolio data and writes
a custom answer aligned to what the company is looking for.

This is LLM use #2. The answers are generated fresh per posting.
"""

import json
from groq import Groq
from config import GROQ_API_KEY, LLM_MODEL, LLM_TEMPERATURE, PORTFOLIO_PATH
from utils import logger


client = Groq(api_key=GROQ_API_KEY)


def _load_portfolio() -> dict:
    """Loads full portfolio for context."""
    with open(PORTFOLIO_PATH, 'r') as f:
        return json.load(f)


def generate_essay(question: str, jd_text: str, job_title: str = "", max_words: int = 250) -> str:
    """
    Generates a tailored answer for a single open-ended form field.
    
    Args:
        question:   The actual question text from the form (e.g. "Tell me about yourself")
        jd_text:    The job description text (for alignment)
        job_title:  The job title (for context)
        max_words:  Target length cap
        
    Returns:
        str: The generated answer text, ready to paste into the form
    """
    portfolio = _load_portfolio()

    # Build a concise but complete context block for the LLM
    experience_summary = []
    for exp in portfolio.get("experience", []):
        experience_summary.append(
            f"- {exp['title']} at {exp['company']} ({exp['start']} – {exp['end']}): "
            f"{'; '.join(exp['bullets'][:2])}"  # First 2 bullets per role
        )

    projects_summary = []
    for proj in portfolio.get("projects", []):
        projects_summary.append(
            f"- {proj['name']} ({proj['date']}): {proj['bullets'][0]}"
        )

    skills_flat = []
    for category, items in portfolio.get("skills", {}).items():
        skills_flat.extend(items)

    context_block = f"""
CANDIDATE NAME: {portfolio['personal']['full_name']}

EDUCATION:
- {portfolio['education'][0]['degree']} from {portfolio['education'][0]['school']} (GPA: {portfolio['education'][0]['gpa']})
- {portfolio['education'][1]['degree']} from {portfolio['education'][1]['school']}

WORK EXPERIENCE:
{chr(10).join(experience_summary)}

PROJECTS:
{chr(10).join(projects_summary)}

KEY SKILLS: {', '.join(skills_flat[:30])}

CERTIFICATION: {portfolio['certifications'][0]['name']} ({portfolio['certifications'][0]['issued']})
"""

    prompt = f"""You are writing a job application answer on behalf of {portfolio['personal']['full_name']}.

QUESTION BEING ASKED:
"{question}"

JOB TITLE: {job_title}

JOB DESCRIPTION (key parts):
{jd_text[:3000]}

CANDIDATE'S BACKGROUND:
{context_block}

RULES:
1. Write in first person as {portfolio['personal']['full_name']}
2. Keep it under {max_words} words
3. Align the answer to skills and experience mentioned in the JD
4. Use specific examples from the candidate's real experience and projects
5. Sound confident but not arrogant — professional tone
6. Do NOT start with "I am" or "My name is"
7. Do NOT use filler phrases like "I am passionate about" or "I am a team player"
8. Be concrete — mention actual technologies, numbers, and project names
9. Return ONLY the answer text. No labels, no JSON, no extra commentary.

WRITE THE ANSWER NOW:"""

    try:
        logger.info(f"Generating answer for: \"{question[:60]}...\"")

        completion = client.chat.completions.create(
            model=LLM_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,  # Slightly higher than 0 for natural variation
            max_tokens=600
        )

        answer = completion.choices[0].message.content.strip()

        # Strip any accidental JSON wrapping or quotes
        if answer.startswith('"') and answer.endswith('"'):
            answer = answer[1:-1]
        if answer.startswith('{'):
            # LLM sometimes wraps in JSON despite instructions
            try:
                parsed = json.loads(answer)
                answer = parsed.get("answer", answer)
            except:
                pass

        logger.success(f"Generated {len(answer.split())} words")
        return answer

    except Exception as e:
        logger.error(f"Essay generation failed: {e}")
        # Fallback: return a generic but still reasonable answer
        return f"I have a strong background in {', '.join(skills_flat[:5])} with hands-on experience building production systems. I am eager to contribute my technical expertise to this role."


def is_essay_field(field_label: str) -> bool:
    """
    Heuristic: checks if a form field label looks like it needs an essay answer
    vs a simple text input (like name or email).
    
    Returns True if the field is likely an open-ended question.
    """
    essay_triggers = [
        "tell me about",
        "describe",
        "why do you",
        "what motivates",
        "how would you",
        "what is your",
        "explain",
        "share",
        "proud",
        "challenge",
        "leadership",
        "experience with",
        "approach to",
        "passion",
        "goal",
        "strength",
        "weakness",
        "about yourself",
        "cover letter",
        "additional info",
        "anything else",
        "comments",
        "message to",
        # --- Added: common Greenhouse/Lever questions we missed ---
        "what excites",
        "excites you",
        "why are you interested",
        "interested in",
        "why this",
        "what draws you",
        "what do you",
        "how do you",
        "in 3-4 sentences",
        "in a few sentences",
        "please share",
        "tell us",
        "we'd like to know",
        "looking for",
        "align",
        "fit",
    ]

    label_lower = field_label.lower()
    return any(trigger in label_lower for trigger in essay_triggers)
