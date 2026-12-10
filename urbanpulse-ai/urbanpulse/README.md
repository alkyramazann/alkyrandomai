# UrbanPulse AI — Smart City Intelligence (NYC)
FastAPI + SQLite backend, React/Leaflet/Plotly frontend, scikit-learn forecasting, pytest suite.

## Setup
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export OPENAQ_API_KEY=...        # free key from openaq.org (optional; air-quality module needs it)
python -m backend.app.ingest     # downloads NYC traffic counts, OpenAQ PM2.5, World Bank indicators
uvicorn backend.app.main:app --reload   # open http://localhost:8000
pytest -q
```
Modules show a clear "No data loaded" message until ingestion has run. The frontend loads React, Leaflet and Plotly from public CDNs (internet needed in the browser; no paid services).

## Data
See the **Sources** tab (also `GET /api/sources`) for licences, coverage, update frequency and limits. No measurements are fabricated; pytest uses synthetic fixtures only to test code paths.

## Forecasting
Daily series → lag/rolling/day-of-week features → GradientBoosting, chronological 80/20 holdout, MAE/RMSE vs a seasonal-naive baseline. Refuses with HTTP 422 below 60 daily points. NYC traffic counts are sampled on rotating segments, so city-wide daily means are noisy proxies.

## Known gaps
- Population-density *map layer* and neighbourhood-level demographics are not wired (World Bank data is country-level); add a verified NYC census dataset to `ingest.py` and an `/api/map/population` branch.
- GeoPandas/Folium/XGBoost/PostgreSQL not used; OSM is used for basemap tiles only.
- City comparison compares countries (World Bank); multi-city comparison needs additional city datasets.
- Ingest field names follow public API docs and were not verified against live endpoints.
