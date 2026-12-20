"""Read-only cockpit data for the app's Home page: sessions, queue, decisions, brief, agents."""

import json
import subprocess

from . import inbox

DURABLE = ("decision", "constraint", "architecture", "instruction", "requirement")
# Agents whose autopilot or brief path was exercised end to end in this release.
VERIFIED = {"claude-code", "codex"}
AGENTS = {
    "claude-code": ("claude", ".mcp.json"),
    "codex": ("agents", ".codex/config.toml"),
    "cursor": ("cursor", ".cursor/mcp.json"),
    "copilot": ("copilot", ".vscode/mcp.json"),
    "gemini": ("gemini", ".gemini/settings.json"),
}


def _lines(body):
    out = {}
    for part in (body or "").replace("\nPending: ", "\n").splitlines():
        for label, name in (
            ("Last request: ", "request"),
            ("Files changed: ", "files"),
            ("Tests: ", "tests"),
            ("Last error: ", "error"),
            ("Task: ", "task"),
        ):
            if label in part:
                out[name] = part.split(label, 1)[1].strip()[:400]
    return out


def sessions(db, rows, limit=5):
    """Recent autopilot checkpoints with what each captured."""
    has = db.execute("SELECT 1 FROM sqlite_master WHERE name='proposals'").fetchone()
    out = []
    for r in rows:
        if r.get("kind") != "checkpoint" or r.get("status") == "expired":
            continue
        source = r.get("source") or ""
        if not source.startswith("autopilot session "):
            continue
        prefix = source.rsplit(" ", 1)[-1]
        counts = (
            dict(
                db.execute(
                    "SELECT state,count(*) FROM proposals WHERE origin='session' AND session LIKE ? GROUP BY state",
                    (prefix + "%",),
                ).fetchall()
            )
            if has
            else {}
        )
        out.append(
            {
                "id": r["id"],
                "session": prefix,
                "created": r.get("created"),
                **_lines(r.get("body")),
                "captured": counts,
            }
        )
        if len(out) >= limit:
            break
    return out


def touched(root, count=20):
    """Files changed by the last commits: {path: (sha, date, subject)}, newest first wins."""
    from .capture import _git_env

    try:
        log = subprocess.run(
            [
                "git",
                "-C",
                str(root),
                "log",
                f"-{count}",
                "--name-only",
                "--format=\x1e%h\x1f%cs\x1f%s",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
            check=False,
            env=_git_env(),
            stdin=subprocess.DEVNULL,
        )
    except (OSError, subprocess.SubprocessError):
        return {}
    if log.returncode:
        return {}
    files = {}
    for block in log.stdout.split("\x1e")[1:]:
        head, _, names = block.partition("\n")
        sha, date, subject = (head.split("\x1f") + ["", ""])[:3]
        for name in names.split("\n"):
            if name.strip():
                files.setdefault(name.strip(), (sha, date, subject[:200]))
    return files


def affected(rows, files, limit=12):
    """Durable records anchored to recently changed files, or already stale."""
    out = []
    for r in rows:
        if r.get("kind") not in DURABLE or r.get("status") in ("superseded", "expired"):
            continue
        hit = files.get(r.get("anchor") or "")
        if hit or r.get("status") in ("stale", "conflict"):
            item = {
                k: r.get(k) for k in ("id", "kind", "topic", "body", "anchor", "status")
            }
            if hit:
                item["commit"] = dict(zip(("sha", "date", "subject"), hit, strict=True))
            out.append(item)
            if len(out) >= limit:
                break
    return out


def _mentions(path):
    try:
        return (
            path.is_file()
            and "splicairn" in path.read_text("utf-8", errors="replace")[:200000]
        )
    except OSError:
        return False


def agents(root, targets):
    """Per agent: autopilot hooks, brief file state, project MCP config, verified flag."""
    from .autopilot import FILES, ours

    hooked = False
    for rel in FILES.values():
        try:
            settings = json.loads((root / rel).read_text("utf-8"))
            groups = (
                settings.get("hooks", {}).values() if isinstance(settings, dict) else []
            )
            hooked = hooked or any(
                ours(h) for g in groups for e in g for h in (e.get("hooks") or [])
            )
        except (OSError, ValueError, AttributeError, TypeError):
            continue
    state = {t["name"]: t["state"] for t in targets}
    return [
        {
            "name": name,
            "autopilot": hooked if name == "claude-code" else None,
            "brief": state.get(brief, "off"),
            "mcp": _mentions(root / mcp),
            "verified": name in VERIFIED,
        }
        for name, (brief, mcp) in AGENTS.items()
    ]


def home(engine):
    from . import brief
    from .continuity import latest

    with engine.db() as db:
        kinds = ("checkpoint", *DURABLE)
        ids = [
            r[0]
            for r in db.execute(
                f"SELECT id FROM docs WHERE kind IN ({','.join('?' * len(kinds))}) ORDER BY id DESC LIMIT 2000",
                kinds,
            )
        ]
        rows = list(engine.rows(db, ids).values()) if ids else []
        recent = sessions(db, rows)
        queue = inbox.pending(db)
    targets = brief.status(engine)
    return {
        "sessions": recent,
        "latest": latest(engine),
        "queue": queue,
        "affected": affected(rows, touched(engine.root)),
        "brief": targets,
        "agents": agents(engine.root, targets),
    }
