"""Materialize immutable public source slices in an external data directory."""

import concurrent.futures
import hashlib
import json
import sys
from pathlib import Path

import requests

HERE = Path(__file__).parent
SOURCES = json.loads((HERE / "sources.json").read_text())


def fetch(task):
    project, repo, sha, name = task
    path = Path(sys.argv[1]) / project / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        r = requests.get(
            f"https://raw.githubusercontent.com/{repo}/{sha}/{name}", timeout=45
        )
        r.raise_for_status()
        path.write_bytes(r.content)
    return project + "/" + name, hashlib.sha256(path.read_bytes()).hexdigest()


if __name__ == "__main__":
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        results = dict(
            pool.map(
                fetch,
                [
                    (p, r, s, f)
                    for p, (_, r, s, _, files) in SOURCES.items()
                    for f in files
                ],
            )
        )
    manifest = HERE / "checksums.json"
    if manifest.exists() and json.loads(manifest.read_text()) != results:
        raise ValueError("Dataset mismatch")
    if not manifest.exists():
        manifest.write_text(json.dumps(results, indent=2) + "\n")
    print(len(results), "verified slices")
