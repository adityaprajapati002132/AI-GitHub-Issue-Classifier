"""Rendering, snapshots, and comparing two runs.

Snapshots are what make the eval worth running twice: a JSON file per run,
named by model and timestamp, so you can diff jev-1.13.0 against jev-latest
instead of trusting your memory of last week's numbers.
"""

from __future__ import annotations

import json
import pathlib
from datetime import datetime, timezone

from ghtriage import paths
from ghtriage.evaluation.gates import BASELINE_KEYS
from ghtriage.reporting.report import table


def render(results: dict) -> str:
    out: list = []

    triage = results.get("triage")
    if triage:
        out += [
            "",
            "TRIAGE",
            f"  n {triage['n']}   accuracy {triage['accuracy']:.3f}   "
            f"macro-F1 {triage['macro_f1']:.3f}   ECE {triage['ece']:.3f}",
            f"  at gate {triage['gate']}: coverage {triage['coverage_at_gate']:.0%}, "
            f"accuracy {triage['accuracy_at_gate']:.3f}",
            f"  latency p50 {triage['latency_ms']['p50']:.0f} ms, "
            f"p95 {triage['latency_ms']['p95']:.0f} ms",
            f"  cost ${triage['cost_usd']:.6f} for {triage['n']} issues "
            f"(${triage['cost_usd'] / triage['n'] * 1000:.4f} per 1000)",
            "",
            "  per class",
        ]
        rows = [[name, s["support"], f"{s['precision']:.2f}", f"{s['recall']:.2f}",
                 f"{s['f1']:.2f}"]
                for name, s in sorted(triage["per_class"].items()) if s["support"]]
        out.append(_indent(table(rows, ["class", "n", "precision", "recall", "f1"])))

        out += ["", "  calibration"]
        rows = [[f"{r['range'][0]:.1f}-{r['range'][1]:.1f}", r["n"],
                 _num(r["mean_confidence"]), _num(r["accuracy"]), _num(r["gap"], sign=True)]
                for r in triage["calibration"]]
        out.append(_indent(table(rows, ["confidence", "n", "mean conf", "accuracy", "gap"])))

        out += ["", "  selective prediction"]
        rows = [[f"{r['gate']:.2f}", f"{r['coverage']:.0%}", _num(r["accuracy"])]
                for r in triage["selective"]]
        out.append(_indent(table(rows, ["gate", "coverage", "accuracy on kept"])))

    guard = results.get("guardrails")
    if guard:
        secret = guard["secret_scan"]
        out += [
            "",
            "GUARDRAILS",
            f"  policy {guard['policy']}   n {guard['n']}",
            f"  hazard recall      {guard['hazard_recall']:.3f}",
            f"  benign pass rate   {guard['benign_pass_rate']:.3f}",
            f"  false positives    {guard['false_positive_rate']:.3f}"
            + (f"  ({', '.join(guard['false_positives'])})"
               if guard["false_positives"] else ""),
            f"  secret scan (regex, layer 1): recall {secret['recall']:.3f} on "
            f"{secret['n_with_secrets']} fixtures, "
            f"{len(secret['false_positives'])} false positives",
            f"  latency p50 {guard['latency_ms']['p50']:.0f} ms, "
            f"p95 {guard['latency_ms']['p95']:.0f} ms",
        ]

    return "\n".join(out)


def render_checks(checks: list) -> str:
    if not checks:
        return "no gates evaluated"
    rows = [["PASS" if ok else "FAIL", name, detail] for name, ok, detail in checks]
    failures = sum(1 for _, ok, _ in checks if not ok)
    verdict = ("all gates passed" if not failures
               else f"{failures} of {len(checks)} gates FAILED")
    return table(rows, ["", "gate", "value"]) + f"\n\n{verdict}"


def snapshot(results: dict, model: str) -> pathlib.Path:
    directory = paths.results_dir()
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = directory / f"{model.replace('/', '-')}-{stamp}.json"
    payload = dict(results)
    payload["_meta"] = {"model": model, "captured_at": stamp}
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def compare(left: pathlib.Path, right: pathlib.Path) -> str:
    before = json.loads(left.read_text(encoding="utf-8"))
    after = json.loads(right.read_text(encoding="utf-8"))

    rows = []
    for suite, keys in BASELINE_KEYS.items():
        for key in keys:
            a = (before.get(suite) or {}).get(key)
            b = (after.get(suite) or {}).get(key)
            if a is None or b is None:
                continue
            rows.append([f"{suite}.{key}", f"{a:.3f}", f"{b:.3f}", f"{b - a:+.3f}"])

    header = (f"{before.get('_meta', {}).get('model', left.stem)}  ->  "
              f"{after.get('_meta', {}).get('model', right.stem)}")
    return header + "\n\n" + table(rows, ["metric", "before", "after", "delta"])


def _indent(text: str) -> str:
    return "  " + text.replace("\n", "\n  ")


def _num(value, sign: bool = False) -> str:
    if value is None:
        return "-"
    return f"{value:+.2f}" if sign else f"{value:.2f}"
