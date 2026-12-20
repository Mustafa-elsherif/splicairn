"""Everyday entry points: the workspace with recent projects, an opt-in Windows
shortcut, and the interactive first run."""

import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

LIMIT = 16
SHOWN = 10
DEMO = "What is this project and where should I start?"
FOLDERS = {"desktop": 0x10, "start-menu": 0x02}


def base():
    """Private Splicairn directory (SPLICAIRN_HOME or ~/.splicairn)."""
    path = Path(os.getenv("SPLICAIRN_HOME") or Path.home() / ".splicairn").absolute()
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    return path


def _stored():
    try:
        data = json.loads((base() / "recent.json").read_text("utf-8"))
    except (OSError, ValueError):
        return []
    items = data.get("projects") if isinstance(data, dict) else None
    return [p for p in items if isinstance(p, str)] if isinstance(items, list) else []


def _usable(text):
    if text.startswith(("//", "\\\\")):
        return None
    path = Path(text)
    try:
        if (
            not path.is_absolute()
            or path.parent == path
            or not path.is_dir()
            or path.resolve(strict=True) != path
        ):
            return None
    except (OSError, RuntimeError):
        return None
    return path


def recent():
    """Recently opened projects that still exist, newest first."""
    seen, out = set(), []
    for text in _stored():
        path = _usable(text)
        if path is not None and os.path.normcase(path) not in seen:
            seen.add(os.path.normcase(path))
            out.append(path)
    return out[:LIMIT]


def remember(*roots):
    """Put projects at the top of the recent list."""
    seen, items = set(), []
    for text in [str(Path(r).absolute()) for r in roots] + _stored():
        if os.path.normcase(text) not in seen:
            seen.add(os.path.normcase(text))
            items.append(text)
    file = base() / "recent.json"
    temp = file.with_name(file.name + ".tmp")
    with open(temp, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps({"projects": items[:LIMIT]}, indent=2) + "\n")
    os.replace(temp, file)


def launch(dirs, *, port=7864, no_browser=False, lexical=False, session=None):
    """Open the workspace with these projects, or the recent ones, or the sample."""
    from .workspace import launch as open_workspace

    projects = [str(p) for p in dirs] or [str(p) for p in recent()]
    sample = None if projects else str(base() / "sample")
    return open_workspace(
        SimpleNamespace(
            project=projects,
            sample=sample,
            lexical=lexical,
            session=session,
            port=port,
            manage=True,
            no_browser=no_browser,
            allow_picker=True,
        )
    )


def folder(where):
    """The current user's Desktop or Start menu Programs folder (Windows)."""
    import ctypes

    buffer = ctypes.create_unicode_buffer(32768)
    # windll exists only on Windows; getattr keeps type checks portable
    shell = getattr(ctypes, "windll").shell32  # noqa: B009
    if shell.SHGetFolderPathW(None, FOLDERS[where], None, 0, buffer) != 0:
        raise OSError("Shortcut folder unavailable")
    return Path(buffer.value)


def write_link(link, target, arguments, workdir):
    """Create a .lnk file through the Windows Script Host shell object."""
    script = (
        "$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:SPLICAIRN_LINK);"
        "$s.TargetPath=$env:SPLICAIRN_TARGET;$s.Arguments=$env:SPLICAIRN_ARGS;"
        "$s.WorkingDirectory=$env:SPLICAIRN_DIR;"
        "$s.Description='Open the Splicairn workspace';$s.Save()"
    )
    env = {
        **os.environ,
        "SPLICAIRN_LINK": str(link),
        "SPLICAIRN_TARGET": str(target),
        "SPLICAIRN_ARGS": arguments,
        "SPLICAIRN_DIR": str(workdir),
    }
    subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
        env=env,
        check=True,
        capture_output=True,
        timeout=60,
    )


def windows():
    """True on Windows, where shortcuts are supported."""
    return os.name == "nt"


def shortcut(where="desktop", yes=False, ask=input):
    """Create a Splicairn shortcut after showing exactly what will be written."""
    if not windows():
        raise ValueError("Shortcuts are available on Windows")
    if where not in FOLDERS:
        raise ValueError("Choose desktop or start-menu")
    link = folder(where) / "Splicairn.lnk"
    target = Path(sys.executable)
    arguments = "-P -m splicairn app"
    workdir = base()
    print("Shortcut:", link, file=sys.stderr)
    print("Opens:   ", target, arguments, file=sys.stderr)
    if link.exists():
        print("The existing shortcut will be replaced.", file=sys.stderr)
    if not yes:
        if not sys.stdin.isatty():
            raise ValueError("Pass --yes to create the shortcut")
        if ask("Create this shortcut? [y/N] ").strip().casefold() not in {"y", "yes"}:
            return {"created": False}
    link.parent.mkdir(parents=True, exist_ok=True)
    write_link(link, target, arguments, workdir)
    return {"created": True, "path": str(link)}


def _yes(ask, prompt):
    try:
        return ask(prompt).strip().casefold() in {"y", "yes"}
    except EOFError:
        return False


def _line(ask, prompt):
    try:
        return ask(prompt).strip()
    except EOFError:
        return ""


def setup(lexical=False, ask=input, say=print):
    """Interactive first run: project, index preview, agents, demo question."""
    from .ask import ask as answer
    from .cli import answer_text
    from .retrieve import Engine
    from .workspace import preview

    say("Splicairn setup. Press Enter to accept a default; Ctrl+C stops at any time.")
    here = Path.cwd()
    chosen = _line(ask, f"\n1. Project folder [{here}]: ") or str(here)
    if chosen.startswith(("//", "\\\\")):
        raise ValueError("Use a local folder")
    root = Path(chosen).expanduser().resolve(strict=True)
    if not root.is_dir() or root.parent == root:
        raise ValueError("Choose a project directory")
    engine = Engine(root, None, None if lexical else "auto")
    found = preview(engine)
    say(
        f"\n2. Splicairn will read {found['count']} files ({found['bytes']:,} bytes) "
        f"in {root}; {found['skipped']} are skipped."
    )
    for path in found["paths"][:8]:
        say("   " + path)
    if found["count"] > 8:
        say(f"   ... and {found['count'] - 8} more")
    say(
        "   Memory stays in private local storage; project files are read, not changed."
    )
    if not _yes(ask, "   Index this project? [y/N] "):
        return {"root": str(root), "indexed": False}
    result = engine.index()
    remember(root)
    say(f"   Indexed {result['indexed']} files.")
    _seed(engine, ask, say)
    say("\n3. Agents. Each change is shown before anything is written.")
    if _yes(ask, "   Turn on autopilot for Claude Code? [y/N] "):
        from .autopilot import run

        say(run(root, ask=ask)["message"])
    _brief(root, ask, say)
    _mcp(root, lexical, ask, say)
    question = _line(ask, f"\n4. Ask your project a question [{DEMO}]: ") or DEMO
    say(answer_text(answer(engine, question, 3)))
    say("\nOpen the workspace any time with: splicairn app")
    return {"root": str(root), "indexed": True}


def _seed(engine, ask, say):
    """Offer the memories found in repository text, then one note from the owner."""
    from . import inbox
    from .capture import refresh

    refresh(engine)
    with engine.db() as db:
        waiting = inbox.pending(db, SHOWN)
        total = inbox.count(db)
    if waiting:
        origins = ", ".join(sorted({p["origin"] for p in waiting}))
        say(f"   Found {total} suggested memories in {origins}:")
        for p in waiting:
            text = " ".join(p["body"].split())
            more = "..." if len(text) > 100 else ""
            say(f"   - {p['kind']}: {text[:100]}{more}")
        if total > len(waiting):
            say(f"   ... and {total - len(waiting)} more in the review queue")
        if _yes(ask, "   Add the suggestions listed above to memory? [y/N] "):
            added = 0
            for p in waiting:
                try:
                    inbox.review(engine, p["id"], True)
                    added += 1
                except ValueError:
                    continue
            rest = total - added
            queued = f" {rest} wait in the review queue." if rest > 0 else ""
            noun = "memory" if added == 1 else "memories"
            say(f"   Added {added} {noun}.{queued}")
    note = _line(
        ask, "   One thing every agent should know here (Enter to skip): "
    ).strip()
    if note:
        engine.remember("fact", "project overview", note[:1000], source="owner")
        say("   Saved to memory.")


def _brief(root, ask, say):
    from .brief import TARGETS, sync

    names = _line(
        ask,
        "   Keep a living project brief in which files? ("
        + ", ".join(TARGETS)
        + "; Enter to skip): ",
    )
    chosen = [n for n in names.replace(",", " ").split() if n]
    if not chosen:
        return
    try:
        say(sync(root, chosen, ask=ask)["message"])
    except ValueError as ex:
        say("   Splicairn: " + str(ex))


def _mcp(root, lexical, ask, say):
    from .connect import CLIENTS, change, connect

    client = _line(
        ask,
        "   Connect an MCP client? (" + ", ".join(CLIENTS) + "; Enter to skip): ",
    )
    if not client:
        return
    try:
        plan = change(root, client, lexical=lexical)
        if not plan["changed"]:
            say(f"   {plan['path']} already has this configuration.")
            return
        say(plan["diff"].rstrip("\n"))
        if _yes(ask, f"   Write these changes to {plan['path']}? [y/N] "):
            connect(root, client, lexical=lexical, write="")
            say(f"   {client} can now use Splicairn in this project.")
        else:
            say("   No changes written.")
    except ValueError as ex:
        say("   Splicairn: " + str(ex))
