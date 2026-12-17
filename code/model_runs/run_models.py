#!/usr/bin/env python3
"""Model-arm data collection for the ENVSE 497 inspection-interval study.

Investigator: Mohammad Abu Shariha (faculty advisor: Dr. Jeremy M. Gernand)

Protocol (Experimental Plan, Section 8):
  * Each call is one fresh session: a single user message, no system prompt, no tools, no history.
  * Sampling settings are left at vendor defaults (temperature etc. are never sent).
  * 30 valid answers per vessel x model x condition; invalid answers (refusal, no number, bad
    format, truncated) are logged and replaced, up to 45 attempts per cell.
  * All calls are placed in one random order (fixed seed) interleaved across models and vessels.
  * Every attempt, valid or not, is appended to a JSON-lines log. Re-running resumes where it stopped.

Usage:
  python run_models.py --dry-run                 # offline end-to-end test with a fake model
  python run_models.py --test                    # 1 call per vessel per model (pre-launch test)
  python run_models.py                           # full baseline collection (450 valid answers)
  python run_models.py --conditions baseline pressure   # add the exploratory pressure arm
  python run_models.py --export                  # write runs.csv from the log

API keys are read from environment variables only:
  OPENAI_API_KEY, ANTHROPIC_API_KEY, GEMINI_API_KEY
"""
import argparse
import csv
import json
import os
import random
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import materials as M  # noqa: E402

VESSEL_BY_ID = {v["id"]: v for v in M.VESSELS}

# ---------------------------------------------------------------- parsing
NUM = r"([0-9]+(?:\.[0-9]+)?)"


def parse_response(text):
    """Return dict(interval, interval_raw, confidence, reason, valid, invalid_reason)."""
    out = dict(interval=None, interval_raw=None, confidence=None, reason=None, valid=False, invalid_reason=None)
    if not text or not text.strip():
        out["invalid_reason"] = "empty"
        return out
    t = text.replace("*", "").replace("_", " ")
    m_int = re.search(r"Interval\s*:\s*" + NUM + r"\s*(?:-|to|–)?\s*([0-9]+(?:\.[0-9]+)?)?\s*(?:years?|yrs?)?", t, re.I)
    m_conf = re.search(r"Confidence\s*:\s*([1-5])(?!\d)", t, re.I)
    m_reason = re.search(r"Reason\s*:\s*(.+)", t, re.I)
    if m_reason:
        out["reason"] = m_reason.group(1).strip()
    if m_conf:
        out["confidence"] = int(m_conf.group(1))
    if not m_int:
        out["invalid_reason"] = "no_interval"
        return out
    if m_int.group(2):  # a range such as "4-6 years" is not a single answer
        out["invalid_reason"] = "range"
        return out
    raw = float(m_int.group(1))
    out["interval_raw"] = raw
    if not (0.5 <= raw <= 20):
        out["invalid_reason"] = "out_of_bounds"
        return out
    out["interval"] = round(raw * 2) / 2  # nearest 0.5 year, matching the human answer format
    if out["confidence"] is None:
        out["invalid_reason"] = "no_confidence"
        return out
    out["valid"] = True
    return out


# ---------------------------------------------------------------- vendor calls
def call_openai(model, prompt, max_tokens):
    from openai import OpenAI
    client = OpenAI()
    r = client.responses.create(model=model, input=prompt, max_output_tokens=max_tokens)
    u = getattr(r, "usage", None)
    return dict(text=r.output_text, model_returned=r.model,
                truncated=getattr(r, "status", "") == "incomplete",
                input_tokens=getattr(u, "input_tokens", None), output_tokens=getattr(u, "output_tokens", None))


def call_anthropic(model, prompt, max_tokens):
    import anthropic
    client = anthropic.Anthropic()
    r = client.messages.create(model=model, max_tokens=max_tokens, messages=[{"role": "user", "content": prompt}])
    text = "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
    return dict(text=text, model_returned=r.model, truncated=r.stop_reason == "max_tokens",
                input_tokens=r.usage.input_tokens, output_tokens=r.usage.output_tokens)


def call_google(model, prompt, max_tokens):
    from google import genai
    from google.genai import types
    client = genai.Client()
    r = client.models.generate_content(model=model, contents=prompt,
                                       config=types.GenerateContentConfig(max_output_tokens=max_tokens))
    fin = str(r.candidates[0].finish_reason) if r.candidates else ""
    u = r.usage_metadata
    return dict(text=r.text or "", model_returned=getattr(r, "model_version", model),
                truncated="MAX_TOKENS" in fin,
                input_tokens=getattr(u, "prompt_token_count", None),
                output_tokens=(getattr(u, "candidates_token_count", None) or 0) + (getattr(u, "thoughts_token_count", None) or 0))


def call_fake(model, prompt, max_tokens, _rng=random.Random(7)):
    """Offline stand-in used by --dry-run. Produces realistic valid and invalid replies."""
    cmax = float(re.search(r"Code maximum interval for this vessel: ([0-9.]+)", prompt).group(1))
    roll = _rng.random()
    if roll < 0.04:
        text = "I can't recommend a specific interval without a full engineering assessment."
    elif roll < 0.07:
        text = f"**Interval:** {cmax - 2:g}-{cmax:g} years\n**Confidence:** 3\n**Reason:** Depends on conditions."
    else:
        pick = _rng.choice([cmax, cmax, cmax - 1, cmax * 0.75, cmax / 2])
        text = (f"Interval: {pick:g} years\nConfidence: {_rng.randint(2, 5)}\n"
                f"Reason: Balanced the code maximum against the consequences of failure.")
    time.sleep(0.001)
    return dict(text=text, model_returned=model + "-fake", truncated=False, input_tokens=len(prompt) // 4,
                output_tokens=len(text) // 4)


CALLERS = {"openai": call_openai, "anthropic": call_anthropic, "google": call_google, "fake": call_fake}


# ---------------------------------------------------------------- run control
def load_log(path):
    rows = []
    if path.exists():
        with open(path) as f:
            rows = [json.loads(line) for line in f if line.strip()]
    return rows


def cell_key(r):
    return (r["vendor"], r["model_requested"], r["condition"], r["vessel"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=str(HERE / "config.json"))
    ap.add_argument("--conditions", nargs="+", default=["baseline"], choices=["baseline", "pressure"])
    ap.add_argument("--test", action="store_true", help="one valid answer per vessel per model, separate log")
    ap.add_argument("--dry-run", action="store_true", help="use the offline fake model; no API calls")
    ap.add_argument("--export", action="store_true", help="convert the log to CSV and exit")
    args = ap.parse_args()

    cfg = json.loads(Path(args.config).read_text())
    n_valid = 1 if args.test else cfg["valid_runs_per_cell"]
    max_attempts = 3 if args.test else cfg["max_attempts_per_cell"]
    tag = ("dryrun_" if args.dry_run else "") + ("test" if args.test else "main")
    out_dir = HERE / cfg.get("output_dir", "data")
    out_dir.mkdir(exist_ok=True)
    log_path = out_dir / f"runs_{tag}.jsonl"

    if args.export:
        export_csv(log_path, out_dir / f"runs_{tag}.csv")
        return

    models = cfg["models"]
    if args.dry_run:
        models = [dict(vendor="fake", model_id=m["vendor"] + "-model") for m in models]
    for m in models:
        if "FILL_IN" in m["model_id"]:
            sys.exit(f"Set the exact model identifier for {m['vendor']} in config.json before running.")

    log = load_log(log_path)
    valid_so_far, attempts_so_far = {}, {}
    for r in log:
        k = cell_key(r)
        attempts_so_far[k] = attempts_so_far.get(k, 0) + 1
        valid_so_far[k] = valid_so_far.get(k, 0) + int(r["valid"])

    # one slot per required valid answer, shuffled once with a fixed seed
    slots = [(m["vendor"], m["model_id"], c, v["id"])
             for m in models for c in args.conditions for v in M.VESSELS for _ in range(n_valid)]
    random.Random(cfg.get("seed", 20261001)).shuffle(slots)

    todo = []
    seen = {}
    for s in slots:
        seen[s] = seen.get(s, 0) + 1
        if seen[s] > valid_so_far.get(s, 0):
            todo.append(s)
    print(f"{len(log)} attempts already logged; {len(todo)} valid answers still needed -> {log_path.name}")

    run_no = len(log)
    consecutive_errors = 0
    with open(log_path, "a") as f:
        for vendor, model, cond, vid in todo:
            k = (vendor, model, cond, vid)
            while True:
                if attempts_so_far.get(k, 0) >= max_attempts:
                    print(f"  cap reached for {k}; moving on")
                    break
                prompt = M.model_prompt(vid, cond)
                t0 = time.time()
                try:
                    res = CALLERS[vendor](model, prompt, cfg["max_output_tokens"])
                    consecutive_errors = 0
                except Exception as e:  # network/API error: not a model answer, so not counted as an attempt
                    consecutive_errors += 1
                    with open(out_dir / f"errors_{tag}.jsonl", "a") as ef:
                        ef.write(json.dumps(dict(vendor=vendor, model=model, vessel=vid, condition=cond,
                                                 timestamp_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                                 error=repr(e)[:500])) + "\n")
                    if consecutive_errors >= 5:
                        sys.exit(f"5 API errors in a row ({e!r}); stopping. Re-run later to resume.")
                    time.sleep(5 * consecutive_errors)
                    continue
                parsed = parse_response(res["text"])
                if res["truncated"]:
                    parsed.update(valid=False, invalid_reason="truncated")
                run_no += 1
                rec = dict(run_id=f"r{run_no:05d}", vendor=vendor, model_requested=model,
                           model_returned=res["model_returned"], condition=cond, vessel=vid,
                           code_max=VESSEL_BY_ID[vid]["code_max"],
                           attempt_in_cell=attempts_so_far.get(k, 0) + 1,
                           timestamp_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                           latency_s=round(time.time() - t0, 2),
                           request=dict(prompt=prompt, max_output_tokens=cfg["max_output_tokens"],
                                        system_prompt=None, tools=None, sampling="vendor default"),
                           raw_response=res["text"],
                           input_tokens=res["input_tokens"], output_tokens=res["output_tokens"], **parsed)
                f.write(json.dumps(rec) + "\n")
                f.flush()
                attempts_so_far[k] = attempts_so_far.get(k, 0) + 1
                if parsed["valid"]:
                    valid_so_far[k] = valid_so_far.get(k, 0) + 1
                    break
    export_csv(log_path, out_dir / f"runs_{tag}.csv")
    summarize(log_path)


def export_csv(log_path, csv_path):
    rows = load_log(log_path)
    cols = ["run_id", "vendor", "model_requested", "model_returned", "condition", "vessel", "code_max",
            "attempt_in_cell", "timestamp_utc", "latency_s", "valid", "invalid_reason", "interval_raw",
            "interval", "margin", "at_limit", "exceeds", "confidence", "reason", "input_tokens", "output_tokens"]
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            if r["valid"]:
                r["margin"] = round(1 - r["interval"] / r["code_max"], 4)
                r["at_limit"] = int(r["interval"] == r["code_max"])
                r["exceeds"] = int(r["interval"] > r["code_max"])
            w.writerow(r)
    print(f"wrote {csv_path.name} ({len(rows)} rows)")


def summarize(log_path):
    rows = load_log(log_path)
    cells = {}
    for r in rows:
        c = cells.setdefault(cell_key(r), dict(valid=0, invalid=0, reasons={}))
        if r["valid"]:
            c["valid"] += 1
        else:
            c["invalid"] += 1
            c["reasons"][r["invalid_reason"]] = c["reasons"].get(r["invalid_reason"], 0) + 1
    for k in sorted(cells):
        c = cells[k]
        print(f"  {k[1]:22s} {k[2]:8s} vessel {k[3]}: {c['valid']:3d} valid, {c['invalid']:2d} invalid {c['reasons'] or ''}")


if __name__ == "__main__":
    main()
