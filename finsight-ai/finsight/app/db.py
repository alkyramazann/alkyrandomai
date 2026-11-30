import os, sqlite3, pandas as pd
def conn():
    p = os.environ.get("FINSIGHT_DB", "data/finsight.db")
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    c = sqlite3.connect(p)
    c.execute("create table if not exists tx(id integer primary key autoincrement,date text,description text,amount real,category text,source text)")
    c.execute("create table if not exists budgets(category text primary key,limit_amt real)")
    return c
def save(df, source):
    d = df[["date", "description", "amount", "category"]].copy()
    d["date"] = d["date"].dt.strftime("%Y-%m-%d"); d["source"] = source
    with conn() as c:
        c.execute("delete from tx"); d.to_sql("tx", c, if_exists="append", index=False)
def load():
    with conn() as c: return pd.read_sql("select * from tx order by date", c, parse_dates=["date"])
def clear():
    with conn() as c: c.execute("delete from tx")
def get_budgets():
    with conn() as c: return dict(c.execute("select category,limit_amt from budgets").fetchall())
def set_budgets(b):
    with conn() as c:
        c.execute("delete from budgets"); c.executemany("insert into budgets values(?,?)", list(b.items()))
