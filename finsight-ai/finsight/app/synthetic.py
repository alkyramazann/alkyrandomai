"""Synthetic DEMO transactions. Not real data; stored with source='synthetic demo'."""
import numpy as np, pandas as pd
def generate(months=12, seed=42):
    r = np.random.default_rng(seed); rows = []
    end = pd.Timestamp.today().normalize().replace(day=1)
    for i in range(months, 0, -1):
        s = end - pd.DateOffset(months=i)
        rows += [(s, "Payroll - Demo Employer", 4200 + r.normal(0, 50)), (s + pd.Timedelta(days=1), "Rent - Demo Landlord", -1300),
                 (s + pd.Timedelta(days=4), "Electric bill", -(90 + r.normal(0, 12))), (s + pd.Timedelta(days=5), "Internet provider", -45),
                 (s + pd.Timedelta(days=6), "Netflix subscription", -15), (s + pd.Timedelta(days=7), "City gym", -30)]
        for d in range(28):
            day = s + pd.Timedelta(days=d)
            for name, p, mu, sd in [("Supermarket", .35, 55, 15), ("Cafe Coffee", .3, 6, 2), ("Restaurant dinner", .12, 38, 10), ("Uber ride", .25, 13, 4)]:
                if r.random() < p: rows.append((day, name, -abs(r.normal(mu, sd)) - 1))
        for _ in range(2): rows.append((s + pd.Timedelta(days=int(r.integers(8, 27))), "Amazon order", -abs(r.normal(70, 25)) - 5))
    for m, name, amt in [(4, "Electronics Store", -1450), (8, "Pharmacy - emergency", -620), (10, "Amazon order", -980)]:
        rows.append((end - pd.DateOffset(months=m) + pd.Timedelta(days=15), name, amt))
    df = pd.DataFrame(rows, columns=["date", "description", "amount"]); df["amount"] = df["amount"].round(2)
    return df
