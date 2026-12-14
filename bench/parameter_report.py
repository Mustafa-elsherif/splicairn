"""Verify the parameter follow-up and calculate paired family intervals offline."""

import json
import sys
from pathlib import Path
from statistics import mean

from phase3_report import ROOT, interval


def report(folder):
    rows = [
        json.loads(x) for x in (folder / "parameter.jsonl").read_text().splitlines()
    ]
    assert len(rows) == 500
    arms = ["none", "lexical", "dense", "code", "adaptive"]
    records = {arm: {x["task"]: x for x in rows if x["arm"] == arm} for arm in arms}
    assert len({x["family"] for x in rows}) == 20
    result = {}
    for arm, items in records.items():
        assert len(items) == 100 and items.keys() == records["none"].keys()
        for task, x in items.items():
            assert x["expected"] == records["none"][task]["expected"]
            assert x["contract"] == (x["chosen"] == x["expected"])
            assert x["correct"] == (x["tests"] == x["passed"])
            assert 0 <= x["context"] <= 160
        summary = {
            k: sum(x[k] for x in items.values())
            for k in [
                "correct",
                "contract",
                "delivered",
                "regression",
                "passed",
                "tests",
                "tools",
            ]
        }
        summary.update(
            {
                k: mean(x[k] for x in items.values())
                for k in ["context", "prompt_tokens", "seconds", "retrieve_s"]
            }
        )
        for ref in ["none", "lexical"]:
            summary["vs_" + ref] = interval(
                (x["family"], int(x["correct"]) - int(records[ref][task]["correct"]))
                for task, x in items.items()
            )
        result[arm] = summary
    return result


if __name__ == "__main__":
    print(
        json.dumps(report(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT), indent=2)
    )
