"""Structured agent events. No policy changes, command execution or automatic feedback."""

import json
import re
import time
from collections import Counter

from .security import clean, label

HANDOFF = (
    "objective",
    "completed",
    "pending",
    "decisions",
    "files",
    "tests",
    "failures",
    "constraints",
    "next",
)
FEEDBACK = ("task", "outcome", "tests", "missing", "conflicts", "corrections")
LISTS = ("selected", "used", "unnecessary", "incorrect")


def fields(data, keys):
    if not isinstance(data, dict) or data.keys() != set(keys):
        raise ValueError("Expected exactly " + ", ".join(keys))
    return {k: clean(data[k], 1000) for k in keys}


def parse_record(raw):
    try:
        return json.loads(clean(raw, 8000))
    except (ValueError, RecursionError) as exc:
        raise ValueError(
            "Provide a valid, secret-free JSON object under 8000 characters"
        ) from exc


def append(engine, kind, data, *, source="owner", cancelled=None, ttl=None):
    if kind == "handoff":
        event = fields(data, HANDOFF)
        topic = "session/" + engine.session
    elif kind == "outcome":
        if not isinstance(data, dict) or data.keys() != set(FEEDBACK + LISTS):
            raise ValueError("Expected " + ", ".join(FEEDBACK + LISTS))
        event = fields({k: data[k] for k in FEEDBACK}, FEEDBACK)
        if event["outcome"] not in {"success", "failed", "partial"}:
            raise ValueError("Use success, partial or failed")
        for name in LISTS:
            ids = data[name]
            if (
                not isinstance(ids, list)
                or len(ids) > 64
                or any(type(i) is not int or not 0 < i < 2**63 for i in ids)
                or len(ids) != len(set(ids))
            ):
                raise ValueError("Use up to 64 unique evidence IDs")
            event[name] = ids
        selected = set(event["selected"])
        if any(set(event[k]) - selected for k in LISTS[1:]) or set(event["used"]) & set(
            event["unnecessary"]
        ):
            raise ValueError("Feedback must describe selected evidence consistently")
        topic = "feedback/" + engine.session
    else:
        raise ValueError("Expected a handoff or outcome")
    body = json.dumps(event, ensure_ascii=False)
    with engine.db(True) as db:
        if kind == "outcome":
            for i in event["selected"]:
                if not db.execute(
                    "SELECT 1 FROM docs WHERE id=? AND kind!='outcome'", (i,)
                ).fetchone():
                    raise ValueError("Unknown project evidence")
        result = engine._put(db, kind, topic, body, source, 1, ttl, "", None)
        if cancelled and cancelled.is_set():
            raise RuntimeError("Write cancelled")
        return result


def latest(engine, session=""):
    sql = "SELECT id,body,session,source,created,rev FROM docs WHERE kind='handoff' AND active=1 AND (expires IS NULL OR expires>?)"
    args = [time.time()]
    if session:
        sql += " AND session=?"
        args.append(label(session, 100))
    with engine.db() as db:
        row = db.execute(sql + " ORDER BY id DESC LIMIT 1", args).fetchone()
    if not row:
        return {"handoff": None}
    return {
        **{k: row[k] for k in dict(row) if k != "body"},
        "handoff": fields(parse_record(row["body"]), HANDOFF),
        "trust": "Agent report. Verify files, tests and current rules.",
    }


def ranking_preview(engine, query, ids):
    """Local utility estimates from recorded outcomes. Never modify the live planner."""
    from .retrieve import words

    keys = words(clean(query, 1000))
    positive = Counter()
    negative = Counter()
    with engine.db() as db:
        for row in db.execute(
            """SELECT body FROM docs WHERE kind='outcome' AND active=1 AND source NOT LIKE 'import/%'
          AND (expires IS NULL OR expires>?) ORDER BY id DESC LIMIT 500""",
            (time.time(),),
        ):
            event = parse_record(row[0])
            if (
                not isinstance(event, dict)
                or not isinstance(event.get("task"), str)
                or not keys & words(event["task"])
            ):
                continue
            if any(
                not isinstance(event.get(k), list)
                or any(type(i) is not int for i in event[k])
                for k in LISTS
            ):
                continue
            if event.get("outcome") == "success":
                positive.update(event["used"])
            negative.update(event["incorrect"] + event["unnecessary"])
    return sorted(
        ids,
        key=lambda i: (1 + positive[i]) / (2 + positive[i] + negative[i]),
        reverse=True,
    )


def guard(engine, operation, target):
    """Advisory vocabulary for dependency, path and architectural checks."""
    operation = label(operation, 32).casefold()
    if operation not in {
        "read",
        "write",
        "delete",
        "install",
        "import",
        "run",
        "publish",
        "decision",
    }:
        raise ValueError("Unknown operation")
    target = label(target, 500).replace(chr(92), "/").casefold()
    warnings = []
    rules = []

    def warn(message, row=None):
        warnings.append(
            {
                "message": message,
                "id": row["id"] if row else None,
                "evidence": row["body"] if row else None,
            }
        )

    if operation in {"publish", "delete", "run"}:
        warn("Risky operation. Confirm scope and approval first.")
    if operation in {"read", "write", "delete", "import"} and (
        re.search(
            r"(^|/)(\.|~)|:|secret|credential|password|private.key|\.(pem|key)$", target
        )
        or target.startswith("/")
    ):
        warn("Sensitive or out-of-root path. Stop and verify permissions.")
    with engine.db() as db:
        ids = [
            r[0]
            for r in db.execute(
                """SELECT id FROM docs WHERE
            (active=1 AND kind IN ('constraint','instruction')) OR
            (kind IN ('requirement','decision','architecture') AND topic=?)""",
                (target,),
            )
        ]
        records = engine.rows(db, ids)
    paths = []
    for row in records.values():
        if row["status"] != "current":
            if row["status"] != "expired" or row["kind"] not in {
                "instruction",
                "constraint",
            }:
                warn(row["status"] + " record. Inspect the timeline.", row)
            continue
        topic = row["topic"]
        rules.append({"id": row["id"], "topic": topic, "body": row["body"]})
        if topic.startswith("allow/path/"):
            paths.append(row)
        prefix = f"deny/{operation}/"
        if topic.startswith(prefix):
            denied = topic[len(prefix) :].rstrip("/")
            if (
                denied == "*"
                or target == denied
                or target.startswith(denied + "/")
                or (
                    operation == "install"
                    and re.split(r"(?<=[\w.-])[<>=~!@\[ ]", target, 1)[0] == denied
                )
            ):
                warn(
                    "Proposed action conflicts with a confirmed rule. Review before proceeding.",
                    row,
                )
    if (
        paths
        and operation in {"read", "write", "delete", "import"}
        and not any(
            (target + "/").startswith(r["topic"][11:].rstrip("/") + "/") for r in paths
        )
    ):
        warn("Outside approved path prefixes. Obtain approval.", paths[0])
    return {
        "advisory": True,
        "intercepted": False,
        "warnings": warnings,
        "rules": rules,
        "review_required": bool(warnings),
    }
