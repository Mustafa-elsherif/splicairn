"""Validate published retrieval tables against query-level observations, offline."""

import json
from pathlib import Path

from evaluate import METHODS, summary
from parameter_report import report as parameter_report
from phase3_report import ROOT as V3
from phase3_report import report
from report import ROOT, main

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
    assert main() == json.loads((ROOT / "summary.json").read_text())
    for run in (
        "replica-cpu",
        "replica-gpu",
        "release-cpu",
        "release-gpu",
        "newdev",
        "newdev2",
    ):
        rows = [
            json.loads(line)
            for line in (ROOT / f"{run}.jsonl").read_text().splitlines()
        ]
        assert len({(r["method"], r["project"], r["query"]) for r in rows}) == len(rows)
        assert (
            summary(rows) == json.loads((ROOT / f"{run}.json").read_text())["metrics"]
        )
    for name in ("release-cpu", "release-gpu"):
        m = json.loads((ROOT / f"{name}.json").read_text())["metrics"]["full"]
        assert m["recall"] >= 0.83333 and m["task"] >= 0.80952
        assert m["pin"] == 1 and m["stale"] == 0 and m["tokens"] < 227
    reader = json.loads((ROOT / "reader.json").read_text())
    for method, accuracy in reader["accuracy"].items():
        block = [r for r in reader["rows"] if r["method"] == method]
        assert len(block) == 24
        assert (
            sum(r["target"].casefold() in r["prediction"].casefold() for r in block)
            / 24
            == accuracy
        )
    print("Phase 2 legacy, expanded, adaptation and reader results verified")
    assert parameter_report(V3, scoped=True) == json.loads(
        (V3 / "scoped.json").read_text()
    )
    assert parameter_report(V3) == json.loads((V3 / "parameter.json").read_text())
    assert report() == json.loads((V3 / "summary.json").read_text())
    for name in ("replay", "gpu3", "cpu3"):
        raw = [json.loads(x) for x in (V3 / f"{name}.jsonl").read_text().splitlines()]
        saved = json.loads((V3 / f"{name}.json").read_text())
        for method, metrics in saved["metrics"].items():
            subset = [r for r in raw if r["method"] == method]
            assert len(subset) == 42
            for key in ("tokens", "task", "recall", "pin", "stale"):
                assert round(sum(row[key] for row in subset) / 42, 5) == metrics[key]
        assert (
            saved["metrics"]["full"]["pin"] == 1
            and saved["metrics"]["full"]["stale"] == 0
        )
    print("Phase 3 regressions, issue ranks, calibration and editing runs verified")


if __name__ == "__main__":
    verify()
