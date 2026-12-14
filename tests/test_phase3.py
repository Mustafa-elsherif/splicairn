import asyncio
import json
import os
import sqlite3
import threading

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from splicairn import Engine
from splicairn.cli import main
from splicairn.policy import plan
from splicairn.protocol import server
from splicairn.python_links import bindings, fingerprint
from splicairn.security import read_checked
from splicairn.transfer import load, new_key


def test_selection_does_not_hash_irrelevant_code(engine, monkeypatch):
    from splicairn import store

    (engine.root / "module.py").write_text("def other(): pass")
    engine.index()
    with engine.db(True) as db:
        for i in range(520):
            engine._put(
                db, "event", "log", f"part{i} complete", "test", 1, None, "", None
            )
    engine.remember("instruction", "privacy", "Keep local.")
    calls = []
    original = store.source_bytes

    def read(*args):
        calls.append(args[1])
        return original(*args)

    monkeypatch.setattr(store, "source_bytes", read)
    assert "Keep local" in engine.context("part7", 128)["text"]
    assert not calls
    engine.remember("decision", "scope", "Use part7")
    engine.remember("decision", "scope", "Use part8")
    assert all(r["kind"] != "decision" for r in engine.search("part7"))
    file = engine.root / "module.py"
    engine.remember("instruction", "anchor", "Verify data.", anchor=file.name)
    file.write_text("def other(): return 0")
    with pytest.raises(ValueError, match="stale"):
        engine.context("part7")


def test_rollback_and_reopen(engine):
    with pytest.raises(sqlite3.OperationalError), engine.db(True) as db:
        engine._put(db, "fact", "key", "not committed", "test", 1, None, "", None)
        raise sqlite3.OperationalError("interrupted")
    assert not Engine(engine.root, models=None).history()


def test_adaptive_exact_and_portable_history(engine, monkeypatch):
    first = engine.root / "core.py"
    first.write_text("def send_mail(user): return len(user) + 3")
    engine.index()

    def fail():
        pytest.fail("unnecessary model load")

    monkeypatch.setattr(engine, "model", fail)
    hits = engine.search("send_mail", mode="adaptive")
    assert hits[0]["trace"]["route"] == "exact symbol"
    first.write_text("def dispatch_mail(user): return len(user) + 3")
    update = engine.index()
    assert update["rename_candidates"][0]["old"] == "send_mail"
    assert engine.index(rebuild=True)["indexed"] == 1
    assert not engine.search("send_mail", mode="lexical", kind="decision")


def test_import_resolution_and_shadowing(engine):
    (engine.root / "helpers.py").write_text("def parse(x): return x")
    (engine.root / "other.py").write_text("def parse(x): return str(x)")
    caller = engine.root / "caller.py"
    caller.write_text("from helpers import parse as read\ndef run(x): return read(x)")
    engine.index()

    def calls():
        return [
            (engine.evidence(i)["topic"], engine.evidence(j)["anchor"])
            for i, j, k in engine.network()["edges"]
            if k == "imported call"
        ]

    assert calls() == [("run", "helpers.py")]
    caller.write_text(
        "from helpers import parse as read\ndef run(x,read): return read(x)"
    )
    engine.index()
    assert not calls()
    assert bindings("a.py", "from m import *\nf()") == {}
    assert bindings("a.py", "def broken( ") == {}
    assert fingerprint("def f(): pass", "f") is None
    assert fingerprint("def bad(", "f") is None
    assert fingerprint("x=3", "x") is None


def test_guard_keeps_rules(engine):
    engine.remember("instruction", "privacy", "No logging")
    engine.remember("decision", "queue policy", "Keep pending jobs")
    pkt = engine.context("queue policy cost", strict=True, compact=True)
    assert (
        pkt["abstained"]
        and "No logging" in pkt["text"]
        and "pending" not in pkt["text"]
    )
    assert pkt["support"]["missing"] == ["cost"]
    assert pkt["budget"] <= pkt["requested_budget"]
    assert not engine.context("queue policy", strict=True)["abstained"]
    assert (
        engine.context("previous queue policy", strict=True)["support"]["reason"]
        == "inspect timeline"
    )
    engine.remember("decision", "queue policy", "Stop pending jobs")
    assert (
        engine.context("queue policy", strict=True)["support"]["reason"] == "conflict"
    )
    assert plan("هل الخدمة تعمل").multilingual
    assert plan("function import").intent == "code"


def test_transfer_authenticated_and_ordered(engine, tmp_path):
    key = tmp_path / "key"
    target = tmp_path / "protected"
    new_key(key)
    with pytest.raises(FileExistsError):
        new_key(key)
    engine.remember("fact", "queue choice", "Approved backlog", sequence=7)
    engine.export(target, key_file=key)
    assert b"Approved backlog" not in target.read_bytes()
    with pytest.raises(ValueError, match="required"):
        load(target, None)
    root = tmp_path / "fresh"
    root.mkdir()
    e = Engine(root, models=None)
    e.transfer(target, trusted=True, key_file=key)
    assert e.history()[0]["sequence"] == 7
    with pytest.raises(ValueError, match="Sequence"):
        e.transfer(target, trusted=True, key_file=key)
    content = bytearray(target.read_bytes())
    content[-1] ^= 1
    target.write_bytes(content)
    with pytest.raises(ValueError, match="authentication"):
        e.transfer(target, trusted=True, key_file=key)
    assert len(e.history()) == 1
    target.write_bytes(b"{}")
    with pytest.raises(ValueError, match="encrypted"):
        load(target, key)
    key.write_bytes(b"too short")
    with pytest.raises(ValueError, match="32-byte"):
        engine.export(tmp_path / "another", key_file=key)


def test_file_caps_and_hardlinks(tmp_path):
    path = tmp_path / "a"
    path.write_bytes(b"1234")
    with pytest.raises(ValueError):
        read_checked(path, 3)
    os.link(path, tmp_path / "b")
    with pytest.raises(ValueError):
        read_checked(path, 4)


def test_checkpoint_cancel_before_commit(engine, monkeypatch):
    event = threading.Event()
    original = engine._put

    def interrupt(*args):
        result = original(*args)
        event.set()
        return result

    monkeypatch.setattr(engine, "_put", interrupt)
    for _ in range(2):
        with pytest.raises(RuntimeError, match="cancelled"):
            engine.checkpoint("done", "todo", cancelled=event)
    assert not engine.history()


@pytest.mark.asyncio
async def test_mcp_cancelled_checkpoint(engine, monkeypatch):
    ready = threading.Event()
    finished = threading.Event()

    def wait(*args, cancelled):
        ready.set()
        if cancelled.wait(4):
            finished.set()

    monkeypatch.setattr(engine, "checkpoint", wait)
    m = server(engine, write=True)
    task = asyncio.create_task(
        m.call_tool("checkpoint", {"completed": "done", "pending": "review"})
    )
    assert await asyncio.to_thread(ready.wait, 3)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert await asyncio.to_thread(finished.wait, 3)
    with pytest.raises(ValueError):
        await m.call_tool("project_context", {"query": "test", "strict": 1})


def test_cli_transfer_and_completion(engine, tmp_path, capsys, monkeypatch):
    def run(*args):
        monkeypatch.setattr(
            "sys.argv",
            ["splicairn", "--lexical", "--root", str(engine.root), *map(str, args)],
        )
        main()
        return capsys.readouterr().out

    key = tmp_path / "k"
    data = tmp_path / "t"
    assert "timeline" in run("completion", "bash")
    assert json.loads(run("keygen", key))["created"]
    with pytest.raises(SystemExit):
        run("keygen", engine.root / "key")
    engine.remember("event", "build", "done")
    assert json.loads(run("export", data, "--key-file", key))["exported"] == 1
    assert json.loads(run("import", data, "--trust", "--key-file", key))
    assert json.loads(run("context", "unknown", "--strict", "--compact"))["abstained"]
    assert json.loads(run("index", "--rebuild"))["indexed"] == 0


@given(st.text(max_size=200))
@settings(deadline=None, max_examples=80)
def test_source_fragment_fuzz(text):
    assert isinstance(bindings("pkg/lib.py", text), dict)
    assert fingerprint(text, "fn") is None or text.strip()


def test_scoped_context_keeps_global_rules(engine, monkeypatch, capsys):
    import json

    from splicairn.cli import main

    engine.remember("instruction", "security", "Keep records private.")
    engine.remember("decision", "retention/blue", "Archive after seven days.")
    engine.remember("decision", "other", "Archive after ten days.")
    monkeypatch.setattr(
        "sys.argv",
        [
            "splicairn",
            "--lexical",
            "--root",
            str(engine.root),
            "context",
            "archive",
            "--scope",
            "Retention",
        ],
    )
    main()
    packet = json.loads(capsys.readouterr().out)
    assert (
        "private" in packet["text"]
        and "seven" in packet["text"]
        and "ten days" not in packet["text"]
    )
    assert engine.context("archive", scope="unknown")["abstained"]
