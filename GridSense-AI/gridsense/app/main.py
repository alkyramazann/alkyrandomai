"""GridSense AI - FastAPI application."""
import logging
from contextlib import asynccontextmanager
from typing import Literal
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from . import analytics as an, config, db, forecasting as fc, upload as up

log = logging.getLogger("gridsense")


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="GridSense AI", version="1.0.0",
              description="Energy intelligence & demand forecasting API", lifespan=lifespan)


@app.exception_handler(KeyError)
async def _nf(request, exc):
    return JSONResponse(status_code=404, content={"detail": f"Not found: {exc.args[0]}"})


@app.exception_handler(ValueError)
async def _bad(request, exc):
    return JSONResponse(status_code=422, content={"detail": str(exc)})


def _metric(m: str) -> str:
    if m not in an.METRICS:
        raise HTTPException(422, f"Unknown metric '{m}'. Options: {list(an.METRICS)}")
    return m


# ------------------------------------------------------------------ meta
@app.get("/api/health")
def health():
    return {"status": "ok", "rows": len(db.energy_df()), "sample_data": db.is_sample()}


@app.get("/api/meta")
def meta():
    df = db.energy_df()
    return an.py({"is_sample": db.is_sample(), "year_min": int(df.year.min()), "year_max": int(df.year.max()),
                  "metrics": {k: {"label": v[0], "unit": v[1]} for k, v in an.METRICS.items()},
                  "sources": {k: an.LABELS[k] for k in an.LABELS},
                  "targets": fc.TARGETS, "models": fc.MODEL_LABELS,
                  "dataset": {"name": "Our World in Data - Energy dataset", "license": "CC BY 4.0",
                              "origin": "https://github.com/owid/energy-data",
                              "upstream": "Ember, Energy Institute Statistical Review of World Energy, EIA",
                              "units": "Electricity in TWh; shares in %; carbon intensity in gCO2/kWh"}})


@app.get("/api/countries")
def countries():
    return an.countries()


# ------------------------------------------------------------------ overview / explorer
@app.get("/api/overview")
def overview(country: str = "World", year: int | None = None):
    return an.overview(country, year)


@app.get("/api/compare")
def compare(countries: str = Query(..., description="comma-separated names or ISO codes"),
            metric: str = "electricity_generation", start_year: int = 1985):
    names = [c for c in countries.split(",") if c.strip()]
    if not 1 <= len(names) <= 8:
        raise HTTPException(422, "Select between 1 and 8 countries.")
    return an.compare(names, _metric(metric), start_year)


@app.get("/api/map")
def world_map(metric: str = "renewables_share_elec", year: int = 2023):
    return an.map_data(_metric(metric), year)


# ------------------------------------------------------------------ renewables / carbon
@app.get("/api/renewables")
def renewables(country: str = "World"):
    return an.renewables(country)


@app.get("/api/renewables/ranking")
def renewables_ranking(year: int | None = None, min_twh: float = 5.0):
    return an.renewables_ranking(year, min_twh)


@app.get("/api/carbon")
def carbon(country: str = "World"):
    return an.carbon(country)


@app.get("/api/carbon/ranking")
def carbon_ranking(year: int | None = None, min_twh: float = 5.0):
    return an.carbon_ranking(year, min_twh)


# ------------------------------------------------------------------ anomalies
@app.get("/api/anomalies")
def anomalies(country: str = "World", metric: str = "electricity_demand",
              threshold: float = Query(2.5, ge=1.5, le=6)):
    return an.detect_anomalies(country, metric, threshold)


@app.get("/api/anomalies/global")
def anomalies_global(metric: str = "electricity_demand", threshold: float = Query(3.5, ge=2, le=8)):
    return an.global_anomalies(metric, threshold)


# ------------------------------------------------------------------ forecasting
@app.get("/api/forecast")
def forecast(country: str = "World", target: str = "electricity_demand",
             horizon: int = Query(10, ge=1, le=25)):
    return fc.run_forecast(country, target, horizon)


@app.get("/api/forecast/export.csv")
def forecast_export(country: str = "World", target: str = "electricity_demand", horizon: int = 10):
    res = fc.run_forecast(country, target, horizon)
    return Response(fc.forecast_csv(res), media_type="text/csv", headers={
        "Content-Disposition": f'attachment; filename="gridsense_forecast_{res["country"].replace(" ", "_")}.csv"'})


# ------------------------------------------------------------------ data explorer (uploads)
class Filter(BaseModel):
    col: str
    op: Literal["eq", "ne", "gt", "gte", "lt", "lte", "contains", "in"]
    value: object


class Query_(BaseModel):
    filters: list[Filter] = Field(default_factory=list, max_length=12)
    limit: int = Field(2000, ge=1, le=5000)


@app.post("/api/upload")
async def upload(file: UploadFile = File(...)):
    raw = await file.read(config.MAX_UPLOAD_BYTES + 1)
    try:
        df, report = up.clean(raw, file.filename or "upload.csv")
    except up.UploadError as e:
        raise HTTPException(422, str(e))
    uid = up.save(df, file.filename, report)
    return an.py({"id": uid, "filename": file.filename, "report": report, **up.summary(df),
                  "preview": up.rows_json(df, 20)})


@app.get("/api/upload/{uid}")
def upload_info(uid: str):
    df = up.load(uid)
    return {"id": uid, **up.summary(df)}


@app.post("/api/upload/{uid}/query")
def upload_query(uid: str, q: Query_):
    df = up.load(uid)
    try:
        f = up.apply_filters(df, [x.model_dump() for x in q.filters])
    except up.UploadError as e:
        raise HTTPException(422, str(e))
    return {"total_rows": len(df), "matched_rows": len(f), "rows": up.rows_json(f, q.limit),
            "summary": up.summary(f) if len(f) else None}


@app.post("/api/upload/{uid}/export")
def upload_export(uid: str, q: Query_):
    df = up.load(uid)
    try:
        f = up.apply_filters(df, [x.model_dump() for x in q.filters])
    except up.UploadError as e:
        raise HTTPException(422, str(e))
    return Response(f.to_csv(index=False), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="gridsense_export.csv"'})


# ------------------------------------------------------------------ frontend
app.mount("/", StaticFiles(directory=config.FRONTEND_DIR, html=True), name="frontend")
