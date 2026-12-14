"""Validate published retrieval tables against query-level observations, offline."""

import json
from pathlib import Path

from evaluate import METHODS, summary

DATA = Path(__file__).parent / "evidence"


def verify():
    for run in ("test", "gpu"):
        saved = json.loads((DATA / f"{run}.json").read_text())
        rows = [
            json.loads(line)
            for line in (DATA / f"{run}.jsonl").read_text().splitlines()
        ]
        assert len(rows) == len(METHODS) * 42
        assert len({(r["method"], r["project"], r["query"]) for r in rows}) == len(rows)
        for r in rows:
            expected = r["top"].index(r["gold"]) + 1 if r["gold"] in r["top"] else 0
            assert expected == r["rank"]
            assert r["recall"] == int(0 < expected <= 5)
            if r["method"] == "full":
                assert r["tokens"] <= 256
        metrics = summary(rows)
        assert metrics == saved["metrics"]
        full = metrics["full"]
        assert (
            full["recall"] >= 0.70
            and full["recall"] - metrics["lexical"]["recall"] >= 0.10
        )
        assert (
            full["task"] >= 0.65 and full["tokens"] <= 0.75 * metrics["top5"]["tokens"]
        )
        assert full["pin"] == 1 and full["stale"] == 0
        assert saved["metadata"]["detected_conflicting_records"] == dict.fromkeys(
            ("flask", "queue", "uuid"), 2
        )
        if run == "test":
            assert full["p95_ms"] < 2500
        print(run, len(rows), "rows verified")
    reader = json.loads((DATA / "reader.json").read_text())
    for key, accuracy in reader["accuracy"].items():
        subset = [r for r in reader["rows"] if r["method"] == key]
        assert len(subset) == 24
        assert (
            sum(r["target"].casefold() in r["prediction"].casefold() for r in subset)
            / 24
            == accuracy
        )
    print("Reader accuracy verified")


if __name__ == "__main__":
    verify()
