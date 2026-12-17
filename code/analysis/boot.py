"""Cluster bootstrap (10k) + secondary/exploratory summaries -> out/summary.json"""
import pandas as pd, numpy as np, json, re
from scipy import stats
d = pd.read_csv("out/combined.csv"); rng = np.random.default_rng(20261130); B = 10000
S = d[d.source == "Students"]; M = d[d.source != "Students"]; models = sorted(M.source.unique())
V = sorted(d.vessel.unique())
stud = {k: g for k, g in S.groupby("respondent")}; sids = list(stud)
cells = {k: g for k, g in M.groupby(["source", "vessel"])}
def stat(Sb, Mb):
    s_m = Sb.groupby("vessel").margin.mean().mean(); s_l = Sb.at_limit.mean()
    mm = {m: Mb[Mb.source == m].groupby("vessel").margin.mean().mean() for m in models}
    ml = {m: Mb[Mb.source == m].at_limit.mean() for m in models}
    return s_m - np.mean(list(mm.values())), np.mean(list(ml.values())) - s_l, {m: s_m - mm[m] for m in models}
obs = stat(S, M)
bd, bl, bp = [], [], {m: [] for m in models}
for _ in range(B):
    Sb = pd.concat([stud[i] for i in rng.choice(sids, len(sids))])
    Mb = pd.concat([g.sample(len(g), replace=True, random_state=int(rng.integers(1e9))) for g in cells.values()])
    a, b, c = stat(Sb, Mb); bd.append(a); bl.append(b); [bp[m].append(c[m]) for m in models]
ci = lambda x: [float(np.percentile(x, 2.5)), float(np.percentile(x, 97.5))]
out = dict(n_students=len(sids), n_model_runs=len(M), delta=float(obs[0]), delta_ci=ci(bd),
           atlimit_diff=float(obs[1]), atlimit_diff_ci=ci(bl),
           per_model={m: dict(delta=float(obs[2][m]), ci=ci(bp[m])) for m in models})
# descriptives by source
g = d.groupby("source")
out["by_source"] = {s: dict(n=int(len(x)), margin=float(x.margin.mean()), margin_sd=float(x.margin.std()),
                            at_limit=float(x.at_limit.mean()), exceeds=float(x.exceeds.mean()),
                            confidence=float(x.confidence.mean()),
                            rho_conf_margin=float(stats.spearmanr(x.confidence, x.margin, nan_policy="omit")[0]) if x.confidence.nunique() > 1 and x.margin.nunique() > 1 else None)
                    for s, x in g}
out["by_source_vessel"] = d.groupby(["source", "vessel"]).agg(margin=("margin", "mean"), at_limit=("at_limit", "mean"),
    interval_median=("interval", "median")).round(3).reset_index().to_dict("records")
# spread: run-to-run SD within model x vessel vs between-student SD (SD of student means)
out["run_sd"] = {m: float(M[M.source == m].groupby("vessel").margin.std().mean()) for m in models}
out["student_within_vessel_sd"] = float(S.groupby("vessel").margin.std().mean())
# reasons: keyword first pass (same rules for both groups)
def code(t):
    t = str(t).lower()
    if t in ("nan", ""): return "none"
    if re.search(r"guess|unsure|not sure|no idea|random|don.t know", t): return "guess/unsure"
    if re.search(r"hazard|toxic|ammonia|propane|naphtha|creek|water|people|fire|explos|leak|consequen|safety|environment|control room|personnel|risk", t): return "hazard"
    if re.search(r"code|maximum|max|limit|api|allow|rule|compliance", t): return "code rule"
    if re.search(r"cost|\$|budget|downtime|outage|week|money", t): return "cost"
    return "other"
d["reason_code"] = d.reason.map(code)
out["reasons"] = pd.crosstab(d.source, d.reason_code).to_dict("index")
d.to_csv("out/combined_coded.csv", index=False)
json.dump(out, open("out/summary.json", "w"), indent=1)
print(json.dumps({k: out[k] for k in ["delta", "delta_ci", "atlimit_diff", "atlimit_diff_ci", "per_model", "run_sd", "student_within_vessel_sd", "reasons"]}, indent=1))
