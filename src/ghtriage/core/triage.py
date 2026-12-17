"""One issue -> one typed decision -> a set of proposed labels.

The policy is ordinary Python and every branch is gated on a number Jev
returned. Read it, argue with it, change the thresholds. That auditability is
the thing you cannot get from "ask an LLM to output JSON".
"""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field


@dataclass(frozen=True)
class Policy:
    label_confidence: float = 0.55    # below this we do not claim to know the type/area
    severity_high: float = 2.40       # on the 0..3 rubric
    needs_repro: float = 0.70
    security: float = 0.50            # deliberately twitchy: a false positive is cheap
    good_first: float = 0.75
    duplicate: float = 0.80


@dataclass
class Decision:
    number: int
    title: str
    url: str
    type: str
    type_confidence: float
    type_probabilities: dict
    area: str
    area_confidence: float
    severity: float
    severity_confidence: float
    needs_repro: float
    actionable: float
    security_sensitive: float
    good_first_issue: float
    duplicate_ish: float
    labels: list = field(default_factory=list)
    holds: list = field(default_factory=list)
    latency_ms: float = 0.0
    input_tokens: int = 0

    def as_dict(self) -> dict:
        return asdict(self)


def propose_labels(answers, policy: Policy) -> tuple[list[str], list[str]]:
    """Return (labels to apply, reasons we held something back).

    Edit the label strings to match your repo's taxonomy -- these are the only
    opinionated names in the project.
    """
    labels: list[str] = []
    holds: list[str] = []

    kind = answers["type"]
    if kind.confidence >= policy.label_confidence:
        labels.append(f"type: {kind.choice}")
    else:
        runners = sorted(kind.probabilities.items(), key=lambda kv: -kv[1])[:2]
        holds.append(
            f"type withheld ({kind.confidence:.2f}): "
            + " vs ".join(f"{n} {p:.2f}" for n, p in runners)
        )

    area = answers["area"]
    if area.confidence >= policy.label_confidence:
        labels.append(f"area: {area.choice}")
    else:
        holds.append(f"area withheld ({area.confidence:.2f}, best guess {area.choice})")

    if answers["severity"].score >= policy.severity_high:
        labels.append("severity: high")
    if answers["security_sensitive"].noul >= policy.security:
        labels.append("security")
    if answers["needs_repro"].noul >= policy.needs_repro:
        labels.append("needs more info")
    if answers["good_first_issue"].noul >= policy.good_first:
        labels.append("good first issue")
    if answers["duplicate_ish"].noul >= policy.duplicate:
        holds.append(f"possible duplicate ({answers['duplicate_ish'].noul:.2f}) - not labelled, just flagged")

    return labels, holds


def triage_issue(client, issue: dict, questions: dict, policy: Policy,
                 state: dict | None = None) -> Decision:
    """`state` lets the caller pass an already-screened, already-redacted state
    so the guardrail pass and the triage pass agree on exactly what was read.
    """
    from ghtriage.core.questions import issue_state

    started = time.perf_counter()
    response = client.system_one(state or issue_state(issue), questions)
    latency_ms = (time.perf_counter() - started) * 1000

    a = response.answers
    labels, holds = propose_labels(a, policy)

    return Decision(
        number=issue["number"],
        title=issue.get("title") or "",
        url=issue.get("html_url", ""),
        type=a["type"].choice,
        type_confidence=a["type"].confidence,
        type_probabilities=dict(a["type"].probabilities),
        area=a["area"].choice,
        area_confidence=a["area"].confidence,
        severity=a["severity"].score,
        severity_confidence=a["severity"].confidence,
        needs_repro=a["needs_repro"].noul,
        actionable=a["actionable"].noul,
        security_sensitive=a["security_sensitive"].noul,
        good_first_issue=a["good_first_issue"].noul,
        duplicate_ish=a["duplicate_ish"].noul,
        labels=labels,
        holds=holds,
        latency_ms=latency_ms,
        input_tokens=(response.usage.input_tokens or 0) if response.usage else 0,
    )
