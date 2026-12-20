import asyncio
import json
import threading
from http.client import HTTPConnection

import pytest

from splicairn import Engine
from splicairn.browser import create
from splicairn.workspace import Workspace, configuration, discover, opened, preview


def test_scoped_registry(engine, tmp_path, monkeypatch):
    (engine.root / "code.py").write_text("pass")
    (engine.root / "secrets.py").write_text("pass")
    (engine.root / "other.py").write_text("pass")
    (engine.root / ".gitignore").write_text("other.py")

    def nowhere(*args):
        pytest.fail("Preview read source")

    with monkeypatch.context() as m:
        m.setattr("splicairn.code.source_bytes", nowhere)
        assert preview(engine)["paths"] == ["code.py"]
    d = tmp_path / "another"
    d.mkdir()
    other = Engine(d, models=None)
    engine.index(active=True)
    opened(other)
    registry = Workspace([engine, other])
    b, a = registry.listing()
    assert b["name"] == "another" and a["refreshed"] > 0
    with pytest.raises(ValueError):
        Workspace([engine, engine])
    srv, url = create(None, 0, manage=True, workspace=registry)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    origin, secret = url.split("/#")

    def call(action, project=None, auth=secret, **args):
        conn = HTTPConnection(srv.host, timeout=10)
        try:
            conn.request(
                "POST",
                "/api",
                json.dumps(dict(action=action, project=project, **args)),
                {"Origin": origin, "X-Workspace": auth},
            )
            r = conn.getresponse()
            return r.status, r.read()
        finally:
            conn.close()

    try:
        assert call("projects", auth="x")[0] == 403
        assert len(json.loads(call("projects")[1])["projects"]) == 2
        for invalid in ("../", "", None, [], str(tmp_path)):
            assert call("load", invalid)[0] == 400
        assert (
            call("save", a["key"], kind="decision", topic="only here", body="isolated")[
                0
            ]
            == 200
        )
        assert b"isolated" not in call("load", b["key"])[1]
        status, body = call("ask", a["key"], q="What is isolated?")
        assert status == 200 and json.loads(body)["answer"][0]["text"] == "isolated"
        assert not json.loads(call("ask", b["key"], q="What is isolated?")[1])[
            "answered"
        ]
        assert call("ask", a["key"], q="isolated", limit=9)[0] == 400
        assert call("open", a["key"])[0] == 200
        assert call("preview", a["key"])[0] == 200
        assert call("agents", b["key"])[0] == 200
    finally:
        srv.shutdown()
        srv.server_close()


def test_tools(engine):
    assert "--allow-events" not in configuration(engine)["config"]["args"]
    with pytest.raises(ValueError):
        configuration(engine, 1)
    names = asyncio.run(discover(engine, True))["tools"]
    assert {"task_plan", "action_guard", "record_event"} <= set(names)
    assert "checkpoint" not in names


from splicairn.continuity import append
from splicairn.mapping import parameters, validate_action
from splicairn.planner import plan_task


def test_mapping_requires_complete_live_claim():
    fields = {"start": (0, 9), "step": (1, 9)}
    row = {
        "kind": "decision",
        "topic": "samples",
        "status": "current",
        "body": "samples; start=3; step=2",
    }
    contract = parameters([row], "samples", fields)
    assert validate_action({"start": 3, "step": 2}, contract)
    for proposal in [None, {}, {"start": 3, "step": True}, {"start": 2, "step": 3}]:
        assert not validate_action(proposal, contract)
    for bad in [
        "samples; start=3; step=0",
        "samples; start=3; step=2; cost=3",
        "samples; step=2; start=3",
        "samples; start=3; step=foo",
    ]:
        assert not parameters([row | {"body": bad}], "samples", fields)
    assert not parameters([row, row], "samples", fields)
    assert not parameters([row | {"status": "conflict"}], "samples", fields)


def test_feedback_influences_selection_only_with_consent_and_history(engine):
    pin = engine.remember("instruction", "stability", "Keep the API")["id"]
    a, b = [
        engine.remember("decision", name, "Cache retry " + name)["id"]
        for name in ["alpha", "bravo"]
    ]

    def plan(learn=True):
        return plan_task(engine, "cache retry", learning=learn, budget=96)

    assert plan()["ids"] == [pin, b]

    def vote(session, source="owner", value="ok"):
        return append(
            Engine(engine.root, session, None),
            "outcome",
            {
                "task": "cache retry tests",
                "outcome": "success",
                "tests": value,
                "missing": "none",
                "corrections": "none",
                "conflicts": "none",
                "used": [a],
                "selected": [a, b],
                "incorrect": [],
                "unnecessary": [b],
            },
            source=source,
        )["id"]

    for i in range(4):
        vote("repeat", value=str(i))
        vote("agent" + str(i), "mcp")
    vote("first")
    vote("two")
    assert not plan()["learning"]["scores"]
    third = vote("three")
    assert plan()["ids"] == [pin, a]
    assert plan(False)["ids"] == [pin, b]
    assert plan_task(engine, "cache retry", scope="bravo", learning=True)["ids"] == [
        pin,
        b,
    ]
    assert not plan_task(engine, "unrelated", learning=True)["learning"]["scores"]
    engine.forget(third)
    assert plan()["ids"] == [pin, b]


def test_native_registration_requires_explicit_local_choice(
    engine, tmp_path, monkeypatch
):
    with pytest.raises(ValueError):
        Workspace().choose()
    reg = Workspace([engine], picker=True, models=None)
    monkeypatch.setattr("splicairn.workspace.choose_directory", lambda _: "")
    assert reg.choose() is None
    monkeypatch.setattr(
        "splicairn.workspace.choose_directory", lambda _: "//remote/folder"
    )
    with pytest.raises(ValueError):
        reg.choose()
    folder = tmp_path / "approved"
    folder.mkdir()
    monkeypatch.setattr("splicairn.workspace.choose_directory", lambda _: str(folder))
    key = reg.choose()
    assert reg.resolve(key).root == folder and reg.choose() == key
    assert reg.resolve(key).history() == []


def test_locale_and_offline_demo():
    import re
    from pathlib import Path

    from splicairn.browser import ASSETS

    strings = (ASSETS / "locale.js").read_text(encoding="utf8")
    keys = set()
    for line in strings.splitlines():
        if re.match(r"^\w+\|", line):
            key, en, ar = line.split("|")
            assert key not in keys and en.strip() and re.search("[\u0600-\u06ff]", ar)
            keys.add(key)
    for name in [
        "views.js",
        "app.js",
        "icons.js",
        "tokens.css",
        "style.css",
        "locale.js",
        "layers.svg",
        "boot.js",
        "state.js",
        "ui.js",
        "parts.js",
        "projects.js",
        "home.js",
        "memory.js",
        "studio.js",
        "sessions.js",
        "graph.js",
        "agents.js",
        "brief.js",
        "ask.js",
        "demo.js",
    ]:
        assert (ASSETS / name).read_bytes() == (Path("docs/demo") / name).read_bytes()
    for name in [path.name for path in ASSETS.glob("*.js")]:
        code = (ASSETS / name).read_text(encoding="utf8")
        assert (
            set(
                re.findall(
                    r"\b(?:t|act|tool|label|head|section|empty)\('([a-zA-Z]+)'", code
                )
            )
            <= keys
        )
        assert ".innerHTML" not in code


def test_workspace_launcher(tmp_path, monkeypatch):
    from splicairn.cli import execute, parser

    launches = []
    monkeypatch.setattr(
        "splicairn.browser.serve",
        lambda _, port, **kwargs: launches.append((port, kwargs)),
    )
    sample = str(tmp_path / "Dispatch")
    other = tmp_path / "Other"
    other.mkdir()

    def launch(*flags):
        return execute(
            parser().parse_args(["--lexical", "workspace", "--sample", sample, *flags])
        )

    launch(
        "--project",
        str(other),
        "--manage",
        "--allow-picker",
        "--no-browser",
        "--port",
        "7822",
    )
    port, opts = launches.pop()
    assert port == 7822 and opts["manage"] and not opts["open_browser"]
    registry = opts["workspace"]
    assert registry.picker
    assert {(row["name"], row["sample"]) for row in registry.listing()} == {
        ("Dispatch", True),
        ("Other", False),
    }
    launch()
    _, opts = launches.pop()
    assert not opts["manage"] and not opts["workspace"].picker
    with pytest.raises(ValueError, match="separate"):
        launch("--project", sample)
    with pytest.raises(ValueError, match="16"):
        launch(*(["--project", str(other)] * 17))
    (other / "existing").touch()
    with pytest.raises(ValueError, match="empty sample"):
        execute(parser().parse_args(["workspace", "--sample", str(other)]))
    assert not launches
