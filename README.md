# Application Pilot RPA

> **Automated job application assistant powered by Python, Playwright, and Groq LLM**

Application Pilot is an intelligent bot that streamlines your job search by automating the tedious parts of job applications while matching your best qualifications to each opportunity.

## ✨ Key Features

- **Platform Detection** - Automatically identifies job board platforms from URLs
- **H1B Sponsorship Check** - Scans job descriptions for visa sponsorship indicators
- **Resume Matching** - Uses LLM to select your most relevant resume for each position
- **Custom Essay Generation** - Creates tailored responses to open-ended questions
- **Form Automation** - Fills and submits applications with minimal intervention
- **Telegram Integration** (Coming Soon) - Apply to jobs while away from your keyboard

## 🔄 Workflow

```mermaid
graph LR
    A[URL] --> B[Platform Detection]
    B --> C[JD Analysis]
    C --> D[H1B Check]
    D --> E[Resume Matching]
    E --> F[Form Filling]
    F --> G[Submission]

```
## The Vision: Apply While AFK

The ultimate goal of Application Pilot is complete automation through Telegram integration:

1. Send a job URL to the Telegram bot while at the gym, in class, or anywhere
2. The bot handles everything: analyzing, matching, filling, submitting
3. Receive confirmation and application summary when complete

*No more sitting at your desk for hours submitting applications!*

## Setup

### Prerequisites
- Python 3.8+
- Groq API key

### Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/hmankar01/Application-Pilot-RPA.git
   cd Application-Pilot-RPA
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   playwright install chromium
   ```

3. **Configure environment variables**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` with your credentials:
   ```
   GROQ_API_KEY=your_groq_api_key
   EMAIL=your_job_board_email
   PASSWORD=your_job_board_password
   ```

4. **Add your resumes**
   Place your different resume PDFs in the `resumes/` directory. Having multiple specialized resumes improves matching.

5. **Launch the application**
   ```bash
   python main.py
   ```

## Supported Platforms

| Platform | Status | Implementation |
|----------|--------|----------------|
| Greenhouse | ✅ Ready | Form identification via static element IDs |
| Lever | ✅ Ready | Form identification via name attributes |
| Workday | 🔜 Coming Soon | Requires login workflow and complex form handling |
| Others | 📋 Planned | See "Contributing" to help add more platforms |

## AI Intelligence

The application uses Groq LLM at two critical decision points:

1. **Resume Selection** - Analyzes the job description to select your most relevant resume
2. **Custom Responses** - Generates tailored answers for free-text questions based on your background

All other processes use deterministic rules for maximum speed and reliability.

## Project Structure

```
Application-Pilot-RPA/
├── main.py               # Entry point
├── config.py             # Configuration and environment loading
├── portfolio.json        # Your profile data (single source of truth)
├── resumes/              # Directory for your resume PDFs
├── core/                 # Analysis modules (non-browser)
│   ├── detector.py       # Platform detection logic
│   ├── jd_scraper.py     # Job description extraction
│   ├── h1b_filter.py     # Visa sponsorship analyzer
│   ├── resume_matcher.py # LLM-powered resume selection
│   └── essay_generator.py # Custom response generation
├── agents/               # Browser automation modules
│   ├── base_agent.py     # Shared browser logic
│   ├── greenhouse.py     # Greenhouse-specific implementation
│   └── lever.py          # Lever-specific implementation
└── utils/
    └── logger.py         # Enhanced logging utilities
```

## Extending Functionality

### Adding a New Platform

1. Update `core/detector.py` to recognize URL patterns for the new platform
2. Create a new agent class in `agents/your_platform.py` that inherits from `BaseAgent`
3. Implement platform-specific form filling logic
4. Add a route in `main.py` to connect detection to your new agent

## License

[MIT License](LICENSE)

## Contributing

Contributions are welcome! Areas that need help:
- Additional platform support (Workday, LinkedIn Easy Apply, etc.)
- Telegram bot integration
- Improved resume parsing and matching
- UI/UX for configuration

## Disclaimer

This tool is for educational purposes and personal use only. Always comply with terms of service for job platforms and respect rate limits.

---

*Built with 💻 by [Harsh Mankar](https://www.linkedin.com/in/hmankar01/)*
```