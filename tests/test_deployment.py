"""Offline integration tests with a stubbed GitHub adapter and scripted Jev responses."""
from tests.fakes import ScriptedClient
from ghtriage.commands import classify
from ghtriage.adapters import github
from ghtriage.core.questions import issue_questions


def test_classify_comment(monkeypatch, config):
    writes = []
    monkeypatch.setattr(github, "get_issue", lambda repo, n: {"number": n, "title": "Export fails"})
    monkeypatch.setattr(github, "add_comment", lambda repo,n,msg: writes.append((repo, n, msg)))
    monkeypatch.setattr(github, "add_labels", lambda *a: (_ for _ in ()).throw(AssertionError()))
    client = ScriptedClient()
    assert classify.classify(client, "owner/project", 7, config=config, mode="comment") == 0
    assert client.calls == 2
    assert len(writes) == 1 and writes[0][:2] == ("owner/project", 7)
    assert "Proposed labels" in writes[0][2]


def test_existing_label_filter(monkeypatch, config):
    repo = "owner/demo"
    cfg = {**config, "repo":repo,"areas_tuned_for":repo}
    data = []
    monkeypatch.setattr(github, "get_issue", lambda r, n: {"number":n, "title":"Missing annotation"})
    monkeypatch.setattr(github, "list_repo_labels",lambda r: {"type: bug"})
    def save(r,n,labels):
        data.append((r,n,labels))
        return labels
    monkeypatch.setattr(github,"add_labels",save)
    assert classify.classify(ScriptedClient(),repo,8,config=cfg,mode="apply")==0
    assert data == [(repo,8,["type: bug"])]


def test_qa_topics(config):
    questions=issue_questions(config)
    assert set(questions["area"].criteria) == {"annotation", "data-quality", "model-training",
        "inference","evaluation","documentation","interface","other"}
