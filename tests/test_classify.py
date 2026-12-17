"""Guards that exist only on the unattended path."""

from __future__ import annotations

from tests.fakes import decision

from ghtriage.commands import classify

CONFIG = {"areas_tuned_for": "microsoft/vscode",
          "areas": {"editor": "x"}, "types": {"bug": "y"}}
LABELS = ["type: bug", "area: editor", "severity: high"]


def test_area_labels_survive_on_the_repo_they_were_tuned_for():
    kept, notes = classify.filter_area(LABELS, CONFIG, "microsoft/vscode")
    assert kept == LABELS
    assert notes == []


def test_area_labels_are_dropped_on_a_different_repo():
    kept, notes = classify.filter_area(LABELS, CONFIG, "someone/else")
    assert kept == ["type: bug", "severity: high"]
    assert len(notes) == 1
    assert "someone/else" in notes[0]


def test_no_areas_tuned_for_means_no_opinion():
    kept, notes = classify.filter_area(LABELS, {"areas": {}}, "any/repo")
    assert kept == LABELS
    assert notes == []


def test_event_context_reads_the_actions_payload(tmp_path, monkeypatch):
    payload = tmp_path / "event.json"
    payload.write_text('{"issue": {"number": 4242}}', encoding="utf-8")
    monkeypatch.setenv("GITHUB_REPOSITORY", "me/repo")
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(payload))
    assert classify.event_context() == ("me/repo", 4242)


def test_event_context_without_a_payload(monkeypatch):
    monkeypatch.setenv("GITHUB_REPOSITORY", "me/repo")
    monkeypatch.delenv("GITHUB_EVENT_PATH", raising=False)
    assert classify.event_context() == ("me/repo", None)


def test_comment_body_reports_the_decision():
    body = classify.comment_body(decision(), None, ["type: bug"], ["a note"])
    assert "`bug`" in body
    assert "`type: bug`" in body
    assert "a note" in body
    assert "area withheld" in body
