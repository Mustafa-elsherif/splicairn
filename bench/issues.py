"""Rebuild a read-only issue retrieval corpus from pinned SWE-bench training data."""

import hashlib
import json
import re
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

import duckdb
import requests

REV = "e48e2bd1e9fecd5bbd641e9414ac59da9f2e69f6"
SHA = "0ba403a7060af657e1f0476937a703726c07da15b759836694b16e553705a10f"
SPLITS = [
    (
        "train",
        "2000-01",
        "2019-01",
        "pandas-dev/pandas numpy/numpy ipython/ipython docker/compose googleapis/google-cloud-python conda/conda pypa/pip",
    ),
    (
        "dev",
        "2019-01",
        "2020-06",
        "Qiskit/qiskit conan-io/conan PrefectHQ/prefect google/jax",
    ),
    (
        "cal",
        "2020-06",
        "2021-11",
        "mesonbuild/meson Lightning-AI/lightning ray-project/ray open-mmlab/mmdetection",
    ),
    (
        "test",
        "2021-11",
        "2025-01",
        "huggingface/transformers pantsbuild/pants apache/airflow wagtail/wagtail dagster-io/dagster",
    ),
]


def data(folder):
    path = folder / "train.parquet"
    if not path.exists():
        folder.mkdir(parents=True, exist_ok=True)
        r = requests.get(
            f"https://huggingface.co/datasets/princeton-nlp/SWE-bench/resolve/{REV}/data/train-00000-of-00001.parquet",
            timeout=120,
        )
        r.raise_for_status()
        if hashlib.sha256(r.content).hexdigest() != SHA:
            raise ValueError("Wrong source digest")
        path.write_bytes(r.content)
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA:
        raise ValueError("Wrong source digest")
    conn = duckdb.connect(config={"threads": 2})
    raw = conn.execute(
        "SELECT repo,created_at,instance_id,problem_statement,patch FROM read_parquet(?) ORDER BY created_at,instance_id",
        [str(path)],
    ).fetchall()
    conn.close()
    groups = defaultdict(list)
    fingerprints = set()
    for repo, stamp, ident, body, patch in raw:
        paths = {
            s
            for s in re.findall(r"^\+\+\+ b/(.+?\.py)$", patch or "", re.MULTILINE)
            if not re.search(r"(^|/)(tests?/|test_|conftest)|_test\.py$", s)
        }
        text = " ".join((body or "").split())[:360]
        terms = re.findall(r"\w+", text.casefold())
        key = " ".join(terms)
        if not paths or len(terms) < 6 or key in fingerprints:
            continue
        fingerprints.add(key)
        groups[repo].append((ident, stamp[:10], text, paths, set(terms)))
    for split, low, high, repos in SPLITS:
        for repo in repos.split():
            rows = groups[repo]
            tasks = []
            end = 0
            for i, (ident, stamp, _, paths, terms) in enumerate(rows):
                if not low <= stamp[:7] < high:
                    continue
                today = date.fromisoformat(stamp)
                while end < i and (today - date.fromisoformat(rows[end][1])).days >= 60:
                    end += 1
                ids = list(range(max(end - 128, 0), end))
                if len(ids) < 10 or any(
                    len(terms & rows[j][4]) >= 0.8 * len(terms | rows[j][4])
                    for j in ids
                ):
                    continue
                gold = [j for j in ids if paths & rows[j][3]]
                tasks.append(
                    {
                        "id": ident,
                        "i": i,
                        "lo": ids[0],
                        "hi": end,
                        "gold": gold,
                        "date": stamp,
                    }
                )
            if tasks:
                yield repo, split, rows[: tasks[-1]["i"] + 1], tasks


def manifest(folder):
    for repo, split, rows, tasks in data(folder):
        yield {
            "repo": repo,
            "split": split,
            "ids": [r[0] for r in rows],
            "tasks": tasks,
        }


if __name__ == "__main__":
    collection = list(manifest(Path(sys.argv[1])))
    for group in collection:
        tasks = group["tasks"]
        print(
            group["split"],
            group["repo"],
            len(tasks),
            sum(bool(t["gold"]) for t in tasks),
        )
    print("total", sum(len(g["tasks"]) for g in collection))
    print(hashlib.sha256(json.dumps(collection, sort_keys=True).encode()).hexdigest())
