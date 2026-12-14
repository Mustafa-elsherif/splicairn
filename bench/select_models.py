"""Measure model alternatives on development projects only."""

import json
import sys
import time
from contextlib import ExitStack
from pathlib import Path

import numpy as np
from cases import fixture
from download import SOURCES

from splicairn.neural import Models


def run(data, device):
    for encoder in ["mini", "bge"]:
        for ranker in ["tiny", "rank"]:
            model = Models(encoder, ranker, device)
            with ExitStack() as stack:
                projects = [
                    fixture(data, p, model, stack)
                    for p, v in SOURCES.items()
                    if v[0] == "dev"
                ]
                for mode in ["lexical", "dense", "hybrid", "full"]:
                    ranks = []
                    latency = []
                    for engine, cases in projects:
                        for kind, q, gold, _ in cases:
                            start = time.perf_counter()
                            hits = [r["id"] for r in engine.search(q, k=10, mode=mode)]
                            latency.append((time.perf_counter() - start) * 1000)
                            ranks.append(1 + hits.index(gold) if gold in hits else 0)
                    print(
                        json.dumps(
                            {
                                "encoder": encoder,
                                "ranker": ranker,
                                "mode": mode,
                                "device": model.device,
                                "n": len(ranks),
                                "mrr": np.mean([1 / r if r else 0 for r in ranks]),
                                "recall": np.mean([0 < r <= 5 for r in ranks]),
                                "median_ms": np.median(latency),
                                "ranks": ranks,
                            }
                        ),
                        flush=True,
                    )


if __name__ == "__main__":
    run(Path(sys.argv[1]), sys.argv[2])
