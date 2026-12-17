"""Check Jev against how the repo actually triaged these issues.

For every label in config["truth_labels"] we pull real issues carrying it and
ask whether Jev picks the same type. Two things come out of it:

  accuracy    - does it agree with the maintainers?
  calibration - when it says 0.9, is it right 90% of the time?

The second matters more. Accuracy tells you whether to use the model;
calibration tells you where to put the gate.
"""

from __future__ import annotations

from ghtriage.adapters import github
from ghtriage.core.triage import triage_issue
from ghtriage.reporting.report import table

BUCKETS = [(0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.01)]


def collect(repo: str, truth_labels: dict, per_label: int) -> list[tuple[dict, str]]:
    pairs = []
    for gh_label, our_type in truth_labels.items():
        issues, _, _ = github.list_issues(
            repo, state="all", per_page=per_label, labels=gh_label
        )
        for issue in issues or []:
            pairs.append((issue, our_type))
    return pairs


def run(client, repo, questions, policy, truth_labels, per_label=10, emit=print):
    pairs = collect(repo, truth_labels, per_label)
    emit(f"backtesting {len(pairs)} already-triaged issues from {repo}\n")

    rows, results = [], []
    for issue, truth in pairs:
        d = triage_issue(client, issue, questions, policy)
        hit = d.type == truth
        results.append((d, truth, hit))
        rows.append([
            f"#{d.number}", truth, f"{d.type} {d.type_confidence:.2f}",
            "ok" if hit else "MISS", f"{d.latency_ms:.0f}ms", d.title[:44],
        ])
        emit(f"  {'ok ' if hit else 'MISS'} #{d.number:<7} label={truth:<9} "
             f"jev={d.type:<9} {d.type_confidence:.2f}  {d.title[:50]}")

    if not results:
        emit("no labelled issues found - check truth_labels in config.json")
        return results

    hits = sum(1 for _, _, h in results if h)
    out = ["", f"agreement: {hits}/{len(results)} ({hits/len(results):.0%})", "", "calibration"]

    cal = []
    for low, high in BUCKETS:
        bucket = [(d, t, h) for d, t, h in results if low <= d.type_confidence < high]
        if not bucket:
            cal.append([f"{low:.1f}-{min(high,1.0):.1f}", "0", "-", "-"])
            continue
        b_hits = sum(1 for _, _, h in bucket if h)
        mean = sum(d.type_confidence for d, _, _ in bucket) / len(bucket)
        cal.append([f"{low:.1f}-{min(high,1.0):.1f}", str(len(bucket)),
                    f"{mean:.2f}", f"{b_hits/len(bucket):.2f}"])
    out.append(table(cal, ["confidence", "n", "mean conf", "agreement"]))

    out += ["", "selective prediction"]
    sel = []
    for gate in (0.0, 0.3, 0.5, 0.55, 0.7, 0.9):
        kept = [(d, t, h) for d, t, h in results if d.type_confidence >= gate]
        if not kept:
            sel.append([f"{gate:.2f}", "0%", "-"])
            continue
        k_hits = sum(1 for _, _, h in kept if h)
        sel.append([f"{gate:.2f}", f"{len(kept)/len(results):.0%}", f"{k_hits/len(kept):.2f}"])
    out.append(table(sel, ["gate", "coverage", "agreement on kept"]))

    misses = [[f"#{d.number}", t, f"{d.type} {d.type_confidence:.2f}", d.title[:50]]
              for d, t, h in results if not h]
    out += ["", "disagreements (worth reading - the repo's label is not always right either)"]
    out.append(table(misses, ["issue", "repo label", "jev", "title"]) if misses else "none")

    emit("\n".join(out))
    return results
