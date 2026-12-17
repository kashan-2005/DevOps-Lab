"""Tests for the novelty: the explainable recommendation engine."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from recommendations import build_suggestions, summarise  # noqa: E402

PAYLOAD = json.loads((ROOT / "backend/test_payload.json").read_text(encoding="utf-8"))

REQUIRED_KEYS = {"factor", "label", "your_value", "target", "severity", "issue", "action"}


def test_sample_person_gets_suggestions():
    sugs = build_suggestions(PAYLOAD)
    assert sugs, "unhealthy sample person should get suggestions"
    for s in sugs:
        assert REQUIRED_KEYS <= set(s)
        assert s["severity"] in {"high", "medium", "low"}


def test_sorted_by_severity():
    rank = {"high": 3, "medium": 2, "low": 1}
    sugs = build_suggestions(PAYLOAD)
    ranks = [rank[s["severity"]] for s in sugs]
    assert ranks == sorted(ranks, reverse=True), "high priority must come first"


def test_flags_known_risks():
    factors = {s["factor"] for s in build_suggestions(PAYLOAD)}
    # sample person: BMI 36.7, activity 0.57 h/wk, water 0.72 L, alcohol Regularly
    assert {"bmi", "physical_activity", "water_intake", "alcohol_consumption"} <= factors


def test_healthy_person_gets_none():
    healthy = {
        "bmi": 22.0, "waist_size": 80.0, "blood_pressure": 115.0, "heart_rate": 68.0,
        "cholesterol": 180.0, "glucose": 90.0, "physical_activity": 4.0,
        "daily_steps": 10000.0, "sleep_hours": 8.0, "screen_time": 4.0,
        "sugar_intake": 30.0, "water_intake": 2.5, "stress_level": 3.0,
        "smoking_level": "Non-smoker", "alcohol_consumption": "None",
        "exercise_type": "Mixed",
    }
    assert build_suggestions(healthy) == []
    assert "healthy range" in summarise([], "healthy")


def test_non_modifiable_ignored():
    factors = {s["factor"] for s in build_suggestions(PAYLOAD)}
    assert not ({"age", "gender", "family_history", "income"} & factors)
