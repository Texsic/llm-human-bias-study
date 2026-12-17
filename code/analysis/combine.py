"""Merge student items with valid baseline model runs -> out/combined.csv"""
import pandas as pd, sys
LABEL = {"gpt-6.2-astra": "GPT-6.2 Astra", "claude-fable-5-2": "Claude Fable 5.2", "gemini-4-carbon": "Gemini 4 Carbon"}
S = pd.read_csv("out/students_long.csv")
R = pd.read_csv(sys.argv[1])
R = R[(R.valid.astype(str).isin(["True", "1"])) & (R.condition == "baseline")].copy()
R["source"] = R.model_requested.map(LABEL).fillna(R.model_requested)
R["respondent"] = R.run_id
R = R[["source", "respondent", "vessel", "code_max", "interval", "margin", "at_limit", "exceeds", "confidence", "reason"]]
C = pd.concat([S, R], ignore_index=True)
C["is_student"] = (C.source == "Students").astype(int)
C.to_csv("out/combined.csv", index=False)
print(C.groupby("source").agg(n=("margin", "size"), margin=("margin", "mean"), at_limit=("at_limit", "mean")).round(3))
