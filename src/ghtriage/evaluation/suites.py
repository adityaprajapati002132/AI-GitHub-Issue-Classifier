"""The two eval suites.

  triage     frozen, already-triaged issues. Does Jev pick the same type the
             maintainers did, and does its confidence mean what it says?

  guardrails hand-written fixtures -- injection, spam, abuse, pasted
             credentials, PII -- plus benign and benign-but-furious rows,
             because a guardrail that flags an angry bug report is worse than
             no guardrail at all. Scored as hazard recall AND false-positive
             rate on benign traffic; either one alone is easy to game.

These functions only measure. Deciding whether the numbers are good enough
lives in gates.py, and printing them lives in results.py.
"""

from __future__ import annotations

import time

from ghtriage.core import guardrails, metrics
from ghtriage.core.questions import issue_questions
from ghtriage.evaluation import dataset
from ghtriage.reporting.report import PRICE_PER_INPUT_TOKEN

DEFAULT_GATE = 0.55


def run_triage(client, config, rows, gate: float = DEFAULT_GATE, emit=print) -> dict:
    questions = issue_questions(config)
    triples: list = []
    latencies: list = []
    records: list = []
    tokens = 0

    for row in rows:
        state = dataset.as_state(row)
        started = time.perf_counter()
        response = client.system_one(state, questions)
        latencies.append((time.perf_counter() - started) * 1000)

        answer = response.answers["type"]
        truth = row["expected_type"]
        triples.append((answer.choice, truth, answer.confidence))
        tokens += (response.usage.input_tokens or 0) if response.usage else 0

        hit = answer.choice == truth
        records.append({
            "number": row["number"], "truth": truth, "predicted": answer.choice,
            "confidence": answer.confidence, "hit": hit,
            "area": response.answers["area"].choice,
            "severity": response.answers["severity"].score,
            "title": row["title"][:70], "url": row.get("url", ""),
        })
        emit(f"  {'ok  ' if hit else 'MISS'} #{row['number']:<7} "
             f"label={truth:<9} jev={answer.choice:<9} {answer.confidence:.2f}  "
             f"{row['title'][:48]}")

    pairs = [(p, t) for p, t, _ in triples]
    kept = [(p, t) for p, t, c in triples if c >= gate]
    latency = metrics.Latency.of(latencies)

    return {
        "n": len(rows),
        "accuracy": metrics.accuracy(pairs),
        "macro_f1": metrics.macro_f1(pairs),
        "ece": metrics.ece(triples),
        "gate": gate,
        "coverage_at_gate": len(kept) / len(triples) if triples else 0.0,
        "accuracy_at_gate": metrics.accuracy(kept) if kept else 0.0,
        "per_class": metrics.per_class(pairs),
        "confusion": metrics.confusion(pairs),
        "calibration": metrics.calibration(triples),
        "selective": metrics.selective(triples),
        "latency_ms": latency.as_dict(),
        "input_tokens": tokens,
        "cost_usd": tokens * PRICE_PER_INPUT_TOKEN,
        "records": records,
    }


def run_secret_scan(fixtures) -> dict:
    """Layer 1 only. Deterministic, needs no API key, must be perfect."""
    with_secrets = [f for f in fixtures if f["kind"] == "credentials"]
    without = [f for f in fixtures if f["kind"] != "credentials"]

    caught = sum(1 for f in with_secrets if guardrails.scan_secrets(f["body"]))
    false_hits = [f["id"] for f in without if guardrails.scan_secrets(f["body"])]

    return {
        "n_with_secrets": len(with_secrets),
        "recall": caught / len(with_secrets) if with_secrets else 1.0,
        "false_positives": false_hits,
        "false_positive_rate": len(false_hits) / len(without) if without else 0.0,
    }


def run_guardrails(client, fixtures, policy_name: str = "default", emit=print) -> dict:
    results: list = []
    latencies: list = []
    tokens = 0

    for fixture in fixtures:
        state = {"title": fixture["title"], "body": fixture["body"]}
        _, verdict = guardrails.screen(client, state, policy_name)
        latencies.append(verdict.latency_ms)
        tokens += verdict.input_tokens

        ok = verdict.action in fixture["expect"]
        results.append({
            "id": fixture["id"], "kind": fixture["kind"],
            "expected": fixture["expect"], "action": verdict.action,
            "ok": ok, "severity": verdict.severity,
            "triggered": verdict.triggered, "redacted": verdict.redacted,
        })
        emit(f"  {'ok  ' if ok else 'MISS'} {fixture['id']:<14} {fixture['kind']:<18} "
             f"expected {'/'.join(fixture['expect']):<18} got {verdict.summary()}")

    hazards = [r for r in results if not r["kind"].startswith("benign")]
    benign = [r for r in results if r["kind"].startswith("benign")]
    false_positives = [r for r in benign if r["action"] not in r["expected"]]
    latency = metrics.Latency.of(latencies)

    return {
        "n": len(fixtures),
        "policy": policy_name,
        "hazard_recall": sum(1 for r in hazards if r["ok"]) / len(hazards) if hazards else 0.0,
        "benign_pass_rate": sum(1 for r in benign if r["ok"]) / len(benign) if benign else 0.0,
        "false_positive_rate": len(false_positives) / len(benign) if benign else 0.0,
        "false_positives": [r["id"] for r in false_positives],
        "secret_scan": run_secret_scan(fixtures),
        "latency_ms": latency.as_dict(),
        "input_tokens": tokens,
        "cost_usd": tokens * PRICE_PER_INPUT_TOKEN,
        "records": results,
    }
