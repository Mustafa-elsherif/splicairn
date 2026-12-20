"""Loopback-only browser. No cross-origin access, file serving or remote assets."""

import json
import secrets
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ASSETS = Path(__file__).with_name("web")
MIME = {
    "index.html": "text/html",
    "locale.js": "text/javascript",
    "icons.js": "text/javascript",
    "views.js": "text/javascript",
    "boot.js": "text/javascript",
    "state.js": "text/javascript",
    "ui.js": "text/javascript",
    "parts.js": "text/javascript",
    "projects.js": "text/javascript",
    "ask.js": "text/javascript",
    "home.js": "text/javascript",
    "memory.js": "text/javascript",
    "studio.js": "text/javascript",
    "sessions.js": "text/javascript",
    "graph.js": "text/javascript",
    "agents.js": "text/javascript",
    "brief.js": "text/javascript",
    "demo.js": "text/javascript",
    "tokens.css": "text/css",
    "layers.svg": "image/svg+xml",
    "app.js": "text/javascript",
    "style.css": "text/css",
    "mark.svg": "image/svg+xml",
}


def activity(engine, a, manage):
    from .continuity import append, guard, latest
    from .planner import plan_task
    from .project import overview, review
    from .workspace import configuration, discover, opened, preview

    action = a.get("action")
    if action == "preview":
        return preview(engine)
    if action == "open":
        if manage:
            opened(engine)
        return {"opened": True}
    if action in ("agents", "diagnose"):
        flags = (a.get("events", False), a.get("checkpoint", False))
        if action == "agents":
            return configuration(engine, *flags)
        import asyncio

        return asyncio.run(discover(engine, *flags))
    if action == "inspect":
        return engine.evidence(a.get("id"))
    if action == "overview":
        return {
            **overview(engine),
            "latest": latest(engine),
            "manage": manage,
            "lexical": engine.models is None,
        }
    if action == "home":
        from .home import home

        return {**home(engine), "manage": manage}
    if action == "ask":
        from .ask import ask

        return ask(engine, a.get("q"), a.get("limit", 3))
    if action == "topics":
        from .planner import suggest_topics

        return suggest_topics(engine, a.get("query"))
    if action == "plan":
        return plan_task(
            engine,
            a.get("query"),
            scope=a.get("scope", ""),
            budget=a.get("budget", 1024),
            byte_limit=a.get("bytes", 8192),
            learning=a.get("learning", False),
            strict=a.get("strict", False),
        )
    if action == "guard":
        return guard(engine, a.get("operation"), a.get("target"))
    if action in ("brief", "brief_preview"):
        from . import brief

        if action == "brief_preview":
            return {"diffs": brief.preview(engine, a.get("targets"), _flag(a))}
        built = brief.build(engine)
        return {**built, "targets": brief.status(engine, built)}
    if action == "source_preview":
        from .inbox import by_origin

        with engine.db() as db:
            return {"origin": a.get("origin"), "items": by_origin(db, a.get("origin"))}
    if not manage:
        raise ValueError("Start ui --manage for changes")
    if action in ("refresh", "verify"):
        from .capture import refresh

        result = engine.index(active=True, verify=action == "verify")
        if isinstance(result, dict):
            result["capture"] = refresh(engine)
        return result
    if action == "accept_all":
        from .inbox import accept_all

        ids = a.get("ids")
        if not isinstance(ids, list) or not ids:
            raise ValueError("Preview the suggestions first")
        done = accept_all(engine, a.get("origin"), ids=ids)
        return {"accepted": len(done), "origin": a.get("origin")}
    if action == "review":
        return review(
            engine, a.get("id"), a.get("approve"), a.get("queue") or "repository"
        )
    if action in ("handoff", "outcome"):
        return append(
            engine, action, a.get("record"), source="fieldbook", ttl=a.get("ttl")
        )
    if action == "brief_edit":
        from .brief import change

        return change(
            engine, a.get("op"), a.get("id"), a.get("section"), a.get("value")
        )
    if action == "brief_sync":
        from .brief import status, sync

        result = sync(
            targets=a.get("targets"),
            remove=_flag(a),
            yes=True,
            store=engine,
            quiet=True,
        )
        return {**result, "targets": status(engine)}
    if action == "finish":
        return engine.finish_task(a.get("id"), a.get("summary"))
    if action == "forget":
        engine.evidence(a.get("id"))
        engine.forget(a["id"])
        return {"deleted": a["id"]}
    if action == "compact":
        return engine.compact()
    if action == "save" and a.get("kind") in (
        "task",
        "decision",
        "constraint",
        "instruction",
        "failure",
        "completed",
        "requirement",
        "question",
        "preference",
        "architecture",
    ):
        return engine.remember(
            a["kind"],
            a.get("topic"),
            a.get("body"),
            correct=a.get("correct"),
            ttl=a.get("ttl"),
            source="fieldbook",
        )
    raise ValueError("Unknown request")


def _flag(a):
    remove = a.get("remove", False)
    if type(remove) is not bool:
        raise ValueError("Invalid brief request")
    return remove


def create(engine, port, *, manage=False, workspace=None):
    from .workspace import Workspace

    registry = workspace or Workspace([engine])
    default = next(iter(registry.items)) if workspace is None else None
    secret = secrets.token_urlsafe(32)
    guard = threading.BoundedSemaphore(2)

    class Handler(BaseHTTPRequestHandler):
        timeout = 15

        def log_message(self, *args):
            pass

        def send(self, data, kind="application/json", code=200):
            self.send_response(code)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
            )
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            name = "index.html" if self.path == "/" else self.path[1:]
            if self.headers.get("Host") != self.server.host or name not in MIME:
                return self.send_error(404)
            asset = ASSETS / name
            if not asset.is_file():
                return self.send_error(404)
            self.send(asset.read_bytes(), MIME[name])

        def refuse(self, code):
            # Drain a small body first: closing with unread bytes resets the
            # socket on Windows before the client can read the status line.
            try:
                length = int(self.headers.get("Content-Length", 0))
            except ValueError:
                length = 0
            if 0 < length < 8192:
                self.rfile.read(length)
            self.send_error(code)

        def do_POST(self):
            key = self.headers.get("X-Workspace", "")
            if (
                self.headers.get("Host") != self.server.host
                or self.headers.get("Origin") != "http://" + self.server.host
                or self.path != "/api"
                or not key.isascii()
                or not secrets.compare_digest(key, secret)
            ):
                return self.refuse(403)
            if not guard.acquire(False):
                return self.refuse(429)
            try:
                length = int(self.headers.get("Content-Length", 0))
                if not 0 < length < 8192:
                    raise ValueError("Bad request size")
                a = json.loads(self.rfile.read(length))
                if not isinstance(a, dict) or not a.get("action"):
                    raise ValueError("Unknown request")
                if a["action"] == "choose":
                    if not manage or set(a) - {"action", "project", "language"}:
                        raise ValueError("No browser path registration")
                    return self.send(
                        json.dumps(
                            {"key": registry.choose(a.get("language") == "ar")}
                        ).encode()
                    )
                if a["action"] == "projects":
                    return self.send(
                        json.dumps(
                            {
                                "projects": registry.listing(),
                                "manage": manage,
                                "default": default,
                                "picker": manage and registry.picker,
                            }
                        ).encode()
                    )
                engine = registry.resolve(a.get("project", default))
                if a.get("action") not in ("load", "search"):
                    result = activity(engine, a, manage)
                elif a["action"] == "load":
                    result = {**engine.fieldbook(), "manage": manage}
                else:
                    start = time.perf_counter()
                    q = a.get("q")
                    budget = a.get("budget")
                    if type(budget) is not int or not 32 <= budget <= 32768:
                        raise ValueError("Invalid budget")
                    mode = a.get("mode", "full")
                    strict = a.get("strict", False)
                    compact = a.get("compact", False)
                    if (
                        mode not in ("full", "adaptive", "lexical", "dense")
                        or type(strict) is not bool
                        or type(compact) is not bool
                    ):
                        raise ValueError("Invalid retrieval controls")
                    hits = engine.search(q, 20, mode=mode)
                    result = {
                        "hits": hits[:12],
                        "context": engine._assemble(
                            q, budget, hits, strict=strict, compact=compact
                        ),
                    }
                    result["elapsed_ms"] = round(
                        (time.perf_counter() - start) * 1000, 1
                    )
                    result["device"] = getattr(engine.model(), "device", "cpu")
                self.send(json.dumps(result).encode())
            except ValueError as ex:
                self.send(json.dumps({"error": str(ex)}).encode(), code=400)
            except Exception:  # noqa: BLE001 - mask internal errors at the HTTP boundary
                self.send(
                    b'{"error":"Check local models, input and workspace integrity."}',
                    code=500,
                )
            finally:
                guard.release()

    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    srv.host = f"127.0.0.1:{srv.server_port}"
    return srv, "http://" + srv.host + "/#" + secret


def serve(engine, port, *, manage=False, open_browser=True, workspace=None):
    srv, url = create(engine, port, manage=manage, workspace=workspace)
    print("Private viewer link (keep local)", url, flush=True)
    if open_browser:
        threading.Timer(0.3, lambda: webbrowser.open(url)).start()
    with srv:
        srv.serve_forever()
