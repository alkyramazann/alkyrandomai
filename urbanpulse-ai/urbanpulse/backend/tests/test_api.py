# Fixtures below are SYNTHETIC test data used only to exercise code paths. Never shipped in the app DB.
import numpy as np, pandas as pd, pytest
from fastapi.testclient import TestClient
from backend.app import db, ml
@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "PATH", str(tmp_path / "t.db"))
    from backend.app.main import app
    return TestClient(app)
def seed(n_days=120):
    c = db.conn(); idx = pd.date_range("2024-01-01", periods=n_days * 4, freq="6h")
    rows = [("Bronx", t.strftime("%Y-%m-%d %H:%M:%S"), 100 + 10 * (t.dayofweek) + t.hour, 40.8, -73.9, "Main St") for t in idx]
    c.executemany("insert into traffic values(?,?,?,?,?,?)", rows)
    c.executemany("insert into indicators values(?,?,?,?)", [("US", "SP.POP.TOTL", 2020, 3.3e8), ("DE", "SP.POP.TOTL", 2020, 8.3e7), ("FR", "SP.POP.TOTL", 2020, 6.7e7)]); c.commit(); c.close()
def test_empty_db_404(client): assert client.get("/api/map/traffic").status_code == 404
def test_health_and_sources(client): assert client.get("/api/health").json()["status"] == "ok"; assert len(client.get("/api/sources").json()) >= 3
def test_mobility_and_map(client):
    seed(); assert len(client.get("/api/mobility/hourly").json()["peak_hours"]) == 3
    assert client.get("/api/map/traffic").json()["points"]; assert client.get("/api/map/bogus").status_code == 404
def test_forecast_ok(client):
    seed(); r = client.get("/api/forecast?target=traffic&horizon=7").json()
    assert len(r["forecast"]) == 7 and r["metrics"]["mae"] >= 0 and r["limitations"]
def test_forecast_insufficient(client):
    c = db.conn(); c.execute("insert into traffic values('Bronx','2024-01-01 00:00:00',5,1,1,'x')"); c.commit(); c.close()
    assert client.get("/api/forecast").status_code == 422
def test_compare_normalised(client):
    seed(); rows = client.get("/api/compare?entities=US,DE&indicators=SP.POP.TOTL").json()["rows"]
    assert {r["country"]: r["norm"] for r in rows}["US"] == 1.0
def test_upload_validate_filter_export(client):
    r = client.post("/api/upload", files={"file": ("a.csv", b"a,b\n1,x\n2,y\n3,z\n")}).json(); assert r["rows"] == 3
    assert client.get("/api/explorer?column=a&lo=2").json()["count"] == 2
    assert b"a,b" in client.get("/api/export").content
    assert client.post("/api/upload", files={"file": ("e.csv", b"")}).status_code == 422
def test_ml_deterministic():
    s = pd.Series(np.arange(100.0) % 7 + 10, index=pd.date_range("2024-01-01", periods=100))
    assert ml.forecast(s, 3)["forecast"] == ml.forecast(s, 3)["forecast"]
