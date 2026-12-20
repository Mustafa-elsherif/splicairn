import json
import os
import sys

import pytest

from splicairn import app
from splicairn.cli import execute, parser


@pytest.fixture
def launches(monkeypatch):
    calls = []
    monkeypatch.setattr(
        "splicairn.browser.serve",
        lambda _, port, **kwargs: calls.append((port, kwargs)),
    )
    return calls


def folders(tmp_path, *names):
    out = []
    for name in names:
        path = tmp_path / name
        path.mkdir()
        out.append(path)
    return out


def test_recent_projects(tmp_path):
    a, b, c = folders(tmp_path, "a", "b", "c")
    assert app.recent() == []
    app.remember(a)
    app.remember(b, a)
    app.remember(c)
    assert app.recent() == [c, b, a]
    stored = (app.base() / "recent.json").read_bytes()
    assert b"\r\n" not in stored and json.loads(stored)["projects"][0] == str(c)
    b.rmdir()
    assert app.recent() == [c, a]
    many = folders(tmp_path, *(f"p{i}" for i in range(20)))
    app.remember(*many)
    assert app.recent() == many[: app.LIMIT]


def test_recent_ignores_unsafe_entries(tmp_path):
    (good,) = folders(tmp_path, "good")
    entries = [
        "relative/path",
        "\\\\server\\share\\repo",
        str(tmp_path / "missing"),
        os.path.abspath(os.sep),
        str(good),
        str(good),
        42,
    ]
    (app.base() / "recent.json").write_text(json.dumps({"projects": entries}))
    assert app.recent() == [good]
    for broken in ["not json", "[]", '{"projects": "x"}']:
        (app.base() / "recent.json").write_text(broken)
        assert app.recent() == []
    app.remember(good)
    assert app.recent() == [good]


def test_app_opens_recent_projects(tmp_path, launches):
    project, other = folders(tmp_path, "Service", "Other")
    execute(parser().parse_args(["--lexical", "app", "--no-browser"]))
    port, opts = launches.pop()
    assert port == 7864 and opts["manage"] and not opts["open_browser"]
    assert opts["workspace"].picker
    rows = opts["workspace"].listing()
    assert [(r["name"], r["sample"]) for r in rows] == [("sample", True)]
    execute(
        parser().parse_args(
            ["--lexical", "app", str(project), "--yes", "--port", "7811"]
        )
    )
    port, opts = launches.pop()
    assert port == 7811 and opts["open_browser"]
    assert [r["path"] for r in opts["workspace"].listing()] == [str(project)]
    execute(parser().parse_args(["--lexical", "workspace", "--project", str(other)]))
    launches.pop()
    execute(parser().parse_args(["--lexical", "app"]))
    _, opts = launches.pop()
    assert {r["path"] for r in opts["workspace"].listing()} == {
        str(project),
        str(other),
    }
    assert not any(r["sample"] for r in opts["workspace"].listing())
    assert app.recent() == [other, project]


def test_app_requires_consent_without_terminal(tmp_path, launches, monkeypatch):
    (project,) = folders(tmp_path, "Service")
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False)
    with pytest.raises(ValueError, match="--yes"):
        execute(parser().parse_args(["--lexical", "app", str(project)]))
    assert not launches and app.recent() == []


def test_shortcut_is_opt_in(tmp_path, monkeypatch, capsys):
    made = []
    monkeypatch.setenv("SPLICAIRN_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(app, "windows", lambda: True)
    monkeypatch.setattr(app, "folder", lambda where: tmp_path / where)
    monkeypatch.setattr(app, "write_link", lambda *args: made.append(args))
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False)
    with pytest.raises(ValueError, match="--yes"):
        execute(parser().parse_args(["app", "--shortcut"]))
    assert "desktop" in capsys.readouterr().err and not made
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    assert app.shortcut("start-menu", ask=lambda _: "n") == {"created": False}
    assert not made
    result = execute(parser().parse_args(["app", "--shortcut", "start-menu", "--yes"]))
    link = tmp_path / "start-menu" / "Splicairn.lnk"
    assert result == {"created": True, "path": str(link)}
    err = capsys.readouterr().err
    assert str(link) in err and "-m splicairn app" in err
    assert made == [(link, app.Path(sys.executable), "-P -m splicairn app", app.base())]
    with pytest.raises(SystemExit):
        parser().parse_args(["app", "--shortcut", "startup"])


def test_home_override_never_reads_the_user_home(tmp_path, monkeypatch):
    def no_home():
        raise RuntimeError("Could not determine home directory.")

    monkeypatch.setenv("SPLICAIRN_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(app.Path, "home", staticmethod(no_home))
    assert app.base() == (tmp_path / "home").absolute()


def test_shortcut_needs_windows(monkeypatch):
    monkeypatch.setattr(app, "windows", lambda: False)
    with pytest.raises(ValueError, match="Windows"):
        app.shortcut("desktop", yes=True)


def test_setup_first_run(isolate):
    (isolate / "service.py").write_text(
        "def route_order(order):\n    '''Send an order to the nearest depot.'''\n"
        "    return order\n"
    )
    answers = iter(
        [
            str(isolate),
            "y",
            "Orders are routed to the nearest depot by route_order in service.py.",
            "y",
            "y",
            "agents",
            "y",
            "cursor",
            "y",
            "where are orders routed?",
        ]
    )
    prompts, lines = [], []

    def ask(prompt):
        prompts.append(prompt)
        return next(answers)

    result = app.setup(lexical=True, ask=ask, say=lines.append)
    assert result == {"root": str(isolate), "indexed": True}
    assert next(answers, None) is None
    text = "\n".join(lines)
    assert "service.py" in text and "Autopilot is on" in text
    assert "Saved to memory." in text and "Found" not in text
    assert "service.py" in lines[-2]
    assert (isolate / ".claude" / "settings.local.json").exists()
    assert "splicairn" in (isolate / "AGENTS.md").read_text("utf-8")
    config = json.loads((isolate / ".cursor" / "mcp.json").read_text("utf-8"))
    assert "splicairn" in config["mcpServers"]
    assert app.recent() == [isolate]
    assert "+++ b/.cursor/mcp.json" in text
    assert "splicairn app" in lines[-1]


def test_setup_can_stop_early(isolate):
    lines = []
    answers = iter([str(isolate), "n"])
    result = app.setup(lexical=True, ask=lambda _: next(answers), say=lines.append)
    assert result == {"root": str(isolate), "indexed": False}
    assert app.recent() == [] and not any(isolate.iterdir())

    with pytest.raises(ValueError, match="directory"):
        app.setup(lexical=True, ask=lambda _: os.path.abspath(os.sep), say=lines.append)
    answers = iter([str(isolate), "y"])

    def scripted(prompt):
        try:
            return next(answers)
        except StopIteration:
            raise EOFError from None

    assert app.setup(lexical=True, ask=scripted, say=lines.append)["indexed"]
    assert not (isolate / ".claude").exists() and not (isolate / "AGENTS.md").exists()


def test_setup_offers_suggestions_from_the_repository(isolate):
    (isolate / "tool.py").write_text(
        "# TODO: replace the retry loop with a backoff helper\n", encoding="utf-8"
    )
    (isolate / "CLAUDE.md").write_text(
        "Never commit secrets to the repository.\n", encoding="utf-8"
    )
    lines = []
    answers = iter([str(isolate), "y", "y", ""])

    def scripted(prompt):
        try:
            return next(answers)
        except StopIteration:
            raise EOFError from None

    assert app.setup(lexical=True, ask=scripted, say=lines.append)["indexed"]
    text = "\n".join(lines)
    assert "Found 2 suggested memories in agent files, code comments:" in text
    assert "backoff helper" in text and "Never commit secrets" in text
    assert "   Added 2 memories." in lines and "Saved to memory." not in text
    from splicairn import Engine, inbox

    engine = Engine(isolate, None, None)
    with engine.db() as db:
        assert inbox.count(db) == 0
        bodies = [row[0] for row in db.execute("SELECT body FROM docs")]
    assert any("backoff helper" in body for body in bodies)
    assert any("Never commit secrets" in body for body in bodies)


def test_setup_keeps_unlisted_suggestions_for_review(isolate, monkeypatch):
    monkeypatch.setattr(app, "SHOWN", 1)
    (isolate / "tool.py").write_text(
        "# TODO: replace the retry loop with a backoff helper\n"
        "# TODO: cache the parsed settings between calls\n",
        encoding="utf-8",
    )
    lines = []
    answers = iter([str(isolate), "y", "y", "Payments run nightly."])

    def scripted(prompt):
        try:
            return next(answers)
        except StopIteration:
            raise EOFError from None

    app.setup(lexical=True, ask=scripted, say=lines.append)
    assert "   ... and 1 more in the review queue" in lines
    assert "   Added 1 memory. 1 wait in the review queue." in lines
    assert "   Saved to memory." in lines
    from splicairn import Engine, inbox

    with Engine(isolate, None, None).db() as db:
        assert inbox.count(db) == 1


def test_setup_refuses_without_terminal(monkeypatch):
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False)
    with pytest.raises(ValueError, match="interactive"):
        execute(parser().parse_args(["setup"]))


def test_connect_change_previews_edit(isolate):
    from splicairn.connect import change, connect

    plan = change(isolate, "vscode", lexical=True)
    assert plan["changed"] and plan["path"] == str(isolate / ".vscode" / "mcp.json")
    assert plan["diff"].startswith("--- a/.vscode/mcp.json")
    assert not (isolate / ".vscode").exists()
    connect(isolate, "vscode", lexical=True, write="")
    assert not change(isolate, "vscode", lexical=True)["changed"]
    with pytest.raises(ValueError, match="client"):
        change(isolate, "notepad")
