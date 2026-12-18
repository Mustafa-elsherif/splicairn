import json
import sys
from pathlib import Path

import pytest

from splicairn import autopilot, cli


def settings(root, shared=False):
    return root / (".claude/settings.json" if shared else ".claude/settings.local.json")


def commands(data, event):
    return [h["command"] for g in data["hooks"].get(event, []) for h in g["hooks"]]


def test_install_merges_and_remove_restores_user_hooks(isolate, capsys):
    path = settings(isolate)
    path.parent.mkdir()
    user = {
        "permissions": {"allow": ["Bash(ls)"]},
        "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "echo mine"}]}]},
    }
    path.write_text(json.dumps(user), encoding="utf-8")
    message = autopilot.run(isolate, yes=True)["message"]
    assert message.startswith("Autopilot is on")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["permissions"] == user["permissions"]
    assert "echo mine" in commands(data, "Stop")
    for event in ("SessionStart", "PreCompact", "Stop", "SessionEnd"):
        line = [c for c in commands(data, event) if autopilot.MARK in c]
        assert len(line) == 1 and line[0].endswith(f"hook {event}")
        assert " -P -m splicairn hook " in line[0]
    assert "UserPromptSubmit" not in data["hooks"]
    diff = capsys.readouterr().out
    assert "+++ b/" in diff and "splicairn hook SessionStart" in diff

    assert (
        autopilot.run(isolate, yes=True)["message"]
        == "Claude Code hooks are already up to date."
    )
    assert (
        autopilot.run(isolate, remove=True, yes=True)["message"]
        == "Splicairn hooks removed."
    )
    assert json.loads(path.read_text(encoding="utf-8")) == user
    raw = path.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf") and b"\r\n" not in raw


def test_install_creates_memory_so_hooks_can_find_it(isolate):
    from splicairn.hooks import locate

    assert locate(isolate) is None
    autopilot.run(isolate, yes=True)
    assert locate(isolate) == isolate.resolve()
    assert locate(isolate / "src" / "deep") == isolate.resolve()


def test_shared_file_and_options(isolate):
    autopilot.run(
        isolate, shared=True, per_prompt=True, threshold=1.5, budget=900, yes=True
    )
    data = json.loads(settings(isolate, True).read_text(encoding="utf-8"))
    assert not settings(isolate).exists()
    assert commands(data, "SessionStart")[0].endswith("SessionStart --budget 900")
    assert commands(data, "UserPromptSubmit")[0].endswith(
        "UserPromptSubmit --threshold 1.5"
    )
    assert data["hooks"]["SessionStart"][0]["hooks"][0]["timeout"] == 10
    result = autopilot.plan(isolate, shared=True)
    assert (
        result["changed"] and "-" in result["diff"] and "--budget 900" in result["diff"]
    )
    autopilot.write(result)
    data = json.loads(settings(isolate, True).read_text(encoding="utf-8"))
    assert "UserPromptSubmit" not in data["hooks"]


@pytest.mark.parametrize("answer", ["n", "", None])
def test_nothing_is_written_without_consent(isolate, answer, capsys):
    def ask(prompt):
        assert str(settings(isolate)) in prompt or "settings.local.json" in prompt
        if answer is None:
            raise EOFError
        return answer

    assert autopilot.run(isolate, ask=ask)["message"] == "No changes written."
    assert not settings(isolate).exists()
    assert "splicairn hook" in capsys.readouterr().out


def test_yes_answer_writes(isolate):
    assert autopilot.run(isolate, ask=lambda _: "y")["message"].startswith(
        "Autopilot is on"
    )
    assert settings(isolate).is_file()


@pytest.mark.parametrize(
    "kwargs",
    [{"threshold": -1}, {"threshold": 101}, {"budget": 100}, {"budget": 9000}],
)
def test_option_ranges(isolate, kwargs):
    with pytest.raises(ValueError):
        autopilot.plan(isolate, **kwargs)


@pytest.mark.parametrize("content", ["{not json", "[1, 2]"])
def test_invalid_settings_are_not_overwritten(isolate, content):
    path = settings(isolate)
    path.parent.mkdir()
    path.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError):
        autopilot.run(isolate, yes=True)
    assert path.read_text(encoding="utf-8") == content


def test_refuses_user_level_settings(isolate, monkeypatch):
    home = isolate / "home"
    (home / ".claude").mkdir(parents=True)
    monkeypatch.setattr(
        autopilot, "global_configs", lambda: [home / ".claude" / "settings.json"]
    )
    with pytest.raises(ValueError, match="user-level"):
        autopilot.plan(home, shared=True)
    assert not (home / ".claude" / "settings.json").exists()


def test_cli_alias_and_option_checks(isolate, monkeypatch, capsys):
    def call(*args):
        monkeypatch.setattr(sys, "argv", ["splicairn", "--root", str(isolate), *args])
        with pytest.raises(SystemExit) as stop:
            cli.main()
        return stop.value.code, capsys.readouterr()

    code, out = call("connect", "claude-code", "--shared")
    assert code == 2 and "need --autopilot" in out.err
    code, out = call("connect", "codex", "--autopilot")
    assert code == 2
    code, out = call("connect", "claude-code", "--autopilot", "--write", "--yes")
    assert code == 2 and "MCP options" in out.err
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "splicairn",
            "--root",
            str(isolate),
            "connect",
            "claude-code",
            "--autopilot",
            "--yes",
        ],
    )
    cli.main()
    assert "Autopilot is on" in capsys.readouterr().err
    assert settings(isolate).is_file()
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "splicairn",
            "--root",
            str(isolate),
            "autopilot",
            "claude-code",
            "--remove",
            "--yes",
        ],
    )
    cli.main()
    assert "removed" in capsys.readouterr().err
    assert "hooks" not in json.loads(settings(isolate).read_text(encoding="utf-8"))


def test_strip_keeps_foreign_groups_untouched():
    data = {
        "hooks": {
            "PreToolUse": [
                {"matcher": "Bash", "hooks": [{"type": "command", "command": "guard"}]}
            ],
            "Stop": [
                {
                    "hooks": [
                        {"type": "command", "command": "x -m splicairn hook Stop"},
                        {"type": "command", "command": "keep"},
                    ]
                },
                {"matcher": "", "hooks": []},
            ],
        }
    }
    out = autopilot.strip(json.loads(json.dumps(data)))
    assert out["hooks"]["PreToolUse"] == data["hooks"]["PreToolUse"]
    assert [h["command"] for g in out["hooks"]["Stop"] for h in g["hooks"]] == ["keep"]
    assert {"matcher": "", "hooks": []} in out["hooks"]["Stop"]


def test_hook_command_uses_this_interpreter():
    line = autopilot.command("SessionStart")
    assert Path(sys.executable).as_posix() in line
