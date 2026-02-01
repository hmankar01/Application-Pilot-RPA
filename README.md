# Job Application Agent

An automated job application tool that detects the job board, checks H1B sponsorship, matches your best resume, and fills + submits the application form.

## How It Works

```
You paste URL  →  Detect platform  →  Scrape JD  →  H1B check  →  Match resume  →  Confirm  →  Fill & Submit
```

## Setup

**1. Install dependencies:**
```bash
pip install -r requirements.txt
playwright install chromium
```

**2. Create your `.env` file** (copy from `.env.example`):
```bash
cp .env.example .env
```
Edit `.env` and fill in:
- `GROQ_API_KEY` — your Groq API key
- `EMAIL` — your login email for job boards
- `PASSWORD` — your password

**3. Put your resume PDFs in the `resumes/` folder:**
```
resumes/
├── Harsh_Mankar_AI.pdf
├── HARSH_MANKAR_AIENGINEER_FIN.pdf
├── Harsh_Mankar_cryptoc.pdf
├── Harsh_Mankar_SWE.pdf
├── Harsh_Mankar_Analyst.pdf
└── Harsh_Mankar_Operations.pdf
```

**4. Run:**
```bash
python main.py
```

## Supported Platforms

| Platform   | Status     | How it works                          |
|------------|------------|---------------------------------------|
| Greenhouse | ✓ Ready    | Static IDs (#first_name, #email)      |
| Lever      | ✓ Ready    | Name attributes ([name="email"])      |
| Workday    | Coming soon| Needs login + complex form handling   |

## File Structure

```
Job_Agent/
├── main.py              # Entry point — run this
├── config.py            # Loads .env secrets + constants
├── portfolio.json       # All your data (single source of truth)
├── requirements.txt     # Python dependencies
├── .env                 # YOUR SECRETS (never commit this)
├── .env.example         # Template for .env
├── resumes/             # Your resume PDFs go here
├── core/                # Brain modules (no browser here)
│   ├── detector.py      # URL → platform detection
│   ├── jd_scraper.py    # Pulls JD text from the page
│   ├── h1b_filter.py    # Sponsorship keyword scanner
│   ✓── resume_matcher.py  # LLM picks best resume
│   └── essay_generator.py # LLM writes custom answers
├── agents/              # Browser automation specialists
│   ├── base_agent.py    # Shared: browser, login, upload, submit
│   ├── greenhouse.py    # Greenhouse form filler
│   └── lever.py         # Lever form filler
└── utils/
    └── logger.py        # Colored terminal logging
```

## Where the LLM is used

Only 2 places (everything else is rule-based and fast):
1. **resume_matcher.py** — picks which of your resumes best fits the JD
2. **essay_generator.py** — writes custom answers for open-ended form fields

## Adding a New Platform

1. Add URL patterns to `core/detector.py` → `PLATFORMS` dict
2. Create `agents/your_platform.py` inheriting from `BaseAgent`
3. Add a route in `main.py` → `route_to_agent()`
