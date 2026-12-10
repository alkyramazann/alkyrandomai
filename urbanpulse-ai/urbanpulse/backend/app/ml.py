"""Reproducible daily forecasting: lag features + GradientBoosting, chronological holdout."""
import numpy as np, pandas as pd
from sklearn.ensemble import GradientBoostingRegressor
MIN_POINTS = 60
LIMITS = ["Chronological 80/20 holdout on a single series; no cross-validation.",
          "Recursive multi-step forecasts accumulate error with horizon.",
          "No weather, events or calendar effects are modelled.",
          "Skill is reported against a seasonal-naive (t-7) baseline; if it does not beat it, do not rely on the model."]
def _row(h):
    return [h.iloc[-1], h.iloc[-2], h.iloc[-7], h.iloc[-7:].mean()]
COLS = ["l1", "l2", "l7", "r7", "dow"]
def forecast(s: pd.Series, horizon: int = 14) -> dict:
    s = s.sort_index().asfreq("D").interpolate(limit=3).dropna()
    if len(s) < MIN_POINTS:
        raise ValueError(f"Need at least {MIN_POINTS} consecutive daily points, found {len(s)}.")
    df = pd.DataFrame({"y": s})
    df["l1"], df["l2"], df["l7"] = s.shift(1), s.shift(2), s.shift(7)
    df["r7"] = s.shift(1).rolling(7).mean(); df["dow"] = df.index.dayofweek
    df = df.dropna(); cut = int(len(df) * .8); tr, te = df.iloc[:cut], df.iloc[cut:]
    mk = lambda: GradientBoostingRegressor(random_state=42, n_estimators=200, max_depth=3, learning_rate=.05)
    m = mk().fit(tr[COLS], tr.y); p = m.predict(te[COLS])
    mae = float(np.mean(np.abs(te.y - p))); rmse = float(np.sqrt(np.mean((te.y - p) ** 2)))
    naive = float(np.mean(np.abs(te.y - te.l7)))
    m = mk().fit(df[COLS], df.y); hist = s.copy(); out = []
    for _ in range(horizon):
        d = hist.index[-1] + pd.Timedelta(days=1)
        x = pd.DataFrame([_row(hist) + [d.dayofweek]], columns=COLS)
        hist.loc[d] = float(m.predict(x)[0]); out.append({"date": d.strftime("%Y-%m-%d"), "value": hist.loc[d]})
    return {"history": [{"date": i.strftime("%Y-%m-%d"), "value": float(v)} for i, v in s.items()],
            "test": [{"date": i.strftime("%Y-%m-%d"), "value": float(v)} for i, v in zip(te.index, p)],
            "forecast": out, "metrics": {"mae": mae, "rmse": rmse, "naive_mae": naive, "n_train": len(tr), "n_test": len(te)},
            "limitations": LIMITS}
