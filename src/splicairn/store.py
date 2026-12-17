"""One isolated SQLite database per canonical workspace."""

import json
import re
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

from . import transfer as portable
from .code import head, scan
from .python_links import fingerprint
from .relations import index_references, migrate
from .security import clean, digest, label, source_bytes, storage

KINDS = {
    "decision": "semantic",
    "fact": "semantic",
    "instruction": "procedural",
    "event": "episodic",
    "checkpoint": "episodic",
    "task": "working",
    "requirement": "procedural",
    "bug": "working",
    "preference": "semantic",
    "constraint": "procedural",
    "completed": "episodic",
    "failure": "episodic",
    "correction": "episodic",
    "architecture": "semantic",
    "question": "working",
    "handoff": "episodic",
    "outcome": "episodic",
    "test": "semantic",
}
DDL = """
BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS files(path TEXT PRIMARY KEY, hash TEXT, rev TEXT);
CREATE TABLE IF NOT EXISTS docs(
 id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, topic TEXT NOT NULL, body TEXT NOT NULL,
 source TEXT NOT NULL, session TEXT NOT NULL, created REAL NOT NULL, expires REAL, confidence REAL NOT NULL,
 active INTEGER DEFAULT 1, version INTEGER DEFAULT 1, previous INTEGER, anchor TEXT DEFAULT '', hash TEXT DEFAULT '',
 line INTEGER DEFAULT 0, endline INTEGER DEFAULT 0, refs TEXT DEFAULT '[]', rev TEXT DEFAULT '');
CREATE INDEX IF NOT EXISTS current_topic ON docs(active,kind,topic);
CREATE INDEX IF NOT EXISTS anchors ON docs(anchor);
CREATE TABLE IF NOT EXISTS vectors(id INTEGER REFERENCES docs ON DELETE CASCADE, model TEXT, value BLOB, PRIMARY KEY(id,model));
CREATE VIRTUAL TABLE IF NOT EXISTS terms USING fts5(topic, body, anchor, tokenize='unicode61');
CREATE TRIGGER IF NOT EXISTS created AFTER INSERT ON docs BEGIN
 INSERT INTO terms(rowid,topic,body,anchor) VALUES(new.id,new.topic,new.body,new.anchor);
END;
CREATE TRIGGER IF NOT EXISTS removed AFTER DELETE ON docs BEGIN DELETE FROM terms WHERE rowid=old.id; END;
PRAGMA user_version=1;
COMMIT;
"""


class Store:
    def __init__(self, root=".", session=None, models="auto"):
        self.root = Path(root).resolve(strict=True)
        if not self.root.is_dir():
            raise ValueError("Project root must be a directory")
        self.home = storage(self.root)
        self.session = label(session or uuid.uuid4().hex[:12], 100)
        self.models = models
        with self.db() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version > 2:
                raise RuntimeError("Newer schema. Upgrade Splicairn.")
            if not version:
                db.commit()
                db.execute("PRAGMA journal_mode=WAL")
                db.execute("BEGIN IMMEDIATE")
                if db.execute("PRAGMA user_version").fetchone()[0] == 0:
                    statement = ""
                    for line in DDL.splitlines():
                        if line in {"BEGIN IMMEDIATE;", "COMMIT;"}:
                            continue
                        statement += line + "\n"
                        if sqlite3.complete_statement(statement):
                            db.execute(statement)
                            statement = ""
                db.commit()
            if version < 2:
                migrate(db)
        # A covering partial index keeps packet validation independent of the
        # number of unanchored events. It is safe for older v2 readers.
        with self.db() as db:
            indexed = db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='index' AND name='packet_anchors'"
            ).fetchone()
        if not indexed:
            with self.db(True) as db:
                db.execute(
                    "CREATE INDEX IF NOT EXISTS packet_anchors ON docs(id) WHERE active=1 AND kind!='code' AND anchor!=''"
                )

    @contextmanager
    def db(self, write=False):
        path = self.home / "memory.sqlite3"
        for candidate in (
            path,
            path.with_name(path.name + "-wal"),
            path.with_name(path.name + "-shm"),
            path.with_name(path.name + "-journal"),
        ):
            try:
                info = candidate.lstat()
            except FileNotFoundError:
                continue
            import stat

            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_nlink != 1
                or getattr(info, "st_file_attributes", 0) & 1024
            ):
                raise ValueError("Unsafe database path")
        db = sqlite3.connect(path, timeout=20)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA secure_delete=ON")
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db
            db.commit()
        finally:
            db.close()

    def index(self, *, rebuild=False, active=False, cancelled=None, verify=False):
        with self.db(True) as db:
            known = dict(db.execute("SELECT path,hash FROM files"))
            if rebuild:
                known = dict.fromkeys(known, "")
            from .project import Tracker

            tracker = Tracker(db, cancelled, verify) if active else None
            if tracker is None:
                changed, removed, skipped = scan(self.root, known)
            else:
                changed, removed, skipped = scan(self.root, known, tracker=tracker)
            rev = head(self.root)
            prior = {}
            previous_functions = {}
            for path in removed | changed.keys():
                for row in db.execute(
                    "SELECT anchor,topic,body,line,rev FROM docs WHERE kind='code' AND anchor=?",
                    (path,),
                ):
                    prior.setdefault(digest(row["body"].encode()), []).append(row)
                    if path.endswith(".py"):
                        signature = fingerprint(row["body"], row["topic"])
                        if signature:
                            previous_functions.setdefault(signature, []).append(row)
            moved = 0
            renames = []
            function_counts = {}
            for filename, (_, units) in changed.items():
                if filename.endswith(".py"):
                    for _, _, symbol, text, _ in units:
                        sig = fingerprint(text, symbol)
                        if sig:
                            function_counts[sig] = function_counts.get(sig, 0) + 1
            counts = {}
            for _, parts in changed.values():
                for _, _, _, text, _ in parts:
                    key = digest(text.encode())
                    counts[key] = counts.get(key, 0) + 1
            for name in sorted(removed | changed.keys()):
                db.execute("DELETE FROM docs WHERE kind='code' AND anchor=?", (name,))
                db.execute("DELETE FROM files WHERE path=?", (name,))
            for name, (h, parts) in changed.items():
                db.execute("INSERT INTO files VALUES(?,?,?)", (name, h, rev))
                for a, b, key, body, refs in parts:
                    cursor = db.execute(
                        """INSERT INTO docs(kind,topic,body,source,session,created,confidence,anchor,hash,line,endline,refs,rev)
                      VALUES('code',?,?,?,?,?,1,?,?,?,?,?,?)""",
                        (
                            key,
                            body,
                            name,
                            self.session,
                            time.time(),
                            name,
                            h,
                            a,
                            b,
                            json.dumps(refs),
                            rev,
                        ),
                    )
                    index_references(db, cursor.lastrowid, body, json.dumps(refs))
                    signature = digest(body.encode())
                    old = prior.get(signature, [])
                    sig = fingerprint(body, key) if name.endswith(".py") else None
                    if (
                        sig
                        and len(previous_functions.get(sig, []))
                        == function_counts.get(sig)
                        == 1
                    ):
                        candidate = previous_functions[sig][0]
                        if candidate["topic"] != key:
                            renames.append(
                                {
                                    "from": candidate["anchor"],
                                    "old": candidate["topic"],
                                    "to": name,
                                    "new": key,
                                    "line": a,
                                    "id": cursor.lastrowid,
                                }
                            )
                            db.execute(
                                "INSERT INTO moves VALUES(?,?,?,?)",
                                (
                                    cursor.lastrowid,
                                    candidate["anchor"],
                                    candidate["line"],
                                    candidate["rev"],
                                ),
                            )
                    if (
                        len(old) == counts[signature] == 1
                        and old[0]["anchor"] != name
                        and old[0]["topic"] == key
                        and key != "module"
                    ):
                        db.execute(
                            "INSERT INTO moves VALUES(?,?,?,?)",
                            (
                                cursor.lastrowid,
                                old[0]["anchor"],
                                old[0]["line"],
                                old[0]["rev"],
                            ),
                        )
                        moved += 1
            if tracker:
                tracker.finish(changed, removed, known, rev, self.session)
        return {
            **({"reused": tracker.reused} if tracker else {}),
            "indexed": len(changed),
            "removed": len(removed),
            "skipped": skipped,
            "revision": rev,
            "moved_symbols": moved,
            "rename_candidates": renames,
        }

    def remember(
        self,
        kind: str,
        topic: str,
        body: str,
        *,
        source="owner",
        confidence=1.0,
        ttl=None,
        anchor="",
        correct=None,
        sequence: int | None = None,
        importance: float = 0.5,
    ):
        if kind in {"outcome", "handoff"}:
            raise ValueError("Use the structured handoff or outcome interface")
        with self.db(True) as db:
            return self._put(
                db,
                kind,
                topic,
                body,
                source,
                confidence,
                ttl,
                anchor,
                correct,
                sequence,
                importance,
            )

    def _put(
        self,
        db,
        kind,
        topic,
        body,
        source,
        confidence,
        ttl,
        anchor,
        correct,
        sequence=None,
        importance=0.5,
    ):
        if kind not in KINDS:
            raise ValueError("Unknown memory type")
        topic, body, source = (
            label(topic, 160).casefold(),
            clean(body),
            label(source, 200),
        )
        if (
            type(importance) not in (int, float)
            or not 0 <= importance <= 1
            or type(confidence) not in (int, float)
            or not 0 <= confidence <= 1
            or (
                ttl is not None
                and (type(ttl) not in (int, float) or not 0 < ttl <= 315576000)
            )
        ):
            raise ValueError("Invalid confidence or lifetime")
        if correct is not None and (type(correct) is not int or correct <= 0):
            raise ValueError("Invalid correction ID")
        if sequence is not None and (
            kind not in {"decision", "fact"}
            or type(sequence) is not int
            or not 0 < sequence < 2**63
            or correct is not None
        ):
            raise ValueError(
                "Ordered writes require a positive sequence and a decision or fact"
            )
        now = time.time()
        if kind == "task" and ttl is None:
            ttl = 604800
        h = digest(source_bytes(self.root, clean(anchor, 500))) if anchor else ""
        current = list(
            db.execute(
                "SELECT * FROM docs WHERE kind=? AND topic=? AND active=1 AND (expires IS NULL OR expires>?) ORDER BY id DESC",
                (kind, topic, now),
            )
        )
        version = 1
        if sequence is not None:
            latest = db.execute(
                "SELECT max(sequence) FROM docs WHERE kind=? AND topic=? AND source=?",
                (kind, topic, source),
            ).fetchone()[0]
            if latest is not None and sequence <= latest:
                raise ValueError(
                    "Sequence must advance beyond the previous source revision"
                )
            candidates = [
                r
                for r in current
                if r["source"] == source and r["sequence"] is not None
            ]
            if len(candidates) == 1:
                correct = candidates[0]["id"]
        if correct is not None:
            old = next((r for r in current if r["id"] == correct), None)
            if old is None:
                raise ValueError(
                    "Correction requires a live version with matching kind and topic"
                )
            version = old["version"] + 1
            db.execute("UPDATE docs SET active=0 WHERE id=?", (correct,))
        for r in current:
            if (
                sequence is None
                and r["id"] != correct
                and (
                    r["body"],
                    r["anchor"],
                    r["hash"],
                    r["source"],
                )
                == (body, anchor, h, source)
            ):
                return {"id": r["id"], "state": "duplicate"}
        cursor = db.execute(
            """INSERT INTO docs(kind,topic,body,source,session,created,expires,confidence,version,previous,anchor,hash,rev)
           VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                kind,
                topic,
                body,
                source,
                self.session,
                now,
                now + ttl if ttl else None,
                confidence,
                version,
                correct,
                anchor,
                h,
                head(self.root),
            ),
        )
        db.execute(
            "UPDATE docs SET sequence=?,importance=? WHERE id=?",
            (sequence, importance, cursor.lastrowid),
        )
        index_references(db, cursor.lastrowid, body)
        conflict = kind in (
            "constraint",
            "architecture",
            "preference",
            "instruction",
            "decision",
            "fact",
            "requirement",
        ) and any(r["id"] != correct and r["body"] != body for r in current)
        return {
            "id": cursor.lastrowid,
            "version": version,
            "state": "conflict" if conflict else "stored",
        }

    def checkpoint(self, done: str, pending: str, source="owner", *, cancelled=None):
        done, pending = clean(done, 3600), clean(pending, 3600)
        with self.db(True) as db:
            if cancelled and cancelled.is_set():
                raise RuntimeError("Checkpoint cancelled")
            record = self._put(
                db,
                "checkpoint",
                "handoff",
                f"Completed: {done}\nPending: {pending}",
                source,
                1,
                None,
                "",
                None,
            )
            if cancelled and cancelled.is_set():
                raise RuntimeError("Checkpoint cancelled")
            return record

    def finish_task(self, ident: int, summary: str):
        """Close one current task and persist its completion atomically."""
        if type(ident) is not int or not 0 < ident < 2**63:
            raise ValueError("Invalid task ID")
        with self.db(True) as db:
            task = self.rows(db, [ident]).get(ident)
            if not task or task["kind"] != "task" or task["status"] != "current":
                raise ValueError("Select an active task")
            result = self._put(
                db,
                "completed",
                task["topic"],
                f"[#{ident}] " + clean(summary, 3600),
                "owner",
                1,
                None,
                "",
                None,
            )
            db.execute("UPDATE docs SET active=0 WHERE id=?", (ident,))
            db.execute("UPDATE docs SET previous=? WHERE id=?", (ident, result["id"]))
            return result

    def forget(self, ident: int):
        with self.db(True) as db:
            if not db.execute(
                "DELETE FROM docs WHERE id=? AND kind!='code'", (ident,)
            ).rowcount:
                raise ValueError("Unknown memory. Remove code at source and reindex.")
        self.compact()

    def compact(self):
        with self.db(True) as db:
            n = db.execute("DELETE FROM docs WHERE expires<=?", (time.time(),)).rowcount
            db.execute("INSERT INTO terms(terms) VALUES('optimize')")
            db.commit()
            db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        return {"expired_removed": n}

    def rows(self, db, candidates=None, *, packet=False):
        """Keep competing claims in scope even if only one matches a search."""
        if candidates is None:
            records = db.execute("SELECT * FROM docs ORDER BY id DESC")
        else:
            extra = ""
            if packet:
                extra = """UNION SELECT id FROM docs
                    WHERE active=1 AND kind IN ('fact','decision','requirement','instruction','constraint')
                    UNION SELECT id FROM docs WHERE active=1 AND kind!='code' AND anchor!=''"""
            records = db.execute(
                f"""WITH selected(id) AS (SELECT value FROM json_each(?)),
                eligible(id) AS (
                    SELECT id FROM selected
                    UNION SELECT other.id FROM selected
                    JOIN docs original USING(id)
                    JOIN docs other ON original.kind=other.kind AND original.topic=other.topic
                     AND other.active=1
                    WHERE original.kind IN ('fact','decision','requirement','instruction','constraint','architecture','preference')
                    {extra}
                ) SELECT * FROM docs WHERE id IN eligible ORDER BY id DESC""",
                (json.dumps(list(candidates)),),
            )
        now = time.time()
        hashes = {}
        rows = {}
        groups = {}
        for record in records:
            r = dict(record)
            r["memory"] = KINDS.get(r["kind"], "source")
            status = "current"
            if not r["active"]:
                status = "superseded"
            elif r["expires"] and r["expires"] <= now:
                status = "expired"
            elif r["anchor"]:
                name = r["anchor"]
                if name not in hashes:
                    try:
                        hashes[name] = digest(source_bytes(self.root, name))
                    except (OSError, ValueError):
                        hashes[name] = None
                if hashes[name] != r["hash"]:
                    status = "stale"
            r["status"] = status
            rows[r["id"]] = r
            if status == "current" and r["kind"] in {
                "constraint",
                "architecture",
                "preference",
                "fact",
                "decision",
                "instruction",
                "requirement",
            }:
                groups.setdefault((r["kind"], r["topic"]), []).append(r)
        for group in groups.values():
            if len({r["body"] for r in group}) > 1:
                for r in group:
                    r["status"] = "conflict"
        for ident, path, line, rev in db.execute("SELECT * FROM moves"):
            if ident in rows:
                rows[ident]["moved_from"] = {"path": path, "line": line, "rev": rev}
        return rows

    def history(self):
        with self.db() as db:
            return list(self.rows(db).values())

    def timeline(
        self,
        *,
        scope: str | None = None,
        session: str | None = None,
        limit: int = 50,
        before: int | None = None,
    ) -> list[dict]:
        """Paged history in descending insertion order, including obsolete revisions."""
        if (
            type(limit) is not int
            or not 1 <= limit <= 500
            or (before is not None and (type(before) is not int or before <= 0))
        ):
            raise ValueError("Invalid page size or cursor")
        prefix = label(scope, 160).casefold().rstrip("/") if scope else ""
        if session is not None:
            session = label(session, 100)
        return [
            r
            for r in self.history()
            if (before is None or r["id"] < before)
            and (session is None or r["session"] == session)
            and (
                not prefix
                or r["topic"] == prefix
                or r["topic"].startswith(prefix + "/")
            )
        ][:limit]

    def evidence(self, ident):
        with self.db() as db:
            if type(ident) is not int or not 0 < ident < 2**63:
                raise ValueError("Unknown evidence ID")
            row = self.rows(db, [ident]).get(ident)
            if not row:
                raise ValueError("Unknown evidence ID")
            return row

    def status(self):
        with self.db() as db:
            return self._status(db, self.rows(db))

    def _status(self, db, rows):
        integrity = db.execute("PRAGMA quick_check").fetchone()[0]
        counts = {}
        for r in rows.values():
            counts[r["status"]] = counts.get(r["status"], 0) + 1
        return {
            "project": self.root.name,
            "session": self.session,
            "files": db.execute("SELECT count(*) FROM files").fetchone()[0],
            "counts": counts,
            "integrity": integrity,
        }

    def export(self, path, *, key_file=None):
        rows = self.history()
        if any(
            r["kind"] in {"instruction", "constraint"}
            and r["status"] in {"stale", "conflict"}
            for r in rows
        ):
            raise ValueError("Resolve mandatory instructions before export")
        data = [
            {
                k: r[k]
                for k in (
                    "id",
                    "anchor",
                    "hash",
                    "kind",
                    "topic",
                    "body",
                    "confidence",
                    "expires",
                    "source",
                    "session",
                    "created",
                    "importance",
                    "sequence",
                )
            }
            for r in rows
            if r["kind"] not in {"code", "outcome"} and r["status"] == "current"
        ]
        encoded = json.dumps({"format": 1, "records": data}, ensure_ascii=False)
        if len(data) > 1000 or len(encoded.encode()) > 4000000:
            raise ValueError(
                "Transfer too large. Compact or reduce the live history first."
            )
        portable.save(path, encoded.encode(), key_file)
        return {"exported": len(data)}

    def transfer(self, path, *, trusted=False, key_file=None):
        if not trusted:
            raise ValueError(
                "Review the export first and explicitly trust its contents"
            )
        try:
            data = json.loads(portable.load(path, key_file).decode("utf8"))
        except RecursionError as exc:
            raise ValueError("Transfer nesting limit exceeded") from exc
        if (
            not isinstance(data, dict)
            or type(data.get("format")) is not int
            or data["format"] != 1
            or not isinstance(data.get("records"), list)
            or len(data["records"]) > 1000
        ):
            raise ValueError("Unsupported handoff")
        ids = set()
        for r in data["records"]:
            if (
                not isinstance(r, dict)
                or type(r.get("id")) is not int
                or r["id"] <= 0
                or r["id"] in ids
                or not all(
                    isinstance(r.get(k), str)
                    for k in ("kind", "topic", "body", "source", "anchor", "hash")
                )
                or type(r.get("confidence")) not in (int, float)
                or "expires" not in r
                or (r["expires"] is not None and type(r["expires"]) not in (int, float))
            ):
                raise ValueError("Malformed or duplicate handoff record")
            if r["kind"] == "outcome":
                raise ValueError("Outcome references are project-local")
            if r["kind"] == "handoff":
                from .continuity import HANDOFF, fields, parse_record

                fields(parse_record(r["body"]), HANDOFF)
            ids.add(r["id"])
        results = []
        translated = {}

        def remap(match):
            old = int(match[1])
            return (
                f"[#{translated[old]}]"
                if old in translated
                else f"[external reference {old}]"
            )

        with self.db(True) as db:
            for r in reversed(data["records"]):
                anchor = r.get("anchor", "")
                if (
                    anchor
                    and digest(source_bytes(self.root, clean(anchor, 500))) != r["hash"]
                ):
                    raise ValueError(
                        "Source hash mismatch. Transfer requires the same code revision."
                    )
                ttl = None if r["expires"] is None else r["expires"] - time.time()
                if ttl is not None and ttl <= 0:
                    continue
                results.append(
                    self._put(
                        db,
                        r["kind"],
                        r["topic"],
                        re.sub(r"\[#(\d{1,12})\]", remap, r["body"]),
                        "import/" + clean(r["source"], 170),
                        r["confidence"],
                        ttl,
                        anchor,
                        None,
                        importance=r.get("importance", 0.5),
                        sequence=r.get("sequence"),
                    )
                )
                translated[r["id"]] = results[-1]["id"]
        return results
