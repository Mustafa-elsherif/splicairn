"""Illustrative local voting controls with held-out session queries. No neural inference."""

import json
import tempfile
from pathlib import Path

from splicairn import Engine
from splicairn.continuity import append
from splicairn.learning import signals
from splicairn.planner import plan_task


def study():
    reports = []
    for j, area in enumerate(
        (
            "cache",
            "queue",
            "broker",
            "archive",
            "router",
            "device",
            "session",
            "receipt",
        )
    ):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            e = Engine(root, "consumer", None)
            ids = [
                e.remember(
                    "decision", area + "/" + s, f"{area} retry contract for {s}"
                )["id"]
                for s in ("ios", "web")
            ]
            gold = ids[j % 2]
            q = f"{area} retry"
            # Different wording in history and each vote belongs to another session.
            for i in range(3):
                old = Engine(root, "earlier-" + str(i), None)
                pick = ids[1 - j % 2] if j >= 6 else gold
                append(
                    old,
                    "outcome",
                    {
                        "task": f"diagnose {area} retry failures",
                        "outcome": "success",
                        "tests": "synthetic",
                        "missing": "none",
                        "corrections": "none",
                        "conflicts": "none",
                        "selected": ids,
                        "used": [pick],
                        "incorrect": [],
                        "unnecessary": [x for x in ids if x != pick],
                    },
                )
            lexical = [r["id"] for r in e.search(q, mode="lexical", kind="decision")]
            with e.db() as db:
                scores = signals(db, e.session, q, set(lexical))
            reranked = sorted(lexical, key=lambda x: scores.get(x, 0), reverse=True)
            predictions = {
                "static": ids[0],
                "lexical": lexical[0],
                "feedback": reranked[0],
                "topic": plan_task(e, q, scope=area)["ids"][0],
                "learned": plan_task(e, q, scope=area, learning=True)["ids"][0],
            }
            reports.append(
                {
                    "area": area,
                    "misleading": j >= 6,
                    "gold": gold,
                    "predictions": predictions,
                    "hits": {k: v == gold for k, v in predictions.items()},
                }
            )
    return reports


if __name__ == "__main__":
    print(json.dumps(study(), indent=2))
