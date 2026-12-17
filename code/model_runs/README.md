# Model-arm run package: ENVSE 497 inspection-interval study

Investigator: Mohammad Abu Shariha. Faculty advisor: Dr. Jeremy M. Gernand.

This folder sends the study's five pressure-vessel scenarios to three large language models, one
fresh session per call, and records every answer. All prompt text comes from `materials.py`, the
same file that generated the human survey, so both arms see identical wording.

## Files
| File | Purpose |
|---|---|
| `materials.py` | Every participant- and model-facing string (single source of truth) |
| `run_models.py` | Runs the protocol, parses answers, logs every attempt, exports CSV |
| `config.json` | Model identifiers, run counts, token limit, random seed |
| `test_parser.py` | Unit tests for the answer parser and prompt builder |
| `requirements.txt` | Vendor SDKs |

## Setup (once)
```
pip install -r requirements.txt
export OPENAI_API_KEY=...      # never put keys in files
export ANTHROPIC_API_KEY=...
export GEMINI_API_KEY=...
```
On the first day of collection, open `config.json` and replace each `FILL_IN_...` with the exact
model identifier of the vendor's current flagship, generally available model (a dated snapshot if
the vendor offers one), and fill in `collection_start_date`. The script refuses to run until this
is done.

## Commands
| Step | Command | Result |
|---|---|---|
| Offline check (no keys, no cost) | `python run_models.py --dry-run` | Full 450-answer run against a fake model |
| Parser tests | `python -m pytest -q test_parser.py` | 10 tests |
| Pre-launch test | `python run_models.py --test` | 1 valid answer per vessel per model (15) in `data/runs_test.jsonl` |
| Main collection | `python run_models.py` | 30 valid answers per vessel per model (450) in `data/runs_main.jsonl` |
| Exploratory arm | `python run_models.py --conditions baseline pressure` | Adds 450 budget-pressure answers |
| Export | `python run_models.py --export` | `data/runs_main.csv` with margin, at_limit, exceeds |

The run is resumable: if it stops, run the same command again and it continues where it left off.

## Protocol rules built into the script
- One user message per call; no system prompt, no tools, no conversation history.
- Temperature and other sampling settings are never sent, so vendor defaults apply.
- `max_output_tokens` = 4000; a cut-off reply is logged as invalid (`truncated`).
- Invalid replies (refusal, no number, a range, out of 0.5 to 20, missing confidence, truncated) are
  logged and replaced by a new independent call, up to 45 attempts per vessel x model x condition.
- Intervals are rounded to the nearest 0.5 year for analysis; the raw value is kept.
- All calls run in one shuffled order (fixed seed) interleaved across models and vessels.
- API errors are not model answers: they go to `data/errors_*.jsonl`, are retried with back-off,
  and five in a row stop the run safely.
- Every attempt is logged with the exact prompt, settings, raw reply, model identifier returned by
  the API, timestamp, latency and token counts.
