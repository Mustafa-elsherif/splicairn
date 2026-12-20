import argparse
import io
import json
import sqlite3
import sys

from . import __version__
from .store import KINDS

CLIENTS = (
    "claude-code",
    "codex",
    "cursor",
    "vscode",
    "gemini",
    "generic",
)

GUIDE = """Splicairn {version}: local project memory with inspectable evidence.

Start here:
  splicairn setup                      guided first run: project, agents, a first question
  splicairn app                        open the workspace with your recent projects
  splicairn workspace --sample DIR     open the Dispatch sample (DIR must be empty)
  splicairn workspace .                open this project after you confirm it
  splicairn autopilot claude-code      give Claude Code this project's memory automatically
  splicairn brief sync --target agents keep the project brief in AGENTS.md
                                       (claude, cursor, copilot, gemini)
  splicairn connect claude-code        print MCP configuration for a client
                                       (codex, cursor, vscode, gemini, generic)
  splicairn plan "task"                compile a cited task packet for this folder
  splicairn doctor                     check storage, schema and models offline

All commands: splicairn -h
"""


def consent(dirs, yes):
    from pathlib import Path

    roots = [str(Path(d).resolve(strict=True)) for d in dirs]
    if yes:
        return roots
    if not sys.stdin.isatty():
        raise ValueError("Confirm project folders with --yes or use --project DIR")
    for root in roots:
        print("Splicairn will index", root, file=sys.stderr)
    print(
        "Memory stays in private local storage; files are read, not changed.",
        file=sys.stderr,
    )
    if input("Authorize? [y/N] ").strip().lower() not in {"y", "yes"}:
        raise ValueError("Project not authorized")
    return roots


def accept_source(a):
    """Show what one source proposed, then accept exactly what was shown."""
    from .inbox import accept_all, by_origin
    from .store import Store

    store = Store(a.root, a.session)
    with store.db() as db:
        shown = by_origin(db, a.origin)
    if not shown:
        return {"accepted": 0, "origin": a.origin}
    for row in shown:
        where = f"  [{row['reference']}]" if row["reference"] else ""
        print(
            f"{row['id']:>5} {row['kind']:<12} {row['body'][:140]}{where}",
            file=sys.stderr,
        )
    if not a.yes:
        if not sys.stdin.isatty():
            raise ValueError("Review the list, then confirm with --yes")
        prompt = f"Accept these {len(shown)} suggestions from {a.origin}? [y/N] "
        if input(prompt).strip().lower() not in {"y", "yes"}:
            return {"accepted": 0, "origin": a.origin, "cancelled": True}
    done = accept_all(store, a.origin, ids=[row["id"] for row in shown])
    return {"accepted": len(done), "origin": a.origin}


def parser():
    p = argparse.ArgumentParser(
        prog="splicairn", description="Local project memory with inspectable evidence"
    )
    p.add_argument("--version", action="version", version="splicairn " + __version__)
    p.add_argument("--root", default=".", help="workspace directory")
    p.add_argument("--session")
    p.add_argument(
        "--pretty",
        action="store_true",
        help="print the packet text or compact search results",
    )
    p.add_argument(
        "--lexical", action="store_true", help="use FTS only, including for MCP and UI"
    )
    sub = p.add_subparsers(dest="cmd")

    def command(name, help):
        return sub.add_parser(name, help=help)

    for name, desc in [
        ("init", "initialize private storage"),
        ("index", "refresh code and markdown"),
        ("status", "check memory integrity"),
        ("history", "show all versions"),
        ("compact", "purge expired records"),
        ("sample", "create a two-session example in an empty root"),
        ("doctor", "check configuration, schema and neural model integrity offline"),
        ("start", "guide an interactive sample or project setup"),
    ]:
        action = command(name, desc)
        if name == "index":
            action.add_argument(
                "--rebuild",
                action="store_true",
                help="reparse all indexed sources after a grammar update",
            )
    command(
        "keygen", "create an owner-controlled transfer key outside the workspace"
    ).add_argument("path")
    command("completion", "print Bash command completion").add_argument(
        "shell", choices=["bash"]
    )
    command("refresh", "update project inventory and review queue").add_argument(
        "--verify",
        action="store_true",
        help="rehash all eligible files even when metadata matches",
    )
    command("project", "inspect files, recent changes and suggestions")
    command("watch", "monitor this root until Ctrl+C").add_argument(
        "--interval", type=int, default=10
    )
    v = command("review", "approve or reject a suggested memory")
    v.add_argument("id", type=int)
    v.add_argument("decision", choices=["approve", "reject"])
    v.add_argument(
        "--proposal",
        action="store_true",
        help="review a suggestion captured from an agent session",
    )
    x = command(
        "accept-source", "preview and accept every pending suggestion from one source"
    )
    x.add_argument(
        "origin",
        choices=[
            "git history",
            "decision records",
            "agent files",
            "code comments",
            "session",
        ],
    )
    x.add_argument(
        "--yes", action="store_true", help="accept the previewed suggestions unattended"
    )
    m = command("models", "download and verify local neural models")
    m.add_argument("names", nargs="*", metavar="MODEL")
    r = command("remember", "record a memory or supersede a version")
    r.add_argument("kind", choices=sorted(KINDS.keys() - {"outcome", "handoff"}))
    r.add_argument("topic")
    r.add_argument("body")
    r.add_argument("--source", default="owner")
    r.add_argument("--anchor", default="")
    r.add_argument("--correct", type=int)
    r.add_argument(
        "--sequence",
        type=int,
        help="ordered revision of a fact or decision from one source",
    )
    r.add_argument("--importance", type=float, default=0.5)
    r.add_argument("--ttl", type=int)
    r.add_argument("--confidence", type=float, default=1)
    s = command("search", "retrieve evidence")
    s.add_argument("query")
    s.add_argument("-k", type=int, default=8)
    s.add_argument(
        "--mode",
        choices=["lexical", "dense", "hybrid", "full", "adaptive"],
        default="full",
    )
    s.add_argument("--kind")
    s.add_argument("--scope")
    ask = command("ask", "answer a question with sentences quoted from memory")
    ask.add_argument("question")
    ask.add_argument(
        "-k", "--limit", type=int, default=3, help="most sentences, 1 to 5"
    )
    ask.add_argument(
        "--json", action="store_true", help="print the full answer as JSON"
    )
    t = command("timeline", "inspect a page of session and topic history")
    t.add_argument("--scope")
    t.add_argument("--before", type=int)
    t.add_argument("--limit", type=int, default=50)
    t.add_argument("--from-session")
    w = command("resume", "refresh, consolidate, retrieve and verify live evidence")
    w.add_argument("query")
    w.add_argument("--budget", type=int, default=512)
    task = command("plan", "compile an intact, cited task packet")
    command(
        "topics", "suggest possible topics using verified local embeddings"
    ).add_argument("query")
    task.add_argument("query")
    task.add_argument(
        "--learning",
        action="store_true",
        help="prefer context that helped in earlier sessions",
    )
    task.add_argument(
        "--strict",
        action="store_true",
        help="retain only mandatory rules if review is required",
    )
    task.add_argument("--scope", default="")
    task.add_argument("--budget", type=int, default=1024)
    task.add_argument("--bytes", type=int, default=8192)
    c = command("context", "build a bounded evidence packet")
    c.add_argument("query")
    c.add_argument(
        "--scope", help="restrict optional evidence to this topic and its children"
    )
    c.add_argument("--budget", type=int, default=512)
    c.add_argument(
        "--strict",
        action="store_true",
        help="withhold uncertain excerpts, keep mandatory rules",
    )
    c.add_argument(
        "--compact", action="store_true", help="use a smaller packet when rules fit"
    )
    c.add_argument(
        "--mode",
        choices=["lexical", "dense", "hybrid", "full", "adaptive", "focus"],
        help="focus returns one intact named claim or just the required rules",
        default="full",
    )
    for name in ["evidence", "forget"]:
        command(name, name + " by memory ID").add_argument("id", type=int)
    h = command("checkpoint", "record a handoff")
    h.add_argument("completed")
    h.add_argument("pending")
    export = command("export", "save current portable memories and anchor hashes")
    export.add_argument("path")
    export.add_argument("--key-file")
    x = command("import", "load reviewed memories")
    x.add_argument("path")
    x.add_argument("--key-file")
    x.add_argument("--trust", action="store_true", required=True)
    done = command("finish", "close an active task with a completion record")
    done.add_argument("id", type=int)
    done.add_argument("summary")
    g = command("guard", "check a proposed operation against confirmed rules")
    g.add_argument("operation")
    g.add_argument("target")
    for event in ["handoff", "outcome"]:
        command(event, "save a structured JSON record from stdin").add_argument(
            "--ttl", type=int
        )
    command("latest", "read the latest structured handoff").add_argument(
        "--from-session", default=""
    )
    mcp = command("mcp", "serve the stdio protocol")
    mcp.add_argument(
        "--allow-events",
        action="store_true",
        help="allow structured handoffs and outcomes",
    )
    mcp.add_argument("--allow-checkpoint", action="store_true")
    w = command("workspace", "open authorized projects in a private workspace")
    w.add_argument(
        "dirs",
        nargs="*",
        metavar="DIR",
        help="project to authorize after confirmation, such as .",
    )
    w.add_argument("--yes", action="store_true", help="confirm DIR without a prompt")
    w.add_argument("--project", action="append", default=[], metavar="DIR")
    w.add_argument("--sample", metavar="EMPTY_DIR")
    w.add_argument(
        "--allow-picker",
        action="store_true",
        help="allow a local user to authorize folders through the OS dialog",
    )
    w.add_argument("--manage", action="store_true")
    w.add_argument("--no-browser", action="store_true")
    w.add_argument("--port", type=int, default=7864)
    app = command("app", "open the workspace with recent projects")
    app.add_argument("dirs", nargs="*", metavar="DIR", help="projects to authorize")
    app.add_argument("--yes", action="store_true", help="confirm without a prompt")
    app.add_argument("--no-browser", action="store_true")
    app.add_argument("--port", type=int, default=7864)
    app.add_argument(
        "--shortcut",
        nargs="?",
        const="desktop",
        choices=["desktop", "start-menu"],
        help="create a Windows shortcut that opens the app (asks first)",
    )
    command("setup", "guided first run: project, index, agents and a first question")
    link = command("connect", "print or write project MCP configuration for a client")
    link.add_argument("client", choices=list(CLIENTS))
    out = link.add_mutually_exclusive_group()
    out.add_argument("--print", action="store_true", help="print the snippet (default)")
    out.add_argument(
        "--write",
        nargs="?",
        const="",
        metavar="PATH",
        help="merge into a project file; refuses user-level configuration",
    )
    link.add_argument("--allow-events", action="store_true")
    link.add_argument("--allow-checkpoint", action="store_true")
    link.add_argument(
        "--autopilot",
        action="store_true",
        help="install Claude Code hooks instead (same as: splicairn autopilot claude-code)",
    )
    autopilot_options(link)
    auto = command("autopilot", "give an agent this project's memory automatically")
    auto.add_argument("client", choices=["claude-code"])
    autopilot_options(auto)
    brief = command("brief", "show, edit or sync the living project brief")
    brief.add_argument(
        "action",
        nargs="?",
        default="show",
        choices=[
            "show",
            "sync",
            "status",
            "pin",
            "unpin",
            "hide",
            "unhide",
            "edit",
            "add",
            "reset",
        ],
    )
    brief.add_argument(
        "args", nargs="*", help="line key (and new text), or section and text for add"
    )
    brief.add_argument(
        "--target",
        action="append",
        choices=["claude", "agents", "cursor", "copilot", "gemini"],
        help="file to keep the brief in; repeat for more (default: those synced before)",
    )
    brief.add_argument("--yes", action="store_true", help="write without asking")
    brief.add_argument(
        "--remove", action="store_true", help="take the brief out of the files"
    )
    brief.add_argument("--json", action="store_true", help="print lines with keys")
    ui = command("ui", "serve local workspace (read-only by default)")
    ui.add_argument(
        "--manage", action="store_true", help="enable local project and memory changes"
    )
    ui.add_argument("--no-browser", action="store_true")
    ui.add_argument("--port", type=int, default=7864)
    return p


def autopilot_options(cmd):
    cmd.add_argument(
        "--shared",
        action="store_true",
        help="write .claude/settings.json (committed) instead of settings.local.json",
    )
    cmd.add_argument("--yes", action="store_true", help="write without asking")
    cmd.add_argument("--remove", action="store_true", help="remove Splicairn's hooks")
    cmd.add_argument(
        "--per-prompt",
        action="store_true",
        help="also add related memory to prompts that match it strongly",
    )
    cmd.add_argument("--threshold", type=float, metavar="SCORE")
    cmd.add_argument("--budget", type=int, metavar="TOKENS", help="start packet size")


def brief_command(a):
    from . import brief
    from .store import Store

    if a.action == "sync":
        if a.args:
            raise ValueError("brief sync takes no line arguments; use --target")
        result = brief.sync(a.root, a.target, remove=a.remove, yes=a.yes)
        print(result["message"], file=sys.stderr)
        return None
    if a.target or a.remove or a.yes:
        raise ValueError("--target, --remove and --yes belong to brief sync")
    store = Store(a.root)
    if a.action in {"show", "status"}:
        if a.args:
            raise ValueError(f"brief {a.action} takes no arguments")
        if a.action == "status":
            return brief.status(store)
        if a.json:
            return brief.build(store)
        print(brief.text(brief.build(store)))
        return None
    if not a.args:
        raise ValueError(
            "Give a section and text"
            if a.action == "add"
            else "Give a line key from: splicairn brief --json"
        )
    rest = " ".join(a.args[1:]) or None
    if a.action == "add":
        result = brief.change(store, "add", section=a.args[0], value=rest)
    else:
        if a.action != "edit" and rest:
            raise ValueError(f"brief {a.action} takes only a line key")
        result = brief.change(store, a.action, a.args[0], value=rest)
    if a.json:
        return result
    print(brief.text(result))
    return None


def execute(a):
    cmd = a.cmd
    if cmd is None:
        print(GUIDE.format(version=__version__), end="")
        return None
    if cmd == "connect" and a.autopilot:
        if a.client != "claude-code":
            raise ValueError("Autopilot is available for Claude Code")
        if a.write is not None or a.allow_events or a.allow_checkpoint:
            raise ValueError("--autopilot cannot be combined with MCP options")
        cmd = "autopilot"
    elif cmd == "connect" and (
        a.shared
        or a.yes
        or a.remove
        or a.per_prompt
        or a.threshold is not None
        or a.budget is not None
    ):
        raise ValueError("These options need --autopilot")
    if cmd == "autopilot":
        from .autopilot import run

        result = run(
            a.root,
            shared=a.shared,
            remove=a.remove,
            per_prompt=a.per_prompt,
            threshold=a.threshold,
            budget=a.budget,
            yes=a.yes,
        )
        print(result["message"], file=sys.stderr)
        return None
    if cmd == "brief":
        return brief_command(a)
    if cmd == "review" and a.proposal:
        from .inbox import review as decide
        from .store import Store

        return decide(Store(a.root, a.session), a.id, a.decision == "approve")
    if cmd == "accept-source":
        return accept_source(a)
    if cmd == "connect":
        from .connect import connect

        result = connect(
            a.root,
            a.client,
            lexical=a.lexical,
            events=a.allow_events,
            checkpoint=a.allow_checkpoint,
            write=a.write,
        )
        if "text" in result:
            print(result["text"], end="")
            print("Project file for this client:", result["path"], file=sys.stderr)
            return None
        return result
    if cmd == "workspace":
        from .workspace import launch

        if a.dirs:
            a.project = consent(a.dirs, a.yes) + a.project
        return launch(a)
    if cmd == "app":
        from . import app

        if a.shortcut:
            return app.shortcut(a.shortcut, a.yes)
        dirs = consent(a.dirs, a.yes) if a.dirs else []
        return app.launch(
            dirs,
            port=a.port,
            no_browser=a.no_browser,
            lexical=a.lexical,
            session=a.session,
        )
    if cmd == "setup":
        from .app import setup

        if not sys.stdin.isatty():
            raise ValueError("Run splicairn setup in an interactive terminal")
        setup(lexical=a.lexical)
        return None
    if cmd == "completion":
        import argparse

        sub = next(
            action
            for action in parser()._actions
            if isinstance(action, argparse._SubParsersAction)
        )
        print("complete -W '" + " ".join(sub.choices) + "' splicairn")
        return None
    if cmd == "keygen":
        from pathlib import Path

        from .transfer import new_key

        if Path(a.path).resolve().is_relative_to(Path(a.root).resolve()):
            raise ValueError("Keep the key outside the workspace")
        new_key(a.path)
        return {"created": True}
    if cmd == "start":
        if not sys.stdin.isatty():
            raise ValueError("For unattended setup choose init or sample explicitly.")
        choice = input(
            "Create Dispatch in an empty folder [s], index the selected project [i], or cancel [Enter]? "
        ).lower()
        if choice not in {"s", "i"}:
            return {"cancelled": True}
        cmd = "sample" if choice == "s" else "index"
    if cmd == "models":
        from .neural import DEFAULT, SPEC, install

        a.names = a.names or list(DEFAULT)
        if set(a.names) - SPEC.keys():
            raise ValueError("Choose models from " + ", ".join(SPEC))
        install(a.names)
        return {"verified": a.names}
    if cmd == "sample":
        from .sample import seed

        return seed(a.root)
    from .retrieve import Engine

    e = Engine(a.root, a.session, None if a.lexical else "auto")
    if cmd in {"refresh", "project", "watch", "review"}:
        import threading

        from .project import overview, review, watch

        if cmd == "refresh":
            from .brief import refresh
            from .capture import refresh as capture

            result = e.index(active=True, verify=a.verify)
            synced = refresh(e)
            if isinstance(result, dict):
                if synced:
                    result["brief"] = synced
                result["capture"] = capture(e)
            return result
        if cmd == "project":
            return overview(e)
        if cmd == "review":
            return review(e, a.id, a.decision == "approve")
        try:
            for update in watch(e, threading.Event(), a.interval):
                print(json.dumps(update), flush=True)
        except KeyboardInterrupt:
            return {"stopped": True}
    if cmd == "doctor":
        from .neural import diagnostics

        return {"workspace": e.status(), **diagnostics()}
    if cmd == "timeline":
        return e.timeline(
            scope=a.scope, session=a.from_session, before=a.before, limit=a.limit
        )
    if cmd in {"init", "status"}:
        return e.status()
    if cmd == "index":
        return e.index(rebuild=getattr(a, "rebuild", False))
    if cmd in {"history", "compact"}:
        return getattr(e, cmd)()
    if cmd == "remember":
        return e.remember(
            a.kind,
            a.topic,
            a.body,
            source=a.source,
            anchor=a.anchor,
            correct=a.correct,
            ttl=a.ttl,
            confidence=a.confidence,
            sequence=a.sequence,
            importance=a.importance,
        )
    if cmd == "ask":
        from .ask import ask

        return ask(e, a.question, a.limit)
    if cmd == "search":
        return e.search(a.query, a.k, mode=a.mode, kind=a.kind, scope=a.scope)
    if cmd == "resume":
        from .workflow import resume

        return resume(e, a.query, a.budget)
    if cmd == "topics":
        from .planner import suggest_topics

        return suggest_topics(e, a.query)
    if cmd == "plan":
        from .planner import plan_task

        return plan_task(
            e,
            a.query,
            scope=a.scope,
            budget=a.budget,
            byte_limit=a.bytes,
            learning=a.learning,
            strict=a.strict,
        )
    if cmd == "context":
        return e.context(
            a.query,
            a.budget,
            mode=a.mode,
            strict=a.strict,
            compact=a.compact,
            scope=a.scope,
        )
    if cmd == "checkpoint":
        return e.checkpoint(a.completed, a.pending)
    if cmd == "evidence":
        return e.evidence(a.id)
    if cmd == "forget":
        e.forget(a.id)
        return {"deleted": a.id}
    if cmd == "export":
        return e.export(a.path, key_file=a.key_file)
    if cmd == "import":
        return e.transfer(a.path, trusted=a.trust, key_file=a.key_file)
    if cmd == "finish":
        return e.finish_task(a.id, a.summary)
    if cmd in {"guard", "handoff", "outcome", "latest"}:
        from .continuity import append, guard, latest, parse_record

        if cmd == "guard":
            return guard(e, a.operation, a.target)
        if cmd == "latest":
            return latest(e, a.from_session)
        return append(e, cmd, parse_record(sys.stdin.read(8001)), ttl=a.ttl)
    if cmd == "mcp":
        from .protocol import server

        server(e, a.allow_checkpoint, events=a.allow_events).run(transport="stdio")
    if cmd == "ui":
        from .browser import serve

        serve(e, a.port, manage=a.manage, open_browser=not a.no_browser)


def answer_text(result):
    """Readable answer: each quoted sentence with the record and place it came from."""
    if not result["answered"]:
        lines = ["The memory does not contain an answer to this question."]
        if result["missing"]:
            lines.append("Not found in memory: " + ", ".join(result["missing"]))
        lines += [
            f"Related: #{r['id']} {r['kind']} {r['topic']}"
            for r in result["related"][:3]
        ]
        return "\n".join(lines)
    lines = []
    for n, item in enumerate(result["answer"], 1):
        place = item["source"]
        if item["anchor"]:
            place = item["anchor"] + (f":{item['line']}" if item["line"] else "")
        lines += [
            f"{n}. {item['text']}",
            f"   #{item['id']} {item['kind']} | {item['topic']} | {place}",
        ]
    return "\n".join(lines)


def main():
    if sys.argv[1:2] == ["hook"]:
        from .hooks import main as hook

        sys.exit(hook(sys.argv[2:]))
    try:
        args = parser().parse_args()
        result = execute(args)
        if args.pretty and args.cmd == "plan":
            print(result["trust"], *result["warnings"], sep="\n", file=sys.stderr)
            print(result["text"])
            return
        if args.pretty and args.cmd in {"resume", "context"}:
            packet = result.get("context", result)
            print(packet["trust"], file=sys.stderr)
            if packet["review"]:
                print("Review", packet["review"], file=sys.stderr)
            print(packet["text"])
            return
        if args.cmd == "ask" and not args.json:
            if isinstance(sys.stdout, io.TextIOWrapper):
                sys.stdout.reconfigure(errors="replace")
            print(answer_text(result))
            return
        if args.pretty and args.cmd == "search":
            for row in result:
                print(f"#{row['id']}  {row['kind']}  {row['topic']}  ({row['source']})")
            return
        if result is not None:
            print(json.dumps(result, ensure_ascii=True, indent=2))
    except (
        ValueError,
        OSError,
        RuntimeError,
        sqlite3.Error,
        KeyError,
        TypeError,
    ) as ex:
        print(
            "Splicairn:",
            str(ex)
            if isinstance(ex, (ValueError, sqlite3.Error, FileNotFoundError))
            else type(ex).__name__
            + " — check workspace, input, and model installation",
            file=sys.stderr,
        )
        sys.exit(2)
