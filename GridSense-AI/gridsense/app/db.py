"""SQLite integration: energy table, upload registry, forecast cache."""
import json
import sqlite3
from functools import lru_cache
import pandas as pd
from . import config
from .data_loader import load_energy

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS uploads (id TEXT PRIMARY KEY, filename TEXT, rows INTEGER,
    cols INTEGER, created TEXT DEFAULT CURRENT_TIMESTAMP, report TEXT);
CREATE TABLE IF NOT EXISTS forecast_cache (key TEXT PRIMARY KEY, payload TEXT,
    created TEXT DEFAULT CURRENT_TIMESTAMP);
"""


def connect() -> sqlite3.Connection:
    config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(force: bool = False) -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)
        have = conn.execute("SELECT name FROM sqlite_master WHERE name='energy'").fetchone()
        if have and not force:
            return
        df, is_sample = load_energy()
        df.to_sql("energy", conn, if_exists="replace", index=False)
        conn.execute("CREATE INDEX IF NOT EXISTS ix_energy ON energy(country, year)")
        conn.execute("INSERT OR REPLACE INTO meta VALUES ('is_sample', ?)", (str(int(is_sample)),))
        conn.execute("DELETE FROM forecast_cache")
    energy_df.cache_clear()


@lru_cache(maxsize=1)
def energy_df() -> pd.DataFrame:
    with connect() as conn:
        return pd.read_sql("SELECT * FROM energy", conn)


def is_sample() -> bool:
    with connect() as conn:
        r = conn.execute("SELECT value FROM meta WHERE key='is_sample'").fetchone()
    return bool(r and r["value"] == "1")


def cache_get(key: str):
    with connect() as conn:
        r = conn.execute("SELECT payload FROM forecast_cache WHERE key=?", (key,)).fetchone()
    return json.loads(r["payload"]) if r else None


def cache_set(key: str, payload: dict) -> None:
    with connect() as conn:
        conn.execute("INSERT OR REPLACE INTO forecast_cache(key,payload) VALUES (?,?)",
                     (key, json.dumps(payload)))
