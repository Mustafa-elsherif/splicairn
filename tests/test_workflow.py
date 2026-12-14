import json

from splicairn.workflow import resume


def test_orchestrated_retry(engine, monkeypatch):
    (engine.root / "work.py").write_text("def resume_dispatch(): pass")
    original = engine.index
    attempts = []

    def transient():
        attempts.append(1)
        if len(attempts) == 1:
            raise FileNotFoundError()
        return original()

    monkeypatch.setattr(engine, "index", transient)
    result = resume(engine, "dispatch")
    assert len(attempts) == 2 and result["steps"][-1]["stage"] == "ready"
    assert result["context"]["ids"]
    trace = (engine.home / "last-run.json").read_text()
    assert "dispatch" not in trace and json.loads(trace) == result["steps"]


def test_recovery(engine):
    engine.checkpoint("implemented parser", "review logging")
    result = resume(engine, "absentfooword")
    assert result["steps"][-1]["stage"] == "abstained"
