"""Reproducible retrieval and evidence delivery experiment. See research/evaluation.md."""

import argparse
import json
import math
import platform
import re
import statistics
import time
from contextlib import ExitStack
from pathlib import Path

import numpy as np
import psutil
import torch
import transformers
from cases import fixture
from download import SOURCES

from splicairn.neural import Models

BUDGET = 256
METHODS = {
    "none": {},
    "history": {},
    "truncate": {},
    "lead": {},
    "top5": {},
    "lexical": {"mode": "lexical"},
    "dense": {"mode": "dense"},
    "hybrid": {"mode": "hybrid"},
    "no_graph": {"graph_on": False},
    "no_time": {"temporal": False},
    "no_rerank": {"rerank": False},
    "no_compression": {"compress": False},
    "no_consolidation": {"consolidate": False},
    "full": {},
}


def naive(engine, rows, method):
    tok = engine.model().embed_tok
    text = ""
    parts = {}
    for r in rows:
        s = r["body"]
        if method == "lead":
            s = re.split(r"(?<=[.!?])\s+|\n", s)[0]
        prefix = f"[#{r['id']}] "
        if method in ("lead", "truncate"):
            remaining = BUDGET - engine.model().tokens(text + prefix) - 1
            if remaining < 1:
                break
            pieces = tok.encode(s, add_special_tokens=False, verbose=False)
            if len(pieces) > remaining:
                s = tok.decode(pieces[:remaining])
        parts[r["id"]] = s
        text += prefix + s + "\n"
    return {"tokens": engine.model().tokens(text), "excerpts": parts}


def run(e, cases, method, config):
    e.model()
    history = e.history()
    stale = {r["id"] for r in history if r["status"] != "current"}
    pin = next(r for r in history if r["kind"] == "instruction")
    for category, q, gold, answer in cases:
        options = config.copy()
        compress = options.pop("compress", True)
        compact = options.pop("compact", False)
        start = time.perf_counter()
        if method in ("none", "history", "truncate", "lead"):
            hits = [] if method == "none" else history
            packet = naive(e, hits, method)
        elif method == "top5":
            hits = e.search(q, 5, mode="hybrid")
            packet = naive(e, hits, method)
        else:
            hits = e.search(q, 20, **options)
            packet = e._assemble(
                q, BUDGET, hits, compress=compress, compact=compact, **options
            )
        elapsed = (time.perf_counter() - start) * 1000
        ids = [r["id"] for r in hits[:10]]
        rank = ids.index(gold) + 1 if gold in ids else 0
        ex = packet["excerpts"]
        yield {
            "method": method,
            "project": e.root.name,
            "kind": category,
            "query": q,
            "gold": gold,
            "top": ids,
            "rank": rank,
            "recall": int(0 < rank <= 5),
            "precision": int(0 < rank <= 5) / 5,
            "mrr": 1 / rank if rank else 0,
            "ndcg": 1 / math.log2(rank + 1) if 0 < rank <= 5 else 0,
            "task": int(answer.casefold() in ex.get(gold, "").casefold()),
            "pin": int(pin["body"] == ex.get(pin["id"])),
            "stale": int(bool(stale & ex.keys())),
            "tokens": packet["tokens"],
            "ms": elapsed,
        }


def summary(rows):
    metrics = {}
    rng = np.random.default_rng(4060)
    for method in METHODS:
        subset = [r for r in rows if r["method"] == method]
        if not subset:
            continue
        stats = {
            key: round(statistics.mean(r[key] for r in subset), 5)
            for key in (
                "recall",
                "precision",
                "mrr",
                "ndcg",
                "task",
                "pin",
                "stale",
                "tokens",
                "ms",
            )
        }
        stats["decision_top1"] = statistics.mean(
            int(r["rank"] == 1) for r in subset if r["kind"] == "decision"
        )
        stats["p95_ms"] = float(np.percentile([r["ms"] for r in subset], 95))
        stats["recall_ci"] = np.quantile(
            rng.choice([r["recall"] for r in subset], (2000, len(subset))).mean(axis=1),
            [0.025, 0.975],
        ).tolist()
        metrics[method] = stats
    return metrics


def evaluate(data, out, split, device, methods):
    torch.manual_seed(4060)
    torch.set_num_threads(4)
    model = Models(device=device)
    out.mkdir(exist_ok=True, parents=True)
    checks = {}
    rows = []
    for p, v in SOURCES.items():
        if v[0] != split:
            continue
        with ExitStack() as stack:
            e, cases = fixture(data, p, model, stack)
            checks[p] = sum(r["status"] == "conflict" for r in e.history())
            t = time.perf_counter()
            e.search("warm index")
            print(p, "warmup seconds", time.perf_counter() - t, flush=True)
            for method, config in METHODS.items():
                if method not in methods:
                    continue
                path = out / f"{p}-{method}.json"
                if not path.exists():
                    results = list(run(e, cases, method, config))
                    path.with_suffix(".part").write_text(json.dumps(results, indent=2))
                    path.with_suffix(".part").replace(path)
                rows += json.loads(path.read_text())
                print(p, method, len(rows), flush=True)
    info = {
        "platform": platform.system(),
        "python": platform.python_version(),
        "device": model.device,
        "encoder": model.encoder,
        "ranker": model.ranker,
        "torch": str(torch.__version__),
        "transformers": transformers.__version__,
        "split": split,
        "detected_conflicting_records": checks,
        "peak_vram_mib": torch.cuda.max_memory_allocated() / 2**20
        if model.device == "cuda"
        else None,
        "rss_mib": psutil.Process().memory_info().rss / 2**20,
    }
    if model.device == "cuda":
        info["gpu"] = torch.cuda.get_device_name()
    result = {
        "label": f"{split} · {len(rows) // len(methods)} queries",
        "note": "Task = exact evidence span delivered. Retrieval metrics use one labeled record per query.",
        "metadata": info,
        "metrics": summary(rows),
    }
    (out / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    (out / "raw.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    print(info)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("data", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--device", default="auto")
    p.add_argument("--split", default="dev", choices=["dev", "validation", "test"])
    p.add_argument("--methods", nargs="+", default=list(METHODS), choices=list(METHODS))
    evaluate(**vars(p.parse_args()))
