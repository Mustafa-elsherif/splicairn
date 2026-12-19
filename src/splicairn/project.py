"""Opt-in incremental inventory, bounded change log and human-reviewed suggestions."""

import json
import re
import time
import tomllib
from pathlib import PurePosixPath

from . import inbox
from .code import CONFIG, LANG, check_visible
from .security import digest, label, source_bytes

SCHEMA = (
    """CREATE TABLE IF NOT EXISTS inventory(
    path TEXT PRIMARY KEY REFERENCES files ON DELETE CASCADE, stamp TEXT,
    hash TEXT, role TEXT, language TEXT, dependencies TEXT)""",
    """CREATE TABLE IF NOT EXISTS changes(
    id INTEGER PRIMARY KEY AUTOINCREMENT,path TEXT,operation TEXT,
    created REAL,rev TEXT,session TEXT,hash TEXT)""",
    """CREATE TABLE IF NOT EXISTS suggestions(
    id INTEGER PRIMARY KEY AUTOINCREMENT,path TEXT REFERENCES inventory ON DELETE CASCADE,
    line INTEGER, kind TEXT, topic TEXT, body TEXT, created REAL, rev TEXT,
    session TEXT, state TEXT DEFAULT 'pending')""",
)
MARKER = re.compile(
    r"^(decision|requirement|task|preference|constraint|question|architecture|instruction)\[([^\]]{1,160})\]:\s*(.{1,1000})$",
    re.IGNORECASE,
)


def dependencies(name, data):
    """Retain package names only. Do not evaluate build scripts or resolve URLs."""
    try:
        if name == "pyproject.toml":
            names = tomllib.loads(data.decode())["project"]["dependencies"]
        elif name == "Cargo.toml":
            names = list(tomllib.loads(data.decode())["dependencies"])
        elif name == "package.json":
            packages = json.loads(data)
            names = list(packages.get("dependencies", {})) + list(
                packages.get("devDependencies", {})
            )
        elif name == "requirements.txt":
            names = data.decode().splitlines()
        elif name == "go.mod":
            names = re.findall(r"(?m)^\s*(?:require )?([\w./-]+) v\d", data.decode())
        else:
            return []
        return sorted(
            {
                m[0]
                for n in names[:256]
                if isinstance(n, str)
                and (m := re.match(r"(?!https?://)(?:@[\w.-]+/)?[\w][\w./-]{0,120}", n))
            }
        )
    except (ValueError, AttributeError, TypeError, KeyError, RecursionError):
        return []


def stamp(st):
    return f"{st.st_dev}:{st.st_ino}:{st.st_size}:{st.st_mtime_ns}:{st.st_ctime_ns}"


def role(path):
    p = PurePosixPath(path)
    if p.name in CONFIG:
        return "config"
    if p.name.lower() in {"agents.md", "contributing.md", "security.md"}:
        return "convention"
    if p.suffix == ".md":
        return "docs"
    if re.search(r"(^|/)(tests?(/|_)|__tests__/)|[._](test|spec)\.", path):
        return "test"
    return "source"


def mark_time(db, name, stamp):
    db.execute(
        "CREATE TABLE IF NOT EXISTS project_times(name TEXT PRIMARY KEY,stamp REAL)"
    )
    db.execute("INSERT OR REPLACE INTO project_times VALUES(?,?)", (name, stamp))


class Tracker:
    def __init__(self, db, cancelled, verify):
        self.verify = verify
        self.db = db
        self.cancelled = cancelled
        for sql in SCHEMA:
            db.execute(sql)
        self.cache = {
            p: (s, h) for p, s, h in db.execute("SELECT path,stamp,hash FROM inventory")
        }
        self.pending = {}
        self.reused = 0

    def check(self):
        if self.cancelled and self.cancelled.is_set():
            raise RuntimeError("Refresh cancelled")

    def unchanged(self, path, st, known):
        self.check()
        if (
            not self.verify
            and known
            and st.st_nlink == 1
            and self.cache.get(path) == (stamp(st), known)
        ):
            self.reused += 1
            return True
        return False

    def record(self, path, st, data, h):
        p = PurePosixPath(path)
        markers = []
        if p.suffix == ".md":
            for i, line in enumerate(data.decode().splitlines(), 1):
                if match := MARKER.fullmatch(line.strip()):
                    try:
                        markers.append(
                            (
                                i,
                                match[1].lower(),
                                label(match[2], 160),
                                label(match[3], 1000),
                            )
                        )
                    except ValueError:
                        continue
                    if len(markers) >= 32:
                        break
        self.pending[path] = (
            stamp(st),
            h,
            role(path),
            LANG.get(p.suffix, p.suffix[1:]),
            json.dumps(dependencies(p.name, data)),
            markers,
        )

    def finish(self, changed, removed, known, rev, session):
        db = self.db
        now = time.time()
        for path, (*meta, markers) in self.pending.items():
            if path not in changed and path in self.cache:
                db.execute("UPDATE inventory SET stamp=? WHERE path=?", (meta[0], path))
                continue
            db.execute("INSERT INTO inventory VALUES(?,?,?,?,?,?)", (path, *meta))
            db.executemany(
                "INSERT INTO suggestions(path,line,kind,topic,body,created,rev,session) VALUES(?,?,?,?,?,?,?,?)",
                [(path, *m, now, rev, session) for m in markers],
            )
        for path in sorted(removed | changed.keys()):
            op = (
                "removed" if path in removed else "edited" if path in known else "added"
            )
            db.execute(
                "INSERT INTO changes(path,operation,created,rev,session,hash) VALUES(?,?,?,?,?,?)",
                (
                    path,
                    op,
                    now,
                    rev,
                    session,
                    known[path] if path in removed else changed[path][0],
                ),
            )
        db.execute("DELETE FROM changes WHERE id <= (SELECT max(id)-500 FROM changes)")
        mark_time(db, "refreshed", time.time())
        self.check()


def overview(engine):
    from .workspace import metadata

    with engine.db() as db:
        times = metadata(db)
        if not db.execute(
            "SELECT 1 FROM sqlite_master WHERE name='inventory'"
        ).fetchone():
            return {
                **times,
                "inventory": [],
                "recent": [],
                "pending": inbox.pending(db),
                "total": 0,
            }
        return {
            **times,
            "languages": dict(
                db.execute(
                    "SELECT language,count(*) FROM inventory GROUP BY language ORDER BY count(*) DESC"
                )
            ),
            "total": db.execute("SELECT count(*) FROM inventory").fetchone()[0],
            "inventory": [
                {
                    **dict(r),
                    "dependencies": json.loads(r["dependencies"]),
                    "area": r["path"].split("/")[0] if "/" in r["path"] else ".",
                }
                for r in db.execute("""SELECT path,role,language,dependencies,
            (SELECT count(*) FROM docs WHERE anchor=path AND kind='code' AND topic!='module') symbols
            FROM inventory ORDER BY role,path LIMIT 500""")
            ],
            "recent": [
                dict(r)
                for r in db.execute("SELECT * FROM changes ORDER BY id DESC LIMIT 30")
            ],
            "pending": inbox.pending(db)
            + [
                {**dict(r), "queue": "repository"}
                for r in db.execute(
                    "SELECT * FROM suggestions WHERE state='pending' ORDER BY id LIMIT 50"
                )
            ],
            "sources": inbox.origins(db),
        }


def review(engine, ident, approve, queue="repository"):
    if queue == "proposal":
        return inbox.review(engine, ident, approve)
    if queue != "repository":
        raise ValueError("Invalid review")
    if type(ident) is not int or not 0 < ident < 2**63 or type(approve) is not bool:
        raise ValueError("Invalid review")
    with engine.db(True) as db:
        if not db.execute(
            "SELECT 1 FROM sqlite_master WHERE name='suggestions'"
        ).fetchone():
            raise ValueError("Run refresh before reviewing suggestions")
        item = db.execute(
            "SELECT s.*,i.hash FROM suggestions s JOIN inventory i USING(path) WHERE id=? AND state='pending'",
            (ident,),
        ).fetchone()
        if not item:
            raise ValueError("Suggestion unavailable. Refresh project.")
        result = {"state": "rejected"}
        if approve:
            check_visible(engine.root, item["path"])
            if digest(source_bytes(engine.root, item["path"])) != item["hash"]:
                raise ValueError("Source changed. Refresh project.")
            result = engine._put(
                db,
                item["kind"],
                item["topic"],
                item["body"],
                f"reviewed line {item['line']}",
                1,
                None,
                item["path"],
                None,
            )
            if (
                db.execute(
                    "SELECT hash FROM docs WHERE id=?", (result["id"],)
                ).fetchone()[0]
                != item["hash"]
            ):
                raise ValueError("Source changed during review")
        db.execute(
            "DELETE FROM suggestions WHERE id=?",
            (ident,),
        )
        return result


def watch(engine, stop, interval=10):
    """Caller owns cancellation and explicitly opts in for this root."""
    if not 2 <= interval <= 3600:
        raise ValueError("Choose 2–3600 seconds")
    while not stop.is_set():
        yield engine.index(active=True, cancelled=stop)
        if stop.wait(interval):
            break
