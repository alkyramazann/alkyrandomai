"""Descriptive analytics: overview, renewables, carbon, country comparison, anomalies."""
from functools import lru_cache
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from .data_loader import SOURCE_COLS
from .db import energy_df

LABELS = {"coal": "Coal", "gas": "Gas", "oil": "Oil", "nuclear": "Nuclear", "hydro": "Hydro",
          "wind": "Wind", "solar": "Solar", "bio_other": "Bioenergy & other"}
FOSSIL, RENEW = ["coal", "gas", "oil"], ["hydro", "wind", "solar", "bio_other"]
METRICS = {
    "electricity_generation": ("Electricity generation", "TWh"),
    "electricity_demand": ("Electricity demand", "TWh"),
    "per_capita_electricity": ("Generation per person", "kWh"),
    "renewables_share_elec": ("Renewables share", "%"),
    "low_carbon_share_elec": ("Low-carbon share", "%"),
    "fossil_share_elec": ("Fossil share", "%"),
    "carbon_intensity_elec": ("Carbon intensity", "gCO2/kWh"),
    "solar_share_elec": ("Solar share", "%"),
    "wind_share_elec": ("Wind share", "%"),
}
# IPCC AR5 WGIII Annex III median life-cycle emissions (gCO2e/kWh)
LIFECYCLE_REF = {"Coal": 820, "Gas": 490, "Solar PV (utility)": 48, "Hydro": 24,
                 "Nuclear": 12, "Wind (onshore)": 11}


def py(o):
    """Recursively convert numpy/pandas scalars to JSON-safe python (NaN -> None)."""
    if isinstance(o, dict):
        return {k: py(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [py(v) for v in o]
    if isinstance(o, np.ndarray):
        return py(o.tolist())
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (float, np.floating)):
        return None if not np.isfinite(o) else round(float(o), 4)
    if o is pd.NA or o is None:
        return None
    return o


def _df() -> pd.DataFrame:
    return energy_df()


def resolve(country: str) -> pd.DataFrame:
    df = _df()
    key = country.strip().lower()
    m = df[df["country"].str.lower() == key]
    if m.empty:
        m = df[df["iso_code"].fillna("").str.lower() == key]
    if m.empty:
        raise KeyError(country)
    return m.sort_values("year")


def countries() -> list[dict]:
    df = _df()
    has = df[df["electricity_generation"].notna()]
    out = []
    for (name, iso, agg), g in has.groupby(["country", df["iso_code"].fillna(""), "is_aggregate"]):
        out.append({"name": name, "iso": iso or None, "aggregate": bool(agg),
                    "first_year": int(g.year.min()), "last_year": int(g.year.max())})
    out.sort(key=lambda c: (c["name"] != "World", c["aggregate"], c["name"]))
    return out


def series(df: pd.DataFrame, cols: list[str]) -> dict:
    d = {"years": df["year"].astype(int).tolist()}
    for c in cols:
        d[c] = df[c].tolist()
    return py(d)


def latest_year(df: pd.DataFrame, col="electricity_generation") -> int:
    v = df.dropna(subset=[col])
    if v.empty:
        raise ValueError("No data")
    return int(v["year"].max())


def _yoy(cur, prev):
    if cur is None or prev in (None, 0) or pd.isna(cur) or pd.isna(prev):
        return None
    return (cur / prev - 1) * 100


def overview(country="World", year=None) -> dict:
    df = resolve(country)
    year = int(year) if year else latest_year(df)
    cur = df[df.year == year]
    if cur.empty:
        raise ValueError(f"No data for {year}")
    cur, prev = cur.iloc[0], df[df.year == year - 1]
    prev = prev.iloc[0] if len(prev) else None
    kpi_defs = [("electricity_generation", "Generation", "TWh"), ("electricity_demand", "Demand", "TWh"),
                ("renewables_share_elec", "Renewables share", "%"),
                ("low_carbon_share_elec", "Low-carbon share", "%"),
                ("carbon_intensity_elec", "Carbon intensity", "gCO2/kWh"),
                ("per_capita_electricity", "Per person", "kWh")]
    kpis = []
    for k, label, unit in kpi_defs:
        v = cur.get(k)
        p = prev.get(k) if prev is not None else None
        d = None if v is None or p is None or pd.isna(v) or pd.isna(p) else (
            (v - p) if unit == "%" else _yoy(v, p))
        kpis.append({"key": k, "label": label, "unit": unit, "value": v, "change": d,
                     "change_unit": "pp" if unit == "%" else "%"})
    mix = [{"source": s, "label": LABELS[s], "twh": cur.get(c)} for s, c in SOURCE_COLS.items()]
    tot = sum(m["twh"] for m in mix if pd.notna(m["twh"])) or None
    for m in mix:
        m["share"] = (m["twh"] / tot * 100) if tot and pd.notna(m["twh"]) else None
    ts = series(df[df.year >= 1985], ["electricity_generation", "electricity_demand",
                                       *SOURCE_COLS.values(), "renewables_share_elec"])
    allc = _df()
    top = allc[(allc.year == year) & (allc.is_aggregate == 0)].nlargest(10, "electricity_generation")
    top = top[["country", "iso_code", "electricity_generation", "renewables_share_elec",
               "carbon_intensity_elec"]].to_dict("records")
    return py({"country": cur["country"], "year": year, "kpis": kpis, "mix": mix,
               "timeseries": ts, "top_producers": top})


def compare(isos: list[str], metric: str, start_year: int = 1985) -> dict:
    if metric not in METRICS:
        raise ValueError(f"Unknown metric '{metric}'")
    out = []
    for c in isos:
        df = resolve(c)
        df = df[df.year >= start_year]
        out.append({"country": df["country"].iloc[0], "years": df.year.tolist(),
                    "values": df[metric].tolist()})
    return py({"metric": metric, "label": METRICS[metric][0], "unit": METRICS[metric][1], "series": out})


def map_data(metric: str, year: int) -> dict:
    if metric not in METRICS:
        raise ValueError(f"Unknown metric '{metric}'")
    df = _df()
    d = df[(df.year == year) & (df.is_aggregate == 0)].dropna(subset=[metric])
    return py({"metric": metric, "label": METRICS[metric][0], "unit": METRICS[metric][1], "year": year,
               "data": [{"iso": r.iso_code, "country": r.country, "value": getattr(r, metric)}
                        for r in d.itertuples()]})


def _cagr(s: pd.Series, years: int = 5):
    s = s.dropna()
    if len(s) <= years:
        return None
    a, b = s.iloc[-years - 1], s.iloc[-1]
    return None if a <= 0 or b <= 0 else ((b / a) ** (1 / years) - 1) * 100


def renewables(country="World") -> dict:
    df = resolve(country)
    df = df[df.year >= 1985]
    cols = [*SOURCE_COLS.values(), "renewables_electricity", "fossil_electricity",
            "renewables_share_elec", "fossil_share_elec", "nuclear_share_elec",
            "solar_share_elec", "wind_share_elec", "hydro_share_elec", "electricity_generation"]
    y = latest_year(df)
    growth = {s: _cagr(df.set_index("year")[c]) for s, c in
              [("solar", "solar_electricity"), ("wind", "wind_electricity"), ("hydro", "hydro_electricity"),
               ("renewables", "renewables_electricity"), ("fossil", "fossil_electricity")]}
    return py({"country": df["country"].iloc[0], "latest_year": y, "series": series(df, cols),
               "cagr_5y_pct": growth})


def renewables_ranking(year: int | None = None, min_twh: float = 5.0, n: int = 15) -> dict:
    df = _df()
    df = df[df.is_aggregate == 0]
    year = year or int(df.dropna(subset=["renewables_share_elec"]).year.max())
    cur = df[(df.year == year) & (df.electricity_generation >= min_twh)].dropna(subset=["renewables_share_elec"])
    old = df[df.year == year - 10].set_index("country")["renewables_share_elec"]
    cur = cur.assign(change_10y=cur["country"].map(old))
    cur["change_10y"] = cur["renewables_share_elec"] - cur["change_10y"]
    cols = ["country", "iso_code", "electricity_generation", "renewables_share_elec", "change_10y"]
    return py({"year": year, "min_twh": min_twh,
              "top_share": cur.nlargest(n, "renewables_share_elec")[cols].to_dict("records"),
              "fastest_growth": cur.dropna(subset=["change_10y"]).nlargest(n, "change_10y")[cols].to_dict("records")})


def carbon(country="World") -> dict:
    df = resolve(country)
    df = df[df.year >= 1985].copy()
    df["emissions_mt"] = df["carbon_intensity_elec"] * df["electricity_generation"] / 1000  # g/kWh*TWh = kt -> /1000 = Mt
    ci = df.set_index("year")["carbon_intensity_elec"].dropna()
    summary = {}
    if len(ci):
        summary = {"latest_year": int(ci.index[-1]), "latest": ci.iloc[-1],
                   "peak": ci.max(), "peak_year": int(ci.idxmax()),
                   "change_since_2000_pct": _yoy(ci.iloc[-1], ci.get(2000))}
    return py({"country": df["country"].iloc[0], "summary": summary,
               "series": series(df, ["carbon_intensity_elec", "emissions_mt", "electricity_generation",
                                      *SOURCE_COLS.values()]),
               "lifecycle_reference": LIFECYCLE_REF,
               "note": "Carbon intensity is as reported by OWID/Ember (direct combustion emissions per kWh "
                       "generated); emissions_mt is derived as intensity x generation."})


def carbon_ranking(year: int | None = None, min_twh: float = 5.0, n: int = 15) -> dict:
    df = _df()
    df = df[df.is_aggregate == 0].dropna(subset=["carbon_intensity_elec"])
    year = year or int(df.year.max())
    cur = df[(df.year == year) & (df.electricity_generation >= min_twh)]
    cols = ["country", "iso_code", "carbon_intensity_elec", "electricity_generation"]
    return py({"year": year, "min_twh": min_twh,
               "cleanest": cur.nsmallest(n, "carbon_intensity_elec")[cols].to_dict("records"),
               "dirtiest": cur.nlargest(n, "carbon_intensity_elec")[cols].to_dict("records")})


# ---------------------------------------------------------------- anomalies
@lru_cache(maxsize=4)
def _global_yoy(metric: str) -> pd.DataFrame:
    df = _df()
    df = df[df.is_aggregate == 0]
    return df.pivot(index="year", columns="country", values=metric).pct_change(fill_method=None) * 100


def detect_anomalies(country="World", metric="electricity_demand", threshold=2.5, use_iforest=True) -> dict:
    """Detrended robust z-score on YoY change, cross-checked with Isolation Forest.

    residual = yoy - centred rolling median of yoy (removes slow growth regimes);
    z = residual / (1.4826 * MAD(residual)). Flag |z| >= threshold.
    """
    if metric not in ("electricity_demand", "electricity_generation"):
        raise ValueError("metric must be electricity_demand or electricity_generation")
    df = resolve(country)
    s = df.set_index("year")[metric].dropna()
    s = s[s.index >= 1985]
    if len(s) < 12:
        raise ValueError("Not enough history for anomaly detection (need >= 12 years)")
    yoy = s.pct_change(fill_method=None) * 100
    yoy = yoy.dropna()
    base = yoy.rolling(9, center=True, min_periods=5).median()
    res = yoy - base
    sigma = max(1.4826 * np.median(np.abs(res - np.median(res))), 0.5)
    z = res / sigma
    feats = np.c_[yoy.values, res.values]
    iso_flag = np.zeros(len(feats), dtype=bool)
    if use_iforest:   # skipped in the worldwide scan for speed; z-score is the primary detector
        iso_flag = IsolationForest(n_estimators=100, contamination=0.1, random_state=0).fit(feats).predict(feats) == -1
    gy = _global_yoy(metric)
    items = []
    for i, yr in enumerate(yoy.index):
        if abs(z.iloc[i]) < threshold:
            continue
        pct, direction = yoy.iloc[i], "spike" if yoy.iloc[i] > base.iloc[i] else "drop"
        ctx = []
        ctx.append(f"{metric.split('_')[1].capitalize()} {'rose' if pct > 0 else 'fell'} {abs(pct):.1f}% in {yr} "
                   f"({s.iloc[i]:,.1f} to {s.loc[yr]:,.1f} TWh) versus a local typical change of {base.iloc[i]:+.1f}%.")
        prev = df[df.year == yr - 1]
        cur = df[df.year == yr]
        if len(prev) and len(cur):
            deltas = {LABELS[k]: cur[c].iloc[0] - prev[c].iloc[0] for k, c in SOURCE_COLS.items()
                      if pd.notna(cur[c].iloc[0]) and pd.notna(prev[c].iloc[0])}
            top = sorted(deltas.items(), key=lambda kv: -abs(kv[1]))[:2]
            if top:
                ctx.append("Largest generation changes by source: " +
                           ", ".join(f"{k} {v:+,.1f} TWh" for k, v in top) + ".")
        if yr in gy.index:
            col = gy.loc[yr].dropna()
            if len(col) >= 30:
                share = float((col < 0).mean() if pct < 0 else (col > 0).mean()) * 100
                is_agg = bool(df["is_aggregate"].iloc[0])
                verdict = ("" if is_agg else
                           ", consistent with a broad-based movement across countries rather than a local event."
                           if share >= 70 else ", so this looks country-specific." if share <= 40
                           else ", a mixed picture across countries.")
                ctx.append(f"{share:.0f}% of {len(col)} countries reporting data also saw a "
                           f"{'decline' if pct < 0 else 'rise'} that year" + (verdict or "."))
        items.append({"year": int(yr), "value": float(s.loc[yr]), "yoy_pct": float(pct),
                      "expected_pct": float(base.iloc[i]), "z": float(z.iloc[i]), "kind": direction,
                      "severity": "strong" if abs(z.iloc[i]) >= 3.5 else "moderate",
                      "iso_forest_agrees": bool(iso_flag[i]), "explanation": " ".join(ctx)})
    return py({"country": df["country"].iloc[0], "metric": metric, "threshold": threshold,
               "method": "Detrended robust z-score on YoY change + Isolation Forest cross-check",
               "note": "Explanations are data-derived context (magnitude, source mix, cross-country breadth); "
                       "they do not assert external causes.",
               "series": {"years": s.index.tolist(), "values": s.tolist()},
               "anomalies": sorted(items, key=lambda a: -abs(a["z"]))})


@lru_cache(maxsize=16)
def global_anomalies(metric="electricity_demand", threshold=3.5, n=20, min_twh=5.0) -> dict:
    df = _df()
    names = df[(df.is_aggregate == 0) & (df.year == df[df[metric].notna()].year.max())
               & (df[metric] >= min_twh)]["country"].unique()
    rows = []
    for c in names:
        try:
            r = detect_anomalies(c, metric, threshold, use_iforest=False)
        except (ValueError, KeyError):
            continue
        rows += [{"country": c, "year": a["year"], "yoy_pct": a["yoy_pct"], "z": a["z"], "kind": a["kind"]}
                 for a in r["anomalies"]]
    rows.sort(key=lambda a: -abs(a["z"]))
    return py({"metric": metric, "threshold": threshold, "anomalies": rows[:n], "total": len(rows)})
