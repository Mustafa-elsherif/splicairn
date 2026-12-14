"""End-to-end ranking on canonical, comment-masked code records."""

import json
import sys
import tempfile
import time
from pathlib import Path

import torch
from corpus import load

from splicairn import Engine, __version__
from splicairn.neural import Models


def run(data, out, split, profile):
    torch.set_num_threads(4)
    model = Models(device="cuda")
    if profile != "mini":
        from splicairn.portable import Encoder

        model.profile = Encoder(profile)
    out.mkdir(exist_ok=True, parents=True)
    records = []
    for project, stage, rows in load(data):
        if stage != split:
            continue
        dest = out / f"{project}.json"
        if not dest.exists():
            with tempfile.TemporaryDirectory() as folder:
                e = Engine(folder, models=model)
                # Standardized code units. Keep identical candidate boundaries
                # across parser releases. No query text in the index.
                with e.db(True) as db:
                    for x in rows:
                        cursor = db.execute(
                            """INSERT INTO docs(kind,topic,body,source,session,created,confidence,line)
                        VALUES('code',?,?,?,'snapshot',?,1,?)""",
                            (x["key"], x["body"], x["path"], time.time(), x["line"]),
                        )
                        if __version__ != "0.1.0":
                            from splicairn.relations import index_references

                            index_references(db, cursor.lastrowid, x["body"])
                e.search("warm symbol index")
                block = []
                for i, x in enumerate(rows, 1):
                    ts = time.perf_counter()
                    hits = e.search(x["query"], 20)
                    packet = e._assemble(x["query"], 256, hits)
                    seconds = time.perf_counter() - ts
                    ids = [r["id"] for r in hits]
                    block.append(
                        {
                            "project": project,
                            "gold": i,
                            "top": ids[:10],
                            "rank": ids.index(i) + 1 if i in ids else 0,
                            "delivered": int(x["key"] in packet["excerpts"].get(i, "")),
                            "tokens": packet["tokens"],
                            "seconds": seconds,
                            "version": __version__,
                            "profile": profile,
                        }
                    )
                dest.with_suffix(".part").write_text(json.dumps(block))
                dest.with_suffix(".part").replace(dest)
        records += json.loads(dest.read_text())
        print(project, len(records), flush=True)
    (out / "observations.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in records)
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4])
