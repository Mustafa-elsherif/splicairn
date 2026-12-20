import json
import shutil
import subprocess

import pytest

from splicairn import capture, home, inbox
from splicairn.browser import activity

needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="git is missing")


def git(root, *args):
    return subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
        ]
        + ["-c", "commit.gpgsign=false", *args],
        check=True,
        capture_output=True,
        env=capture._git_env(),
    )


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def commit(root, subject):
    with (root / "history.txt").open("a", encoding="utf-8") as file:
        file.write(subject + "\n")
    git(root, "add", "history.txt")
    git(root, "commit", "-q", "-m", subject)


def test_checkpoint_lines():
    body = "Completed: Last request: add login\nFiles changed: app.py\nTests: pytest (passed)\nPending: Last error: boom"
    assert home._lines(body) == {
        "request": "add login",
        "files": "app.py",
        "tests": "pytest (passed)",
        "error": "boom",
    }


def test_affected_records():
    rows = [
        {
            "id": 1,
            "kind": "decision",
            "topic": "db",
            "body": "Use SQLite.",
            "anchor": "store.py",
            "status": "current",
        },
        {
            "id": 2,
            "kind": "decision",
            "topic": "ui",
            "body": "Old.",
            "anchor": "store.py",
            "status": "superseded",
        },
        {
            "id": 3,
            "kind": "task",
            "topic": "x",
            "body": "Do.",
            "anchor": "store.py",
            "status": "current",
        },
        {
            "id": 4,
            "kind": "constraint",
            "topic": "net",
            "body": "Offline.",
            "anchor": "",
            "status": "stale",
        },
        {
            "id": 5,
            "kind": "rule",
            "topic": "r",
            "body": "No.",
            "anchor": "other.py",
            "status": "current",
        },
    ]
    hits = home.affected(
        rows, {"store.py": ("abc1234", "2026-01-01", "refactor store")}
    )
    assert [h["id"] for h in hits] == [1, 4]
    assert hits[0]["commit"] == {
        "sha": "abc1234",
        "date": "2026-01-01",
        "subject": "refactor store",
    }
    assert "commit" not in hits[1]


@needs_git
def test_touched_files(isolate):
    isolate.mkdir(parents=True, exist_ok=True)
    assert home.touched(isolate) == {}
    git(isolate, "init", "-q")
    commit(isolate, "first")
    commit(isolate, "second change")
    files = home.touched(isolate)
    assert list(files) == ["history.txt"]
    assert files["history.txt"][2] == "second change"


def test_agent_status(isolate):
    isolate.mkdir(parents=True, exist_ok=True)
    write(
        isolate / ".claude/settings.local.json",
        json.dumps(
            {
                "hooks": {
                    "Stop": [
                        {
                            "hooks": [
                                {
                                    "type": "command",
                                    "command": "python -m splicairn hook stop",
                                }
                            ]
                        }
                    ]
                }
            }
        ),
    )
    write(
        isolate / ".codex/config.toml", "[mcp_servers.splicairn]\ncommand = 'python'\n"
    )
    write(isolate / ".cursor/mcp.json", "{}")
    status = {
        a["name"]: a
        for a in home.agents(isolate, [{"name": "agents", "state": "synced"}])
    }
    assert status["claude-code"]["autopilot"] is True
    assert status["codex"] == {
        "name": "codex",
        "autopilot": None,
        "brief": "synced",
        "mcp": True,
        "verified": True,
    }
    assert status["cursor"]["mcp"] is False and status["cursor"]["verified"] is False
    write(isolate / ".claude/settings.local.json", "not json")
    assert home.agents(isolate, [])[0]["autopilot"] is False


def test_home_action(engine):
    engine.index(active=True)
    engine.checkpoint(
        "Last request: wire login\nFiles changed: app.py",
        "Last test run failed.",
        source="autopilot session 0123456789ab",
    )
    engine.checkpoint("manual note", "later", source="owner")
    data = activity(engine, {"action": "home"}, False)
    assert data["manage"] is False
    (session,) = data["sessions"]
    assert session["session"] == "0123456789ab"
    assert session["request"] == "wire login" and session["files"] == "app.py"
    assert session["captured"] == {}
    assert data["queue"] == [] and data["affected"] == []
    assert {a["name"] for a in data["agents"]} == set(home.AGENTS)
    assert "handoff" in data["latest"]


def test_demo_home_fixture_matches_live_shape(engine):
    from pathlib import Path

    demo = json.loads(Path("docs/demo/sample.json").read_text(encoding="utf8"))["home"]
    live = activity(engine, {"action": "home"}, False)
    assert set(demo) | {"manage"} == set(live)
    names = [a["name"] for a in demo["agents"]]
    assert names == list(home.AGENTS)
    assert {a["name"] for a in demo["agents"] if a["verified"]} == home.VERIFIED
    assert all(
        a["autopilot"] is None for a in demo["agents"] if a["name"] != "claude-code"
    )
    states = {"off", "synced", "stale", "missing", "damaged"}
    assert {b["state"] for b in demo["brief"]} <= states
    assert {a["brief"] for a in demo["agents"]} <= states
    session_keys = {"id", "session", "created", "request", "files", "tests", "captured"}
    assert all(set(s) == session_keys for s in demo["sessions"])
    assert all(a["commit"]["sha"] and a["commit"]["subject"] for a in demo["affected"])


def test_demo_review_queue_matches_live_proposals(engine):
    from pathlib import Path

    demo = json.loads(Path("docs/demo/sample.json").read_text(encoding="utf8"))
    inbox.propose(
        engine,
        [{"kind": "decision", "topic": "retries", "body": "Retry with backoff."}],
        "session",
        "abcdef0123456789",
    )
    live = activity(engine, {"action": "overview"}, False)["pending"]
    assert live and demo["pending"]
    assert all(set(p) == set(live[0]) for p in demo["pending"])
    assert {p["kind"] for p in demo["pending"]} <= set(inbox.KINDS)
    assert {p["state"] for p in demo["pending"]} == {"pending"}
    assert {p["queue"] for p in demo["pending"]} == {"proposal"}
    shown = demo["home"]["sessions"][0]["captured"]["pending"]
    assert shown == len(demo["pending"])
