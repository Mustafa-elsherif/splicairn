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
            result = store._put(
                db,
                row["kind"],
                row["topic"],
                row["body"],
                f"reviewed {row['origin']}",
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


def accept_all(store, origin, limit=200):
    """Accept every pending proposal from one origin, after the owner previewed it."""
    origin = label(origin, 80)
    with store.db() as db:
        try:
            ids = [
                r[0]
                for r in db.execute(
                    "SELECT id FROM proposals WHERE state='pending' AND origin=? ORDER BY id LIMIT ?",
                    (origin, limit),
                )
            ]
        except sqlite3.OperationalError as error:
            if "no such table" in str(error):
                return []
            raise
    return [review(store, ident, True) for ident in ids]
