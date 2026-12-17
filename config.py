from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
RAW_DATA_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DATA_DIR = BASE_DIR / "data" / "processed"

REQUEST_TIMEOUT = 15
SLEEP_MIN_SECONDS = 1.5
SLEEP_MAX_SECONDS = 3.5
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) EHTP-DataScience-Project/1.0"

ROUTES = [
    {"origin": "CMN", "destination": "CDG"},
    {"origin": "CMN", "destination": "BCN"},
    {"origin": "RAK", "destination": "ORY"},
    {"origin": "RAK", "destination": "LGW"},
    {"origin": "TNG", "destination": "MAD"},
    {"origin": "AGA", "destination": "BRU"},
    {"origin": "FEZ", "destination": "MRS"},
]

HORIZON_DAYS = 30
