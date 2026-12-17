import threading

import pytest

from splicairn.project import overview, review, watch


def test_refresh_review_and_revalidation(engine, monkeypatch):
    r = engine.root
    assert overview(engine)["total"] == 0
    (r / "package.json").write_text('{"dependencies":{"express":"^4"}}')
    (r / "tests").mkdir()
    (r / "tests/test_one.py").write_text("def test_one(): pass")
    p = r / "AGENTS.md"
    p.write_text("Instruction[logging]: Never log payloads\nTask[one]: Run tests")
    (r / "ignored.py").write_text("pass")
    (r / ".gitignore").write_text("ignored.py")
    (r / "secrets.py").write_text("pass")
    (r / "public.py").write_text("password = '123456'")
    assert engine.index(active=True)["indexed"] == 3
    state = overview(engine)
    assert {i["role"] for i in state["inventory"]} == {"config", "convention", "test"}
    assert state["inventory"][0]["dependencies"] == ["express"]
    assert not any(x["kind"] == "instruction" for x in engine.history())
    with monkeypatch.context() as m:
        from splicairn.code import source_bytes

        def unexpected(root, path):
            if path == "public.py":
                return source_bytes(root, path)
            pytest.fail("Unchanged source read")

        m.setattr("splicairn.code.source_bytes", unexpected)
        assert engine.index(active=True)["reused"] == 3
    a, b = state["pending"]
    assert review(engine, b["id"], False)["state"] == "rejected"
    with pytest.raises(ValueError):
        review(engine, b["id"], True)
    p.write_text("Instruction[logging]: Never log users")
    with pytest.raises(ValueError):
        review(engine, a["id"], True)
    assert engine.index(active=True)["indexed"] == 1
    c = overview(engine)["pending"][0]
    ident = review(engine, c["id"], True)["id"]
    assert engine.evidence(ident)["kind"] == "instruction"
    p.unlink()
    assert engine.index(active=True)["removed"] == 1
    assert engine.evidence(ident)["status"] == "stale"
    assert overview(engine)["recent"][0]["operation"] == "removed"


def test_watch_upgrade_and_cancel(engine):
    stop = threading.Event()
    (engine.root / "x.py").write_text("def hello(): pass")
    engine.index()
    stream = watch(engine, stop)
    assert next(stream)["indexed"] == 0
    assert overview(engine)["total"] == 1
    stop.set()
    assert list(stream) == []
    with pytest.raises(RuntimeError):
        engine.index(active=True, cancelled=stop)
    with pytest.raises(ValueError):
        next(watch(engine, stop, 1))
    assert engine.status()["integrity"] == "ok"
