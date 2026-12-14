import argparse
import json
import sqlite3
import sys

from .neural import DEFAULT, SPEC, install
from .retrieve import Engine
from .store import KINDS


def parser():
    p = argparse.ArgumentParser(
        prog="splicairn", description="Local project memory with inspectable evidence"
    )
    p.add_argument("--root", default=".", help="workspace directory")
    p.add_argument("--session")
    p.add_argument(
        "--lexical", action="store_true", help="use FTS only, including for MCP and UI"
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    def command(name, help):
        return sub.add_parser(name, help=help)

    for name, desc in [
        ("init", "initialize private storage"),
        ("index", "refresh code and markdown"),
        ("status", "check memory integrity"),
        ("history", "show all versions"),
        ("compact", "purge expired records"),
        ("sample", "create a two-session example in an empty root"),
    ]:
        command(name, desc)
    m = command("models", "download and verify local neural models")
    m.add_argument("names", nargs="*", default=list(DEFAULT), metavar="MODEL")
    r = command("remember", "record a memory or supersede a version")
    r.add_argument("kind", choices=sorted(KINDS))
    r.add_argument("topic")
    r.add_argument("body")
    r.add_argument("--source", default="owner")
    r.add_argument("--anchor", default="")
    r.add_argument("--correct", type=int)
    r.add_argument("--ttl", type=int)
    r.add_argument("--confidence", type=float, default=1)
    s = command("search", "retrieve evidence")
    s.add_argument("query")
    s.add_argument("-k", type=int, default=8)
    s.add_argument(
        "--mode", choices=["lexical", "dense", "hybrid", "full"], default="full"
    )
    s.add_argument("--kind")
    w = command("resume", "refresh, consolidate, retrieve and verify live evidence")
    w.add_argument("query")
    w.add_argument("--budget", type=int, default=512)
    c = command("context", "build a bounded evidence packet")
    c.add_argument("query")
    c.add_argument("--budget", type=int, default=512)
    for name in ["evidence", "forget"]:
        command(name, name + " by memory ID").add_argument("id", type=int)
    h = command("checkpoint", "record a handoff")
    h.add_argument("completed")
    h.add_argument("pending")
    command("export", "save current portable memories and anchor hashes").add_argument(
        "path"
    )
    x = command("import", "load reviewed memories")
    x.add_argument("path")
    x.add_argument("--trust", action="store_true", required=True)
    command("mcp", "serve the stdio protocol").add_argument(
        "--allow-checkpoint", action="store_true"
    )
    command("ui", "serve read-only local inspector").add_argument(
        "--port", type=int, default=7864
    )
    return p


def execute(a):
    cmd = a.cmd
    if cmd == "models":
        if set(a.names) - SPEC.keys():
            raise ValueError("Choose models from " + ", ".join(SPEC))
        install(a.names)
        return {"verified": a.names}
    if cmd == "sample":
        from .sample import seed

        return seed(a.root)
    e = Engine(a.root, a.session, None if a.lexical else "auto")
    if cmd in {"init", "status"}:
        return e.status()
    if cmd in {"index", "history", "compact"}:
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
        )
    if cmd == "search":
        return e.search(a.query, a.k, mode=a.mode, kind=a.kind)
    if cmd == "resume":
        from .workflow import resume

        return resume(e, a.query, a.budget)
    if cmd == "context":
        return e.context(a.query, a.budget)
    if cmd == "checkpoint":
        return e.checkpoint(a.completed, a.pending)
    if cmd == "evidence":
        return e.evidence(a.id)
    if cmd == "forget":
        e.forget(a.id)
        return {"deleted": a.id}
    if cmd == "export":
        return e.export(a.path)
    if cmd == "import":
        return e.transfer(a.path, trusted=a.trust)
    if cmd == "mcp":
        from .protocol import server

        server(e, a.allow_checkpoint).run(transport="stdio")
    if cmd == "ui":
        from .browser import serve

        serve(e, a.port)


def main():
    try:
        result = execute(parser().parse_args())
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
