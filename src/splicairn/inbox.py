"""Review queue for memories proposed by sessions and repository scans.

Nothing in this queue becomes memory until the owner accepts it. Rejected and
accepted proposals are kept so the same text is never proposed twice.
"""

import sqlite3
import time

from .security import clean, label

KINDS = (
    "decision",
    "instruction",
    "constraint",
    "requirement",
    "preference",
    "architecture",
    "task",
)
# Origins of proposals found in repository text by capture.refresh.
REPOSITORY = ("git history", "decision records", "agent files", "code comments")
SCHEMA = """CREATE TABLE IF NOT EXISTS proposals(
 id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, topic TEXT NOT NULL,
 body TEXT NOT NULL, origin TEXT NOT NULL, quote TEXT DEFAULT '', session TEXT DEFAULT '',
 created REAL NOT NULL, reference TEXT DEFAULT '', state TEXT DEFAULT 'pending',
 UNIQUE(kind, topic, body))"""


def ensure(db):
    db.execute(SCHEMA)


def _item(raw):
    kind = raw.get("kind")
    if kind not in KINDS:
        raise ValueError("Unsupported proposal type")
    body = clean(str(raw.get("body", "")), 1000)
    topic = label(" ".join(str(raw.get("topic", "")).split())[:160], 160).casefold()
    quote = str(raw.get("quote", "") or "")[:600]
    quote = clean(quote, 600) if quote.strip() else ""
    reference = str(raw.get("reference", "") or "")[:300]
    reference = label(reference, 300) if reference.strip() else ""
    return kind, topic, body, quote, reference


def propose(store, items, origin, session=""):
    """Queue proposals. Secrets, duplicates and known memories are skipped."""
    origin = label(origin, 80)
    session = label(session, 100) if session else ""
    added = []
    with store.db(True) as db:
        ensure(db)
        for raw in items:
            try:
                kind, topic, body, quote, reference = _item(raw)
            except (ValueError, TypeError, AttributeError):
                continue
            known = db.execute(
                "SELECT 1 FROM docs WHERE active=1 AND kind=? AND body=? LIMIT 1",
                (kind, body),
            ).fetchone()
            if known:
                continue
            cursor = db.execute(
                """INSERT OR IGNORE INTO proposals(kind,topic,body,origin,quote,session,created,reference)
                VALUES(?,?,?,?,?,?,?,?)""",
                (kind, topic, body, origin, quote, session, time.time(), reference),
            )
            if cursor.rowcount:
                added.append(cursor.lastrowid)
    return added


def pending(db, limit=50):
    try:
        rows = db.execute(
            "SELECT * FROM proposals WHERE state='pending' ORDER BY id LIMIT ?",
            (limit,),
        ).fetchall()
    except sqlite3.OperationalError as error:
        if "no such table" in str(error):
            return []
        raise
    return [{**dict(r), "queue": "proposal"} for r in rows]


def count(db):
    try:
        return db.execute(
            "SELECT count(*) FROM proposals WHERE state='pending'"
        ).fetchone()[0]
    except sqlite3.OperationalError as error:
        if "no such table" in str(error):
            return 0
        raise


def review(store, ident, approve):
    """Accept a proposal into memory or reject it. Returns the stored memory."""
    if type(ident) is not int or not 0 < ident < 2**63 or type(approve) is not bool:
        raise ValueError("Select a pending suggestion")
    with store.db(True) as db:
        ensure(db)
        row = db.execute(
            "SELECT * FROM proposals WHERE id=? AND state='pending'", (ident,)
        ).fetchone()
        if not row:
            raise ValueError("Select a pending suggestion")
        result = {"id": ident, "state": "rejected"}
        if approve:
            source = f"reviewed {row['origin']}"
            if row["origin"] in REPOSITORY and row["reference"]:
                source = f"{source}: {row['reference']}"[:200]
            result = store._put(
                db,
                row["kind"],
                row["topic"],
                row["body"],
                source,
                1,
                None,
                "",
                None,
            )
        db.execute(
            "UPDATE proposals SET state=? WHERE id=?",
            ("accepted" if approve else "rejected", ident),
        )
        return result


def by_origin(db, origin, limit=200):
    """Pending proposals from one origin, oldest first, for a bulk-accept preview."""
    origin = label(origin, 80)
    try:
        rows = db.execute(
            "SELECT * FROM proposals WHERE state='pending' AND origin=? ORDER BY id LIMIT ?",
            (origin, limit),
        ).fetchall()
    except sqlite3.OperationalError as error:
        if "no such table" in str(error):
            return []
        raise
    return [{**dict(r), "queue": "proposal"} for r in rows]


def origins(db):
    """Pending proposal counts per origin."""
    try:
        rows = db.execute(
            "SELECT origin, count(*) FROM proposals WHERE state='pending' "
            "GROUP BY origin ORDER BY origin"
        ).fetchall()
    except sqlite3.OperationalError as error:
        if "no such table" in str(error):
            return {}
        raise
    return {r[0]: r[1] for r in rows}


def accept_all(store, origin, limit=200, ids=None):
    """Accept pending proposals from one origin after the owner previewed them.

    With ids, only those previewed proposals are accepted, so anything queued
    after the preview still waits for review.
    """
    if ids is not None and (
        not isinstance(ids, list | tuple)
        or len(ids) > limit
        or any(type(i) is not int for i in ids)
    ):
        raise ValueError("Select pending suggestions")
    with store.db() as db:
        found = [r["id"] for r in by_origin(db, origin, limit)]
    wanted = None if ids is None else set(ids)
    chosen = [i for i in found if wanted is None or i in wanted]
    accepted = []
    for ident in chosen:
        try:
            accepted.append(review(store, ident, True))
        except ValueError:
            continue
    return accepted
