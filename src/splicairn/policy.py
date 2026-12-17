"""Inspectable routing and conservative support checks. No probabilistic claims."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Plan:
    intent: str
    depth: int
    identifier: str | None
    multilingual: bool
    graph: bool
    rerank: bool


def plan(q: str) -> Plan:
    key = re.fullmatch(r"(?:where is |find |definition of )?`?([a-zA-Z_]\w*)`?\??", q)
    symbol = (
        key[1]
        if key and ("_" in key[1] or any(c.isupper() for c in key[1][1:]))
        else None
    )
    wide = any(c.isalpha() and not c.isascii() for c in q)
    text = q.casefold()
    if re.search(
        r"\b(previous|earlier|history|before|replaced|changed|superseded)\b", text
    ):
        kind = "history"
    elif re.search(r"\b(policy|instruction|rule|decision|adr|requirement)\b", text):
        kind = "policy"
    elif symbol or re.search(
        r"\b(function|call|import|class|method|definition|implementation)\b|\w+\.\w+",
        text,
    ):
        kind = "code"
    else:
        kind = "general"
    complex_query = len(q.split()) >= 10 or bool(
        re.search(r"\b(and|or|depends|calls)\b", text)
    )
    return Plan(
        kind,
        20 if complex_query else 12,
        symbol,
        wide,
        complex_query or kind in {"code", "policy"},
        complex_query or kind == "policy",
    )


def support(q, packet, rows, terms):
    required = terms(q) - {
        "where",
        "why",
        "who",
        "when",
        "does",
        "did",
        "do",
        "which",
        "our",
        "much",
        "many",
        "can",
        "please",
        "us",
        "find",
        "give",
        "me",
        "about",
    }
    included = [
        rows[k]
        for k in packet["ids"]
        if rows[k]["kind"] not in {"instruction", "constraint"}
    ]

    def bag(r):
        return terms(r["topic"] + " " + packet["excerpts"][r["id"]])

    best = max((required & bag(r) for r in included), key=len, default=set())
    missing = sorted(required - best)
    conflicts = [
        r["id"]
        for r in rows.values()
        if r["status"] == "conflict" and terms(r["topic"]) & required
    ]
    names = [
        r["topic"]
        for r in included
        if r["kind"] == "code" and r["topic"].casefold() == q.casefold()
    ]
    intent = plan(q).intent
    if conflicts:
        reason = "conflict"
    elif intent == "history":
        reason = "inspect timeline"
    elif not included:
        reason = "no evidence fits" if packet["omissions"] else "no match"
    elif (
        len(names) > 1
        or len(required) < 2
        and not any(q.casefold() == r["topic"].casefold() for r in included)
    ):
        reason = "ambiguous"
    elif missing or re.match(r"(?i)^(who|when|why)\b", q):
        reason = "insufficient detail"
    else:
        reason = "term match"
    return {
        "reason": reason,
        "intent": intent,
        "missing": missing[:20],
        "conflicts": conflicts[:20],
        "review_required": reason != "term match",
    }
