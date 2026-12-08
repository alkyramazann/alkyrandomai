"""CSV upload: validation, cleaning, filtering, export. Data stored in SQLite."""
import io
import json
import re
import uuid
import numpy as np
import pandas as pd
from . import config
from .analytics import py
from .db import connect

OPS = {"eq", "ne", "gt", "gte", "lt", "lte", "contains", "in"}


class UploadError(ValueError):
    pass


def _decode(raw: bytes) -> str:
    for enc in ("utf-8-sig", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    raise UploadError("Could not decode file; save it as UTF-8 CSV.")


def clean(raw: bytes, filename: str) -> tuple[pd.DataFrame, dict]:
    if not filename.lower().endswith((".csv", ".txt", ".tsv")):
        raise UploadError("Only .csv files are accepted.")
    if len(raw) == 0:
        raise UploadError("The file is empty.")
    if len(raw) > config.MAX_UPLOAD_BYTES:
        raise UploadError(f"File exceeds {config.MAX_UPLOAD_BYTES // 1024 // 1024} MB limit.")
    text = _decode(raw)
    try:
        df = pd.read_csv(io.StringIO(text), sep=None, engine="python")
    except Exception as e:
        raise UploadError(f"Could not parse CSV: {str(e)[:120]}")
    if df.shape[1] < 1 or df.shape[0] < 1:
        raise UploadError("No data rows found.")
    if len(df) > config.MAX_UPLOAD_ROWS:
        raise UploadError(f"Too many rows (max {config.MAX_UPLOAD_ROWS:,}).")
    rep = {"original_rows": len(df), "original_cols": df.shape[1], "actions": [], "warnings": []}
    cols, seen = [], {}
    for c in df.columns:                         # normalise + de-duplicate names
        n = re.sub(r"\s+", " ", str(c)).strip() or "column"
        seen[n] = seen.get(n, 0) + 1
        cols.append(n if seen[n] == 1 else f"{n}_{seen[n]}")
    if cols != [str(c) for c in df.columns]:
        rep["actions"].append("Normalised column names (trimmed, de-duplicated).")
    df.columns = cols
    n0 = len(df)
    df = df.dropna(how="all").dropna(axis=1, how="all")
    if len(df) < n0 or df.shape[1] < rep["original_cols"]:
        rep["actions"].append(f"Dropped {n0 - len(df)} empty rows and {rep['original_cols'] - df.shape[1]} empty columns.")
    n0 = len(df)
    df = df.drop_duplicates()
    if len(df) < n0:
        rep["actions"].append(f"Removed {n0 - len(df)} duplicate rows.")
    for c in df.columns:
        if df[c].dtype == object or str(df[c].dtype).startswith("str"):
            s = df[c].astype("string").str.strip()
            num = pd.to_numeric(s.str.replace(",", "", regex=False), errors="coerce")
            nn = s.notna().sum()
            if nn and num.notna().sum() / nn >= 0.9:
                df[c] = num
                rep["actions"].append(f"Converted '{c}' to numeric.")
                continue
            if nn and re.search(r"date|time|year|month|period", c, re.I):
                dt = pd.to_datetime(s, errors="coerce")
                if dt.notna().sum() / nn >= 0.9:
                    df[c] = dt
                    rep["actions"].append(f"Parsed '{c}' as dates.")
                    continue
            df[c] = s
    if len(df) == 0:
        raise UploadError("No usable rows after cleaning.")
    miss = df.isna().mean()
    for c in miss[miss > 0.3].index:
        rep["warnings"].append(f"'{c}' is {miss[c]*100:.0f}% missing.")
    if len(df) < 10:
        rep["warnings"].append("Very few rows; charts and statistics may not be meaningful.")
    rep["rows"], rep["cols"] = len(df), df.shape[1]
    return df.reset_index(drop=True), rep


def save(df: pd.DataFrame, filename: str, report: dict) -> str:
    uid = uuid.uuid4().hex[:12]
    with connect() as conn:
        df.to_sql(f"up_{uid}", conn, index=False)
        conn.execute("INSERT INTO uploads(id,filename,rows,cols,report) VALUES (?,?,?,?,?)",
                     (uid, filename, len(df), df.shape[1], json.dumps(report)))
    return uid


def load(uid: str) -> pd.DataFrame:
    if not re.fullmatch(r"[0-9a-f]{12}", uid):
        raise KeyError(uid)
    with connect() as conn:
        if not conn.execute("SELECT 1 FROM uploads WHERE id=?", (uid,)).fetchone():
            raise KeyError(uid)
        df = pd.read_sql(f'SELECT * FROM "up_{uid}"', conn)
    for c in df.columns:                       # restore datetimes
        if df[c].dtype == object and re.search(r"date|time|period", c, re.I):
            dt = pd.to_datetime(df[c], errors="coerce")
            if dt.notna().mean() > 0.9:
                df[c] = dt
    return df


def summary(df: pd.DataFrame) -> dict:
    cols = []
    for c in df.columns:
        s = df[c]
        info = {"name": c, "missing": int(s.isna().sum()), "unique": int(s.nunique())}
        if pd.api.types.is_numeric_dtype(s):
            info.update(kind="numeric", min=s.min(), max=s.max(), mean=s.mean(), median=s.median(), std=s.std())
        elif pd.api.types.is_datetime64_any_dtype(s):
            info.update(kind="date", min=str(s.min().date()) if s.notna().any() else None,
                        max=str(s.max().date()) if s.notna().any() else None)
        else:
            info.update(kind="text", top=s.value_counts().head(5).to_dict())
        cols.append(info)
    num = df.select_dtypes("number")
    corr = num.iloc[:, :12].corr().round(3) if num.shape[1] >= 2 else None
    return py({"columns": cols, "correlation": None if corr is None else
               {"columns": corr.columns.tolist(), "matrix": corr.values.tolist()}})


def apply_filters(df: pd.DataFrame, filters: list[dict]) -> pd.DataFrame:
    for f in filters:
        c, op, v = f.get("col"), f.get("op"), f.get("value")
        if c not in df.columns:
            raise UploadError(f"Unknown column '{c}'.")
        if op not in OPS:
            raise UploadError(f"Unknown operator '{op}'.")
        s = df[c]
        try:
            if pd.api.types.is_numeric_dtype(s) and op != "contains":
                v = [float(x) for x in v] if op == "in" else float(v)
            elif pd.api.types.is_datetime64_any_dtype(s):
                v = [pd.Timestamp(x) for x in v] if op == "in" else pd.Timestamp(v)
        except (TypeError, ValueError):
            raise UploadError(f"Value '{v}' is not valid for column '{c}'.")
        m = {"eq": lambda: s == v, "ne": lambda: s != v, "gt": lambda: s > v, "gte": lambda: s >= v,
             "lt": lambda: s < v, "lte": lambda: s <= v,
             "contains": lambda: s.astype("string").str.contains(str(v), case=False, na=False, regex=False),
             "in": lambda: s.isin(v)}[op]()
        df = df[m.fillna(False)]
    return df


def rows_json(df: pd.DataFrame, limit: int = 2000) -> list[dict]:
    d = df.head(limit).copy()
    for c in d.columns:
        if pd.api.types.is_datetime64_any_dtype(d[c]):
            d[c] = d[c].dt.strftime("%Y-%m-%d")
    return py(d.replace({np.nan: None}).to_dict("records"))
