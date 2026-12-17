"""Optional project-local feedback. No persistent model or changes to rules."""

import json
import time
from collections import defaultdict

from .retrieve import words


def signals(db, session: str, query: str, ids: set[int]) -> dict[int, float]:
    """Score repeated evidence usage from other local sessions, one vote per session."""
    terms = words(query)
    if not terms:
        return {}
    votes: dict[int, dict[str, int]] = defaultdict(dict)
    reports = db.execute(
        """SELECT body,session FROM docs WHERE kind='outcome' AND active=1
        AND source IN ('owner','fieldbook') AND session!=?
        AND (expires IS NULL OR expires>?) ORDER BY id DESC LIMIT 500""",
        (session, time.time()),
    )
    for body, author in reports:
        event = json.loads(body)
        previous = words(event["task"])
        overlap = len(previous & terms)
        if overlap < min(2, len(terms)) or overlap * 2 < len(terms):
            continue
        for i in ids.intersection(event["selected"]):
            if i in event["incorrect"] or i in event["unnecessary"]:
                votes[i].setdefault(author, -1)
            elif i in event["used"] and event["outcome"] == "success":
                votes[i].setdefault(author, 1)
    # Shrink small histories toward zero. Never amplify repeated writes in one session.
    return {i: sum(v.values()) / (len(v) + 2) for i, v in votes.items() if len(v) >= 3}


def prioritize(choices, scores):
    """Only change the recency tie-breaker. All higher-priority relevance keys stay fixed."""
    return sorted(
        choices,
        key=lambda item: (item[0][:-1], scores.get(item[1]["id"], 0), item[0][-1]),
        reverse=True,
    )
