"""Extract numerical inputs for paired issue ranking. Do not publish source reports."""

import hashlib
import json
import math
import re
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np
import torch
from issues import data

from splicairn.neural import Models

DIGEST = "be03ef42526d3849f5efc56e5620d9116c9f9ae10b34d6080b9f61a557984d9c"


def tokens(s):
    return re.findall(r"\w{2,}", s.casefold())


def compute(rows, tasks, vectors):
    bags = [Counter(tokens(row[2])) for row in rows]
    sizes = np.array([sum(b.values()) for b in bags])
    result = np.zeros((len(tasks), 128, 9), dtype=np.float32)
    result[:, :, 0] = -1
    y = np.zeros((len(tasks), 128), dtype=np.float32)
    for ix, t in enumerate(tasks):
        a, b, i = t["lo"], t["hi"], t["i"]
        block = bags[a:b]
        n = b - a
        lens = sizes[a:b]
        q = bags[i]
        bm = np.zeros(n)
        shared = np.zeros(n)
        for term in q:
            tf = np.array([doc.get(term, 0) for doc in block])
            df = (tf > 0).sum()
            bm += (
                math.log(1 + (n - df + 0.5) / (df + 0.5))
                * tf
                * 2.5
                / (tf + 1.5 * (0.25 + 0.75 * lens / max(1, lens.mean())))
            )
            shared += tf > 0
        cosine = vectors[a:b] @ vectors[i]
        lex = bm / max(1, bm.max())
        result[ix, :n] = np.column_stack(
            [
                np.ones(n),
                lex,
                cosine,
                shared / max(1, len(q)),
                shared / np.maximum(lens, 1),
                np.arange(n) / n,
                np.minimum(bm / 50, 1),
                lex * cosine,
                np.full(n, min(len(q) / 50, 1)),
            ]
        )
        for j in t["gold"]:
            y[ix, j - a] = 1
    return result, y


def run(folder):
    groups = list(data(folder))
    manifest = [
        {"repo": p, "split": s, "ids": [r[0] for r in rows], "tasks": t}
        for p, s, rows, t in groups
    ]
    if (
        hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
        != DIGEST
    ):
        raise ValueError("Frozen group mismatch")
    features = folder / "features"
    features.mkdir(exist_ok=True)
    model = Models(device="cuda")
    torch.set_num_threads(4)
    for index, (repo, split, rows, tasks) in enumerate(groups):
        target = features / f"{index}.npz"
        if target.exists():
            continue
        start = time.perf_counter()
        cache = features / f"{index}.npy"
        if not cache.exists():
            vectors = model.run([r[2] for r in rows])
            with cache.with_suffix(".tmp").open("wb") as f:
                np.save(f, vectors)
            cache.with_suffix(".tmp").replace(cache)
        vectors = np.load(cache)
        x, y = compute(rows, tasks, vectors)
        with target.with_suffix(".tmp").open("wb") as f:
            np.savez_compressed(
                f, x=x, y=y, repo=repo, split=split, ids=[t["id"] for t in tasks]
            )
        target.with_suffix(".tmp").replace(target)
        print(
            repo,
            split,
            len(tasks),
            time.perf_counter() - start,
            torch.cuda.max_memory_allocated() / 2**20,
            flush=True,
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
