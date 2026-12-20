"""Extractive answers: cited sentences from project memory, never generated text."""

import math
import re

from .retrieve import words
from .security import clean

# Words that shape a question but never carry its subject.
ASKING = {
    "about",
    "any",
    "are",
    "can",
    "did",
    "do",
    "does",
    "explain",
    "find",
    "give",
    "had",
    "has",
    "have",
    "is",
    "many",
    "me",
    "much",
    "please",
    "show",
    "tell",
    "there",
    "us",
    "use",
    "used",
    "uses",
    "using",
    "was",
    "were",
    "when",
    "who",
    "why",
    "هل",
    "ما",
    "ماذا",
    "لماذا",
    "كيف",
    "أين",
    "متى",
    "من",
    "في",
    "على",
    "عن",
    "هو",
    "هي",
    "نستخدم",
}
BREAK = re.compile(r"(?<=[.!?\u061f\u06d4])\s+|\n+")
LEAD = re.compile(r"[\s>*#|`\-\u2022\u00b7]+|\d+[.)]\s+")
WORDY = re.compile(r"[^\W\d_]{2}")
ARABIC = re.compile(r"[\u0600-\u06ff\u0750-\u077f]")
# Calibrated on a private development set with the default local models: the
# middle of the gap between the best unanswerable and the worst answerable span.
NEURAL_FLOOR = 2.0
# Without models the question's subject terms must mostly appear together.
LEXICAL_FLOOR = 0.6
WIDTH = 320


def spans(body, width=WIDTH):
    """Sentence or line offsets in body. Every span is body[start:end] exactly."""
    out, start = [], 0
    for m in [*BREAK.finditer(body), None]:
        end = m.start() if m else len(body)
        lead = LEAD.match(body, start, end)
        s = lead.end() if lead else start
        while end > s and body[end - 1].isspace():
            end -= 1
        while end - s > width:
            cut = body.rfind(" ", s + 1, s + width)
            cut = cut if cut > s else s + width
            out.append((s, cut))
            s = cut
            while s < end and body[s].isspace():
                s += 1
        if WORDY.search(body, s, end):
            out.append((s, end))
        if m:
            start = m.end()
    return out


def subject(question):
    return words(question) - ASKING


def candidates(engine, q, required):
    """Search hits and their best spans, each with a reranker logit when models load."""
    hits = engine.search(q, 8) if required else []
    pool = []
    for rank, hit in enumerate(hits[:6]):
        body, topic = hit["body"], words(hit["topic"])
        found = []
        for order, (s, e) in enumerate(spans(body)):
            got = required & (topic | words(body[s:e]))
            found.append((len(got) / len(required), -order, s, e))
        found.sort(reverse=True)
        pool += [
            {"rank": rank, "hit": hit, "cover": c, "start": s, "end": e, "logit": None}
            for c, _, s, e in found[:10]
        ]
    model = engine.model() if pool else None
    if model is not None:
        text = [
            f"{p['hit']['topic']}: {p['hit']['body'][p['start'] : p['end']]}"
            for p in pool
        ]
        for p, v in zip(pool, model.run(text, q), strict=True):
            p["logit"] = float(v)
    return hits, pool


def accept(p, strict=False):
    """Whether a candidate span answers the question, and its ordering value.

    The default reranker was trained on English, so with strict (Arabic script)
    most of the question's subject words must appear as well.
    """
    if p["logit"] is not None:
        enough = p["cover"] >= LEXICAL_FLOOR if strict else p["cover"] > 0
        ok = p["logit"] >= NEURAL_FLOOR and enough
        value = (
            1 / (1 + math.exp(-p["logit"] / 3)) + 0.05 * p["cover"] - 0.01 * p["rank"]
        )
    else:
        ok = p["cover"] >= LEXICAL_FLOOR
        value = p["cover"] - 0.02 * p["rank"]
    return ok, value


def ask(engine, question, limit=3):
    """Answer with sentences quoted from memory, or say that memory has no answer."""
    if type(limit) is not int or not 1 <= limit <= 5:
        raise ValueError("Limit must be an integer from 1 to 5")
    q = clean(question, 1000)
    required = subject(q)
    hits, pool = candidates(engine, q, required)
    strict = bool(ARABIC.search(q))
    ranked = sorted(
        ((v, i) for i, p in enumerate(pool) for ok, v in [accept(p, strict)] if ok),
        reverse=True,
    )
    chosen, seen = [], set()
    for value, i in ranked:
        p = pool[i]
        hit, s, e = p["hit"], p["start"], p["end"]
        text = hit["body"][s:e]
        if text.casefold() in seen:
            continue
        seen.add(text.casefold())
        line = hit.get("line") or 0
        chosen.append(
            {
                "text": text,
                "id": hit["id"],
                "kind": hit["kind"],
                "topic": hit["topic"],
                "source": hit["source"],
                "anchor": hit.get("anchor", ""),
                "line": line + hit["body"].count("\n", 0, s) if line else None,
                "start": s,
                "end": e,
                "score": round(min(max(value, 0.0), 1.0), 3),
            }
        )
        if len(chosen) == limit:
            break
    covered = set()
    for hit in hits:
        covered |= required & words(hit["topic"] + " " + hit["body"])
    return {
        "question": q,
        "answered": bool(chosen),
        "answer": chosen,
        "missing": [] if chosen else sorted(required - covered),
        "related": [
            {"id": h["id"], "kind": h["kind"], "topic": h["topic"]} for h in hits[:5]
        ],
        "ranker": "neural" if any(p["logit"] is not None for p in pool) else "lexical",
    }
