"""The questions, built from config.json.

Nothing here is a prompt. `state` carries the issue; each question carries its
own ask and declares the shape of the answer. All eight are sent in one
request and evaluated in parallel -- the eighth question costs input tokens
but barely any latency, which is why it is worth asking things you are only
mildly curious about.
"""

from __future__ import annotations

from typesafe_sdk import Choice, Noul, Score

# Long issue bodies are mostly stack traces and version tables. Jev accepts 64k
# tokens of state, but latency and cost track input length, so trim.
BODY_LIMIT = 4000


def issue_questions(config: dict) -> dict:
    return {
        "type": Choice(
            instructions="What kind of issue this is",
            criteria=config["types"],
        ),
        "area": Choice(
            instructions="Which part of the product this concerns",
            criteria=config["areas"],
        ),
        "severity": Score(
            instructions="How badly this affects someone trying to use the product",
            criteria=config["severity"],
        ),
        "needs_repro": Noul(
            instructions="The report is missing the steps, version, or environment needed to reproduce it",
        ),
        "actionable": Noul(
            instructions="A maintainer could start work on this today without asking the author anything",
        ),
        "security_sensitive": Noul(
            instructions="This describes a security or privacy exposure",
        ),
        "good_first_issue": Noul(
            instructions="This is small, self-contained, and suitable for a first-time contributor",
        ),
        "duplicate_ish": Noul(
            instructions="This reads like a common recurring complaint rather than a novel report",
        ),
    }


def issue_state(issue: dict) -> dict:
    """Evidence only. No instructions leak in here."""
    body = (issue.get("body") or "").strip()
    if len(body) > BODY_LIMIT:
        body = body[:BODY_LIMIT] + "\n...[truncated]"
    return {
        "title": issue.get("title") or "",
        "body": body or "(no description given)",
        "author_association": issue.get("author_association", "NONE"),
        "reactions": (issue.get("reactions") or {}).get("total_count", 0),
        "comments": issue.get("comments", 0),
    }
