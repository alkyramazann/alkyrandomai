import io
from app import upload as up

CSV = b"Date, Region ,Load MW\n2024-01-01,A,\"1,200\"\n2024-01-02,A,1300\n2024-01-02,A,1300\n2024-01-03,B,900\n,,\n" \
      b"2024-01-04,B,950\n2024-01-05,B,970\n2024-01-06,A,1100\n2024-01-07,A,1250\n2024-01-08,B,990\n2024-01-09,B,1010\n2024-01-10,A,1500\n"


def test_clean_pipeline():
    df, rep = up.clean(CSV, "x.csv")
    assert "Region" in df.columns and "Load MW" in df.columns          # names normalised
    assert df["Load MW"].dtype.kind in "fi" and df["Load MW"].iloc[0] == 1200
    assert rep["original_rows"] > rep["rows"]                          # dup + empty row removed
    assert any("date" in a.lower() for a in rep["actions"])


def test_rejects_bad_files():
    for raw, name in [(b"", "a.csv"), (b"a,b\n1,2\n", "a.exe")]:
        try:
            up.clean(raw, name); assert False
        except up.UploadError:
            pass


def test_filters():
    df, _ = up.clean(CSV, "x.csv")
    f = up.apply_filters(df, [{"col": "Region", "op": "eq", "value": "A"}, {"col": "Load MW", "op": "gte", "value": 1250}])
    assert set(f["Region"]) == {"A"} and f["Load MW"].min() >= 1250
    try:
        up.apply_filters(df, [{"col": "nope", "op": "eq", "value": 1}]); assert False
    except up.UploadError:
        pass


def test_upload_endpoints(client):
    r = client.post("/api/upload", files={"file": ("load.csv", io.BytesIO(CSV), "text/csv")})
    assert r.status_code == 200
    uid = r.json()["id"]
    q = client.post(f"/api/upload/{uid}/query", json={"filters": [{"col": "Region", "op": "eq", "value": "B"}]}).json()
    assert q["matched_rows"] > 0 and all(x["Region"] == "B" for x in q["rows"])
    e = client.post(f"/api/upload/{uid}/export", json={"filters": []})
    assert e.text.startswith("Date,Region,Load MW")
    assert client.post("/api/upload", files={"file": ("bad.csv", io.BytesIO(b""), "text/csv")}).status_code == 422
    assert client.get("/api/upload/doesnotexist").status_code == 404
    assert client.post(f"/api/upload/{uid}/query", json={"filters": [{"col": "x", "op": "eq", "value": 1}]}).status_code == 422
