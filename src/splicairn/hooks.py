"""Entry point for agent lifecycle hooks: `splicairn hook <event>`.

A hook must never get in the agent's way. It reads the event JSON from stdin,
finds the project memory for the working directory and either prints context
or records the session. It loads no models, and on any problem it prints
nothing and exits 0.
"""

import json
import os
import re
import sys
import time
from pathlib import Path

from .security import digest

RULES = ("instruction", "constraint", "requirement", "preference")
DECISIONS = ("decision", "architecture")
CAPTURE = {"Stop", "SessionEnd", "PreCompact", "SubagentStop"}
STOP = {
    "the",
    "and",
    "for",
    "with",
    "that",
    "this",
    "what",
    "which",
    "when",
    "where",
    "how",
    "why",
    "are",
    "was",
    "were",
    "has",
    "have",
    "had",
    "not",
    "but",
    "you",
    "your",
    "our",
    "can",
    "could",
    "should",
    "would",
    "will",
    "from",
    "into",
    "about",
    "there",
    "their",
    "they",
    "them",
    "then",
    "than",
    "also",
    "just",
    "like",
    "make",
    "does",
    "did",
    "its",
    "it's",
}


def locate(start):
    """The nearest folder at or above `start` that already has a memory."""
    base = Path(os.getenv("SPLICAIRN_HOME") or Path.home() / ".splicairn").absolute()
    path = Path(start).resolve()
    for candidate in (path, *path.parents):
        home = base / digest(os.fsencode(os.path.normcase(candidate)))
        if (home / "memory.sqlite3").is_file():
            return candidate
    return None


def _options(argv):
    event, options = (argv[0] if argv else ""), {"budget": 1200, "threshold": 3.0}
    rest = list(argv[1:])
    while rest:
        name = rest.pop(0)
        if name in {"--budget", "--threshold"} and rest:
            value = rest.pop(0)
            try:
                number = float(value)
            except ValueError:
                continue
            if name == "--budget" and 200 <= number <= 8000:
                options["budget"] = int(number)
            elif name == "--threshold" and 0 <= number <= 100:
                options["threshold"] = number
    return event, options


def _line(text, limit=240):
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _when(stamp):
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(stamp))


BRIEF = {"purpose": 2, "structure": 4, "conventions": 3, "changes": 4, "pitfalls": 3}


def _brief(store, skip=()):
    """Brief lines the packet does not already carry: purpose, layout, habits, history."""
    from . import brief

    try:
        built = brief.build(store)
    except Exception:  # noqa: BLE001 - the packet must still be printed
        return []
    out = []
    for section in built["sections"]:
        cap = BRIEF.get(section["name"], 0)
        lines = [
            line
            for line in section["lines"]
            if not line["hidden"] and line["cite"] not in skip
        ][:cap]
        for line in lines:
            cite = f" ({line['cite']})" if line["cite"] else ""
            out.append(f"- {section['title']}: {_line(line['text'])}{cite}")
    return out


def packet(store, budget=1200):
    """A compact, cited start packet for a new session."""
    from . import inbox
    from .continuity import latest

    now = time.time()
    live = "active=1 AND kind!='code' AND (expires IS NULL OR expires>?)"
    with store.db() as db:

        def select(kinds, limit):
            marks = ",".join("?" * len(kinds))
            return [
                dict(r)
                for r in db.execute(
                    f"SELECT id,kind,topic,body,created,anchor FROM docs WHERE {live} AND kind IN ({marks}) "
                    "ORDER BY importance DESC, id DESC LIMIT ?",
                    (now, *kinds, limit),
                )
            ]

        rules, decisions, tasks = (
            select(RULES, 12),
            select(DECISIONS, 12),
            select(("task",), 8),
        )
        checkpoints = [
            dict(r)
            for r in db.execute(
                f"SELECT id,body,created,source FROM docs WHERE {live} AND kind='checkpoint' "
                "ORDER BY id DESC LIMIT 2",
                (now,),
            )
        ]
        status = store.rows(db, [r["id"] for r in rules + decisions + tasks])
        waiting = inbox.count(db)
    handoff = latest(store)
    since = checkpoints[1]["created"] if len(checkpoints) > 1 else None

    def item(r):
        state = status.get(r["id"], {}).get("status", "current")
        mark = "" if state == "current" else f" ({state}: check before relying on it)"
        return f"- #{r['id']}{mark} {_line(r['body'])}"

    sections = []
    attention = [
        r
        for r in rules + decisions
        if status.get(r["id"], {}).get("status") in {"stale", "conflict"}
    ]
    if attention:
        sections.append(
            ("Changed since recorded (verify first):", [item(r) for r in attention])
        )
    sections.append(("Rules:", [item(r) for r in rules if r not in attention]))
    sections.append(("Decisions:", [item(r) for r in decisions if r not in attention]))
    if checkpoints:
        last = checkpoints[0]
        sections.append(
            (
                f"Last checkpoint #{last['id']} ({_when(last['created'])}):",
                [
                    _line(part, 400)
                    for part in last["body"].splitlines()
                    if part.strip()
                ],
            )
        )
    if handoff.get("handoff"):
        h = handoff["handoff"]
        sections.append(
            (
                f"Last handoff #{handoff['id']} ({_when(handoff['created'])}):",
                [
                    _line(f"{name.title()}: {h[name]}")
                    for name in ("objective", "pending", "next")
                    if h.get(name)
                ],
            )
        )
    sections.append(("Open tasks:", [item(r) for r in tasks]))
    sections.append(
        ("Project brief:", _brief(store, {f"#{r['id']}" for r in attention}))
    )
    if since is not None:
        fresh = [r for r in rules + decisions if r["created"] > since]
        if fresh:
            sections.append(
                (
                    "New since the previous checkpoint:",
                    [f"#{r['id']}" for r in fresh][:12],
                )
            )
    head = (
        f"Project memory for {store.root.name} (Splicairn). Cite items as #id. "
        "Memory can lag behind the code: check marked items before relying on them."
    )
    out, limit = [head], budget * 4
    used = len(head)
    for title, lines in sections:
        if not lines:
            continue
        block = [title]
        for line in lines:
            if used + sum(len(b) + 1 for b in block) + len(line) + 1 > limit:
                break
            block.append(line)
        if len(block) > 1:
            out.extend(["", *block])
            used += sum(len(b) + 1 for b in block) + 1
    if waiting:
        tail = f"{waiting} suggested memories are waiting for the owner's review."
        if used + len(tail) + 2 <= limit:
            out.extend(["", tail])
    return "\n".join(out) + "\n" if len(out) > 1 else ""


def related(store, prompt, threshold=3.0):
    """Up to three memories that clearly match the prompt, for per-prompt recall."""
    words = []
    for word in re.findall(r"\w{3,}", str(prompt).casefold()):
        if word not in STOP and word not in words and not word.isdigit():
            words.append(word)
    if not words:
        return ""
    query = " OR ".join(f'"{w}"' for w in words[:12])
    with store.db() as db:
        rows = db.execute(
            """SELECT d.id, d.body, -bm25(terms) AS score FROM terms JOIN docs d ON d.id=terms.rowid
            WHERE terms MATCH ? AND d.active=1 AND d.kind NOT IN ('code','checkpoint','event','outcome')
            AND (d.expires IS NULL OR d.expires>?) ORDER BY bm25(terms) LIMIT 3""",
            (query, time.time()),
        ).fetchall()
    lines = [
        f"- #{r['id']} {_line(r['body'])}" for r in rows if r["score"] >= threshold
    ]
    return "Related project memory:\n" + "\n".join(lines) + "\n" if lines else ""


def capture(store, payload):
    """Record a session checkpoint and queue what it decided for review."""
    from . import inbox
    from .transcript import checkpoint_text, summarize

    path = Path(str(payload.get("transcript_path") or ""))
    if not path.name.endswith(".jsonl") or not path.is_file():
        return
    session = str(payload.get("session_id") or "")[:100] or "session"
    size = path.stat().st_size
    with store.db(True) as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS captures(session TEXT PRIMARY KEY, size INTEGER, checkpoint INTEGER)"
        )
        seen = db.execute(
            "SELECT size, checkpoint FROM captures WHERE session=?", (session,)
        ).fetchone()
    if seen and seen["size"] == size:
        return
    summary = summarize(path, store.root)
    for item in summary["proposals"]:
        item["reference"] = f"session {session[:8]} · {item['reference']}"
    checkpoint = seen["checkpoint"] if seen else None
    worth = (
        summary["files"]
        or summary["tests"]
        or summary["errors"]
        or any(p["kind"] == "task" for p in summary["proposals"])
    )
    with store.db(True) as db:
        if worth:
            done, pending = checkpoint_text(summary)
            live = None
            if checkpoint:
                live = db.execute(
                    "SELECT id FROM docs WHERE id=? AND active=1 AND kind='checkpoint' AND topic='handoff'",
                    (checkpoint,),
                ).fetchone()
            try:
                record = store._put(
                    db,
                    "checkpoint",
                    "handoff",
                    f"Completed: {done}\nPending: {pending}",
                    f"autopilot session {session[:12]}",
                    0.8,
                    None,
                    "",
                    live["id"] if live else None,
                )
                checkpoint = record["id"]
            except ValueError:
                pass
        db.execute(
            "INSERT OR REPLACE INTO captures(session,size,checkpoint) VALUES(?,?,?)",
            (session, size, checkpoint),
        )
    inbox.propose(store, summary["proposals"], "session", session)


def handle(event, options, payload):
    cwd = payload.get("cwd") or os.getcwd()
    root = locate(cwd)
    if root is None:
        return ""
    from .store import Store

    session = str(payload.get("session_id") or "")[:100] or None
    store = Store(root, session=session)
    if event == "SessionStart":
        return packet(store, options["budget"])
    if event == "UserPromptSubmit":
        return related(store, payload.get("prompt", ""), options["threshold"])
    if event in CAPTURE:
        if payload.get("stop_hook_active"):
            return ""
        try:
            capture(store, payload)
        finally:
            if event == "SessionEnd":
                from . import brief

                brief.refresh(store)
    return ""


def main(argv):
    """Run one hook. Always exits 0; prints only useful context."""
    try:
        event, options = _options(argv)
        raw = sys.stdin.buffer.read(1_000_001) if sys.stdin else b""
        if len(raw) > 1_000_000:
            return 0
        payload = json.loads(raw.decode("utf-8") or "{}")
        if not isinstance(payload, dict):
            return 0
        text = handle(event, options, payload)
        if text:
            sys.stdout.buffer.write(text.encode("utf-8"))
            sys.stdout.flush()
    except (Exception, SystemExit):  # noqa: BLE001 - a hook must never break the agent
        return 0
    return 0
