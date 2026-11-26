"""Download real Seattle weather data, train the model, write model.json + frontend/index.html."""
import json, urllib.request, pathlib
import numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score, roc_auc_score, brier_score_loss
R = pathlib.Path(__file__).resolve().parents[1]
URL = "https://raw.githubusercontent.com/vega/vega-datasets/main/data/seattle-weather.csv"
csv = R/"data/seattle-weather.csv"
if not csv.exists(): urllib.request.urlretrieve(URL, csv)
df = pd.read_csv(csv, parse_dates=["date"])
df["rain_today"] = (df.precipitation > 0).astype(int)
df["target"] = (df.weather.shift(-1) == "rain").astype(float)
df.loc[df.index[-1], "target"] = np.nan
doy = df.date.dt.dayofyear
df["s"], df["c"] = np.sin(2*np.pi*doy/365.25), np.cos(2*np.pi*doy/365.25)
df["trange"] = df.temp_max - df.temp_min
F = ["precipitation","temp_max","trange","wind","rain_today","s","c"]
d = df.dropna(subset=["target"])
tr, te = d[d.date < "2015-01-01"], d[d.date >= "2015-01-01"]
sc = StandardScaler().fit(tr[F]); m = LogisticRegression(max_iter=1000).fit(sc.transform(tr[F]), tr.target)
p = m.predict_proba(sc.transform(te[F]))[:,1]; y = te.target.values
base = float(max(y.mean(), 1-y.mean()))
persist = float(((te.precipitation > 0).astype(int) == y).mean())
mo = d.assign(month=d.date.dt.month).groupby("month").agg(
    rain_share=("target","mean"), avg_precip=("precipitation","mean"), avg_tmax=("temp_max","mean")).round(3)
out = dict(features=F, mean=sc.mean_.tolist(), scale=sc.scale_.tolist(), coef=m.coef_[0].tolist(),
  intercept=float(m.intercept_[0]), n_train=len(tr), n_test=len(te),
  acc=float(accuracy_score(y, p>.5)), auc=float(roc_auc_score(y, p)), brier=float(brier_score_loss(y, p)),
  base=base, persist=persist, span=[str(df.date.min().date()), str(df.date.max().date())],
  after_rain=float(d[d.rain_today==1].target.mean()), after_dry=float(d[d.rain_today==0].target.mean()),
  monthly=[dict(month=int(i), **r) for i, r in mo.iterrows()])
json.dump(out, open(R/"frontend/model.json","w"), indent=1)
html = (R/"frontend/template.html").read_text().replace("__DATA__", json.dumps(out))
(R/"frontend/index.html").write_text(html)
print({k: round(v,3) for k,v in out.items() if isinstance(v,float)}, out["n_train"], out["n_test"])
