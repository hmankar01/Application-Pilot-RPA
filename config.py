import os
from dotenv import load_dotenv

# Load .env from project root
load_dotenv(os.path.join(os.path.dirname(__file__), '.env'))

# --- SECRETS (from .env, never hardcoded) ---
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
EMAIL = os.getenv("EMAIL")
PASSWORD = os.getenv("PASSWORD")

# --- PATHS ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PORTFOLIO_PATH = os.path.join(BASE_DIR, "portfolio.json")
RESUMES_DIR = os.path.join(BASE_DIR, "resumes")

# --- LLM CONFIG ---
LLM_MODEL = "llama-3.3-70b-versatile"
LLM_TEMPERATURE = 0

# --- AGENT CONFIG ---
MAX_STEPS = 20              # Max actions per agent run before giving up
STEP_DELAY = 2              # Seconds to wait after each action for page to react
PAGE_LOAD_TIMEOUT = 8       # Seconds to wait for initial page load
SELECTOR_TIMEOUT = 5000     # Milliseconds for Playwright to find an element

# --- VALIDATION ---
def validate_config():
    """Call this at startup to make sure nothing is missing."""
    missing = []
    if not GROQ_API_KEY:
        missing.append("GROQ_API_KEY")
    if not EMAIL:
        missing.append("EMAIL")
    if not PASSWORD:
        missing.append("PASSWORD")
    if missing:
        print(f"[ERROR] Missing .env variables: {', '.join(missing)}")
        print("        Create a .env file in the project root with these keys.")
        return False
    return True
