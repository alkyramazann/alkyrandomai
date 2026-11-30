# FinSight AI

Local personal-finance intelligence app: overview, spending analysis, anomaly detection, expense forecasting, budgets, CSV transaction analyzer and a transparent health score.
**Stack:** FastAPI, Pandas/NumPy, scikit-learn, Plotly (served locally, works offline), SQLite, vanilla HTML/CSS/JS, Pytest. No paid APIs.

## Run
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```
Open http://127.0.0.1:8000 (landing) and http://127.0.0.1:8000/app (dashboard). Test: `python -m pytest -q`.

## Data
- **Demo:** *Data > Load synthetic demo data* generates 12 months of **synthetic** transactions (fixed seed, three injected large expenses). The UI shows a banner whenever demo data is loaded.
- **Your CSV:** columns `date, description, amount` (negative = expense); optional `category`, `type` (income/expense). Invalid dates/amounts and duplicates are dropped and reported. Max 5 MB. Data stays in `data/finsight.db`.

## Methods (and honest limits)
- **Categories:** keyword rules, else "Other"; a `category` column in your CSV wins. Rules are simple and will miss merchants.
- **Anomalies:** Isolation Forest (contamination 3%, seed 42) on log amount and amount relative to the category median. Needs 30+ expenses. It flags statistical outliers, not fraud. No labeled ground truth exists, so no accuracy is claimed.
- **Changes:** latest month vs average of earlier months per category; flagged at >=30% and >=25 absolute.
- **Forecast:** monthly expenses, 3-month average vs linear trend, picked by rolling backtest MAE over the last 3 months. Needs 6+ months. Error bands are +/- backtest MAE, not confidence intervals.
- **Health score (0-100):** savings rate 40 pts (full at 20%), spending stability 30 (coefficient of variation, full at 0, none at 50%), unusual spending share 30 (none at 10%). Educational only, not financial advice.
- Net balance = cumulative income minus expenses in the data (no opening balance).

## Screenshots
Load the demo, then capture each page (Overview, Spending, AI insights, Forecast, Budgets, Health score, landing) and save to `docs/screenshots/` using your OS screenshot tool or browser DevTools "Capture full size screenshot". Embed them here with `![Overview](docs/screenshots/overview.png)`.

## Structure
`app/` (main API, analytics, db, synthetic) · `static/` (landing, dashboard, css, js) · `tests/`
