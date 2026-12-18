import json
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from splicairn import __version__
from splicairn import connect as module
from splicairn.cli import CLIENTS, GUIDE, execute, main, parser
from splicairn.connect import connect


def run(monkeypatch, capsys, *args):
    monkeypatch.setattr("sys.argv", ["splicairn", *args])
    main()
    return capsys.readouterr()


def server(client, text):
    if client == "codex":
        return tomllib.loads(text)["mcp_servers"]["splicairn"]
    data = json.loads(text)
    return data["servers" if client == "vscode" else "mcpServers"]["splicairn"]


@pytest.mark.parametrize("client", CLIENTS)
def test_connect_prints_each_client(client, isolate, monkeypatch, capsys):
    assert tuple(module.CLIENTS) == CLIENTS
    out = run(monkeypatch, capsys, "--root", str(isolate), "connect", client)
    config = server(client, out.out)
    assert config["args"][-1] == "mcp"
    assert config["args"][config["args"].index("--root") + 1] == str(isolate)
    assert config["env"]["HF_HUB_OFFLINE"] == "1"
    assert (config.get("type") == "stdio") == (client == "vscode")
    assert module.CLIENTS[client] in out.err
    assert not list(isolate.iterdir())
    flags = ["--lexical", "--root", str(isolate), "connect", client, "--print"]
    out = run(monkeypatch, capsys, *flags, "--allow-events")
    args = server(client, out.out)["args"]
    assert "--lexical" in args and "--allow-events" in args
    assert "--allow-checkpoint" not in args


@pytest.mark.parametrize("client", CLIENTS)
def test_connect_writes_and_merges_project_files(client, isolate):
    path = isolate / module.CLIENTS[client]
    path.parent.mkdir(parents=True, exist_ok=True)
    if client == "codex":
        path.write_text('model = "x"\n\n[mcp_servers.other]\ncommand = "o"\n')
    else:
        key = "servers" if client == "vscode" else "mcpServers"
        path.write_text(json.dumps({"theme": 1, key: {"other": {"command": "o"}}}))
    result = connect(isolate, client, lexical=True, write="")
    assert Path(result["written"]) == path.resolve()
    text = path.read_text("utf-8")
    assert server(client, text)["args"][-1] == "mcp"
    if client == "codex":
        data = tomllib.loads(text)
        assert data["model"] == "x" and data["mcp_servers"]["other"]
        with pytest.raises(ValueError, match="already exists"):
            connect(isolate, client, write="")
    else:
        data = json.loads(text)
        assert data["theme"] == 1
        assert len(data["servers" if client == "vscode" else "mcpServers"]) == 2
        connect(isolate, client, write="")
        assert json.loads(path.read_text("utf-8"))["theme"] == 1
    assert not list(path.parent.glob("*.splicairn-tmp"))


def test_connect_refuses_user_level_and_outside_paths(isolate, tmp_path, monkeypatch):
    home = tmp_path / "home"
    (home / ".codex").mkdir(parents=True)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    monkeypatch.delenv("CODEX_HOME", raising=False)
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    for client, path in [
        ("codex", home / ".codex" / "config.toml"),
        ("claude-code", home / ".claude.json"),
        ("gemini", home / ".gemini" / "settings.json"),
        ("cursor", home / ".cursor" / "mcp.json"),
        ("vscode", home / ".config" / "Code" / "User" / "settings.json"),
    ]:
        with pytest.raises(ValueError, match="user-level"):
            connect(isolate, client, write=str(path))
        assert not path.exists()
    for client in ("codex", "gemini", "cursor"):
        with pytest.raises(ValueError, match="user-level"):
            connect(home, client, write="")
    custom = tmp_path / "custom-codex"
    monkeypatch.setenv("CODEX_HOME", str(custom))
    with pytest.raises(ValueError, match="user-level"):
        connect(isolate, "codex", write=str(custom / "config.toml"))
    with pytest.raises(ValueError, match="inside the project"):
        connect(isolate, "generic", write=str(tmp_path / "elsewhere.json"))
    with pytest.raises(ValueError, match="file path"):
        connect(isolate, "generic", write=".")
    (isolate / ".mcp.json").write_text("[]")
    with pytest.raises(ValueError, match="JSON object"):
        connect(isolate, "claude-code", write="")
    with pytest.raises(ValueError, match="client"):
        connect(isolate, "unknown")


def test_version_guide_and_workspace_consent(isolate, monkeypatch, capsys):
    with pytest.raises(SystemExit) as done:
        run(monkeypatch, capsys, "--version")
    assert done.value.code == 0
    assert capsys.readouterr().out.strip() == "splicairn " + __version__
    out = run(monkeypatch, capsys)
    assert out.out == GUIDE.format(version=__version__)
    assert "workspace --sample" in out.out and "connect" in out.out
    launches = []
    monkeypatch.setattr("splicairn.workspace.launch", lambda a: launches.append(a))

    def launch(*flags):
        return execute(parser().parse_args(["--lexical", "workspace", *flags]))

    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    with pytest.raises(ValueError, match="--yes"):
        launch(str(isolate))
    launch(str(isolate), "--yes")
    assert launches.pop().project == [str(isolate.resolve())]
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda _: "n")
    with pytest.raises(ValueError, match="not authorized"):
        launch(str(isolate))
    monkeypatch.setattr("builtins.input", lambda _: "y")
    launch(str(isolate), "--project", str(isolate))
    assert launches.pop().project == [str(isolate.resolve()), str(isolate)]
    assert "will index" in capsys.readouterr().err
    with pytest.raises(FileNotFoundError):
        launch(str(isolate / "missing"), "--yes")


def test_cli_starts_without_retrieval_stack():
    code = (
        "import sys, splicairn.cli; "
        "print(sorted({'numpy', 'pathspec', 'splicairn.retrieve'} & sys.modules.keys()))"
    )
    done = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert done.stdout.strip() == "[]"


def test_models_defaults_to_the_shipped_pair(monkeypatch):
    from splicairn import neural

    seen = []
    monkeypatch.setattr(neural, "install", seen.append)
    assert execute(parser().parse_args(["models"])) == {
        "verified": list(neural.DEFAULT)
    }
    assert seen == [list(neural.DEFAULT)]
