"""Offline, synthetic controls for precise decision lookups. No hosted models."""

import json
import sys
import tempfile
from pathlib import Path

from splicairn import Engine

PIN = "Preserve the audit trail verbatim."
TEAMS = ("Saffron", "Indigo", "Tamarind", "Nimbus", "Mica", "Beryl", "Eider", "Slate")
FIELDS = ("timeout", "currency", "window", "region", "interval", "quota")
VALUES = ("17 s", "CHF", "9 days", "Basel", "2 hours", "80 jobs")


def controls(root):
    db = Engine(root, "writer", None)
    db.remember("instruction", "privacy", PIN)
    cases = []
    for i, team in enumerate(TEAMS):
        for j, field in enumerate(FIELDS):
            topic = team + "/" + field
            value = f"{VALUES[j]} (revision {i + 1})"
            old = db.remember("decision", topic, f"Use the retired {field} setting.")
            record = db.remember(
                "decision", topic, f"The {team} {field} is {value}.", correct=old["id"]
            )
            # Nearby mentions have real search overlap but different roles.
            db.remember("event", topic, f"Recheck {team} {field} tomorrow.")
            cases.extend(
                [
                    (
                        team,
                        "direct",
                        f"What is the {team} {field}?",
                        record["id"],
                        value,
                    ),
                    (
                        team,
                        "reordered",
                        f"Which {field} is configured for {team}?",
                        record["id"],
                        value,
                    ),
                    (team, "missing", f"What is the {team} {field} penalty?", None, ""),
                    (
                        team,
                        "historical",
                        f"What was the previous {team} {field}?",
                        None,
                        "",
                    ),
                ]
            )
    for field in FIELDS:
        cases.append(("*", "ambiguous", f"What is the {field}?", None, ""))
    return Engine(root, "reader", None), cases


def run(method):
    assert method in ("lexical", "strict", "focus")
    with tempfile.TemporaryDirectory() as tmp:
        engine, cases = controls(Path(tmp))
        for team, kind, query, ident, value in cases:
            packet = engine.context(
                query,
                512,
                mode="focus" if method == "focus" else "lexical",
                strict=method == "strict",
            )
            assert PIN in packet["text"] and packet["tokens"] <= 512
            excerpts = [x for x in packet["excerpts"].values() if x != PIN]
            yield {
                "team": team,
                "kind": kind,
                "accepted": bool(excerpts),
                "expected": ident is not None,
                "delivered": ident is not None
                and value in packet["excerpts"].get(ident, ""),
                "sole": len(excerpts) == 1 and ident in packet["ids"],
                "bytes": packet["tokens"],
                "retired": "retired" in packet["text"],
            }


if __name__ == "__main__":
    for outcome in run(sys.argv[1]):
        print(json.dumps(outcome))
