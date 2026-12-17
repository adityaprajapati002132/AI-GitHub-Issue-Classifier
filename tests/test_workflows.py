"""The workflows are part of the deployment, so they get checked too.

A YAML typo or a missing permission is the kind of thing you otherwise
discover by pushing to main and watching an Action fail.

.github/workflows/ is currently gitignored, so a fresh clone will not have
these files at all. The whole module skips in that case rather than failing on
something the checkout was never given.
"""

from __future__ import annotations

import pytest

from ghtriage import paths

yaml = pytest.importorskip("yaml")

WORKFLOWS = paths.project_root() / ".github" / "workflows"

pytestmark = pytest.mark.skipif(
    not WORKFLOWS.is_dir(),
    reason="no .github/workflows in this checkout (it is gitignored)",
)


def load(name: str) -> dict:
    # YAML 1.1 parses a bare `on:` key as boolean True; GitHub reads the raw text.
    data = yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))
    data["on"] = data.get("on", data.get(True))
    return data


def test_both_workflows_exist():
    assert {p.name for p in WORKFLOWS.glob("*.yml")} == {"triage.yml", "evals.yml"}


def test_triage_fires_on_new_issues():
    workflow = load("triage.yml")
    assert "opened" in workflow["on"]["issues"]["types"]
    assert "workflow_dispatch" in workflow["on"]


def test_triage_asks_for_the_least_permission_it_can():
    permissions = load("triage.yml")["permissions"]
    assert permissions["issues"] == "write"
    assert permissions["contents"] == "read"
    assert "packages" not in permissions and "actions" not in permissions


def test_triage_needs_the_api_key_secret():
    body = (WORKFLOWS / "triage.yml").read_text(encoding="utf-8")
    assert "secrets.TYPESAFE_API_KEY" in body
    assert "JEV_TRIAGE_MODE" in body     # mode is a variable, not a commit


def test_evals_runs_offline_tests_before_spending_tokens():
    workflow = load("evals.yml")
    assert workflow["jobs"]["live"]["needs"] == "offline"
    assert workflow["permissions"] == {"contents": "read"}


def test_evals_keeps_fork_pull_requests_off_the_live_job():
    condition = load("evals.yml")["jobs"]["live"]["if"]
    assert "pull_request" in condition and "head.repo.full_name" in condition
