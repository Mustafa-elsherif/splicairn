import os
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


def test_manifests_and_ignored_changes(engine):
    from splicairn.project import dependencies

    assert dependencies(
        "pyproject.toml", b'[project]\ndependencies=["numpy>=1","requests"]'
    ) == ["numpy", "requests"]
    assert dependencies("go.mod", b"require example.org/lib v1.0") == [
        "example.org/lib"
    ]
    assert dependencies("Cargo.toml", b'[dependencies]\nserde="1"') == ["serde"]
    assert dependencies("requirements.txt", b"flask==2\nhttps://example.org/file") == [
        "flask"
    ]
    assert dependencies("package.json", b"oops") == []
    with pytest.raises(ValueError):
        review(engine, 1, True)
    with pytest.raises(ValueError):
        review(engine, True, True)
    root = engine.root
    doc = root / "guide.md"
    doc.write_text("Decision[alpha]: choose one")
    engine.index(active=True)
    import os

    os.utime(doc, (1000000000, 1000000000))
    assert engine.index(active=True)["indexed"] == 0
    assert len(overview(engine)["pending"]) == 1
    (root / ".gitignore").write_text("guide.md")
    assert engine.index(active=True)["removed"] == 1
    assert not overview(engine)["pending"] and not engine.history()


def test_concurrent_approval_and_isolation(engine, tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    (engine.root / "notes.md").write_text("Requirement[api]: Return 204")
    engine.index(active=True)
    item = overview(engine)["pending"][0]

    def approve(_):
        try:
            return review(engine, item["id"], True)["state"]
        except ValueError:
            return "rejected"

    with ThreadPoolExecutor(4) as pool:
        assert sorted(pool.map(approve, range(4))) == ["rejected"] * 3 + ["stored"]
    other = tmp_path / "other"
    other.mkdir()
    isolated = Engine(other, models=None)
    assert plan_task(isolated, "api")["abstained"]
    assert "204" in plan_task(engine, "api")["text"]
    assert not overview(isolated)["recent"]


def test_typed_transfer(engine, tmp_path):
    import json

    from splicairn.continuity import parse_record

    with pytest.raises(ValueError):
        engine.remember("handoff", "h", "untyped")
    with pytest.raises(ValueError):
        parse_record("[]garbage")
    with pytest.raises(ValueError):
        append(engine, "unknown", {})
    with pytest.raises(ValueError):
        append(engine, "handoff", {})
    with pytest.raises(ValueError):
        append(engine, "outcome", {})
    report = dict.fromkeys(HANDOFF, "no outstanding issues")
    append(engine, "handoff", report)
    dest = tmp_path / "handoff.json"
    engine.export(dest)
    data = json.loads(dest.read_text())
    root = tmp_path / "new"
    root.mkdir()
    fresh = Engine(root, models=None)
    fresh.transfer(dest, trusted=True)
    assert latest(fresh)["handoff"] == report
    for kind in ["outcome", "handoff"]:
        data["records"][0].update(kind=kind, body="{}")
        dest.write_text(json.dumps(data))
        with pytest.raises(ValueError):
            fresh.transfer(dest, trusted=True)


def test_active_commands(engine, monkeypatch, capsys):
    import io
    import json

    from splicairn.cli import main

    def run(*args):
        monkeypatch.setattr(
            "sys.argv", ["splicairn", "--root", str(engine.root), "--lexical", *args]
        )
        main()
        return capsys.readouterr().out

    (engine.root / "decisions.md").write_text("Decision[retry]: wait 2s")
    assert json.loads(run("refresh"))["indexed"] == 1
    i = json.loads(run("project"))["pending"][0]["id"]
    assert "stored" in run("review", str(i), "approve")
    assert "wait 2s" in run("--pretty", "plan", "retry")
    assert "advisory" in run("guard", "write", "src/demo")
    monkeypatch.setattr(
        "sys.stdin", io.StringIO(json.dumps(dict.fromkeys(HANDOFF, "abc")))
    )
    assert "stored" in run("handoff")
    assert "abc" in run("latest")


@pytest.mark.asyncio
async def test_events_stdio(engine):
    import json
    import os
    import sys

    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    keys = (
        "PYTHONPATH",
        "SPLICAIRN_HOME",
        "TEMP",
        "TMP",
        "PYTHONUTF8",
        "PYTHONDONTWRITEBYTECODE",
        "PIP_NO_INDEX",
        "PIP_DISABLE_PIP_VERSION_CHECK",
        "GIT_ALLOW_PROTOCOL",
        "GIT_LFS_SKIP_SMUDGE",
        "GIT_NO_LAZY_FETCH",
        "HF_HUB_OFFLINE",
        "HF_DATASETS_OFFLINE",
        "TRANSFORMERS_OFFLINE",
        "UV_OFFLINE",
        "UV_PYTHON_DOWNLOADS",
        "UV_NO_SYNC",
    )
    params = StdioServerParameters(
        command=sys.executable,
        args=[
            "-m",
            "splicairn",
            "--lexical",
            "--root",
            str(engine.root),
            "mcp",
            "--allow-events",
        ],
        env={k: os.environ[k] for k in keys if k in os.environ},
    )
    engine.remember("decision", "queue", "Drain jobs")
    async with stdio_client(params) as streams, ClientSession(*streams) as client:
        await client.initialize()
        assert "Drain jobs" in str(
            (await client.call_tool("task_plan", {"query": "queue"})).content
        )
        assert not (
            await client.call_tool(
                "record_event",
                {
                    "kind": "handoff",
                    "record": json.dumps(dict.fromkeys(HANDOFF, "jobs")),
                },
            )
        ).isError
        assert (
            await client.call_tool(
                "record_event", {"kind": "instruction", "record": "{}"}
            )
        ).isError
    assert latest(engine)["handoff"]["objective"] == "jobs"


def test_do_not_promote_newly_excluded_files(engine):
    d = engine.root / "docs"
    d.mkdir()
    (d / "rules.md").write_text("Instruction[logs]: redact sensitive fields")
    engine.index(active=True)
    ident = overview(engine)["pending"][0]["id"]
    (engine.root / ".gitignore").write_text("docs/")
    with pytest.raises(ValueError, match="excluded"):
        review(engine, ident, True)
    assert not any(r["kind"] == "instruction" for r in engine.history())


def test_finish_is_atomic(engine):
    task = engine.remember("task", "upgrade", "Update version")["id"]
    for bad in [True, -1, None]:
        with pytest.raises(ValueError):
            engine.finish_task(bad, "ok")
    with pytest.raises(ValueError):
        engine.finish_task(task, "password=hidden")
    assert engine.evidence(task)["status"] == "current"
    from splicairn.browser import activity

    closed = activity(
        engine, {"action": "finish", "id": task, "summary": "Updated version"}, True
    )
    assert engine.evidence(task)["status"] == "superseded"
    assert engine.evidence(closed["id"])["previous"] == task
    with pytest.raises(ValueError):
        engine.finish_task(task, "finished again")


def test_strict_planning_and_limits(engine):
    pin = engine.remember("instruction", "checks", "Run tests")["id"]
    claim = engine.remember("decision", "transit", "time 20")["id"]
    assert plan_task(engine, "transit time", strict=True)["ids"] == [pin, claim]
    assert plan_task(engine, "transit fees", strict=True)["ids"] == [pin]
    assert plan_task(engine, "what", strict=True)["abstained"]
    with pytest.raises(ValueError):
        plan_task(engine, " ".join(str(i) for i in range(42)))
    for i in range(82):
        engine.remember("task", str(i), "transit")
    result = plan_task(engine, "transit", strict=True)
    assert result["abstained"] and "Candidate window limited" in result["warnings"]
    assert any(reason == "selection limit" for _, reason in result["excluded"])


def test_suggestions_require_local_models(engine):
    from splicairn.planner import suggest_topics

    assert not suggest_topics(engine, "travel")["topics"]
    engine.remember("fact", "car", "drive")
    with pytest.raises(ValueError):
        suggest_topics(engine, "automobile")


@pytest.mark.skipif(
    not os.getenv("SPLICAIRN_TEST_MODELS"), reason="requires cached MiniLM"
)
def test_local_suggestions(engine):
    from splicairn.neural import Models
    from splicairn.planner import suggest_topics

    engine.models = Models(device="cpu")
    engine.remember("decision", "transport", "A car uses electricity from its battery.")
    engine.remember("decision", "produce", "Oranges are harvested in winter.")
    engine.remember("decision", "retired", "car engine")
    engine.remember("decision", "retired", "old car")
    result = suggest_topics(engine, "electric vehicle")
    assert [t["topic"] for t in result["topics"]] == ["transport", "produce"]
    assert suggest_topics(engine, "electric vehicle") == result
    assert plan_task(engine, "electric vehicle")["topic"] is None


def test_snapshot_hides_partial_graph_and_validates_conflicts(engine):
    engine.remember("decision", "limits", "10")
    with engine.db(True) as db:
        db.executemany(
            "INSERT INTO docs(kind,topic,body,source,session,created,confidence) VALUES('event',?,'test','sample','a',1,1)",
            [(str(i),) for i in range(1200)],
        )
    last = engine.remember("decision", "limits", "20")
    snapshot = engine.fieldbook()
    assert snapshot["status"]["partial"] and len(snapshot["rows"]) == 1200
    assert snapshot["rows"][0]["id"] == last["id"]
    assert snapshot["rows"][0]["status"] == "conflict"
    assert snapshot["status"]["counts"] == {"current": 1199, "conflict": 1}
    assert snapshot["graph"] == engine.network(limit=1200)


def test_verify_and_event_api(engine):
    from splicairn.browser import activity

    (engine.root / "file.md").write_text("Decision[transport]: use webhook")

    def request(action, **params):
        return activity(engine, {"action": action, **params}, True)

    request("refresh")
    assert request("refresh")["reused"] == 1
    assert request("verify")["reused"] == 0
    ident = request("overview")["pending"][0]["id"]
    assert request("review", id=ident, approve=True)["state"] == "stored"
    assert (
        request("handoff", record=dict.fromkeys(HANDOFF, "no change"))["state"]
        == "stored"
    )
    with pytest.raises(ValueError):
        request("topics", query="transport")
    with pytest.raises(ValueError):
        activity(engine, {"action": "verify"}, False)


def test_cli_finish_watch_and_topics(engine, monkeypatch, capsys):
    import sys

    from splicairn.cli import main

    def cli(*args):
        monkeypatch.setattr(
            sys, "argv", ["splicairn", "--root", str(engine.root), "--lexical", *args]
        )
        main()
        return capsys.readouterr().out

    assert "topics" in cli("topics", "shipping")
    t = engine.remember("task", "cache", "clear cache")
    assert "stored" in cli("finish", str(t["id"]), "cleared")

    def stop(*args):
        yield {"indexed": 0}
        raise KeyboardInterrupt()

    monkeypatch.setattr("splicairn.project.watch", stop)
    result = cli("watch")
    assert "indexed" in result and "stopped" in result


def test_dispatch_topic_uses_full_title(tmp_path):
    from splicairn.sample import seed

    root = tmp_path / "Dispatch"
    seed(root)
    project = Engine(root, models=None)
    project.index(active=True)
    packet = plan_task(project, "retry policy", strict=True)
    assert packet["topic"] == "retry policy" and packet["routing"] == "inferred"
    assert "30 second" in packet["text"] and not packet["review_required"]
    unsupported = plan_task(project, "retry policy pricing", strict=True)
    assert unsupported["abstained"] and "pricing" in unsupported["missing"]
    project.remember("decision", "retry", "check other targets")
    assert plan_task(project, "retry policy")["topic"] == "retry policy"
    assert plan_task(project, "update retry policy")["abstained"]
