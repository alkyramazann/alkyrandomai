"""Fetch real public data into SQLite. Needs internet. OpenAQ needs a free key: export OPENAQ_API_KEY=...
NOTE: endpoints/field names follow public docs; verify against the live APIs if a source returns 0 rows."""
import os, re, sys, requests, pandas as pd
from . import db
COUNTRIES = "US;DE;GB;FR;JP;CN;IN;BR;CA;AU"
WB = ["SP.POP.TOTL", "SP.URB.TOTL.IN.ZS", "SP.URB.GROW", "EN.POP.DNST", "EN.ATM.PM25.MC.M3"]
def worldbank():
    rows = []
    for ind in WB:
        r = requests.get(f"https://api.worldbank.org/v2/country/{COUNTRIES}/indicator/{ind}", params={"format": "json", "per_page": 5000, "date": "2000:2024"}, timeout=60).json()
        rows += [(x["countryiso3code"][:2] if False else x["country"]["id"], ind, int(x["date"]), x["value"]) for x in (r[1] or [])]
    c = db.conn(); c.execute("delete from indicators"); c.executemany("insert into indicators values(?,?,?,?)", rows); c.commit(); return len(rows)
def nyc_traffic(limit=200000):
    r = requests.get("https://data.cityofnewyork.us/resource/7ym2-wayt.json", params={"$limit": limit, "$where": "yr>=2019"}, timeout=120); r.raise_for_status()
    d = pd.DataFrame(r.json())
    d["ts"] = pd.to_datetime(dict(year=d.yr.astype(int), month=d.m.astype(int), day=d.d.astype(int), hour=d.hh.astype(int)))
    xy = d.wktgeom.str.extract(r"(-?\d+\.\d+)\s+(-?\d+\.\d+)").astype(float)
    d["lon"], d["lat"] = xy[0], xy[1]; d["vol"] = pd.to_numeric(d.vol)
    d = d[["boro", "ts", "vol", "lat", "lon", "street"]]; d["ts"] = d.ts.dt.strftime("%Y-%m-%d %H:%M:%S")
    c = db.conn(); c.execute("delete from traffic"); d.to_sql("traffic", c, if_exists="append", index=False); return len(d)
def openaq():
    key = os.environ.get("OPENAQ_API_KEY")
    if not key: print("OPENAQ_API_KEY not set – skipping air quality"); return 0
    h = {"X-API-Key": key}; rows = []
    locs = requests.get("https://api.openaq.org/v3/locations", params={"coordinates": "40.7128,-74.0060", "radius": 25000, "limit": 100}, headers=h, timeout=60).json()["results"]
    for L in locs:
        for s in L.get("sensors", []):
            if s["parameter"]["name"] != "pm25": continue
            r = requests.get(f"https://api.openaq.org/v3/sensors/{s['id']}/days", params={"limit": 1000}, headers=h, timeout=60)
            if r.status_code != 200: continue
            for x in r.json()["results"]:
                rows.append((L["name"], "New York", L["coordinates"]["latitude"], L["coordinates"]["longitude"], "pm25", x["period"]["datetimeFrom"]["utc"][:10], x["value"]))
    c = db.conn(); c.execute("delete from air"); c.executemany("insert into air values(?,?,?,?,?,?,?)", rows); c.commit(); return len(rows)
if __name__ == "__main__":
    for f in (worldbank, nyc_traffic, openaq):
        try: print(f.__name__, f(), "rows")
        except Exception as e: print(f.__name__, "FAILED:", e, file=sys.stderr)
