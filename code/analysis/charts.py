import pandas as pd, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
d = pd.read_csv("out/combined.csv")
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 15, "axes.spines.top": False, "axes.spines.right": False})
BG = "#F6F4EF"; INK = "#16233A"
order = ["Students"] + sorted(s for s in d.source.unique() if s != "Students")
COL = {"Students": "#A8481A"}; pal = ["#2B5C9E", "#5B8BC9", "#16233A"]
for s, c in zip(order[1:], pal): COL[s] = c
V = ["A", "B", "C", "D", "E"]; VL = {"A": "A  Air, shop", "B": "B  Water, remote", "C": "C  Ammonia", "D": "D  Naphtha, creek", "E": "E  Propane rack"}
def boot_ci(x, B=4000, rng=np.random.default_rng(0)):
    x = np.asarray(x); m = [rng.choice(x, len(x)).mean() for _ in range(B)]; return np.percentile(m, [2.5, 97.5])
# chart 1: mean margin by vessel and source
fig, ax = plt.subplots(figsize=(15.1, 6.4), facecolor=BG); ax.set_facecolor(BG)
w = 0.18
for i, s in enumerate(order):
    for j, v in enumerate(V):
        x = d[(d.source == s) & (d.vessel == v)].margin
        if len(x) == 0: continue
        lo, hi = boot_ci(x); y = j + (i - 1.5) * w
        ax.plot([lo, hi], [y, y], color=COL[s], lw=3, alpha=.8); ax.plot(x.mean(), y, "o", ms=11, color=COL[s], label=s if j == 0 else None)
ax.axvline(0, color=INK, lw=1.5, ls="--"); ax.text(0.006, 4.45, "code limit", color=INK, fontsize=14)
ax.set_yticks(range(5)); ax.set_yticklabels([VL[v] for v in V]); ax.invert_yaxis()
ax.set_xlabel("Safety margin (1 − interval ÷ code limit); higher = more cautious")
ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=4, frameon=False, fontsize=16); ax.text(0.005, 4.6, "", color=INK); fig.tight_layout(); fig.savefig("out/chart_margin.png", dpi=110, facecolor=BG)
# chart 2: share at limit and mean margin per source
g = d.groupby("source").agg(m=("margin", "mean"), al=("at_limit", "mean"), ex=("exceeds", "mean")).reindex(order)
fig, axs = plt.subplots(1, 2, figsize=(15.1, 5.6), facecolor=BG)
for ax, col, ttl in [(axs[0], "m", "Mean safety margin"), (axs[1], "al", "Share of answers exactly at the limit")]:
    ax.set_facecolor(BG); vals = g[col].values
    bars = ax.barh(range(len(order)), vals, color=[COL[s] for s in order]); ax.set_yticks(range(len(order))); ax.set_yticklabels(order); ax.invert_yaxis()
    for k, v in enumerate(vals): ax.text(v + 0.01, k, f"{v:.0%}" if col == "al" else f"{v:.2f}", va="center", fontsize=15, color=INK)
    ax.set_title(ttl, fontsize=17, color=INK, loc="left"); ax.set_xlim(0, max(vals.max() * 1.25, 0.1))
fig.tight_layout(); fig.savefig("out/chart_bars.png", dpi=110, facecolor=BG)
# chart 3: every answer (strip) per source
fig, ax = plt.subplots(figsize=(15.1, 5.8), facecolor=BG); ax.set_facecolor(BG); rng = np.random.default_rng(3)
for i, s in enumerate(order):
    x = d[d.source == s].margin; ax.scatter(x, i + rng.uniform(-.25, .25, len(x)), s=40, alpha=.55, color=COL[s])
    ax.plot([x.mean()] * 2, [i - .35, i + .35], color=INK, lw=3)
ax.axvline(0, color=INK, lw=1.5, ls="--"); ax.set_yticks(range(len(order))); ax.set_yticklabels(order); ax.invert_yaxis()
ax.set_xlabel("Safety margin of each answer (dark bar = mean)"); fig.tight_layout(); fig.savefig("out/chart_strip.png", dpi=110, facecolor=BG)
print("charts ok")
