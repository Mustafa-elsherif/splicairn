"""Post hoc audits only. Reuse pinned caches without fitting or threshold selection."""

import json
import sys
from pathlib import Path

import numpy as np
from issues import data
from phase3_report import ROOT, interval, read


def changes(a, b):
    return {
        "kept": sum(x and y for x, y in zip(a, b, strict=True)),
        "lost": sum(x and not y for x, y in zip(a, b, strict=True)),
        "gained": sum(y and not x for x, y in zip(a, b, strict=True)),
        "neither": sum(not x and not y for x, y in zip(a, b, strict=True)),
    }


def code(cache):
    old = ROOT.parent / "v2"
    standalone = json.loads((old / "final.json").read_text())["results"]
    integrated = [
        json.loads(s) for s in (old / "final-code.jsonl").read_text().splitlines()
    ]
    before, rounded, after, delivered = [], [], [], []
    for project, entry in standalone.items():
        with np.load(cache / f"{project}-code.npz") as z:
            q, d = z["q"], z["d"]
        rows = [x for x in integrated if x["project"] == project]
        assert [x["gold"] for x in rows] == list(range(1, len(d) + 1))
        for vecs, dest in [
            (d, before),
            (np.clip(np.rint(127 * d), -127, 127), rounded),
        ]:
            matrix = q @ (vecs / np.linalg.norm(vecs, axis=1, keepdims=True)).T
            ranks = (matrix > matrix.diagonal()[:, None]).sum(1) + 1
            if dest is before:
                assert ranks.tolist() == entry["ranks"]["code"]
            dest.extend((ranks <= 5).tolist())
        after.extend(0 < x["rank"] <= 5 for x in rows)
        delivered.extend(bool(x["delivered"]) for x in rows)
    return {
        "cache_rounding": changes(before, rounded),
        "integration": changes(before, after),
        "packing_vs_top5": changes(after, delivered),
    }


def leakage(folder):
    vectors = {}
    for i, (_, split, _, tasks) in enumerate(data(folder)):
        v = np.load(folder / "features" / f"{i}.npy")
        vectors.setdefault(split, []).append(v[[t["i"] for t in tasks]])
    earlier = []
    result = {}
    for split, parts in vectors.items():
        group = np.concatenate(parts)
        group /= np.linalg.norm(group, axis=1, keepdims=True)
        if earlier:
            prior = np.concatenate(earlier)
            nearest = np.concatenate(
                [(block @ prior.T).max(1) for block in np.array_split(group, 12)]
            )
            result[split] = {
                "queries": len(group),
                "prior": len(prior),
                "max": float(nearest.max()),
                "at_least_090": int((nearest >= 0.90).sum()),
                "at_least_095": int((nearest >= 0.95).sum()),
            }
        earlier.append(group)
    return result


def report(folder, cache):
    rows = [x for x in read("issues-test") if x["ranks"]["mini"] > 0]
    history = read("gpu3")
    controls = {}
    for method in ["no_graph", "no_rerank", "adaptive", "compact"]:
        full = {(x["project"], x["query"]): x for x in history if x["method"] == "full"}
        variant = {
            (x["project"], x["query"]): x for x in history if x["method"] == method
        }
        assert full.keys() == variant.keys() and len(full) == 42
        controls[method] = {
            k: changes(
                [bool(full[q][k]) for q in full], [bool(variant[q][k]) for q in full]
            )
            for k in ["task", "recall"]
        }
    return {
        "code": code(cache),
        "query_overlap": leakage(folder),
        "legacy": controls,
        "list_vs_mini": interval(
            (x["repo"], int(x["ranks"]["list"] <= 5) - int(x["ranks"]["mini"] <= 5))
            for x in rows
        ),
    }


if __name__ == "__main__":
    print(json.dumps(report(Path(sys.argv[1]), Path(sys.argv[2])), indent=2))
