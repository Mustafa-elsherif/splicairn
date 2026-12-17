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


from splicairn.planner import plan_task


def test_planning(engine):
    rule = engine.remember("constraint", "privacy", "Never log secrets")["id"]
    a = engine.remember("decision", "dispatch", "Use 4 retries")["id"]
    b = engine.remember("decision", "billing", "Use 9 retries")["id"]
    engine.remember("task", "dispatch/run", "Update dispatch retry tests")
    (engine.root / "dispatch.py").write_text("def dispatch(): return 0")
    engine.index(active=True)
    p = plan_task(engine, "Update dispatch retries")
    assert p["ids"][:2] == [rule, a] and p["topic"] == "dispatch"
    assert p["recent"][0]["path"] == "dispatch.py" and "return 0" in p["text"]
    assert [b, "outside topic"] in p["excluded"]
    assert not p["review_required"]
    assert plan_task(engine, "billing and dispatch")["abstained"]
    assert plan_task(engine, "billing and dispatch", scope="billing")["ids"] == [
        rule,
        b,
    ]
    for q in ["previous dispatch", "unknown"]:
        assert plan_task(engine, q)["ids"] == [rule]
    tiny = plan_task(engine, "dispatch", byte_limit=60)
    assert tiny["ids"] == [rule] and tiny["warnings"] and tiny["bytes"] <= 60
    with pytest.raises(ValueError):
        plan_task(engine, "dispatch", budget=32)
    engine.remember("constraint", "privacy", "Log everything")
    with pytest.raises(ValueError):
        plan_task(engine, "dispatch")


def test_conflict_and_token_limits(engine):
    class Counter:
        encoder = "test"

        def tokens(self, text):
            return len(text.split())

    engine.models = Counter()
    engine.remember("decision", "a1", "old")
    engine.remember("decision", "a1", "new")
    p = plan_task(engine, "a1 old")
    assert p["abstained"] and p["review_required"] and p["tokens"] == 0
    engine.remember("fact", "total", "words " * 50)
    assert plan_task(engine, "total", budget=32)["abstained"]
    with pytest.raises(ValueError):
        plan_task(engine, "test", scope="/")
    with pytest.raises(ValueError):
        plan_task(engine, "test", budget=True)


from splicairn import Engine
from splicairn.continuity import HANDOFF, append, guard, latest, ranking_preview


def test_policy(engine):
    i = engine.remember("constraint", "deny/install/requests", "Use standard library")[
        "id"
    ]
    engine.remember("instruction", "allow/path/src", "Work under src only")
    assert guard(engine, "install", "requests==2")["warnings"][0]["id"] == i
    assert not guard(engine, "write", "src/x.py")["warnings"]
    for op, target in [
        ("read", "src/.env"),
        ("delete", "src/a"),
        ("write", "src2/a"),
        ("read", "../a"),
    ]:
        assert guard(engine, op, target)["warnings"]
    a = engine.remember("decision", "transport", "old")["id"]
    engine.remember("decision", "transport", "tcp", correct=a)
    assert guard(engine, "decision", "transport")["warnings"][0]["id"] == a
    assert "standard library" in engine.context("transport", 512, mode="focus")["text"]


def test_events(engine):
    assert not latest(engine)["handoff"]
    record = dict.fromkeys(HANDOFF, "none")
    record["objective"] = "Restore dispatch"
    a = append(engine, "handoff", record)["id"]
    other = Engine(engine.root, "second", None)
    assert latest(other, "first")["handoff"] == record
    b = engine.remember("task", "dispatch", "Verify test")["id"]
    event = {
        "task": "dispatch retry",
        "outcome": "success",
        "tests": "passed",
        "missing": "none",
        "conflicts": "none",
        "corrections": "none",
        "selected": [a, b],
        "used": [b],
        "unnecessary": [a],
        "incorrect": [],
    }
    append(other, "outcome", event)
    assert ranking_preview(engine, "dispatch", [a, b]) == [b, a]
    assert ranking_preview(engine, "different", [a, b]) == [a, b]
    for bad in [
        {"used": [a]},
        {"selected": [a, 9999], "used": []},
        {"used": [True]},
        {"outcome": "great"},
    ]:
        with pytest.raises(ValueError):
            append(engine, "outcome", event | bad)
    with pytest.raises(ValueError):
        append(engine, "handoff", record | {"files": "password=abcd123"})
    stop = threading.Event()
    stop.set()
    with pytest.raises(RuntimeError):
        append(other, "handoff", record, cancelled=stop)
    assert latest(other)["session"] == "first"
    engine.forget(a)
    assert latest(other)["handoff"] is None


@pytest.mark.asyncio
async def test_agent_tools(engine):
    import json

    from splicairn.protocol import server

    read = server(engine, True)
    assert "record_event" not in {t.name for t in await read.list_tools()}
    write = server(engine, events=True)
    await write.call_tool(
        "record_event",
        {"kind": "handoff", "record": json.dumps(dict.fromkeys(HANDOFF, "abc"))},
    )
    assert "abc" in str(await read.call_tool("latest_handoff", {}))
    assert "abstained" in str(await read.call_tool("task_plan", {"query": "missing"}))
    assert "Risky" in str(
        await read.call_tool("action_guard", {"operation": "run", "target": "test"})
    )


def test_manage_gate_and_controls(engine):
    from splicairn.browser import activity

    def call(action, **args):
        return activity(engine, {"action": action, **args}, True)

    for action in (
        "forget",
        "save",
        "handoff",
        "refresh",
        "outcome",
        "review",
        "compact",
    ):
        with pytest.raises(ValueError):
            activity(engine, {"action": action}, False)
    assert call("refresh")["indexed"] == 0
    assert call("overview")["manage"]
    a = call("save", topic="email", kind="task", body="check email")["id"]
    assert call("inspect", id=a)["topic"] == "email"
    assert call("plan", query="email")["ids"] == [a]
    assert call("guard", operation="run", target="test")["advisory"]
    assert call("forget", id=a)["deleted"] == a
    assert call("compact")["expired_removed"] == 0
    with pytest.raises(ValueError):
        call("save", kind="code")
