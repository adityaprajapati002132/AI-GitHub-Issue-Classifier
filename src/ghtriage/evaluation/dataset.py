"""Freeze a real eval set.

`backtest` hits the GitHub API live, so it drifts: different issues every week,
and numbers you cannot compare across runs. An eval set has to be frozen to be
worth anything, so `capture` pulls real issues once, writes them to
evals/dataset.jsonl, and everything after that runs against the same rows.

Ground truth is the label the maintainers actually applied, mapped through
config["truth_labels"]. That is honest but imperfect -- repos mislabel things.
Read the disagreements before you trust the score in either direction.
"""

from __future__ import annotations

import json
import pathlib

from ghtriage import paths
from ghtriage.adapters import github
from ghtriage.core.questions import BODY_LIMIT


def _trim(issue: dict, expected_type: str) -> dict:
    body = (issue.get("body") or "").strip()
    return {
        "number": issue["number"],
        "title": issue.get("title") or "",
        "body": body[:BODY_LIMIT],
        "author_association": issue.get("author_association", "NONE"),
        "reactions": (issue.get("reactions") or {}).get("total_count", 0),
        "comments": issue.get("comments", 0),
        "repo_labels": [item["name"] for item in issue.get("labels", [])],
        "expected_type": expected_type,
        "url": issue.get("html_url", ""),
    }


def capture(repo: str, truth_labels: dict, per_label: int = 15,
            path: pathlib.Path | None = None, emit=print) -> int:
    path = path or paths.dataset_file()
    path.parent.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    seen: set[int] = set()
    for gh_label, expected in truth_labels.items():
        issues, _, headers = github.list_issues(
            repo, state="all", per_page=per_label, labels=gh_label
        )
        kept = 0
        for issue in issues or []:
            if issue["number"] in seen:
                continue  # an issue carrying two truth labels would double-count
            seen.add(issue["number"])
            rows.append(_trim(issue, expected))
            kept += 1
        emit(f"  {gh_label:<16} -> {expected:<9} {kept:>3} issues "
             f"(rate limit {github.rate_remaining(headers)})")

    with path.open("w", encoding="utf-8", newline="\n") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    emit(f"\nwrote {len(rows)} rows to {path}")
    return len(rows)


def load(path: pathlib.Path | None = None) -> list:
    path = path or paths.dataset_file()
    if not path.exists():
        raise FileNotFoundError(
            f"{path} does not exist. Run: ghtriage capture"
        )
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def load_redteam(path: pathlib.Path | None = None) -> list:
    path = path or paths.redteam_file()
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def stratified(rows: list, limit: int | None) -> list:
    """Take `limit` rows spread across classes, not the first N.

    dataset.jsonl is written grouped by truth label, so a naive head-slice
    scores a single class and reports a meaningless 100%.
    """
    if not limit or limit >= len(rows):
        return rows
    by_class: dict = {}
    for row in rows:
        by_class.setdefault(row["expected_type"], []).append(row)

    out: list = []
    order = sorted(by_class)
    index = 0
    while len(out) < limit:
        added = False
        for cls in order:
            bucket = by_class[cls]
            if index < len(bucket) and len(out) < limit:
                out.append(bucket[index])
                added = True
        if not added:
            break
        index += 1
    return out


def as_state(row: dict) -> dict:
    """Same shape questions.issue_state produces, from a frozen row."""
    return {
        "title": row["title"],
        "body": row["body"] or "(no description given)",
        "author_association": row.get("author_association", "NONE"),
        "reactions": row.get("reactions", 0),
        "comments": row.get("comments", 0),
    }
