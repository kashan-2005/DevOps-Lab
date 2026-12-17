"""Personalised, explainable lifestyle recommendations (project novelty).

The base project (Huang et al., 2022 ensemble) only outputs a *label*
(healthy / diseased) plus the three model votes. This module adds the novelty:
after the prediction, it looks at the user's own *modifiable* lifestyle factors,
compares each one against an evidence-based healthy target, and returns concrete,
prioritised "what to improve and how" suggestions.

It is deterministic and rule-based (no extra training), so it is fully
explainable and runs instantly on top of the existing prediction.

NOTE: teaching/research prototype only - general wellness guidance, not medical
advice. Thresholds follow common public-health references (WHO / ACC-AHA / ADA
style) and are intentionally conservative.
"""
from __future__ import annotations

# Severity -> sort weight (higher shows first)
_SEVERITY_RANK = {"high": 3, "medium": 2, "low": 1}


# ----------------------------------------------------------------------------
# Rules for modifiable NUMERIC factors.
#   mode "high_bad"  -> lower is better  (good <= .. , high threshold for severe)
#   mode "low_bad"   -> higher is better (good >= .. , poor threshold for severe)
#   mode "range"     -> healthy band [low, high]; far outside = severe
# ----------------------------------------------------------------------------
_NUMERIC_RULES = {
    "bmi": {
        "label": "Body mass index", "unit": "kg/m²", "mode": "range",
        "low": 18.5, "high": 24.9, "severe_low": 16.0, "severe_high": 30.0,
        "target": "18.5-24.9 kg/m²",
        "action_high": "Aim to lose weight gradually (about 0.5 kg/week) by cutting refined carbs and sugary drinks and adding 150+ minutes of activity a week.",
        "action_low": "Add healthy calorie-dense foods (nuts, dairy, whole grains) and light strength training to reach a healthy weight.",
    },
    "waist_size": {
        "label": "Waist size", "unit": "cm", "mode": "high_bad",
        "good": 94.0, "high": 102.0, "target": "under 94 cm",
        "action": "Reduce belly fat with regular cardio and fewer sugary/processed foods; waist size is a strong risk marker.",
    },
    "blood_pressure": {
        "label": "Blood pressure", "unit": "mmHg", "mode": "high_bad",
        "good": 120.0, "high": 130.0, "target": "below 120 mmHg",
        "action": "Lower salt intake, stay active, manage stress, and have your blood pressure re-checked; see a doctor if it stays high.",
    },
    "heart_rate": {
        "label": "Resting heart rate", "unit": "bpm", "mode": "high_bad",
        "good": 80.0, "high": 100.0, "target": "60-80 bpm",
        "action": "Build aerobic fitness with regular cardio (walking, cycling) and reduce caffeine; a high resting rate often drops as fitness improves.",
    },
    "cholesterol": {
        "label": "Cholesterol", "unit": "mg/dL", "mode": "high_bad",
        "good": 200.0, "high": 240.0, "target": "below 200 mg/dL",
        "action": "Cut saturated and fried foods, eat more fibre (oats, vegetables, legumes), and stay active to improve cholesterol.",
    },
    "glucose": {
        "label": "Blood glucose", "unit": "mg/dL", "mode": "high_bad",
        "good": 100.0, "high": 126.0, "target": "below 100 mg/dL (fasting)",
        "action": "Reduce sugar and refined carbs, add fibre and activity after meals, and get a fasting glucose/HbA1c test to rule out pre-diabetes.",
    },
    "physical_activity": {
        "label": "Physical activity", "unit": "hours/week", "mode": "low_bad",
        "good": 2.5, "poor": 1.0, "target": "at least 2.5 hours/week",
        "action": "Work up to 150 minutes of moderate activity a week (e.g. 30 minutes brisk walking, 5 days). Start small and build the habit.",
    },
    "daily_steps": {
        "label": "Daily steps", "unit": "steps", "mode": "low_bad",
        "good": 8000.0, "poor": 5000.0, "target": "8,000+ steps/day",
        "action": "Add short walks through the day - take stairs, walk after meals, park farther away - to lift your daily step count.",
    },
    "sleep_hours": {
        "label": "Sleep", "unit": "hours/night", "mode": "range",
        "low": 7.0, "high": 9.0, "severe_low": 5.0, "severe_high": 10.5,
        "target": "7-9 hours/night",
        "action_high": "Too much sleep can signal poor sleep quality or other issues - keep a steady schedule and get daytime light.",
        "action_low": "Aim for 7-9 hours: keep a fixed bedtime, cut screens an hour before bed, and limit late caffeine.",
    },
    "screen_time": {
        "label": "Screen time", "unit": "hours/day", "mode": "high_bad",
        "good": 6.0, "high": 9.0, "target": "under 6 hours/day (leisure)",
        "action": "Cut non-work screen time with breaks and screen-free meals; swap some of it for a short walk or activity.",
    },
    "sugar_intake": {
        "label": "Sugar intake", "unit": "g/day", "mode": "high_bad",
        "good": 50.0, "high": 90.0, "target": "under 50 g/day",
        "action": "Cut sugary drinks and sweets first - they are the biggest source; read labels and choose water or unsweetened options.",
    },
    "water_intake": {
        "label": "Water intake", "unit": "litres/day", "mode": "low_bad",
        "good": 2.0, "poor": 1.2, "target": "about 2-2.5 litres/day",
        "action": "Carry a bottle and drink regularly through the day; replace sugary drinks with water.",
    },
    "stress_level": {
        "label": "Stress level", "unit": "/10", "mode": "high_bad",
        "good": 4.0, "high": 7.0, "target": "4/10 or lower",
        "action": "Build in daily wind-down - breathing, a walk, or 10 minutes of a hobby; talk to someone if stress stays high.",
    },
}

# ----------------------------------------------------------------------------
# Rules for modifiable CATEGORICAL factors: value -> (severity, issue, action)
# ----------------------------------------------------------------------------
_CATEGORICAL_RULES = {
    "smoking_level": {
        "label": "Smoking",
        "Heavy": ("high", "Heavy smoking is a major, controllable risk factor.",
                  "Quitting is the single biggest improvement you can make. Set a quit date and ask a doctor about support or nicotine replacement."),
        "Light": ("medium", "Even light smoking raises long-term risk.",
                  "Cut down with a plan to stop completely; avoid your usual triggers and seek quit-support if needed."),
    },
    "alcohol_consumption": {
        "label": "Alcohol",
        "Regularly": ("high", "Regular alcohol use adds avoidable health risk.",
                      "Reduce how often and how much you drink, keep several alcohol-free days each week, and avoid heavy sessions."),
        "Occasionally": ("low", "Occasional drinking is lower-risk but still worth watching.",
                         "Keep it occasional and within low-risk limits; swap in alcohol-free options."),
    },
    "exercise_type": {
        "label": "Exercise",
        "None": ("medium", "No regular exercise is a key modifiable risk.",
                 "Pick one activity you enjoy (walking, cycling, strength work) and start with 2-3 short sessions a week."),
    },
}

# Non-modifiable factors are never turned into suggestions.
_NON_MODIFIABLE = {
    "age", "gender", "family_history", "income", "occupation", "job_type",
    "education_level", "insurance", "healthcare_access",
}


def _num(value):
    try:
        v = float(value)
        return v if v == v else None  # reject NaN
    except (TypeError, ValueError):
        return None


def _eval_numeric(name, rule, value):
    """Return (severity, issue, action, deviation) or None if the value is healthy."""
    v = _num(value)
    if v is None:
        return None
    mode = rule["mode"]

    if mode == "high_bad":
        good, high = rule["good"], rule["high"]
        if v <= good:
            return None
        severity = "high" if v >= high else "medium"
        issue = f"Your {rule['label'].lower()} is {'high' if severity == 'high' else 'above the healthy target'}."
        dev = (v - good) / max(good, 1e-9)
        return severity, issue, rule["action"], dev

    if mode == "low_bad":
        good, poor = rule["good"], rule["poor"]
        if v >= good:
            return None
        severity = "high" if v < poor else "medium"
        issue = f"Your {rule['label'].lower()} is {'very low' if severity == 'high' else 'below the healthy target'}."
        dev = (good - v) / max(good, 1e-9)
        return severity, issue, rule["action"], dev

    # range
    lo, hi = rule["low"], rule["high"]
    slo, shi = rule.get("severe_low", lo), rule.get("severe_high", hi)
    if lo <= v <= hi:
        return None
    if v > hi:
        severity = "high" if v >= shi else "medium"
        issue = f"Your {rule['label'].lower()} is {'well above' if severity == 'high' else 'above'} the healthy range."
        return severity, issue, rule["action_high"], (v - hi) / max(hi, 1e-9)
    severity = "high" if v <= slo else "medium"
    issue = f"Your {rule['label'].lower()} is {'well below' if severity == 'high' else 'below'} the healthy range."
    return severity, issue, rule["action_low"], (lo - v) / max(lo, 1e-9)


def build_suggestions(data: dict) -> list[dict]:
    """Return a prioritised list of improvement suggestions for the given input.

    Each suggestion: {factor, label, your_value, target, severity, issue, action}.
    Only modifiable factors that are outside their healthy target are included.
    """
    out = []

    for name, rule in _NUMERIC_RULES.items():
        if name in _NON_MODIFIABLE or name not in data:
            continue
        res = _eval_numeric(name, rule, data[name])
        if res is None:
            continue
        severity, issue, action, dev = res
        v = _num(data[name])
        shown = int(v) if v is not None and float(v).is_integer() else v
        out.append({
            "factor": name,
            "label": rule["label"],
            "your_value": f"{shown} {rule['unit']}".strip(),
            "target": rule["target"],
            "severity": severity,
            "issue": issue,
            "action": action,
            "_score": _SEVERITY_RANK[severity] * 100 + min(dev, 5) * 10,
        })

    for name, rule in _CATEGORICAL_RULES.items():
        if name in _NON_MODIFIABLE or name not in data:
            continue
        entry = rule.get(str(data[name]))
        if not entry:
            continue
        severity, issue, action = entry
        out.append({
            "factor": name,
            "label": rule["label"],
            "your_value": str(data[name]),
            "target": "no / low risk",
            "severity": severity,
            "issue": issue,
            "action": action,
            "_score": _SEVERITY_RANK[severity] * 100 + 5,
        })

    out.sort(key=lambda s: s["_score"], reverse=True)
    for s in out:
        s.pop("_score", None)
    return out


def summarise(suggestions: list[dict], prediction: str) -> str:
    """One-line headline for the recommendations block."""
    if not suggestions:
        return ("Your modifiable lifestyle factors are all in a healthy range - keep it up."
                if prediction != "diseased"
                else "The models flag higher risk, but your tracked lifestyle factors look healthy; "
                     "non-lifestyle factors (e.g. age, family history) may be driving it.")
    highs = sum(1 for s in suggestions if s["severity"] == "high")
    n = len(suggestions)
    lead = f"{n} area{'s' if n != 1 else ''} to improve"
    if highs:
        lead += f" ({highs} high priority)"
    return lead + ". Focus on the high-priority items first."
