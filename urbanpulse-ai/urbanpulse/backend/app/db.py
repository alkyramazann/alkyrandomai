import os, sqlite3
from pathlib import Path
PATH = os.environ.get("URBANPULSE_DB", str(Path(__file__).resolve().parents[2] / "urbanpulse.db"))
SCHEMA = """
CREATE TABLE IF NOT EXISTS traffic(boro TEXT, ts TEXT, vol REAL, lat REAL, lon REAL, street TEXT);
CREATE TABLE IF NOT EXISTS air(location TEXT, city TEXT, lat REAL, lon REAL, parameter TEXT, date TEXT, value REAL);
CREATE TABLE IF NOT EXISTS indicators(country TEXT, indicator TEXT, year INT, value REAL);
"""
def conn():
    c = sqlite3.connect(PATH); c.executescript(SCHEMA); return c
