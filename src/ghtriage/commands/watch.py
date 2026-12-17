"""The live loop: poll the repo, screen it, classify it, maybe label it.

Polling uses conditional requests -- GitHub answers 304 when nothing changed,
so a quiet repo costs almost nothing. Per new issue the pipeline is:

    redact secrets (regex)  ->  guardrail battery (Jev)  ->  triage (Jev)
                                        |                       |
                                  block / review            proposed labels
                                   (stop here)                  |
                                                        WriteGuard (code)
                                                                |
                                                          GitHub label write

Two Jev calls per issue, each a few hundred milliseconds, which is the only
reason screening every issue separately is affordable at all.
"""

from __future__ import annotations

import time

from ghtriage.adapters import github
from ghtriage.core import guardrails
from ghtriage.core.questions import issue_state
from ghtriage.core.triage import Decision, triage_issue
from ghtriage.reporting import report


def _emit(text: str) -> None:
    print(text, flush=True)


def process_one(client, repo, issue, questions, policy, *, guard_policy=None,
                write_guard=None, apply_labels=False):
    """Screen, classify, and optionally write. Returns (decision_or_None, verdict)."""
    state = issue_state(issue)
    verdict = None

    if guard_policy:
        state, verdict = guardrails.screen(client, state, guard_policy)
        if verdict.action != "pass":
            _emit(f"{'':9}   guard: {verdict.summary()}")
        if verdict.blocked:
            _emit(f"{'':9}-> not classified, not labelled ({verdict.action})")
            return None, verdict

    decision = triage_issue(client, issue, questions, policy, state=state)
    _emit(report.line(decision))

    if not apply_labels or not decision.labels:
        return decision, verdict

    guard = write_guard or guardrails.WriteGuard()
    writable, refusals = guard.check(repo, decision.labels, verdict)
    for refusal in refusals:
        _emit(f"{'':9}   refused: {refusal}")
    if not writable:
        return decision, verdict

    try:
        applied = github.add_labels(repo, decision.number, writable)
        guard.record_write()
        _emit(f"{'':9}   applied: {', '.join(applied)}")
    except github.GitHubError as exc:
        _emit(f"{'':9}   label write failed: {exc}")

    return decision, verdict


def watch(client, repo, questions, policy, *, interval=30, backfill=0,
          apply_labels=False, max_issues=None, guard_policy=None, write_guard=None):
    decisions: list[Decision] = []
    guard_stops: list = []
    started = time.time()

    issues, etag, headers = github.list_issues(repo, per_page=30)
    issues = issues or []
    _emit(f"watching {repo} - {len(issues)} open issues on the first page, "
          f"rate limit {github.rate_remaining(headers)}")
    _emit(f"guardrails: {guard_policy or 'off'}   "
          f"writes: {'ON' if apply_labels else 'dry run'}")

    backlog = list(reversed(issues[:backfill])) if backfill else []
    seen = {i["number"] for i in issues} - {i["number"] for i in backlog}

    if backfill:
        _emit(f"backfilling the {len(backlog)} most recent, then waiting for new ones\n")
    else:
        _emit(f"polling every {interval}s. Only issues opened from now on are classified.")
        _emit("Ctrl-C for the summary.\n")

    queue = backlog
    try:
        while True:
            for issue in queue:
                if max_issues and len(decisions) + len(guard_stops) >= max_issues:
                    return decisions, guard_stops, time.time() - started
                seen.add(issue["number"])
                decision, verdict = process_one(
                    client, repo, issue, questions, policy,
                    guard_policy=guard_policy, write_guard=write_guard,
                    apply_labels=apply_labels,
                )
                if decision is None:
                    guard_stops.append((issue["number"], verdict))
                else:
                    decisions.append(decision)
                _emit("")

            if max_issues and len(decisions) + len(guard_stops) >= max_issues:
                break

            time.sleep(interval)
            fresh, etag, headers = github.list_issues(repo, per_page=30, etag=etag)
            if fresh is None:
                continue  # 304, nothing new
            queue = [i for i in reversed(fresh) if i["number"] not in seen]
            if queue:
                _emit(f"-- {len(queue)} new, rate limit {github.rate_remaining(headers)} --")
    except KeyboardInterrupt:
        _emit("\ninterrupted")
    except github.RateLimit as exc:
        _emit(f"\n{exc}")

    return decisions, guard_stops, time.time() - started


def run(client, repo, questions, policy, *, model_label="jev-latest", **kwargs):
    decisions, guard_stops, elapsed = watch(client, repo, questions, policy, **kwargs)
    _emit("")
    _emit(report.stats(decisions, elapsed, model_label))
    if guard_stops:
        _emit(f"guard stops: {len(guard_stops)} "
              + ", ".join(f"#{n} ({v.action})" for n, v in guard_stops))
    return decisions
