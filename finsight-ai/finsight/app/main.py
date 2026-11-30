import io, pandas as pd
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from plotly.offline import get_plotlyjs
from . import db, analytics as A, synthetic
ROOT = Path(__file__).parent.parent / "static"
app = FastAPI(title="FinSight AI")
def data():
    df = db.load()
    if df.empty: raise HTTPException(404, "No transactions loaded. Upload a CSV or load the demo data.")
    return df
class Budgets(BaseModel): limits: dict[str, float]
@app.get("/api/status")
def status():
    with db.conn() as c: r = c.execute("select count(*),max(source) from tx").fetchone()
    return {"rows": r[0], "source": r[1], "synthetic": r[1] == "synthetic demo"}
@app.post("/api/demo")
def demo():
    df, rep = A.clean(synthetic.generate()); db.save(df, "synthetic demo"); return {"report": rep}
@app.post("/api/upload")
async def upload(file: UploadFile = File(...)):
    if not (file.filename or "").lower().endswith(".csv"): raise HTTPException(400, "Please upload a .csv file.")
    raw = await file.read()
    if len(raw) > 5_000_000: raise HTTPException(400, "File is larger than 5 MB.")
    try: df, rep = A.clean(pd.read_csv(io.BytesIO(raw)))
    except ValueError as e: raise HTTPException(400, str(e))
    except Exception: raise HTTPException(400, "Could not read the file as CSV.")
    db.save(df, "user upload"); return {"report": rep}
@app.delete("/api/data")
def clear(): db.clear(); return {"ok": True}
@app.get("/api/overview")
def ov(): return A.overview(data())
@app.get("/api/categories")
def cats(): return A.categories(data())
@app.get("/api/insights")
def ins(): d = data(); return {"anomalies": A.anomalies(d), "changes": A.changes(d)}
@app.get("/api/forecast")
def fc(): return A.forecast(data())
@app.get("/api/health")
def hl(): return A.health(data())
@app.get("/api/budgets")
def gb(): return {"limits": db.get_budgets(), "status": A.budget_status(data(), db.get_budgets())}
@app.put("/api/budgets")
def pb(b: Budgets):
    if any(v < 0 for v in b.limits.values()): raise HTTPException(400, "Budget limits cannot be negative.")
    db.set_budgets({k: v for k, v in b.limits.items() if v > 0}); return gb()
@app.get("/api/transactions")
def tx(q: str = "", category: str = "", start: str = "", end: str = "", limit: int = 300):
    d = data()
    if q: d = d[d.description.str.contains(q, case=False, regex=False)]
    if category: d = d[d.category == category]
    try:
        if start: d = d[d.date >= pd.Timestamp(start)]
        if end: d = d[d.date <= pd.Timestamp(end)]
    except ValueError: raise HTTPException(400, "Invalid date filter.")
    d = d.sort_values("date", ascending=False); return {"total": len(d), "rows": d.head(min(limit, 1000)).assign(date=lambda x: x.date.dt.strftime("%Y-%m-%d")).to_dict("records")}
@app.get("/plotly.min.js")
def plotly_js(): return Response(get_plotlyjs(), media_type="application/javascript")
@app.get("/")
def landing(): return FileResponse(ROOT / "index.html")
@app.get("/app")
def dash(): return FileResponse(ROOT / "app.html")
app.mount("/static", StaticFiles(directory=ROOT), name="static")
