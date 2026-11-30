import pytest, pandas as pd
from fastapi.testclient import TestClient
from app import analytics as A, synthetic
@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("FINSIGHT_DB", str(tmp_path / "t.db"))
    from app.main import app; return TestClient(app)
@pytest.fixture
def demo_df(): return A.clean(synthetic.generate())[0]
def test_categorize(): assert A.categorize("UBER trip") == "Transport" and A.categorize("zzz") == "Other"
def test_clean_missing_columns():
    with pytest.raises(ValueError): A.clean(pd.DataFrame({"a": [1]}))
def test_clean_drops_bad_and_dupes():
    raw = pd.DataFrame({"Date": ["2024-01-01", "2024-01-01", "bad"], "Description": ["Rent", "Rent", "x"], "Amount": ["-100", "-100", "5"]})
    df, rep = A.clean(raw); assert len(df) == 1 and rep["invalid_dropped"] == 1 and rep["duplicates_dropped"] == 1
def test_overview_totals(demo_df):
    o = A.overview(demo_df); assert o["income"] - o["expenses"] == pytest.approx(o["savings"]) and len(o["monthly"]) >= 12
def test_anomalies_find_injected(demo_df):
    assert "Electronics Store" in " ".join(a["description"] for a in A.anomalies(demo_df))
def test_forecast_reports_backtest(demo_df):
    f = A.forecast(demo_df); assert f["available"] and len(f["forecast"]) == 3 and set(f["backtest_mae"]) == {"3-month average", "linear trend"}
def test_forecast_needs_history(demo_df):
    assert not A.forecast(demo_df[demo_df.date < demo_df.date.min() + pd.Timedelta(days=90)])["available"]
def test_health_bounds(demo_df):
    h = A.health(demo_df); assert 0 <= h["score"] <= 100 and sum(c["max"] for c in h["components"]) == 100 and "not professional" in h["disclaimer"]
def test_api_empty_returns_404(client): assert client.get("/api/overview").status_code == 404
def test_api_rejects_bad_upload(client):
    assert client.post("/api/upload", files={"file": ("a.txt", b"x")}).status_code == 400
    assert client.post("/api/upload", files={"file": ("a.csv", b"foo,bar\n1,2")}).status_code == 400
def test_api_demo_flow_and_filters(client):
    assert client.post("/api/demo").status_code == 200 and client.get("/api/status").json()["synthetic"]
    for p in ["overview", "categories", "insights", "forecast", "health"]: assert client.get(f"/api/{p}").status_code == 200
    r = client.get("/api/transactions", params={"category": "Housing"}).json(); assert r["total"] >= 12 and all(x["category"] == "Housing" for x in r["rows"])
    assert client.get("/api/transactions", params={"start": "nope"}).status_code == 400
def test_api_user_csv_and_budget(client):
    csv = "date,description,amount\n2024-01-05,Salary,3000\n2024-01-06,Supermarket,-80\n"
    assert client.post("/api/upload", files={"file": ("m.csv", csv.encode())}).status_code == 200
    assert client.get("/api/status").json()["source"] == "user upload"
    r = client.put("/api/budgets", json={"limits": {"Groceries": 100}}).json(); assert r["status"]["rows"][0]["remaining"] == 20
    assert client.put("/api/budgets", json={"limits": {"Groceries": -5}}).status_code == 400
