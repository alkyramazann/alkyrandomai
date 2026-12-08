"""Download the OWID energy dataset and rebuild the SQLite database.  Usage: python scripts/fetch_data.py"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from app import db
from app.data_loader import download_owid

if __name__ == "__main__":
    print("Downloaded OWID data" if download_owid() else "Download failed; using existing file or synthetic sample")
    db.init_db(force=True)
    print(f"Database ready ({len(db.energy_df()):,} rows, sample={db.is_sample()})")
