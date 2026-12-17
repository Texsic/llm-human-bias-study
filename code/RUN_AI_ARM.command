#!/bin/bash
# ENVSE 497 AI arm: double-click to run. Safe to re-run; it resumes where it stopped.
cd "$(dirname "$0")/model_runs" || exit 1
KEYS="$HOME/.envse497_keys"
if [ ! -f "$KEYS" ]; then
  echo "Paste each API key and press Enter (input is hidden)."
  read -s -p "OpenAI key: " K1; echo
  read -s -p "Anthropic key: " K2; echo
  read -s -p "Gemini key: " K3; echo
  umask 077
  printf 'export OPENAI_API_KEY=%q\nexport ANTHROPIC_API_KEY=%q\nexport GEMINI_API_KEY=%q\n' "$K1" "$K2" "$K3" > "$KEYS"
  echo "Keys saved to $KEYS (only you can read it). Delete it when the study is done."
fi
source "$KEYS"
if [ ! -d .venv ]; then python3 -m venv .venv && ./.venv/bin/pip -q install -r requirements.txt pytest; fi
PY=./.venv/bin/python
echo; echo "== Step 1: test run (15 calls, a few cents) =="
$PY run_models.py --test || { echo "Test failed. Screenshot this window for Claude."; read -p "Press Enter to close"; exit 1; }
$PY cost_check.py data/runs_test.jsonl 50
echo; read -p "Start the full run (full plan: 450 baseline + 450 pressure)? [y/N] " ok
[ "$ok" = "y" ] || [ "$ok" = "Y" ] || { echo "Stopped before the full run."; read -p "Press Enter to close"; exit 0; }
echo "== Step 2: full run (about 20-40 min; leave this window open) =="
for i in 1 2 3 4 5 6; do
  caffeinate -i $PY run_models.py --conditions baseline pressure && break
  echo "Connection problem; retrying in 60 s (attempt $i of 6)"; sleep 60
done
$PY run_models.py --export
$PY cost_check.py data/runs_main.jsonl 300
echo; echo "FINISHED RUNNING. Tell Claude."; read -p "Press Enter to close"
