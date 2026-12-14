"""Recompute offline metrics, tie-aware calibration curves and paired cluster intervals."""

import json
from pathlib import Path
from statistics import mean

import numpy as np

ROOT = Path(__file__).parent / "evidence" / "v3"


def read(name):
    return [json.loads(s) for s in (ROOT / (name + ".jsonl")).read_text().splitlines()]


def interval(pairs):
    clusters = {}
    for project, difference in pairs:
        clusters.setdefault(project, []).append(difference)
    rng = np.random.default_rng(4060)
    totals = np.array([[sum(v), len(v)] for v in clusters.values()])
    draws = totals[rng.integers(len(totals), size=(10000, len(totals)))].sum(1)
    return {
        "delta": totals[:, 0].sum().item() / totals[:, 1].sum().item(),
        "interval": np.quantile(draws[:, 0] / draws[:, 1], [0.025, 0.975]).tolist(),
    }


def reliability(x, y):
    order = np.argsort(-x, kind="stable")
    scores = x[order]
    labels = y[order]
    ends = np.r_[np.where(np.diff(scores) != 0)[0], len(y) - 1]
    tp = labels.cumsum()[ends]
    fp = ends + 1 - tp
    tpr = tp / y.sum()
    fpr = fp / (len(y) - y.sum())
    precision = tp / (tp + fp)
    auc = (np.diff(np.r_[0, fpr]) * (tpr + np.r_[0, tpr[:-1]]) / 2).sum()
    ap = (np.diff(np.r_[0, tpr]) * precision).sum()
    mask = x >= 0.5
    p = float(y[mask].sum() / max(1, mask.sum()))
    r = float(y[mask].sum() / y.sum())
    bins = np.minimum((10 * x).astype(int), 9)
    risk = {}
    for coverage in [0.1, 0.25, 0.5, 0.75, 1]:
        keep = scores >= scores[int(np.ceil(coverage * len(scores))) - 1]
        risk[str(coverage)] = [int(keep.sum()), float(1 - labels[keep].mean())]
    return {
        "precision": p,
        "recall": r,
        "f1": 2 * p * r / max(p + r, 1e-10),
        "auroc": float(auc),
        "average_precision": float(ap),
        "brier": float(((x - y) ** 2).mean()),
        "ece": float(sum(abs((x - y)[bins == i].sum()) for i in range(10)) / len(y)),
        "risk": risk,
    }


def issues(split):
    raw = read("issues-" + split)
    assert len({x["id"] for x in raw}) == len(raw)
    labels = np.array([int(x["ranks"]["mini"] > 0) for x in raw])
    rows = [v for v, y in zip(raw, labels, strict=True) if y]
    retrieval = {}
    for name in raw[0]["ranks"]:
        ranks = [v["ranks"][name] for v in rows]
        assert all(r > 0 for r in ranks)
        retrieval[name] = {
            "hits": sum(r <= 5 for r in ranks),
            "recall": mean(r <= 5 for r in ranks),
            "mrr": mean(1 / r if r <= 10 else 0 for r in ranks),
        }
    return {
        "total": len(raw),
        "positive": len(rows),
        "retrieval": retrieval,
        "paired_vs_okapi": {
            method: interval(
                (
                    v["repo"],
                    int(v["ranks"][method] <= 5) - int(v["ranks"]["okapi"] <= 5),
                )
                for v in rows
            )
            for method in ["route", "list", "pair", "blend", "mini", "rrf"]
        },
        "existence": {
            name: reliability(np.array([x["scores"][name] for x in raw]), labels)
            for name in raw[0]["scores"]
        },
    }


def editor():
    rows = read("editor")
    assert len(rows) == len({(x["task"], x["arm"]) for x in rows}) == 500
    control = {x["task"]: x["correct"] for x in rows if x["arm"] == "none"}
    result = {}
    for arm in ["none", "lexical", "dense", "code", "adaptive"]:
        subset = [x for x in rows if x["arm"] == arm]
        assert len(subset) == 100
        result[arm] = {
            k: sum(x[k] for x in subset)
            for k in [
                "first_correct",
                "correct",
                "contract",
                "delivered",
                "regression",
                "same_retry",
                "tests",
                "passed",
                "tools",
            ]
        }
        result[arm].update(
            {
                k: mean(x[k] for x in subset)
                for k in ["seconds", "context", "tokens", "retrieve_s"]
            }
        )
        result[arm]["vs_none"] = interval(
            (x["family"], int(x["correct"]) - int(control[x["task"]])) for x in subset
        )
    return result


def report():
    return {"editor": editor(), **{k: issues(k) for k in ["dev", "cal", "test"]}}


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
