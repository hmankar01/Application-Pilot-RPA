import time
from datetime import datetime

# --- COLOR CODES for terminal ---
class Colors:
    GREEN  = "\033[92m"
    YELLOW = "\033[93m"
    RED    = "\033[91m"
    CYAN   = "\033[96m"
    BOLD   = "\033[1m"
    RESET  = "\033[0m"

def _timestamp():
    return datetime.now().strftime("%H:%M:%S")

# --- CORE LOG FUNCTIONS ---

def info(msg):
    print(f"{Colors.CYAN}[{_timestamp()}] INFO{Colors.RESET}  {msg}")

def success(msg):
    print(f"{Colors.GREEN}[{_timestamp()}] ✓ OK{Colors.RESET}   {msg}")

def warn(msg):
    print(f"{Colors.YELLOW}[{_timestamp()}] WARN{Colors.RESET}  {msg}")

def error(msg):
    print(f"{Colors.RED}[{_timestamp()}] ✗ ERR{Colors.RESET}  {msg}")

def section(title):
    """Prints a bold section header to visually separate pipeline stages."""
    print(f"\n{Colors.BOLD}{'─'*60}{Colors.RESET}")
    print(f"{Colors.BOLD}  {title}{Colors.RESET}")
    print(f"{Colors.BOLD}{'─'*60}{Colors.RESET}")

def action(step_num, description):
    """Prints what the agent is about to do."""
    print(f"\n  {Colors.BOLD}[Step {step_num}]{Colors.RESET} {description}")

def result(label, value):
    """Prints a key-value result cleanly."""
    print(f"    {Colors.CYAN}{label}:{Colors.RESET} {value}")
