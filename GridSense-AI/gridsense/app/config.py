"""Central configuration. Override paths with environment variables."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = Path(os.environ.get("GRIDSENSE_DB", DATA_DIR / "gridsense.db"))
OWID_CSV = Path(os.environ.get("GRIDSENSE_CSV", DATA_DIR / "owid-energy-data.csv"))
OWID_URL = "https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv"
FRONTEND_DIR = BASE_DIR / "frontend"
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_UPLOAD_ROWS = 200_000
