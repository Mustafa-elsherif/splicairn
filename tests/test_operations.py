import hashlib
import json
import os

import pytest
import requests

from splicairn import neural
from splicairn.cli import main
from splicairn.protocol import server


def test_verified_download_cache_and_failed_repair(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLICAIRN_MODELS", str(tmp_path))
    body = b"local integrity fixture"
    checksum = hashlib.sha256(body).hexdigest()
    monkeypatch.setitem(
        neural.SPEC,
        "fixture",
        {"repo": "example", "revision": "abc", "files": {"onnx/model.bin": checksum}},
    )
    calls = []

    def fetch(self, url, **kwargs):
        assert self.trust_env is False and kwargs["stream"]
        calls.append(url)
        result = requests.Response()
        result.status_code = 200
        result._content = body if len(calls) == 1 else b"corrupt"
        result._content_consumed = True
        return result

    monkeypatch.setattr(requests.Session, "get", fetch)
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    with pytest.raises(FileNotFoundError, match="Offline mode"):
        neural.install(["fixture"])
    assert not calls
    # Only the in-memory response stub below may serve a cache miss.
    monkeypatch.setattr(neural, "_offline", lambda: False)
    neural.install(["fixture"])
    path = tmp_path / "fixture/onnx/model.bin"
    assert path.read_bytes() == body
    neural.install(["fixture"])
    assert len(calls) == 1
    path.write_bytes(b"old")
    with pytest.raises(ValueError, match="integrity"):
        neural.install(["fixture"])
    assert path.read_bytes() == b"old"
    assert list(path.parent.parent.iterdir()) == [path.parent]
    assert not neural.verified(path, "bad")
    with pytest.raises(FileNotFoundError):
        neural.Models(device="cpu")


def test_guided_first_use_and_cleanup(isolate, monkeypatch, capsys, tmp_path):
    monkeypatch.setenv("SPLICAIRN_MODELS", str(tmp_path / "absent"))
    monkeypatch.setenv("SPLICAIRN_PROFILE", "mini")

    def run(*args):
        monkeypatch.setattr(
            "sys.argv", ["splicairn", "--lexical", "--root", str(isolate), *args]
        )
        main()
        return capsys.readouterr().out

    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    with pytest.raises(SystemExit):
        run("start")
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    choices = iter(["", "s"])
    monkeypatch.setattr("builtins.input", lambda _: next(choices))
    assert json.loads(run("start"))["cancelled"]
    assert json.loads(run("start"))["files"] == 2
    assert not json.loads(run("doctor"))["ready"]
    assert json.loads(run("status"))["integrity"] == "ok"
    packet = json.loads(run("resume", "retry policy"))
    assert "30 second" in packet["context"]["text"]
    handoff = json.loads(run("checkpoint", "checked", "verify again"))
    key = str(handoff["id"])
    assert "verify again" in run("evidence", key)
    assert json.loads(run("forget", key))["deleted"] == handoff["id"]
    assert "verify again" not in run("history")
    with pytest.raises(SystemExit):
        run("evidence", key)
    with pytest.raises(SystemExit):
        run("sample")
    with pytest.raises(SystemExit):
        run("models", "unknown")


def test_file_boundaries_and_schema_refusal(engine, tmp_path):
    file = engine.root / "one.py"
    file.write_text("print('ok')")
    with pytest.raises(ValueError):
        type(engine)(file, models=None)
    for name in ("password.py", "private.key.py"):
        (engine.root / name).write_text("print('excluded')")
    (engine.root / "large.py").write_text("x" * 8000)
    assert engine.index()["skipped"] == 3
    for operation in (
        lambda: engine.network(limit=0),
        lambda: engine.evidence(True),
        lambda: engine.timeline(before=0),
        lambda: engine.search("test", k=False),
        lambda: engine.context("retry", budget=0),
    ):
        with pytest.raises(ValueError):
            operation()
    with engine.db(True) as db:
        db.execute("PRAGMA user_version=99")
    with pytest.raises(RuntimeError, match="Newer schema"):
        type(engine)(engine.root, models=None)


def test_nonmatching_decision_still_blocks_transfer_of_stale_anchor(engine, tmp_path):
    file = engine.root / "note.md"
    file.write_text("one")
    engine.remember("instruction", "review", "Always review.", anchor=file.name)
    file.write_text("two")
    with pytest.raises(ValueError, match="mandatory"):
        engine.export(tmp_path / "blocked")
    assert not (tmp_path / "blocked").exists()


def test_delete_and_late_assembly(engine):
    record = engine.remember("event", "rollout", "Review telemetry")
    hits = engine.search("rollout")
    engine.forget(record["id"])
    packet = engine._assemble("rollout", 128, hits)
    assert packet["abstained"] and packet["omissions"] == [
        [record["id"], "revision changed"]
    ]
    with pytest.raises(ValueError):
        engine.forget(record["id"])
    with engine.db() as db:
        assert not db.execute(
            "SELECT rowid FROM terms WHERE terms MATCH 'rollout'"
        ).fetchall()


@pytest.mark.asyncio
async def test_guarded_mcp_and_errors(engine, monkeypatch):
    engine.remember("decision", "delay policy", "Use a timer")
    client = server(engine, write=True)
    result = await client.call_tool(
        "project_context",
        {"query": "delay policy price", "adaptive": True, "strict": True},
    )
    assert "insufficient detail" in str(result)
    assert "Use a timer" not in str(result)
    assert "delay policy" in str(
        await client.call_tool("memory_timeline", {"scope": "delay policy"})
    )
    assert "stored" in str(
        await client.call_tool("checkpoint", {"completed": "read", "pending": "test"})
    )

    def fail(*args):
        raise OSError("protected path")

    monkeypatch.setattr(engine, "evidence", fail)
    with pytest.raises(Exception, match="doctor") as error:
        await client.call_tool("evidence", {"id": 1})
    assert "protected path" not in str(error.value)


@pytest.mark.skipif(
    not os.getenv("SPLICAIRN_TEST_PROFILES"), reason="requires cached quantized encoder"
)
def test_profile_selection_and_cache(engine, monkeypatch):
    monkeypatch.setenv("SPLICAIRN_PROFILE", "code")
    neural.load.cache_clear()
    engine.models = "auto"
    assert neural.load() is neural.load()
    engine.remember("event", "timeout", "Retries use a network timeout.")
    assert engine.search("timeout", mode="adaptive")[0]["trace"]["backend"] == "mini"
    (engine.root / "queue.py").write_text("def timeout(seconds): return seconds")
    engine.index()
    direct = engine.search("timeout function", kind="code", mode="adaptive")
    assert (
        direct
        and direct[0]["trace"]["route"] == "standalone"
        and direct[0]["trace"]["logit"] is None
    )
    assert engine.search("network timeout")
    neural.load.cache_clear()
