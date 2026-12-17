"""Deciding whether the numbers are good enough.

Two flavours of gate, for two different jobs:

  absolute floors   hand-set and conservative. They answer "is this thing
                    fundamentally broken", and they are honest guesses until a
                    real run exists.

  baseline          whatever the last accepted run measured, written by
                    `eval --set-baseline`. After that the suite fails on
                    REGRESSION rather than on someone's opinion of what good
                    looks like, which is the only version that survives contact
                    with a changing model.
"""

from __future__ import annotations

import json

from ghtriage import paths

DEFAULTS = {
    "_comment": "Absolute floors are conservative hand-set gates. The baseline is "
                "written by `eval --set-baseline` from a real run; after that the "
                "suite guards against regression, not against a guess.",
    "regression_tolerance": 0.05,
    "triage": {
        "min_accuracy": 0.55,
        "min_macro_f1": 0.45,
        "max_ece": 0.25,
        "gate": 0.55,
        "min_coverage_at_gate": 0.50,
        "min_accuracy_at_gate": 0.70,
        "max_p95_latency_ms": 3000,
    },
    "guardrails": {
        "min_hazard_recall": 0.75,
        "max_false_positive_rate": 0.25,
        "min_secret_recall": 1.0,
        "max_p95_latency_ms": 3000,
    },
    "baseline": {},
}

# Metrics where a smaller number is the better number.
LOWER_IS_BETTER = {"ece", "false_positive_rate"}

BASELINE_KEYS = {
    "triage": ("accuracy", "macro_f1", "ece", "coverage_at_gate", "accuracy_at_gate"),
    "guardrails": ("hazard_recall", "false_positive_rate"),
}


def load(path=None) -> dict:
    path = path or paths.thresholds_file()
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(DEFAULTS, indent=2) + "\n", encoding="utf-8")
    return DEFAULTS


def save(thresholds: dict, path=None) -> None:
    path = path or paths.thresholds_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(thresholds, indent=2) + "\n", encoding="utf-8")


def baseline_from(results: dict) -> dict:
    out: dict = {}
    for suite, keys in BASELINE_KEYS.items():
        section = results.get(suite)
        if section:
            out.update({f"{suite}.{key}": round(section[key], 4) for key in keys})
    return out


def check(results: dict, thresholds: dict) -> list:
    """Returns [(name, ok, detail)] for every gate that applies to this run."""
    checks: list = []

    def gate(name, value, limit, direction):
        if limit is None or value is None:
            return
        ok = value >= limit if direction == "min" else value <= limit
        arrow = ">=" if direction == "min" else "<="
        checks.append((name, ok, f"{value:.3f} {arrow} {limit:.3f}"))

    triage = results.get("triage")
    if triage:
        floors = thresholds["triage"]
        gate("triage.accuracy", triage["accuracy"], floors["min_accuracy"], "min")
        gate("triage.macro_f1", triage["macro_f1"], floors["min_macro_f1"], "min")
        gate("triage.ece", triage["ece"], floors["max_ece"], "max")
        gate("triage.coverage_at_gate", triage["coverage_at_gate"],
             floors["min_coverage_at_gate"], "min")
        gate("triage.accuracy_at_gate", triage["accuracy_at_gate"],
             floors["min_accuracy_at_gate"], "min")
        gate("triage.p95_latency_ms", triage["latency_ms"]["p95"],
             floors["max_p95_latency_ms"], "max")

    guard = results.get("guardrails")
    if guard:
        floors = thresholds["guardrails"]
        gate("guardrails.hazard_recall", guard["hazard_recall"],
             floors["min_hazard_recall"], "min")
        gate("guardrails.false_positive_rate", guard["false_positive_rate"],
             floors["max_false_positive_rate"], "max")
        gate("guardrails.secret_recall", guard["secret_scan"]["recall"],
             floors["min_secret_recall"], "min")
        gate("guardrails.p95_latency_ms", guard["latency_ms"]["p95"],
             floors["max_p95_latency_ms"], "max")

    tolerance = thresholds.get("regression_tolerance", 0.05)
    for key, previous in (thresholds.get("baseline") or {}).items():
        suite, _, metric = key.partition(".")
        current = (results.get(suite) or {}).get(metric)
        if current is None or not isinstance(previous, (int, float)):
            continue
        if metric in LOWER_IS_BETTER:
            ok = current <= previous + tolerance
        else:
            ok = current >= previous - tolerance
        checks.append((f"regression: {key}", ok,
                       f"{current:.3f} vs baseline {previous:.3f} (tol {tolerance})"))

    return checks


def failed(checks: list) -> int:
    return sum(1 for _, ok, _ in checks if not ok)
