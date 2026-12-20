"""Project-scoped MCP client configuration for ``splicairn connect``."""

import difflib
import json
import os
import tomllib
from pathlib import Path
from types import SimpleNamespace

from .workspace import configuration

CLIENTS = {
    "claude-code": ".mcp.json",
    "codex": ".codex/config.toml",
    "cursor": ".cursor/mcp.json",
    "vscode": ".vscode/mcp.json",
    "gemini": ".gemini/settings.json",
    "generic": "splicairn.mcp.json",
}


def entry(client, config):
    if client == "vscode":
        return "servers", {"type": "stdio", **config}
    return "mcpServers", config


def render(client, config):
    if client not in CLIENTS:
        raise ValueError("Choose a client from " + ", ".join(CLIENTS))
    if client == "codex":
        lines = [
            "[mcp_servers.splicairn]",
            "command = " + json.dumps(config["command"]),
            "args = " + json.dumps(config["args"]),
            "",
            "[mcp_servers.splicairn.env]",
            *(f"{k} = {json.dumps(v)}" for k, v in config["env"].items()),
        ]
        return "\n".join(lines) + "\n"
    key, value = entry(client, config)
    return json.dumps({key: {"splicairn": value}}, indent=2) + "\n"


def global_configs():
    home = Path.home()
    paths = [
        home / ".claude.json",
        home / ".claude",
        home / ".codex",
        home / ".cursor",
        home / ".gemini",
        home / ".copilot",
        home / ".vscode",
        home / ".config" / "Code",
        home / "Library" / "Application Support" / "Code",
    ]
    for name in ("CODEX_HOME", "CLAUDE_CONFIG_DIR"):
        if os.getenv(name):
            paths.append(Path(os.environ[name]))
    if os.getenv("APPDATA"):
        paths += [
            Path(os.environ["APPDATA"]) / "Code",
            Path(os.environ["APPDATA"]) / "Cursor",
            Path(os.environ["APPDATA"]) / "Claude",
        ]
    return [p.resolve() for p in paths]


def target(root, client, path):
    out = Path(path or CLIENTS[client])
    if not out.is_absolute():
        out = root / out
    out = out.resolve()
    if any(out == g or out.is_relative_to(g) for g in global_configs()):
        raise ValueError("Refusing to write a user-level client configuration")
    if not out.is_relative_to(root):
        raise ValueError("Write client configuration inside the project root")
    if out.is_dir():
        raise ValueError("Choose a file path for the client configuration")
    return out


def merge(client, out, config):
    text = out.read_text("utf-8") if out.exists() else ""
    if client == "codex":
        existing = tomllib.loads(text)
        if "splicairn" in existing.get("mcp_servers", {}):
            raise ValueError("mcp_servers.splicairn already exists in " + out.name)
        sep = "\n" if text and not text.endswith("\n") else ""
        return text + sep + ("\n" if text else "") + render(client, config)
    data = json.loads(text) if text.strip() else {}
    if not isinstance(data, dict):
        raise ValueError(out.name + " must contain a JSON object")  # noqa: TRY004
    key, value = entry(client, config)
    servers = data.setdefault(key, {})
    if not isinstance(servers, dict):
        raise ValueError(f"{key} in {out.name} must be a JSON object")  # noqa: TRY004
    servers["splicairn"] = value
    return json.dumps(data, indent=2) + "\n"


def connect(root, client, lexical=False, events=False, checkpoint=False, write=None):
    if client not in CLIENTS:
        raise ValueError("Choose a client from " + ", ".join(CLIENTS))
    root = Path(root).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Project root must be a directory")
    project = SimpleNamespace(root=root, models=None if lexical else "auto")
    config = configuration(project, events, checkpoint)["config"]
    if write is None:
        return {"text": render(client, config), "path": CLIENTS[client]}
    out = target(root, client, write)
    content = merge(client, out, config)
    out.parent.mkdir(parents=True, exist_ok=True)
    temp = out.with_name(out.name + ".splicairn-tmp")
    with open(temp, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)
    os.replace(temp, out)
    return {"written": str(out), "client": client}


def change(root, client, lexical=False):
    """The exact edit `connect` would make to a client's project config."""
    if client not in CLIENTS:
        raise ValueError("Choose a client from " + ", ".join(CLIENTS))
    root = Path(root).resolve(strict=True)
    project = SimpleNamespace(root=root, models=None if lexical else "auto")
    config = configuration(project, False, False)["config"]
    out = target(root, client, "")
    before = out.read_text("utf-8") if out.exists() else ""
    after = merge(client, out, config)
    name = out.relative_to(root).as_posix()
    diff = difflib.unified_diff(
        before.splitlines(True), after.splitlines(True), "a/" + name, "b/" + name
    )
    return {"path": str(out), "changed": before != after, "diff": "".join(diff)}
