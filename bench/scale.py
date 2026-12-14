"""Incremental parsing and bounded read/write recovery on synthetic workspace histories."""

import concurrent.futures
import json
import statistics
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import psutil

from splicairn import Engine, __version__


def measure(action):
    start = time.perf_counter()
    result = action()
    return (time.perf_counter() - start) * 1000, result


def run():
    series = []
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        startup, engine = measure(lambda: Engine(root, "planner", None))
        last = 0
        for n in [100, 1000, 2500]:
            for i in range(last // 10, n // 10):
                file = root / f"part{i}.py"
                file.write_text(
                    f"def route{i}(data):\n    return data.get('field{i}')\n"
                )
            cold, stats = measure(engine.index)
            warm, unchanged = measure(engine.index)
            assert unchanged["indexed"] == 0
            first = root / "part0.py"
            first.write_text(f"def route0(data): return {n}")
            edit, one = measure(engine.index)
            assert one["indexed"] == 1

            def add(last=last, n=n, engine=engine):
                for i in range(last, n):
                    engine.remember(
                        "event",
                        f"worker/{i // 100}",
                        f"Recorded marker{i} during test pass {i}",
                    )

            writes, _ = measure(add)
            engine = Engine(root, "review", None)
            latency = []
            for k in range(20):
                q = f"marker{k * n // 20}"
                elapsed, hits = measure(
                    lambda q=q, engine=engine: engine.search(q, k=5)
                )
                assert q in hits[0]["body"].split()
                latency.append(elapsed)
            with concurrent.futures.ThreadPoolExecutor(4) as pool:
                start = time.perf_counter()
                found = list(
                    pool.map(
                        lambda i, engine=engine: engine.context(f"marker{i}", 256),
                        range(12),
                    )
                )
                concurrent_ms = (time.perf_counter() - start) * 1000
                assert all(not x["abstained"] for x in found)
            elapsed, graph = measure(engine.network)
            series.append(
                {
                    "version": __version__,
                    "events": n,
                    "files": n // 10,
                    "initialization_ms": startup,
                    "added": stats["indexed"],
                    "index_ms": cold,
                    "unchanged_ms": warm,
                    "edit_ms": edit,
                    "writes_per_s": (n - last) * 1000 / writes,
                    "search_ms": latency,
                    "p95": float(np.percentile(latency, 95)),
                    "median": statistics.median(latency),
                    "concurrent_12_ms": concurrent_ms,
                    "graph_ms": elapsed,
                    "edges": len(graph["edges"]),
                    "bytes": sum(p.stat().st_size for p in engine.home.iterdir()),
                    "rss": psutil.Process().memory_info().rss,
                }
            )
            last = n
            print(n, series[-1]["p95"], flush=True)
    return series


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(run(), indent=2) + "\n")
