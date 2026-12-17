"""A narrow lookup for one explicitly named policy. No estimated probabilities."""

import re

from . import neural
from .packet import build
from .policy import plan, support
from .security import clean

CLAIMS = ("fact", "decision", "requirement")


def _select(engine, db, query, terms, scope):
    # Keep the instructions and candidate validity checks in one read snapshot.
    ids = [
        r[0]
        for r in db.execute(
            "SELECT id FROM docs WHERE active=1 AND kind IN ('instruction','constraint')"
        )
    ]
    keys = terms(query)
    reason = ""
    matches = []
    if plan(query).intent == "history" or re.search(
        r"\b(old|retired|former|yesterday)\b", query, re.IGNORECASE
    ):
        reason = "inspect timeline"
    elif (
        not keys
        or len(keys) > 40
        or re.search(
            r"\b(who|why|when|and|or|not|except|without|compare)\b",
            query,
            re.IGNORECASE,
        )
    ):
        reason = "ambiguous request"
    else:
        # Search by title alone. Requiring all title terms prevents a body
        # mentioning another customer from being used to infer the topic.
        match = "topic : (" + " OR ".join(f'"{w}"' for w in sorted(keys)) + ")"
        # Drive the join from the FTS matches. The opposite loop order
        # asks FTS to repeat the search for every live claim.
        candidates = db.execute(
            """SELECT d.id,d.topic FROM terms CROSS JOIN docs d ON d.id=terms.rowid
               WHERE terms MATCH ? AND d.active=1
               AND d.kind IN ('decision','fact','requirement') LIMIT 2049""",
            (match,),
        )
        for i, (ident, topic) in enumerate(candidates):
            if i >= 2048:
                reason = "too many candidates"
                break
            if scope and not (topic == scope or topic.startswith(scope + "/")):
                continue
            title = terms(topic)
            if title and title <= keys:
                matches.append(ident)
    if not reason:
        ids.extend(matches)
    rows = engine.rows(db, ids)
    return rows, keys, reason


def focused(engine, query, budget, terms, *, scope=None, strict=False):
    if scope is not None:
        scope = clean(scope, 160).casefold().rstrip("/")
        if not scope:
            raise ValueError("Invalid topic scope")
    with engine.db() as db:
        rows, keys, reason = _select(engine, db, query, terms, scope)

    claims = [r for r in rows.values() if r["kind"] in CLAIMS]
    conflicts = [r["id"] for r in claims if r["status"] == "conflict"]
    live = [r for r in claims if r["status"] == "current"]
    missing = set()
    if not reason:
        if conflicts:
            reason = "conflict"
        elif any(r["status"] == "stale" for r in claims):
            reason = "stale evidence"
        elif not live:
            reason = "no current topic"
        elif len(live) != 1:
            reason = "ambiguous topic"
        else:
            hit = live[0]
            required = keys - {"current", hit["kind"]}
            if re.search(r"\b(?:is|are) configured for\b", query, re.IGNORECASE):
                required.discard("configured")
            missing = required - terms(hit["topic"] + " " + hit["body"])
            if missing:
                reason = "insufficient detail"

    # Never shorten the selected claim to fit. A clipped exception or number
    # can change its meaning. Mandatory instructions still take precedence.
    counter = neural.focus_counter() if engine.models == "auto" else engine.models

    def pack(hits):
        return build(list(rows.values()), hits, query, budget, counter, terms, False)

    packet = pack([] if reason else live)
    if not reason and packet["abstained"]:
        reason = "no evidence fits"
    if strict and not reason:
        diagnostic = support(query, packet, rows, terms)
        if diagnostic["review_required"]:
            reason = diagnostic["reason"]
            missing.update(diagnostic["missing"])
            packet = pack([])
            packet["omissions"].append([live[0]["id"], "withheld"])
    packet["requested_budget"] = budget
    packet["support"] = {
        "intent": plan(query).intent,
        "reason": reason or "unique topic",
        "review_required": bool(reason),
        "missing": sorted(missing)[:20],
        "conflicts": conflicts[:20],
        "topic": None if reason else live[0]["topic"],
        "source_confidence": None if reason else live[0]["confidence"],
    }
    return packet
