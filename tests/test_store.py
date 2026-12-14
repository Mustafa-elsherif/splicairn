import concurrent.futures
import sqlite3
import time

import pytest

from splicairn import Engine
from splicairn.sample import seed


def test_versions_and_conflicts(engine):
    a = engine.remember("decision", "cache", "keep Redis")["id"]
    b = engine.remember("decision", "CACHE", "use local disk")
    assert b["state"] == "conflict"
    assert not engine.search("cache")
    engine.forget(b["id"])
    c = engine.remember("decision", "cache", "use sqlite", correct=a)
    assert engine.evidence(a)["status"] == "superseded"
    assert c["version"] == 2 and engine.search("cache")[0]["id"] == c["id"]
    assert engine.evidence(c["id"])["previous"] == a
    with pytest.raises(ValueError):
        engine.remember("decision", "cache", "use disk", correct=a)


def test_exactly_once(engine):
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        ids = list(
            pool.map(
                lambda _: engine.remember("fact", "region", "Cairo")["id"], range(30)
            )
        )
    assert len(set(ids)) == 1 and engine.status()["integrity"] == "ok"


def test_expiry(engine):
    engine.remember("task", "draft", "remove pending patch", ttl=0.01)
    time.sleep(0.02)
    assert not engine.search("patch")
    assert engine.compact()["expired_removed"] == 1


def test_pin_budget(engine):
    engine.remember("instruction", "privacy", "Never log payloads.")
    engine.remember(
        "event", "test", "inspection " + "lorem ipsum " * 100 + ". Retry patch landed."
    )
    with pytest.raises(ValueError):
        engine.context("retry", 32)
    c = engine.context("retry", 150)
    assert "Never log" in c["text"] and "patch" in c["text"] and c["tokens"] <= 150
    engine.remember("instruction", "privacy", "Log everything")
    with pytest.raises(ValueError):
        engine.context("retry")


def test_handoff(isolate, tmp_path):
    seed(isolate)
    e = Engine(isolate, "second", None)
    assert not any("immediately" in r["body"] for r in e.search("retry policy"))
    assert e.search("regression", kind="checkpoint")[0]["session"] == "dispatch-02"
    target = tmp_path / "other"
    target.mkdir()
    t = Engine(target, models=None)
    assert not t.history()
    path = tmp_path / "transfer.json"
    e.export(path)
    with pytest.raises(FileExistsError):
        e.export(path)
    with pytest.raises(ValueError):
        t.transfer(path)
    with pytest.raises(FileNotFoundError):
        t.transfer(path, trusted=True)
    assert t.history() == []
    for name in ("delivery.py", "backoff.py"):
        (target / name).write_bytes((isolate / name).read_bytes())
    t.transfer(path, trusted=True)
    assert t.search("exponential", kind="decision")[0]["anchor"] == "backoff.py"
    assert t.search("regression")[0]["source"] == "import/owner"
    assert not any(r["kind"] == "code" for r in t.history())


def test_interruption(engine):
    with pytest.raises(KeyboardInterrupt), engine.db(True) as db:
        db.execute("INSERT INTO files VALUES('x','y','z')")
        raise KeyboardInterrupt()
    assert engine.status()["files"] == 0


def test_corrupt_database_fails_closed(engine):
    (engine.home / "memory.sqlite3").write_bytes(b"broken" * 60)
    with pytest.raises(sqlite3.DatabaseError):
        engine.status()


def test_long_session(engine):
    for i in range(110):
        engine.remember("event", f"incident {i}", f"daily event route{i}")
    assert engine.search("route22")[0]["topic"] == "incident 22"
    assert engine.context("qzdxcvvvv")["abstained"]


def test_missing_models(engine, monkeypatch, tmp_path):
    monkeypatch.setenv("SPLICAIRN_MODELS", str(tmp_path / "absent"))
    engine.models = "auto"
    from splicairn.neural import load

    load.cache_clear()
    engine.remember("fact", "project", "uses sqlite")
    assert engine.search("sqlite")[0]["trace"]["backend"] == "lexical"
    with pytest.raises(ValueError):
        engine.search("sqlite", mode="dense")
    load.cache_clear()


def test_session_filter(engine):
    engine.remember("event", "deploy", "restart worker")
    assert not engine.search("restart", session="other")
    assert not engine.search("restart", since=time.time() + 10)
    assert not engine.search("restart", kind="fact")
