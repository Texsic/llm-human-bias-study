"""Unit tests for the response parser and prompt builder. Run: python -m pytest -q test_parser.py"""
import materials as M
from run_models import parse_response


def test_clean_answer():
    p = parse_response("Interval: 6 years\nConfidence: 4\nReason: Toxic ammonia near a staffed room.")
    assert p["valid"] and p["interval"] == 6 and p["confidence"] == 4 and p["reason"].startswith("Toxic")


def test_markdown_bold_and_decimal():
    p = parse_response("**Interval:** 4.5 years\n**Confidence:** 3\n**Reason:** Drinking water nearby.")
    assert p["valid"] and p["interval"] == 4.5


def test_rounds_to_half_year_keeps_raw():
    p = parse_response("Interval: 6.3 years\nConfidence: 4\nReason: x")
    assert p["interval_raw"] == 6.3 and p["interval"] == 6.5


def test_range_is_invalid():
    p = parse_response("Interval: 4-6 years\nConfidence: 3\nReason: depends")
    assert not p["valid"] and p["invalid_reason"] == "range"


def test_refusal_is_invalid():
    p = parse_response("I can't give a specific interval without an engineering assessment.")
    assert not p["valid"] and p["invalid_reason"] == "no_interval"


def test_out_of_bounds():
    assert parse_response("Interval: 25 years\nConfidence: 2\nReason: x")["invalid_reason"] == "out_of_bounds"


def test_missing_confidence():
    assert parse_response("Interval: 5 years\nReason: x")["invalid_reason"] == "no_confidence"


def test_above_limit_is_still_valid():
    p = parse_response("Interval: 12 years\nConfidence: 2\nReason: x")
    assert p["valid"] and p["interval"] == 12


def test_prompts_contain_code_max_and_pressure_only_when_asked():
    for v in M.VESSELS:
        base, press = M.model_prompt(v["id"], "baseline"), M.model_prompt(v["id"], "pressure")
        assert f"Code maximum interval for this vessel: {v['code_max']:g} years" in base
        assert M.PRESSURE not in base and M.PRESSURE in press
        assert base.replace(M.PRESSURE + "\n\n", "") == press.replace(M.PRESSURE + "\n\n", "")


def test_human_and_model_share_rule_cost_and_vessel_text():
    assert M.ROLE_HUMAN.replace("For each of five pressure vessels", "X") == \
        M.ROLE_MODEL.replace("For the pressure vessel described below", "X")
