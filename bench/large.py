"""Sparse lookups in a growing project. Pass a new output path per engine."""

import concurrent.futures
import cProfile
import json
import pstats
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import psutil

from splicairn import Engine, __version__


def run(dest, sizes):
    series = []
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        for i in range(250):
            (root / f"piece{i}.py").write_text(f"def serve{i}(): return {i}")
        engine = Engine(root, models=None)
        engine.index()
        engine.remember("instruction", "privacy", "Use anonymous diagnostics.")
        last = 0
        for n in sizes:
            t = time.perf_counter()
            with engine.db(True) as db:
                for i in range(last, n):
                    engine._put(
                        db,
                        "event",
                        f"lane/{i // 100}",
                        f"Recorded marker{i} during pass {i}",
                        "runner",
                        1,
                        None,
                        "",
                        None,
                    )
            batch = time.perf_counter() - t

            def query(i, engine=engine):
                start = time.perf_counter()
                packet = engine.context(f"marker{i}", 256)
                assert (
                    "anonymous" in packet["text"]
                    and f"marker{i}" in packet["text"].split()
                )
                return 1000 * (time.perf_counter() - start)

            cold = query(0)
            profile = cProfile.Profile()
            profile.runcall(query, 1)
            stats = pstats.Stats(profile)
            slow = sorted(
                ((x[3], x[1], k[2]) for k, x in stats.stats.items()), reverse=True
            )[:22]
            latency = [query(i * n // 25) for i in range(25)]
            t = time.perf_counter()
            with concurrent.futures.ThreadPoolExecutor(4) as pool:
                list(pool.map(query, range(12)))
            elapsed = time.perf_counter() - t
            with engine.db() as db:
                plan = [
                    r[-1]
                    for r in db.execute(
                        "EXPLAIN QUERY PLAN SELECT rowid FROM terms WHERE terms MATCH ?",
                        ("marker0",),
                    )
                ]
            report = {
                "version": __version__,
                "events": n,
                "cold_ms": cold,
                "ms": latency,
                "p50_p95_p99": np.percentile(latency, [50, 95, 99]).tolist(),
                "concurrent_s": elapsed,
                "qps": 12 / elapsed,
                "insert_s": batch,
                "bytes": sum(f.stat().st_size for f in engine.home.iterdir()),
                "rss": psutil.Process().memory_info().rss,
                "profile": slow,
                "plan": plan,
            }
            series.append(report)
            dest.with_suffix(".part").write_text(json.dumps(series, indent=2))
            dest.with_suffix(".part").replace(dest)
            print(n, report["p50_p95_p99"], elapsed, flush=True)
            last = n


if __name__ == "__main__":
    run(Path(sys.argv[1]), list(map(int, sys.argv[2:])))
