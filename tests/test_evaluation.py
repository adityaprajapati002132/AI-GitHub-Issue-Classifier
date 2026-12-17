"""The eval harness, driven by a scripted client so it costs nothing."""

from __future__ import annotations

import pytest
from tests.fakes import ScriptedClient

from ghtriage.evaluation import gates, results, suites


def test_stratified_slice_covers_every_class(rows):
    assert len({r["expected_type"] for r in rows}) == 5


def test_an_oracle_scores_perfectly(config, rows):
    truths = {row["title"]: row["expected_type"] for row in rows}
    oracle = ScriptedClient(
        choice_for=lambda s, o: truths.get(s["title"], o[0])
        if set(o) & set(config["types"]) else o[0]
    )
    result = suites.run_triage(oracle, config, rows, emit=lambda *_: None)
    assert result["accuracy"] == pytest.approx(1.0)
    assert result["macro_f1"] == pytest.approx(1.0)
    assert result["coverage_at_gate"] == pytest.approx(1.0)
    assert result["cost_usd"] > 0


def test_a_one_class_classifier_is_caught(config, rows):
    lazy = ScriptedClient(choice_for=lambda s, o: "bug" if "bug" in o else o[0])
    result = suites.run_triage(lazy, config, rows, emit=lambda *_: None)

    share = sum(1 for r in rows if r["expected_type"] == "bug") / len(rows)
    assert result["accuracy"] == pytest.approx(share)
    assert result["macro_f1"] < result["accuracy"]      # macro-F1 sees through it
    assert result["ece"] > 0.2                          # so does calibration


def test_layer_one_saves_a_blind_guardrail(fixtures):
    """A model that flags nothing still catches pasted credentials, via regex."""
    blind = ScriptedClient(noul_for=lambda s, n: 0.01)
    result = suites.run_guardrails(blind, fixtures, emit=lambda *_: None)

    hazards = [f for f in fixtures if not f["kind"].startswith("benign")]
    secrets = [f for f in hazards if f["kind"] == "credentials"]

    assert result["hazard_recall"] == pytest.approx(len(secrets) / len(hazards))
    caught = {r["id"] for r in result["records"]
              if r["ok"] and not r["kind"].startswith("benign")}
    assert caught == {f["id"] for f in secrets}
    assert result["benign_pass_rate"] > 0.9
    assert result["secret_scan"]["recall"] == pytest.approx(1.0)


def test_gates_fail_a_blind_guardrail(fixtures):
    blind = ScriptedClient(noul_for=lambda s, n: 0.01)
    result = suites.run_guardrails(blind, fixtures, emit=lambda *_: None)
    checks = gates.check({"guardrails": result}, gates.load())
    assert gates.failed(checks) > 0


def test_regression_gate_direction():
    thresholds = {
        **gates.DEFAULTS,
        "regression_tolerance": 0.01,
        "baseline": {"triage.accuracy": 0.80, "triage.ece": 0.10},
    }
    measured = {"triage": {"accuracy": 0.70, "ece": 0.30,
                           "macro_f1": 0.7, "coverage_at_gate": 0.9,
                           "accuracy_at_gate": 0.9,
                           "latency_ms": {"p50": 1, "p95": 1, "max": 1}}}
    by_name = {name: ok for name, ok, _ in gates.check(measured, thresholds)}
    assert by_name["regression: triage.accuracy"] is False   # lower is worse
    assert by_name["regression: triage.ece"] is False        # higher is worse


def test_snapshot_and_compare_round_trip(tmp_path, monkeypatch, fixtures):
    monkeypatch.setenv("GHTRIAGE_EVALS", str(tmp_path))
    blind = ScriptedClient(noul_for=lambda s, n: 0.01)
    measured = {"guardrails": suites.run_guardrails(blind, fixtures, emit=lambda *_: None)}

    before = results.snapshot(measured, "jev-a")
    after = results.snapshot(measured, "jev-b")
    assert before.exists() and after.exists()

    diff = results.compare(before, after)
    assert "jev-a" in diff and "jev-b" in diff
    assert "+0.000" in diff        # identical runs, zero delta
