"""Single-issue entrypoint, shaped for GitHub Actions.

`watch` polls, which is the wrong shape for a deployment. In Actions the event
already tells you which issue to look at, so this classifies exactly one and
exits. Two Jev calls, a couple of seconds, no server.

Running unattended is what makes the guardrails load-bearing rather than
decorative, so this path adds two checks the interactive path does not need:

  area drift  - the `areas` in config.json were written for one repo. Applying
                them to a different one produces confident nonsense, so area
                labels are dropped unless config["areas_tuned_for"] matches.

  label drift - GitHub will happily create a label on write. A typo in the
                config would quietly litter the repo with new labels, so only
                labels that ALREADY exist get applied, unless you opt in.
"""

from __future__ import annotations

import json
import os
import pathlib

from ghtriage.adapters import github
from ghtriage.core import guardrails
from ghtriage.core.questions import issue_questions, issue_state
from ghtriage.core.triage import Policy, triage_issue
from ghtriage.reporting import report
from ghtriage.settings import Config

COMMENT_HEADER = "### Jev triage"


def event_context() -> tuple[str | None, int | None]:
    """Pull (repo, issue_number) out of the Actions event payload, if present."""
    repo = os.environ.get("GITHUB_REPOSITORY")
    path = os.environ.get("GITHUB_EVENT_PATH")
    if not path or not pathlib.Path(path).exists():
        return repo, None
    payload = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    issue = payload.get("issue") or {}
    return repo, issue.get("number")


def filter_area(labels: list, config: dict, repo: str) -> tuple[list, list]:
    """Drop area labels when the config was tuned for a different repo."""
    tuned_for = config.get("areas_tuned_for")
    if not tuned_for or tuned_for == repo:
        return labels, []
    kept = [label for label in labels if not label.startswith("area: ")]
    dropped = [label for label in labels if label.startswith("area: ")]
    notes = [
        f"area labels dropped: config areas are written for {tuned_for}, not {repo}. "
        f"Rewrite `areas` in config.json and set areas_tuned_for to {repo} to enable them."
    ] if dropped else []
    return kept, notes


def filter_existing(labels: list, repo: str, create_missing: bool) -> tuple[list, list]:
    """Only apply labels the repo already has, unless told to create them."""
    existing = github.list_repo_labels(repo)
    present = [label for label in labels if label in existing]
    missing = [label for label in labels if label not in existing]
    if not missing:
        return present, []
    if not create_missing:
        return present, [
            f"not applied because the label does not exist in {repo}: {', '.join(missing)}. "
            f"Run `python -m ghtriage bootstrap-labels --repo {repo}` once to create them."
        ]
    for label in missing:
        github.create_label(repo, label, description="created by jev-gh-triage")
    return present + missing, [f"created missing labels: {', '.join(missing)}"]


def comment_body(decision, verdict, labels, notes) -> str:
    lines = [
        COMMENT_HEADER,
        "",
        "| | | |",
        "|---|---|---|",
        f"| type | `{decision.type}` | confidence {decision.type_confidence:.2f} |",
        f"| area | `{decision.area}` | confidence {decision.area_confidence:.2f} |",
        f"| severity | {decision.severity:.2f} / 3.00 | confidence {decision.severity_confidence:.2f} |",
        f"| needs repro | {decision.needs_repro:.2f} | |",
        f"| actionable | {decision.actionable:.2f} | |",
        f"| security | {decision.security_sensitive:.2f} | |",
        f"| good first issue | {decision.good_first_issue:.2f} | |",
        "",
        "**Proposed labels:** " + (", ".join(f"`{label}`" for label in labels) if labels else "_none_"),
    ]
    if decision.holds:
        lines += ["", "**Withheld:**"] + [f"- {h}" for h in decision.holds]
    if notes:
        lines += ["", "**Notes:**"] + [f"- {n}" for n in notes]
    if verdict is not None and verdict.action != "pass":
        lines += ["", f"**Input guard:** {verdict.summary()}"]
    lines += ["", f"<sub>{decision.latency_ms:.0f} ms, {decision.input_tokens} input tokens, "
                  f"jev via typesafe.ai</sub>"]
    return "\n".join(lines)


def summary(text: str) -> None:
    """Write to the Actions job summary when running in a workflow."""
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(text + "\n")


def classify(client, repo: str, number: int, *, config=None, policy=None,
             guard_policy="default", mode="dry-run", write_guard=None,
             create_missing=False, emit=print) -> int:
    """mode: dry-run | comment | apply. Returns a process exit code."""
    config = config or Config.load().as_dict()
    policy = policy or Policy()
    issue = github.get_issue(repo, number)

    emit(f"{repo}#{number}  {issue.get('title', '')[:70]}")

    state = issue_state(issue)
    verdict = None
    if guard_policy:
        state, verdict = guardrails.screen(client, state, guard_policy)
        emit(f"guard ({guard_policy}): {verdict.summary()}  [{verdict.latency_ms:.0f} ms]")
        if verdict.blocked:
            emit(f"stopped: {verdict.action}. Not classified, nothing written.")
            summary(f"{COMMENT_HEADER}\n\n`{repo}#{number}` stopped by the input guard: "
                    f"**{verdict.action}** ({verdict.summary()})")
            return 0

    decision = triage_issue(client, issue, issue_questions(config), policy, state=state)
    emit(report.line(decision))

    labels, notes = filter_area(decision.labels, config, repo)

    guard = write_guard or guardrails.WriteGuard(
        allowed_labels=guardrails.labels_from_config(config),
        repo_allowlist={repo},
    )
    labels, refusals = guard.check(repo, labels, verdict)
    notes += refusals

    if mode == "apply" and labels:
        labels, existence_notes = filter_existing(labels, repo, create_missing)
        notes += existence_notes

    for note in notes:
        emit(f"  note: {note}")

    if mode == "apply" and labels:
        applied = github.add_labels(repo, number, labels)
        guard.record_write()
        emit(f"  applied: {', '.join(applied)}")
    elif mode == "comment":
        url = github.add_comment(repo, number, comment_body(decision, verdict, labels, notes))
        emit(f"  commented: {url}")
    else:
        emit(f"  dry run, would apply: {', '.join(labels) or '(none)'}")

    summary(comment_body(decision, verdict, labels, notes))
    return 0
