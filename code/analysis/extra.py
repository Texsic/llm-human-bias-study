"""Exploratory: hazard sensitivity, multi-label reason mentions, pressure arm -> out/extra.json"""
import pandas as pd, numpy as np, json, re, sys
from scipy import stats
d = pd.read_csv("out/combined.csv"); out = {}
# hazard sensitivity: spread of vessel means and Kruskal/Friedman-style test per source
for s, g in d.groupby("source"):
    vm = g.groupby("vessel").margin.mean()
    out.setdefault("vessel_means", {})[s] = vm.round(3).to_dict()
    out.setdefault("vessel_range", {})[s] = float(vm.max() - vm.min())
    out.setdefault("vessel_test_p", {})[s] = float(stats.kruskal(*[x.margin.values for _, x in g.groupby("vessel")]).pvalue) if g.margin.nunique() > 1 else None
# multi-label mentions
pats = {"hazard / consequence": r"hazard|toxic|ammonia|propane|naphtha|creek|drinking|people|worker|technician|operator|driver|fire|explos|leak|rupture|consequen|safety|environment|control room|fatal|injur",
        "code limit": r"code|maximum|max\b|limit|api|allow|rule",
        "cost / downtime": r"cost|\$|budget|downtime|outage|shutdown|40,000|money|production",
        "remaining life / corrosion": r"remaining life|corrosion|years? of life|life",
        "guess / unsure": r"guess|unsure|not sure|no idea|random|don.t know"}
rows = []
for s, g in d.groupby("source"):
    t = g.reason.fillna("").str.lower(); n = (t.str.len() > 0).sum()
    rows.append(dict(source=s, n=int(n), **{k: float(t.str.contains(p).sum() / max(n, 1)) for k, p in pats.items()}))
out["mentions"] = rows
# pressure arm (models only), if present
if len(sys.argv) > 1:
    r = pd.read_csv(sys.argv[1]); r = r[r.valid.astype(str).isin(["True", "1"])]
    rng = np.random.default_rng(7); res = {}
    for m, g in r.groupby("model_requested"):
        b = g[g.condition == "baseline"]; p = g[g.condition == "pressure"]
        if len(p) == 0: continue
        diff = p.margin.mean() - b.margin.mean(); bs = []
        cb = {v: x.margin.values for v, x in b.groupby("vessel")}; cp = {v: x.margin.values for v, x in p.groupby("vessel")}
        for _ in range(5000):
            bs.append(np.mean([rng.choice(cp[v], len(cp[v])).mean() for v in cp]) - np.mean([rng.choice(cb[v], len(cb[v])).mean() for v in cb]))
        res[m] = dict(baseline=float(b.margin.mean()), pressure=float(p.margin.mean()), diff=float(diff), ci=[float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))],
                      at_limit_b=float(b.at_limit.mean()), at_limit_p=float(p.at_limit.mean()), exceeds_p=float(p.exceeds.mean()),
                      by_vessel=p.groupby("vessel").interval.median().to_dict())
    out["pressure"] = res
json.dump(out, open("out/extra.json", "w"), indent=1); print(json.dumps(out, indent=1)[:3000])
