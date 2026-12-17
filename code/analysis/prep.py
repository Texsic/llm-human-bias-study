"""Clean the Qualtrics export into item-level student data (long format)."""
import pandas as pd, numpy as np, os, sys
CODE_MAX = dict(A=10, B=7, C=8, D=4.5, E=10)
raw = sys.argv[1] if len(sys.argv) > 1 else "raw/" + os.listdir("raw")[0]
d = pd.read_csv(raw).iloc[2:].reset_index(drop=True)
d["sid"] = np.arange(1, len(d) + 1)
d = d[d.DistributionChannel != "preview"]
n_start = len(d)
d = d[d.consent == "I Agree"]; n_cons = len(d)
ok = "Both 8 years and 6 years"
d["practice_pass"] = (d.practice_1 == ok) | (d.practice_2 == ok)
reached = d.practice_1.notna(); n_prac = reached.sum()
for v in CODE_MAX: d[f"{v}_interval"] = pd.to_numeric(d[f"{v}_interval"], errors="coerce")
d["n_int"] = d[[f"{v}_interval" for v in CODE_MAX]].notna().sum(axis=1)
d["dur"] = pd.to_numeric(d["Duration (in seconds)"])
fail2 = reached & ~d.practice_pass & d.practice_2.notna()
short = d.dur < 180
keep = d.practice_pass & (d.dur >= 180) & (d.n_int >= 3)
print(f"starts {n_start}  consented {n_cons}  reached practice {n_prac}  answered>=1 vessel {(d.n_int>0).sum()}")
print(f"failed practice twice {fail2.sum()}  under 3 min (with answers) {(short & (d.n_int>0)).sum()}  usable {keep.sum()}")
u = d[keep]
rows = []
for _, r in u.iterrows():
    for v, cm in CODE_MAX.items():
        x = r[f"{v}_interval"]
        if pd.isna(x): continue
        x = round(x * 2) / 2
        conf = r[f"{v}_confidence"]; conf = int(str(conf)[0]) if isinstance(conf, str) else np.nan
        rows.append(dict(source="Students", respondent=f"S{r.sid}", vessel=v, code_max=cm, interval=x,
                         margin=1 - x / cm, at_limit=int(x == cm), exceeds=int(x > cm), confidence=conf,
                         reason=r[f"{v}_reason"], major=r.demo_major, risk_course=r.demo_risk_course,
                         finished=r.Finished))
L = pd.DataFrame(rows)
L.to_csv("out/students_long.csv", index=False)
print(L.groupby("vessel").margin.mean().round(2).to_dict(), "pooled", round(L.margin.mean(), 3), "n items", len(L))
