"""Print tokens, truncation and estimated cost per model from a run log (no keys needed)."""
import json, sys
from pathlib import Path
PRICE = {"gpt-6.2-astra": (10, 50), "claude-fable-5-2": (8, 40), "gemini-4-carbon": (4, 20)}  # USD per 1M tokens (in, out), checked 2026-11-30
log = Path(sys.argv[1]); target = int(sys.argv[2]) if len(sys.argv) > 2 else 50
rows = [json.loads(l) for l in open(log) if l.strip()]
tot = 0
for m in PRICE:
    r = [x for x in rows if x["model_requested"] == m]
    if not r: continue
    pi, po = PRICE[m]
    c = sum((x["input_tokens"] or 0) * pi + (x["output_tokens"] or 0) * po for x in r) / 1e6
    v = sum(x["valid"] for x in r); tr = sum(x.get("invalid_reason") == "truncated" for x in r)
    per_valid = c / max(v, 1); proj = per_valid * target; tot += proj
    print(f"{m:18s} calls {len(r):2d} valid {v:2d} truncated {tr:2d}  spent ${c:.2f}  -> full run ~${proj:.2f}")
print(f"Projected total for {target} valid answers per model: ~${tot:.2f}")
