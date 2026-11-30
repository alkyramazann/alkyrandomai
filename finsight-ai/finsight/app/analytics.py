import numpy as np, pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import LinearRegression
RULES = {"Housing": ["rent", "mortgage"], "Groceries": ["grocer", "market", "aldi"], "Dining": ["restaurant", "cafe", "coffee", "pizza", "burger"],
         "Transport": ["uber", "taxi", "fuel", "gas ", "metro", "bus"], "Utilities": ["electric", "water", "internet", "utility", "phone"],
         "Entertainment": ["netflix", "spotify", "cinema", "game"], "Health": ["pharmacy", "clinic", "doctor", "gym"],
         "Shopping": ["amazon", "mall", "store", "clothes"], "Income": ["salary", "payroll", "freelance", "bonus"]}
def categorize(desc):
    d = str(desc).lower()
    for c, ks in RULES.items():
        if any(k in d for k in ks): return c
    return "Other"
def clean(raw):
    """Validate/clean an uploaded frame. Needs date, description, amount (optional: category, type). Returns (df, report)."""
    df = raw.copy(); df.columns = [str(c).strip().lower() for c in df.columns]
    miss = {"date", "description", "amount"} - set(df.columns)
    if miss: raise ValueError(f"Missing required columns: {sorted(miss)}. Expected: date, description, amount.")
    n = len(df)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["amount"] = pd.to_numeric(df["amount"].astype(str).str.replace(r"[,$€\s]", "", regex=True), errors="coerce")
    df = df.dropna(subset=["date", "amount"]); invalid = n - len(df)
    if "type" in df:
        exp = df["type"].astype(str).str.lower().str.startswith(("exp", "deb"))
        df["amount"] = np.where(exp, -df["amount"].abs(), df["amount"].abs())
    df["description"] = df["description"].fillna("").astype(str).str.strip()
    before = len(df); df = df.drop_duplicates(subset=["date", "description", "amount"]); dups = before - len(df)
    given = df["category"].astype(str).str.strip().replace({"nan": "", "None": ""}) if "category" in df else pd.Series("", index=df.index)
    df["category"] = [g.title() if g else categorize(d) for g, d in zip(given, df["description"])]
    df.loc[(df.amount > 0) & (df.category == "Other"), "category"] = "Income"
    if df.empty: raise ValueError("No valid rows after cleaning. Check date and amount formats.")
    return df[["date", "description", "amount", "category"]].sort_values("date").reset_index(drop=True), {"rows_in": n, "rows_kept": len(df), "invalid_dropped": invalid, "duplicates_dropped": dups}
def _monthly(df):
    m = df.assign(month=df.date.dt.to_period("M").astype(str)).groupby("month").amount
    return pd.DataFrame({"income": m.apply(lambda s: s[s > 0].sum()), "expenses": m.apply(lambda s: -s[s < 0].sum())}).reset_index()
def overview(df):
    inc = float(df[df.amount > 0].amount.sum()); exp = float(-df[df.amount < 0].amount.sum())
    return {"income": inc, "expenses": exp, "savings": inc - exp, "balance": float(df.amount.sum()), "savings_rate": (inc - exp) / inc if inc else 0,
            "monthly": _monthly(df).round(2).to_dict("records"), "start": str(df.date.min().date()), "end": str(df.date.max().date())}
def categories(df):
    e = df[df.amount < 0].assign(a=lambda x: -x.amount); g = e.groupby("category").a.agg(total="sum", count="count", avg="mean").reset_index()
    g["share"] = g.total / g.total.sum() if len(g) else 0
    wk = e.assign(wd=e.date.dt.dayofweek).groupby("wd").a.sum().reindex(range(7), fill_value=0)
    return {"categories": g.sort_values("total", ascending=False).round(2).to_dict("records"), "by_weekday": [round(float(v), 2) for v in wk]}
def anomalies(df):
    e = df[df.amount < 0].copy(); e["a"] = -e.amount
    if len(e) < 30: return []
    med = e.groupby("category").a.transform("median"); ratio = e.a / med
    X = np.c_[np.log1p(e.a), ratio]; m = IsolationForest(contamination=0.03, random_state=42).fit(X)
    e["score"] = -m.score_samples(X); e["ratio"] = ratio; e["med"] = med
    f = e[m.predict(X) == -1].sort_values("score", ascending=False)
    return [{"id": int(i), "date": str(r.date.date()), "description": r.description, "amount": round(r.a, 2), "category": r.category,
             "reason": f"{r.ratio:.1f}x the typical {r.category} expense ({r.med:.2f})"} for i, r in f.iterrows()]
def changes(df):
    e = df[df.amount < 0].assign(a=lambda x: -x.amount, m=lambda x: x.date.dt.to_period("M").astype(str))
    p = e.pivot_table(index="category", columns="m", values="a", aggfunc="sum", fill_value=0)
    if p.shape[1] < 3: return []
    last, prior = p.iloc[:, -1], p.iloc[:, :-1].mean(axis=1); out = []
    for c in p.index:
        if prior[c] > 0 and abs(last[c] - prior[c]) / prior[c] >= .3 and abs(last[c] - prior[c]) >= 25:
            ch = (last[c] - prior[c]) / prior[c]
            out.append({"category": c, "month": p.columns[-1], "change": round(ch, 3), "text": f"{c} spending in {p.columns[-1]} was {abs(ch):.0%} {'above' if ch > 0 else 'below'} its average of the previous {p.shape[1]-1} months ({last[c]:.0f} vs {prior[c]:.0f})."})
    return sorted(out, key=lambda x: -abs(x["change"]))
def forecast(df, horizon=3):
    s = _monthly(df).set_index("month").expenses
    if len(s) < 6: return {"available": False, "reason": f"Need at least 6 months of history; found {len(s)}."}
    y = s.values
    def lin(h, n): return LinearRegression().fit(np.arange(len(h)).reshape(-1, 1), h).predict(np.array([[len(h) + k] for k in range(n)]))
    def mean3(h, n): return np.repeat(h[-3:].mean(), n)
    models = {"3-month average": mean3, "linear trend": lin}; mae = {k: float(np.mean([abs(f(y[:t], 1)[0] - y[t]) for t in range(len(y) - 3, len(y))])) for k, f in models.items()}
    best = min(mae, key=mae.get); fc = models[best](y, horizon); idx = pd.period_range(pd.Period(s.index[-1]) + 1, periods=horizon, freq="M").astype(str)
    return {"available": True, "history": [{"month": k, "expenses": round(float(v), 2)} for k, v in s.items()], "model": best, "backtest_mae": {k: round(v, 2) for k, v in mae.items()},
            "forecast": [{"month": m, "expenses": round(float(v), 2), "low": round(max(0, float(v) - mae[best]), 2), "high": round(float(v) + mae[best], 2)} for m, v in zip(idx, fc)],
            "limitations": ["Based only on your own history; it cannot see future events (new rent, travel, one-off purchases).", f"Backtest covers just the last 3 months; typical error was {mae[best]:.0f} per month. The band shown is +/- that error, not a statistical guarantee.", "The latest month may be partial, which lowers recent totals."]}
def health(df):
    o = overview(df); mon = _monthly(df).expenses.values; ex = df[df.amount < 0]; na = len(anomalies(df)); share = na / len(ex) if len(ex) else 0
    cv = float(mon.std() / mon.mean()) if len(mon) > 1 and mon.mean() else 0
    comps = [{"name": "Savings rate", "max": 40, "score": round(40 * min(max(o["savings_rate"], 0) / .2, 1), 1), "detail": f"Savings rate is {o['savings_rate']:.1%}; full points at 20% or more."},
             {"name": "Spending stability", "max": 30, "score": round(30 * max(0, 1 - cv / .5), 1), "detail": f"Monthly expenses vary by {cv:.1%} (coefficient of variation); full points at 0%, none at 50%+."},
             {"name": "Unusual spending", "max": 30, "score": round(30 * max(0, 1 - share / .1), 1), "detail": f"{na} unusual expenses ({share:.1%} of expense transactions); full points at 0%, none at 10%+."}]
    return {"score": round(sum(c["score"] for c in comps)), "components": comps, "disclaimer": "Educational estimate from a simple, transparent formula. It is not professional financial advice."}
def budget_status(df, budgets):
    last = df.date.max().to_period("M"); e = df[(df.amount < 0) & (df.date.dt.to_period("M") == last)]
    sp = (-e.groupby("category").amount.sum()).to_dict()
    return {"month": str(last), "rows": [{"category": c, "limit": l, "spent": round(sp.get(c, 0), 2), "remaining": round(l - sp.get(c, 0), 2)} for c, l in sorted(budgets.items())]}
