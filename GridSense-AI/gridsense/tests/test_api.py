def test_health(client):
    r = client.get("/api/health").json()
    assert r["status"] == "ok" and r["rows"] > 100


def test_meta_documents_dataset(client):
    m = client.get("/api/meta").json()
    assert m["dataset"]["license"] and "TWh" in m["dataset"]["units"]


def test_countries_world_first(client):
    c = client.get("/api/countries").json()
    assert c[0]["name"] == "World" and len(c) > 20


def test_overview(client):
    r = client.get("/api/overview?country=World").json()
    assert r["year"] >= 2020 and len(r["kpis"]) == 6
    shares = [m["share"] for m in r["mix"] if m["share"] is not None]
    assert abs(sum(shares) - 100) < 0.01


def test_overview_unknown_country_404(client):
    assert client.get("/api/overview?country=Atlantis").status_code == 404


def test_compare_validation(client):
    assert client.get("/api/compare?countries=World&metric=bogus").status_code == 422
    ok = client.get("/api/compare?countries=World,USA&metric=renewables_share_elec")
    assert ok.status_code == 200 and len(ok.json()["series"]) == 2


def test_map(client):
    r = client.get("/api/map?metric=renewables_share_elec&year=2023").json()
    assert len(r["data"]) > 10 and all(0 <= d["value"] <= 100.001 for d in r["data"])


def test_renewables_and_carbon(client):
    assert "solar" in client.get("/api/renewables?country=World").json()["cagr_5y_pct"]
    c = client.get("/api/carbon?country=World").json()
    assert c["summary"]["latest"] > 0 and "Coal" in c["lifecycle_reference"]
    rk = client.get("/api/carbon/ranking").json()
    assert rk["cleanest"][0]["carbon_intensity_elec"] <= rk["dirtiest"][0]["carbon_intensity_elec"]


def test_anomalies(client):
    r = client.get("/api/anomalies?country=World&threshold=2.5").json()
    assert r["anomalies"] and all(a["explanation"] for a in r["anomalies"])
    assert client.get("/api/anomalies?threshold=99").status_code == 422
    assert client.get("/api/anomalies/global").json()["total"] >= 0


def test_forecast_and_export(client):
    r = client.get("/api/forecast?country=World&horizon=5").json()
    assert len(r["forecast"]["best"]) == 5 and r["metrics"][0]["rmse"] <= r["metrics"][-1]["rmse"]
    assert client.get("/api/forecast?country=World&horizon=5").json()["cached"] is True
    csv = client.get("/api/forecast/export.csv?country=World&horizon=5")
    assert csv.headers["content-type"].startswith("text/csv") and "forecast" in csv.text


def test_forecast_validation(client):
    assert client.get("/api/forecast?horizon=99").status_code == 422
    assert client.get("/api/forecast?target=nope").status_code == 422
    assert client.get("/api/forecast?country=Atlantis").status_code == 404


def test_frontend_served(client):
    assert "GridSense" in client.get("/").text
