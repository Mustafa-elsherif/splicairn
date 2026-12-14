"""Recompute the Phase 2 study tables without model downloads or source material."""

import json
import random
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).parent / "evidence" / "v2"


def read(name):
    return json.loads((ROOT / (name + ".json")).read_text(encoding="utf8"))


def metrics(ranks):
    return {
        "n": len(ranks),
        "hits": sum(0 < r <= 5 for r in ranks),
        "recall": mean(0 < r <= 5 for r in ranks),
        "mrr10": mean(1 / r if 0 < r <= 10 else 0 for r in ranks),
    }


def compare(a, b):
    """Resample whole projects with replacement, preserving within-query pairs."""
    assert a.keys() == b.keys()
    diffs = {}
    for key in a:
        diffs.setdefault(key[0], []).append(
            int(0 < b[key]["rank"] <= 5) - int(0 < a[key]["rank"] <= 5)
        )
    counts = [(sum(v), len(v)) for v in diffs.values()]
    rng = random.Random(4060)
    samples = []
    for _ in range(10000):
        d, n = zip(*rng.choices(counts, k=len(counts)))
        samples.append(sum(d) / sum(n))
    samples.sort()
    return {
        "delta": sum(sum(v) for v in diffs.values()) / len(a),
        "ci95": [samples[249], samples[9749]],
        "project_delta": {p: mean(v) for p, v in diffs.items()},
    }


def calibration(groups):
    # Exploratory reliability analysis, fixed-width bins with Laplace smoothing.
    def samples(split):
        for p in groups.values():
            if p["split"] == split:
                for score, rank in zip(p["peak"], p["ranks"]["mini"], strict=True):
                    yield min(1, max(0, score)), int(rank == 1)

    def bucket(x):
        return min(9, int(x * 10))

    fit = list(samples("calibration"))
    rates = []
    for i in range(10):
        ys = [y for s, y in fit if bucket(s) == i]
        rates.append((sum(ys) + 1) / (len(ys) + 2))

    def summary(pairs):
        return {
            "brier": mean((s - y) ** 2 for s, y in pairs),
            "ece": sum(
                abs(sum(s - y for s, y in pairs if bucket(s) == i)) for i in range(10)
            )
            / len(pairs),
        }

    test = list(samples("test"))
    return {
        "fit": len(fit),
        "test": len(test),
        "rates": rates,
        "raw": summary(test),
        "calibrated": summary([(rates[bucket(s)], y) for s, y in test]),
    }


def main():
    groups = {**read("fit")["results"], **read("final")["results"]}
    result = {"calibration": calibration(groups)}
    for split in ("dev", "test"):
        group = {k: p for k, p in groups.items() if p["split"] == split}
        result[split] = {
            name: metrics([r for p in group.values() for r in p["ranks"][name]])
            for name in next(iter(group.values()))["ranks"]
        }
        for prefix in ("fusion", "contrast", "distill"):
            rows = [result[split][f"{prefix}_{s}"] for s in (7, 41, 4060)]
            result[split][prefix] = {
                k: mean(r[k] for r in rows) for k in ("recall", "mrr10")
            }
    series = {}
    for name in ("original", "dev-mini", "dev-code", "final-mini", "final-code"):
        rows = [
            json.loads(s) for s in (ROOT / (name + ".jsonl")).read_text().splitlines()
        ]
        keyed = {(r["project"], r["gold"]): r for r in rows}
        assert len(keyed) == len(rows) == (135 if name.startswith("dev") else 528)
        for r in rows:
            assert r["tokens"] <= 256
            assert (r["top"].index(r["gold"]) + 1 if r["gold"] in r["top"] else 0) == (
                r["rank"] if r["rank"] <= 10 else 0
            )
        series[name] = keyed
        result[name] = {
            **metrics([r["rank"] for r in rows]),
            "delivered": sum(r["delivered"] for r in rows),
            "tokens": mean(r["tokens"] for r in rows),
            "p95_ms": sorted(r["seconds"] for r in rows)[int(0.95 * len(rows))] * 1000,
        }
        if name.startswith("final"):
            result[name].update(compare(series["original"], keyed))
    return result


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
