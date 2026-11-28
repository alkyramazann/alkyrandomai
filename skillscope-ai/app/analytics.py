from collections import Counter
import re, pandas as pd
from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import silhouette_score
from .nlp import extract_skills, CANON
def stats(s):
    s = s.dropna()
    if s.empty: return None
    q = s.quantile([.25, .5, .75])
    return dict(n=int(len(s)), mean=float(s.mean()), median=float(q[.5]), q1=float(q[.25]), q3=float(q[.75]), min=float(s.min()), max=float(s.max()))
def counts(df): return Counter(s for L in df.skills for s in L)
def top_skills(df, n=20): return [dict(skill=k, count=v, share=v / max(len(df), 1)) for k, v in counts(df).most_common(n)]
def dist(df, col, n=15):
    if col not in df or not df[col].notna().any(): return None
    return [dict(name=k, count=int(v)) for k, v in df[col].value_counts().head(n).items()]
def overview(df):
    d = df.dropna(subset=["date"]); tr = None
    if len(d): tr = [dict(month=k, count=int(v)) for k, v in d.groupby(d.date.dt.strftime("%Y-%m")).size().items()]
    return dict(total=len(df), with_salary=int(df.salary.notna().sum()), top_skills=top_skills(df), salary=stats(df.salary),
                roles=dist(df, "role"), industries=dist(df, "industry"), locations=dist(df, "location"), trend=tr)
def _has(df, skill): return df.skills.map(lambda L: skill in L)
def profile(df, skill):
    skill = CANON.get(skill.strip().lower(), skill.strip()); m = _has(df, skill); n = int(m.sum()); N = len(df)
    if n == 0: return dict(skill=skill, count=0, share=0, related=[], industries=None, salary_with=None, salary_without=None)
    c = counts(df); rel = []
    for k, co in counts(df[m]).items():
        if k != skill and co >= 2:
            rel.append(dict(skill=k, co_count=co, jaccard=co / (n + c[k] - co), lift=(co / N) / ((n / N) * (c[k] / N))))
    rel.sort(key=lambda r: -r["jaccard"])
    return dict(skill=skill, count=n, share=n / N, related=rel[:10], industries=dist(df[m], "industry", 8),
                salary_with=stats(df[m].salary), salary_without=stats(df[~m].salary))
def salary_explorer(df, title="", group="role", min_n=3):
    if group not in ("role", "experience", "location"): raise ValueError("group must be role, experience or location")
    sub = df[df.title.str.contains(title, case=False, regex=False) | df.role.str.contains(title, case=False, regex=False)] if title else df
    if group not in sub or not sub[group].notna().any(): return dict(groups=[], matched=len(sub), note=f"No '{group}' data in this dataset.")
    g = [dict(name=k, **st) for k, x in sub.groupby(group) if (st := stats(x.salary)) and st["n"] >= min_n]
    return dict(groups=sorted(g, key=lambda r: -r["n"])[:12], matched=len(sub), overall=stats(sub.salary))
def career(df, current, target, top=15):
    sub = df[df.role.str.lower() == target.strip().lower()]
    if sub.empty: raise LookupError(f"No postings for role '{target}'.")
    have = {CANON.get(s.strip().lower(), s.strip()) for s in current if s.strip()}; rows = []
    for r in top_skills(sub, top):
        m = _has(sub, r["skill"]); a, b = sub[m].salary.dropna(), sub[~m].salary.dropna()
        r["salary_uplift"] = float(a.median() - b.median()) if len(a) >= 5 and len(b) >= 5 else None
        r["have"] = r["skill"] in have; rows.append(r)
    tot = sum(r["share"] for r in rows)
    return dict(role=sub.role.iloc[0], postings=len(sub), coverage=sum(r["share"] for r in rows if r["have"]) / tot if tot else 0,
                matched=[r for r in rows if r["have"]], missing=[r for r in rows if not r["have"]])
_REQ = re.compile(r"must|required|requirements?|years?|degree|bachelor|master|proficien|experience|knowledge|ability", re.I)
def analyze(df, text):
    sk = extract_skills(text); N = len(df); c = counts(df)
    reqs = [l.strip(" -•*\t") for l in re.split(r"[\n.]", text) if _REQ.search(l) and 8 < len(l.strip()) < 220][:12]
    yrs = sorted({int(y) for y in re.findall(r"(\d+)\+?\s*(?:years|yrs)", text, re.I)})
    comp = [dict(skill=s, dataset_share=c[s] / N if N else 0) for s in sk]
    best = []
    for role, x in df.groupby("role"):
        rs = {k for k, _ in counts(x).most_common(15)}
        if rs and sk: best.append(dict(role=role, similarity=len(rs & set(sk)) / len(rs | set(sk))))
    return dict(skills=comp, requirements=reqs, years_mentioned=yrs, closest_roles=sorted(best, key=lambda r: -r["similarity"])[:3])
def clusters(df, k=5):
    if len(df) < 4: raise ValueError("Need at least 4 postings to cluster.")
    k = max(2, min(k, len(df) // 2)); v = TfidfVectorizer(stop_words="english", max_features=3000, min_df=2)
    X = v.fit_transform(df.description)
    if X.shape[1] < 2: raise ValueError("Descriptions are too short to cluster.")
    km = KMeans(k, n_init=10, random_state=42).fit(X); terms = v.get_feature_names_out()
    sil = float(silhouette_score(X, km.labels_)) if len(set(km.labels_)) > 1 else None
    out = [dict(cluster=i, size=int((km.labels_ == i).sum()), top_terms=[terms[j] for j in km.cluster_centers_[i].argsort()[::-1][:8]],
                top_roles=df[km.labels_ == i].role.value_counts().head(3).to_dict()) for i in range(k)]
    return dict(k=k, silhouette=sil, clusters=out)
