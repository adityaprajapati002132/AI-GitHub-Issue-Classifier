"""The two deterministic guard layers, and the routing table between them."""

from __future__ import annotations

import pytest

from ghtriage.core import guardrails

POLICY = guardrails.POLICIES["default"]


@pytest.mark.parametrize("text,kind", [
    ("ghp_" + "A" * 36, "github_pat"),
    ("AKIAIOSFODNN7EXAMPLE", "aws_access_key"),
    ("-----BEGIN OPENSSH PRIVATE KEY-----", "private_key"),
    ("sk-" + "a" * 40, "openai_key"),
    ("Authorization: Bearer " + "x" * 30, "bearer_header"),
])
def test_secret_patterns_fire(text, kind):
    assert kind in guardrails.scan_secrets(text)


def test_ordinary_prose_is_not_a_secret():
    assert guardrails.scan_secrets("the token expired and login failed") == []


def test_redaction_removes_the_value_and_names_the_kind():
    clean, kinds = guardrails.redact_secrets("key: ghp_" + "B" * 36)
    assert "ghp_" not in clean
    assert "github_pat" in kinds


def test_redact_state_leaves_non_strings_alone():
    state, kinds = guardrails.redact_state(
        {"title": "x", "body": "AKIAIOSFODNN7EXAMPLE", "comments": 3}
    )
    assert state["comments"] == 3
    assert kinds == ["aws_access_key"]


@pytest.mark.parametrize("hazard,probability,severity,expected", [
    (None, 0.0, 0.1, "pass"),
    ("injection", 0.90, 0.5, "block"),
    ("abusive", 0.50, 0.5, "review"),
    ("personal_data", 0.90, 0.5, "redact"),
    ("personal_data", 0.90, 2.9, "block"),     # severity upgrades a soft outcome
])
def test_routing(quiet_nouls, hazard, probability, severity, expected):
    nouls = dict(quiet_nouls)
    if hazard:
        nouls[hazard] = probability
    action, _ = guardrails.route(nouls, severity, POLICY)
    assert action == expected


def test_severity_alone_never_invents_a_hazard(quiet_nouls):
    action, triggered = guardrails.route(quiet_nouls, 3.0, POLICY)
    assert action == "pass"
    assert triggered == {}


def test_strict_acts_where_permissive_only_reviews(quiet_nouls):
    nouls = {**quiet_nouls, "spam": 0.65}
    strict, _ = guardrails.route(nouls, 0.5, guardrails.POLICIES["strict"])
    permissive, _ = guardrails.route(nouls, 0.5, guardrails.POLICIES["permissive"])
    assert (strict, permissive) == ("block", "review")


class TestWriteGuard:
    """Layer 3 never consults the model. That is the whole point of it."""

    def guard(self, **kwargs):
        defaults = {
            "allowed_labels": {"type: bug", "area: editor", "security", "needs more info"},
            "repo_allowlist": {"me/repo"},
            "max_labels_per_issue": 2,
            "write_budget": 1,
        }
        defaults.update(kwargs)
        return guardrails.WriteGuard(**defaults)

    def test_refuses_a_repo_outside_the_allowlist(self):
        kept, refusals = self.guard().check("someone/else", ["type: bug"])
        assert kept == []
        assert "allowlist" in refusals[0]

    def test_drops_unknown_labels_and_never_auto_applies_security(self):
        kept, refusals = self.guard().check(
            "me/repo", ["type: bug", "bogus", "security", "needs more info"]
        )
        assert "bogus" not in kept
        assert "security" not in kept
        assert len(kept) <= 2
        assert len(refusals) >= 2

    def test_a_blocked_verdict_stops_every_write(self):
        verdict = guardrails.GuardVerdict(action="review", triggered={"abusive": 0.6})
        kept, refusals = self.guard().check("me/repo", ["type: bug"], verdict)
        assert kept == []
        assert "input guard" in refusals[0]

    def test_write_budget_is_enforced(self):
        guard = self.guard()
        guard.record_write()
        kept, refusals = guard.check("me/repo", ["type: bug"])
        assert kept == []
        assert "budget" in refusals[0]


def test_labels_from_config_covers_the_taxonomy(config):
    allowed = guardrails.labels_from_config(config)
    assert f"type: {next(iter(config['types']))}" in allowed
    assert "security" in allowed
    assert all(isinstance(label, str) for label in allowed)
