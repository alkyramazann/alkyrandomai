#!/usr/bin/env bash
# One-command start: creates a venv, installs dependencies, loads data, serves on :8000
set -e
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
pip install -q -r requirements.txt
python scripts/fetch_data.py
exec python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
