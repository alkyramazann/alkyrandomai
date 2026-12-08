"""Annual electricity demand forecasting: 6 models, holdout backtest, MAE/RMSE/MAPE.

All models are deterministic (fixed seeds). Backtest = hold out the last `h` years, fit on the rest,
forecast `h` steps ahead (multi-step, recursive for ML models), compare with actuals.
Prediction band is indicative only: scaled from the best model's backtest RMSE.
"""
import hashlib
import numpy as np
from sklearn.linear_model import Ridge
from xgboost import XGBRegressor
from . import db
from .analytics import resolve, py

TARGETS = {"electricity_demand": "Electricity demand", "electricity_generation": "Electricity generation"}
MODEL_LABELS = {"naive": "Naive (last value)", "drift": "Drift (10y avg change)",
                "linear": "Linear trend (15y)", "holt": "Damped Holt",
                "ridge": "Ridge on lagged growth", "xgboost": "XGBoost on lagged growth"}
MIN_POINTS = 15


# ----------------------------------------------------------------- metrics
def mae(a, f): return float(np.mean(np.abs(a - f)))
def rmse(a, f): return float(np.sqrt(np.mean((a - f) ** 2)))
def mape(a, f):
    m = a != 0
    return float(np.mean(np.abs((a[m] - f[m]) / a[m])) * 100) if m.any() else float("nan")


# ----------------------------------------------------------------- models (y: levels, h: steps)
def m_naive(y, h): return np.repeat(y[-1], h)


def m_drift(y, h):
    k = min(10, len(y) - 1)
    return y[-1] + (y[-1] - y[-1 - k]) / k * np.arange(1, h + 1)


def m_linear(y, h):
    k = min(15, len(y)); x = np.arange(k)
    b, a = np.polyfit(x, y[-k:], 1)
    return a + b * np.arange(k, k + h)


def _holt_fit(y, a, b, phi):
    l, t, sse = y[0], y[1] - y[0], 0.0
    for v in y[1:]:
        p = l + phi * t; sse += (v - p) ** 2
        ln = a * v + (1 - a) * p; t = b * (ln - l) + (1 - b) * phi * t; l = ln
    return sse, l, t


def m_holt(y, h):
    best = min(((_holt_fit(y, a, b, p), p) for a in (.2, .4, .6, .8) for b in (.05, .15, .3)
                for p in (.8, .9, .98)), key=lambda r: r[0][0])
    (_, l, t), phi = best
    return l + np.array([sum(phi ** i for i in range(1, k + 1)) for k in range(1, h + 1)]) * t


def _feat(d):
    return [d[-1], d[-2], d[-3], float(np.mean(d[-5:]))]


def _lag_model(make):
    def run(y, h):
        if np.any(y <= 0):
            return m_drift(y, h)
        d = list(np.diff(np.log(y)))
        X = np.array([_feat(d[:i]) for i in range(3, len(d))]); t = np.array(d[3:])
        mdl = make().fit(X, t)
        hist, out, last = list(d), [], y[-1]
        for _ in range(h):
            g = float(np.clip(mdl.predict(np.array([_feat(hist)]))[0], -0.15, 0.15))
            hist.append(g); last *= np.exp(g); out.append(last)
        return np.array(out)
    return run


m_ridge = _lag_model(lambda: Ridge(alpha=0.5))
m_xgb = _lag_model(lambda: XGBRegressor(n_estimators=150, max_depth=2, learning_rate=0.05, subsample=0.8,
                                        random_state=0, n_jobs=1, verbosity=0))
MODELS = {"naive": m_naive, "drift": m_drift, "linear": m_linear, "holt": m_holt,
          "ridge": m_ridge, "xgboost": m_xgb}


# ----------------------------------------------------------------- pipeline
def get_series(country: str, target: str):
    if target not in TARGETS:
        raise ValueError(f"target must be one of {list(TARGETS)}")
    df = resolve(country)
    s = df.set_index("year")[target].dropna()
    s = s[s.index >= 1985]
    if len(s) == 0:
        raise ValueError("No data for this country/target")
    yrs = s.index.values
    gaps = np.where(np.diff(yrs) != 1)[0]
    if len(gaps):                       # keep the latest contiguous run
        s = s.iloc[gaps[-1] + 1:]
    if len(s) < MIN_POINTS:
        raise ValueError(f"Need at least {MIN_POINTS} consecutive years; found {len(s)}")
    return df["country"].iloc[0], s


def run_forecast(country: str, target: str = "electricity_demand", horizon: int = 10) -> dict:
    if not 1 <= horizon <= 25:
        raise ValueError("horizon must be between 1 and 25")
    name, s = get_series(country, target)
    key = hashlib.md5(f"{name}|{target}|{horizon}|{s.index[-1]}|{len(s)}".encode()).hexdigest()
    cached = db.cache_get(key)
    if cached:
        cached["cached"] = True
        return cached
    y, yrs = s.values.astype(float), s.index.values
    n = len(y); h = 5 if n >= 20 else 3
    train, test = y[:-h], y[-h:]
    bt, metrics = {}, []
    for k, fn in MODELS.items():
        try:
            f = np.asarray(fn(train, h), dtype=float)
        except Exception:
            continue
        bt[k] = f
        metrics.append({"model": k, "label": MODEL_LABELS[k], "mae": mae(test, f),
                        "rmse": rmse(test, f), "mape": mape(test, f)})
    metrics.sort(key=lambda m: m["rmse"])
    best = metrics[0]["model"]
    future_years = list(range(int(yrs[-1]) + 1, int(yrs[-1]) + horizon + 1))
    fut = {k: np.asarray(MODELS[k](y, horizon), dtype=float) for k in bt}
    sig = metrics[0]["rmse"]
    width = 1.28 * sig * np.sqrt(np.arange(1, horizon + 1) / h)
    out = {"country": name, "target": target, "label": TARGETS[target], "unit": "TWh",
           "history": {"years": yrs.tolist(), "values": y.tolist()},
           "backtest": {"holdout_years": yrs[-h:].tolist(), "actual": test.tolist(),
                        "predictions": {k: v.tolist() for k, v in bt.items()}, "train_end": int(yrs[-h - 1])},
           "metrics": metrics, "best_model": best, "best_label": MODEL_LABELS[best],
           "forecast": {"years": future_years, "models": {k: v.tolist() for k, v in fut.items()},
                        "best": fut[best].tolist(), "lower": (fut[best] - width).tolist(),
                        "upper": (fut[best] + width).tolist()},
           "method_notes": [
               f"Holdout backtest: trained through {int(yrs[-h-1])}, forecast {h} years, compared with actuals.",
               "Best model chosen by lowest RMSE on the holdout; final forecasts refit on all history.",
               "Band is an indicative 80% range scaled from backtest RMSE, not a calibrated interval.",
               "Annual data; small samples (<=40 points) mean metrics are noisy and structural shocks are not modelled."],
           "cached": False}
    out = py(out)
    db.cache_set(key, out)
    return out


def forecast_csv(res: dict) -> str:
    f = res["forecast"]
    lines = ["year,type,best_model,forecast_twh,lower_twh,upper_twh"]
    lines += [f"{y},history,,{v},," for y, v in zip(res["history"]["years"], res["history"]["values"])]
    lines += [f"{y},forecast,{res['best_model']},{v:.3f},{lo:.3f},{hi:.3f}"
              for y, v, lo, hi in zip(f["years"], f["best"], f["lower"], f["upper"])]
    return "\n".join(lines) + "\n"
