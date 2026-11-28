import os, tempfile
os.environ["SKILLSCOPE_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")
from fastapi.testclient import TestClient
from app.main import app
from app.nlp import extract_skills, normalize_title
# TEST FIXTURE ONLY: synthetic rows to exercise code paths. Not market data.
T = [("Data Scientist","Python SQL machine learning scikit-learn pandas statistics",110000),("Data Analyst","SQL Excel Tableau Power BI statistics",70000),("Data Engineer","Python SQL Spark Airflow AWS ETL",120000)]
CSV = "title,description,salary,location,industry,experience\n" + "\n".join(
    f"{t},{d} {i},{s+i*1000},{'NY' if i%2 else 'SF'},{'Tech' if i%2 else 'Finance'},{'Senior' if i%3 else 'Junior'}" for i in range(4) for t, d, s in T)
c = TestClient(app)
def up(txt, name="a.csv"): return c.post("/api/upload", files={"file": (name, txt.encode())})
def test_extraction():
    s = extract_skills("We use Python, R and Go with C++; JavaScript only. Postgres + Power BI.")
    assert {"Python", "R", "Go", "C++", "JavaScript", "PostgreSQL", "Power BI"} <= set(s) and "Java" not in s
def test_titles(): assert normalize_title("Sr. Data Scientist (Remote)") == "Data Scientist"
def test_no_data_then_upload():
    assert c.get("/api/overview").status_code == 409
    assert up("a,b\n1,2").status_code == 400 and up("x", "a.txt").status_code == 400
    r = up(CSV); assert r.status_code == 200 and r.json()["rows"] == 12
def test_endpoints():
    up(CSV)
    o = c.get("/api/overview").json(); assert o["total"] == 12
    p = c.get("/api/skills/search?q=python").json(); assert p["count"] == 8 and p["related"]
    assert len(c.get("/api/skills/compare?skills=Python,SQL").json()) == 2
    assert c.get("/api/salary?title=data&group=experience").json()["groups"]
    r = c.post("/api/career", json={"skills": ["sql"], "target": "Data Analyst"}).json(); assert r["missing"] and 0 < r["coverage"] < 1
    assert c.post("/api/career", json={"skills": [], "target": "Nope"}).status_code == 404
    a = c.post("/api/analyze", json={"text": "Requires 3+ years of Python and SQL experience. Knowledge of Spark is a plus."}).json()
    assert a["years_mentioned"] == [3] and a["closest_roles"]
    assert c.get("/api/clusters").json()["clusters"]
