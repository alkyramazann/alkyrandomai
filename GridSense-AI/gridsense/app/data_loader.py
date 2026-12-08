"""Dataset acquisition and preprocessing.

Primary source: Our World in Data (OWID) energy dataset (CC BY 4.0), which compiles
Ember, Energy Institute and EIA data. If it cannot be downloaded, a clearly labelled
SYNTHETIC sample is generated so the app still works. Sample values are NOT real statistics.
"""
import urllib.request
import numpy as np
import pandas as pd
from .config import OWID_CSV, OWID_URL

SOURCE_COLS = {
    "coal": "coal_electricity", "gas": "gas_electricity", "oil": "oil_electricity",
    "nuclear": "nuclear_electricity", "hydro": "hydro_electricity",
    "wind": "wind_electricity", "solar": "solar_electricity",
    "bio_other": "bio_other_electricity",
}
KEEP = [
    "country", "year", "iso_code", "population", "gdp",
    "electricity_generation", "electricity_demand", "per_capita_electricity",
    "electricity_demand_per_capita", "carbon_intensity_elec", "net_elec_imports",
    "coal_electricity", "gas_electricity", "oil_electricity", "nuclear_electricity",
    "hydro_electricity", "wind_electricity", "solar_electricity",
    "biofuel_electricity", "other_renewable_exc_biofuel_electricity",
    "renewables_electricity", "fossil_electricity", "low_carbon_electricity",
    "renewables_share_elec", "fossil_share_elec", "low_carbon_share_elec",
    "nuclear_share_elec", "solar_share_elec", "wind_share_elec", "hydro_share_elec",
    "greenhouse_gas_emissions",
]


def download_owid(timeout: int = 90) -> bool:
    try:
        OWID_CSV.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(OWID_URL, timeout=timeout) as r:
            data = r.read()
        if len(data) < 1_000_000:
            return False
        OWID_CSV.write_bytes(data)
        return True
    except Exception:
        return False


def build_frame(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw[[c for c in KEEP if c in raw.columns]].copy()
    for c in KEEP:
        if c not in df.columns:
            df[c] = np.nan
    df["bio_other_electricity"] = df[
        ["biofuel_electricity", "other_renewable_exc_biofuel_electricity"]
    ].sum(axis=1, min_count=1)
    df["is_aggregate"] = df["iso_code"].isna().astype(int)  # World, continents, income groups
    return df.sort_values(["country", "year"]).reset_index(drop=True)


def make_sample() -> pd.DataFrame:
    """SYNTHETIC demo data (fixed seed). Not real statistics."""
    rng = np.random.default_rng(42)
    spec = {"Sampleland": ("SPL", 900, .025, .15), "Northia": ("NRT", 450, .012, .55),
            "Solaria": ("SOL", 300, .035, .35), "Hydrovia": ("HYD", 200, .02, .80),
            "Coalmark": ("CLM", 1500, .045, .05), "Windonia": ("WND", 120, .015, .45)}
    rows = []
    for name, (iso, base, g, ren0) in spec.items():
        gen = base
        for yr in range(1990, 2024):
            gen *= 1 + g + rng.normal(0, .01) - (0.08 if yr == 2020 else 0)
            ren = min(.95, ren0 + .012 * (yr - 1990)); fos = 1 - ren - .08
            rows.append(dict(country=name, year=yr, iso_code=iso, electricity_generation=gen,
                             electricity_demand=gen * .98, renewables_electricity=gen * ren,
                             fossil_electricity=gen * fos, nuclear_electricity=gen * .08,
                             coal_electricity=gen * fos * .6, gas_electricity=gen * fos * .4,
                             hydro_electricity=gen * ren * .6, wind_electricity=gen * ren * .25,
                             solar_electricity=gen * ren * .15, renewables_share_elec=ren * 100,
                             fossil_share_elec=fos * 100, carbon_intensity_elec=fos * 800,
                             population=gen * 1e5))
    w = pd.DataFrame(rows)
    world = w.groupby("year").sum(numeric_only=True).reset_index()
    world["country"], world["iso_code"] = "World", np.nan
    for s in ["renewables", "fossil"]:
        world[f"{s}_share_elec"] = world[f"{s}_electricity"] / world["electricity_generation"] * 100
    world["carbon_intensity_elec"] = world["fossil_share_elec"] * 8
    return pd.concat([w, world], ignore_index=True)


def load_energy() -> tuple[pd.DataFrame, bool]:
    """Return (processed dataframe, is_sample)."""
    if not OWID_CSV.exists():
        download_owid()
    if OWID_CSV.exists():
        return build_frame(pd.read_csv(OWID_CSV)), False
    return build_frame(make_sample()), True
