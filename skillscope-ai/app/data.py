import os, sqlite3, pandas as pd
from .nlp import extract_skills, normalize_title
ALIASES = {"title":["title","job_title","position","job title"],"description":["description","job_description","desc","job description"],
"salary":["salary","salary_avg","salary_year_avg","avg_salary","med_salary"],"salary_min":["salary_min","min_salary"],"salary_max":["salary_max","max_salary"],
"location":["location","city","country","job_location"],"industry":["industry","sector","category"],
"experience":["experience_level","experience","seniority","formatted_experience_level"],"date":["date","posted","date_posted","listed_time","posted_date"]}
class DataError(ValueError): pass
def db_path(): return os.environ.get("SKILLSCOPE_DB", os.path.join(os.path.dirname(__file__), "..", "data", "skillscope.db"))
def prepare(raw):
    if raw is None or raw.empty: raise DataError("The file contains no rows.")
    raw = raw.reset_index(drop=True); cols = {str(c).lower().strip(): c for c in raw.columns}
    def pick(k):
        for a in ALIASES[k]:
            if a in cols: return raw[cols[a]]
    t, d = pick("title"), pick("description")
    if t is None or d is None:
        raise DataError("Missing required columns: a job title column and a job description column are needed. Found: " + ", ".join(map(str, raw.columns[:15])))
    df = pd.DataFrame({"title": t.fillna("").astype(str), "description": d.fillna("").astype(str)})
    df["role"] = df.title.map(normalize_title)
    df["skills"] = (df.title + " . " + df.description).map(extract_skills)
    for k in ("location", "industry", "experience"):
        s = pick(k); df[k] = s.fillna("Unknown").astype(str) if s is not None else None
    num = lambda s: pd.to_numeric(s, errors="coerce")
    s = pick("salary"); sal = num(s) if s is not None else pd.Series(float("nan"), index=df.index)
    lo, hi = pick("salary_min"), pick("salary_max")
    if lo is not None and hi is not None: sal = sal.fillna((num(lo) + num(hi)) / 2)
    df["salary"] = sal.where(sal > 0)
    s = pick("date"); df["date"] = pd.NaT
    if s is not None:
        n = num(s); df["date"] = pd.to_datetime(n, unit="ms", errors="coerce") if n.notna().mean() > .5 else pd.to_datetime(s, errors="coerce")
    return df
def save(df):
    out = df.copy(); out["skills"] = out.skills.map("|".join)
    with sqlite3.connect(db_path()) as c: out.to_sql("jobs", c, if_exists="replace", index=False)
def load():
    try:
        with sqlite3.connect(db_path()) as c: df = pd.read_sql("select * from jobs", c, parse_dates=["date"])
    except Exception: return None
    df["skills"] = df.skills.map(lambda s: [x for x in (s or "").split("|") if x]); return df
