import io, os, pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from . import analytics as A, data as D
FE = os.path.join(os.path.dirname(__file__), "..", "frontend")
app = FastAPI(title="SkillScope AI", version="1.0")
S = {"df": None, "source": None}
@app.on_event("startup")
def boot():
    S["df"] = D.load(); S["source"] = "database" if S["df"] is not None else None
    p = os.path.join(os.path.dirname(__file__), "..", "data", "jobs.csv")
    if S["df"] is None and os.path.exists(p):
        S["df"] = D.prepare(pd.read_csv(p, low_memory=False)); D.save(S["df"]); S["source"] = "data/jobs.csv"
def need():
    if S["df"] is None: raise HTTPException(409, "No dataset loaded. Upload a CSV in Data Upload Studio or place one at data/jobs.csv.")
    return S["df"]
@app.get("/api/status")
def status(): return dict(loaded=S["df"] is not None, rows=0 if S["df"] is None else len(S["df"]), source=S["source"])
@app.get("/api/overview")
def overview(): return A.overview(need())
@app.get("/api/roles")
def roles(): return [r["name"] for r in A.dist(need(), "role", 50)]
@app.get("/api/skills/search")
def skill(q: str): return A.profile(need(), q)
@app.get("/api/skills/compare")
def compare(skills: str):
    L = [s for s in skills.split(",") if s.strip()]
    if len(L) < 2: raise HTTPException(400, "Provide at least two comma-separated skills.")
    return [A.profile(need(), s) for s in L[:6]]
@app.get("/api/salary")
def salary(title: str = "", group: str = "role"):
    try: return A.salary_explorer(need(), title, group)
    except ValueError as e: raise HTTPException(400, str(e))
class CareerIn(BaseModel): skills: list[str]; target: str
@app.post("/api/career")
def career(b: CareerIn):
    try: return A.career(need(), b.skills, b.target)
    except LookupError as e: raise HTTPException(404, str(e))
class TextIn(BaseModel): text: str
@app.post("/api/analyze")
def analyze(b: TextIn):
    if len(b.text.strip()) < 20: raise HTTPException(400, "Paste a longer job description.")
    return A.analyze(need(), b.text)
@app.get("/api/clusters")
def clusters(k: int = 5):
    try: return A.clusters(need(), k)
    except ValueError as e: raise HTTPException(400, str(e))
@app.post("/api/upload")
async def upload(file: UploadFile = File(...)):
    if not (file.filename or "").lower().endswith(".csv"): raise HTTPException(400, "Only .csv files are supported.")
    raw = await file.read()
    if len(raw) > 50_000_000: raise HTTPException(400, "File too large (50 MB max).")
    try: df = D.prepare(pd.read_csv(io.BytesIO(raw), low_memory=False))
    except (D.DataError, pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeDecodeError) as e: raise HTTPException(400, f"Invalid CSV: {e}")
    S["df"] = df; S["source"] = "upload: " + file.filename; D.save(df)
    return dict(rows=len(df), with_salary=int(df.salary.notna().sum()), with_skills=int(df.skills.map(len).gt(0).sum()))
app.mount("/", StaticFiles(directory=FE, html=True), name="fe")
