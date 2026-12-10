import io
from pathlib import Path
import pandas as pd
from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from . import db, ml

app = FastAPI(title="UrbanPulse AI", version="1.0")
NODATA = "No data loaded. Run `python -m backend.app.ingest` (see README)."
def q(sql, p=()):
    c = db.conn()
    try: return pd.read_sql_query(sql, c, params=p)
    finally: c.close()
def need(df):
    if df.empty: raise HTTPException(404, NODATA)
    return df

SOURCES = [
 {"name": "NYC Open Data – Automated Traffic Volume Counts", "url": "https://data.cityofnewyork.us/Transportation/Automated-Traffic-Volume-Counts/7ym2-wayt",
  "license": "NYC Open Data Terms of Use (public domain-style, attribution advised)", "coverage": "NYC, 15-min counts on sampled road segments",
  "update": "Periodic, irregular", "limits": "Counts are taken on different segments on different days; city-wide daily means are NOT a census of traffic."},
 {"name": "OpenAQ v3", "url": "https://openaq.org", "license": "Data licences vary by provider (mostly CC BY 4.0); free API key required",
  "coverage": "Stations near NYC", "update": "Near real-time", "limits": "Sparse stations, gaps, parameter coverage varies."},
 {"name": "World Bank Open Data", "url": "https://data.worldbank.org", "license": "CC BY 4.0", "coverage": "Country level",
  "update": "Annual", "limits": "Country, not city, resolution; 1–2 year publication lag."},
 {"name": "OpenStreetMap / CARTO basemap tiles", "url": "https://www.openstreetmap.org/copyright", "license": "ODbL (map data)",
  "coverage": "Global", "update": "Continuous", "limits": "Tiles only here; no OSM feature extraction implemented."}]
@app.get("/api/health")
def health():
    c = db.conn(); n = {t: c.execute(f"select count(*) from {t}").fetchone()[0] for t in ("traffic", "air", "indicators")}; c.close()
    return {"status": "ok", "rows": n}
@app.get("/api/sources")
def sources(): return SOURCES

@app.get("/api/map/{layer}")
def map_layer(layer: str):
    if layer == "traffic":
        d = need(q("select street label, avg(vol) value, avg(lat) lat, avg(lon) lon from traffic where lat is not null group by street, round(lat,4), round(lon,4) limit 3000")); unit = "vehicles / 15 min"
    elif layer == "air":
        d = need(q("select location label, avg(value) value, avg(lat) lat, avg(lon) lon from air where parameter='pm25' group by location")); unit = "PM2.5 µg/m³ (mean)"
    else: raise HTTPException(404, "Unknown layer (traffic, air). Population density is not available at sub-national level in the loaded data.")
    return {"unit": unit, "points": d.dropna().to_dict("records")}

@app.get("/api/mobility/hourly")
def hourly(boro: str | None = None):
    w, p = ("where boro=?", (boro,)) if boro else ("", ())
    d = need(q(f"select cast(strftime('%H',ts) as int) hour, avg(vol) value from traffic {w} group by hour order by hour", p))
    return {"rows": d.to_dict("records"), "peak_hours": d.nlargest(3, "value").hour.tolist()}
@app.get("/api/mobility/monthly")
def monthly():
    return {"rows": need(q("select strftime('%Y',ts) year, cast(strftime('%m',ts) as int) month, avg(vol) value from traffic group by year, month order by year, month")).to_dict("records")}
@app.get("/api/environment/series")
def env_series(parameter: str = "pm25"):
    d = need(q("select location, date, value from air where parameter=? order by date", (parameter,)))
    return {"rows": d.to_dict("records"), "summary": d.groupby("location").value.agg(["mean", "max", "count"]).reset_index().to_dict("records")}
@app.get("/api/indicators")
def indicators(indicator: str, countries: str = ""):
    d = need(q("select country, year, value from indicators where indicator=? and value is not null order by year", (indicator,)))
    if countries: d = d[d.country.isin(countries.split(","))]
    return {"rows": d.to_dict("records")}

@app.get("/api/forecast")
def forecast(target: str = "traffic", parameter: str = "pm25", horizon: int = 14):
    if not 1 <= horizon <= 60: raise HTTPException(422, "horizon must be 1–60")
    d = need(q("select date(ts) d, avg(vol) v from traffic group by d" if target == "traffic" else
               "select date d, avg(value) v from air where parameter=? group by d", () if target == "traffic" else (parameter,)))
    s = pd.Series(d.v.values, index=pd.to_datetime(d.d))
    try: return ml.forecast(s, horizon)
    except ValueError as e: raise HTTPException(422, str(e))

@app.get("/api/compare")
def compare(entities: str, indicators: str):
    out = []
    for ind in indicators.split(","):
        d = q("select country, year, value from indicators where indicator=? and value is not null", (ind,))
        if d.country.nunique() < 2: raise HTTPException(422, f"Need ≥2 countries loaded for {ind}.")
        last = d.sort_values("year").groupby("country").tail(1); lo, hi = last.value.min(), last.value.max()
        last["norm"] = (last.value - lo) / ((hi - lo) or 1); last["indicator"] = ind
        out += last[last.country.isin(entities.split(","))].to_dict("records")
    return {"rows": out, "note": "Min–max normalised (0–1) across all loaded countries using each country's latest value. Higher is not 'better'; direction is not judged."}

@app.post("/api/upload")
async def upload(file: UploadFile = File(...)):
    raw = await file.read()
    if len(raw) > 5_000_000: raise HTTPException(413, "File exceeds 5 MB")
    try: df = pd.read_csv(io.BytesIO(raw))
    except Exception as e: raise HTTPException(422, f"Not a readable CSV: {e}")
    if df.empty or df.shape[1] < 1: raise HTTPException(422, "CSV has no data")
    df = df.drop_duplicates(); df.columns = [str(c).strip() for c in df.columns]
    c = db.conn(); df.to_sql("user_upload", c, if_exists="replace", index=False); c.close()
    return {"rows": len(df), "columns": [{"name": k, "dtype": str(v), "nulls": int(df[k].isna().sum()), "numeric": bool(pd.api.types.is_numeric_dtype(v))} for k, v in df.dtypes.items()]}
def _filtered(column, lo, hi):
    d = need(q("select * from user_upload"))
    if column:
        if column not in d.columns: raise HTTPException(422, "Unknown column")
        if lo is not None: d = d[d[column] >= lo]
        if hi is not None: d = d[d[column] <= hi]
    return d
@app.get("/api/explorer")
def explorer(column: str = "", lo: float | None = None, hi: float | None = None):
    d = _filtered(column, lo, hi); return {"count": len(d), "rows": d.head(2000).where(d.notna(), None).to_dict("records")}
@app.get("/api/export")
def export(column: str = "", lo: float | None = None, hi: float | None = None):
    return Response(_filtered(column, lo, hi).to_csv(index=False), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=urbanpulse_export.csv"})

FRONT = Path(__file__).resolve().parents[2] / "frontend"
app.mount("/", StaticFiles(directory=FRONT, html=True), name="front")
