# GridSense AI

Energy intelligence and demand forecasting platform built on open data. FastAPI + SQLite backend, scikit-learn / XGBoost models, and a dependency-free HTML/CSS/JS front end with Plotly.

**Modules:** global overview · demand forecasting (6 models, backtested) · renewable intelligence · anomaly detection with explanations · country explorer (world map + comparison) · carbon analytics · CSV data explorer (validate, clean, filter, chart, export).

## Quick start
```bash
./run.sh        # venv + dependencies + data + server  ->  http://127.0.0.1:8000
```
Manual:
```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python scripts/fetch_data.py      # downloads OWID data, builds data/gridsense.db
python -m uvicorn app.main:app --reload
pytest -q                         # 25 tests
```
Interactive API docs live at `/docs`. Plotly and the map topology are vendored in `frontend/vendor`, so charts and the map work offline; only Google Fonts need internet (system fonts are the fallback). No paid APIs or keys.

## Architecture
```
app/
  config.py        paths and limits (env: GRIDSENSE_DB, GRIDSENSE_CSV)
  data_loader.py   download + preprocessing (column selection, derived bio_other, aggregate flag), sample fallback
  db.py            SQLite: energy table, uploads registry, forecast cache
  analytics.py     overview, compare, map, renewables, carbon, anomaly detection
  forecasting.py   models, backtest, metrics, CSV export
  upload.py        CSV validation, cleaning, filtering
  main.py          FastAPI routes, validation, error handlers, static hosting
frontend/          index.html, css/styles.css, js/app.js (hash router), vendor/ (Plotly)
tests/             pytest: API, metrics and models, upload pipeline
```

## API
| Endpoint | Purpose |
|---|---|
| `GET /api/meta`, `/api/countries`, `/api/health` | Dataset documentation, country list, status |
| `GET /api/overview?country=&year=` | KPIs, mix, time series, top producers |
| `GET /api/compare?countries=A,B&metric=` | Multi-country series (max 8) |
| `GET /api/map?metric=&year=` | Choropleth data |
| `GET /api/renewables`, `/api/renewables/ranking` | Source trends, 5-year CAGR, rankings |
| `GET /api/carbon`, `/api/carbon/ranking` | Intensity, estimated emissions, rankings |
| `GET /api/anomalies?country=&metric=&threshold=`, `/api/anomalies/global` | Detected anomalies with explanations |
| `GET /api/forecast?country=&target=&horizon=`, `/api/forecast/export.csv` | Forecast, backtest, metrics, CSV |
| `POST /api/upload`, `/api/upload/{id}/query`, `/api/upload/{id}/export` | Upload, filter, export |

## Methods
**Forecasting.** Annual series (1985+, latest contiguous run, at least 15 years). Models: naive, 10-year drift, 15-year linear trend, damped Holt (grid-searched), and Ridge and XGBoost on lagged log-growth (recursive multi-step, growth clipped to ±15%). Backtest: hold out the last 5 years (3 for short series), train on the rest, forecast the whole holdout, score MAE, RMSE and MAPE. The lowest-RMSE model is refit on all data for the forecast. The shaded band is an indicative range scaled from backtest RMSE, not a calibrated interval. Seeds are fixed, so results are reproducible; forecasts are cached in SQLite.

**Anomalies.** Year-on-year change minus its centred rolling median (removes slow growth regimes), scaled by 1.4826 × MAD, flagged at |z| ≥ threshold (default 2.5), cross-checked with an Isolation Forest. Explanations come from the data only: magnitude versus the local norm, the largest source-mix changes, and the share of countries moving in the same direction. They never assert external causes. The worldwide scan skips the Isolation Forest for speed.

**Limitations.** A single 5-year holdout is a small test and includes the post-2020 rebound; treat the "best model" as a ranking on that window, not a guarantee. Annual data cannot support operational load forecasting. See `DATASETS.md`.

## Data explorer
Accepts `.csv/.tsv/.txt` up to 10 MB and 200k rows. Detects delimiter and encoding, normalises headers, drops empty and duplicate rows, converts numeric text (including thousands separators) and date columns, warns about mostly-missing columns, and stores the cleaned table in SQLite. Filters run server-side; exports contain the filtered rows.

## Extension ideas
Rolling-origin backtests, hourly or daily grid data (ENTSO-E, EIA-930) for short-term load forecasting, pooled cross-country models, scheduled data refresh.
