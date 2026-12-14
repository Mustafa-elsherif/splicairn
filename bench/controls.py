"""Focused controls, independent of the issue path-overlap surrogate."""

import json
import tempfile
from pathlib import Path

from splicairn import Engine
from splicairn.neural import Models

FACTS = [
    ("invoice", "region", "Lisbon", "manager"),
    ("warehouse", "capacity", "1800", "rent"),
    ("queue", "ceiling", "320", "owner"),
    ("checkout", "currency", "EUR", "address"),
    ("scanner", "timeout", "17", "price"),
    ("search", "provider", "Lotus", "version"),
    ("portal", "framework", "Cedar", "domain"),
    ("planner", "timezone", "UTC", "port"),
    ("backup", "interval", "hourly", "location"),
    ("cache", "expiration", "midnight", "size"),
]


def checks():
    model = Models(device="cpu")
    with tempfile.TemporaryDirectory() as folder:
        e = Engine(folder, models=model)
        e.remember("instruction", "privacy", "Keep customer names private.")
        for topic, attr, gold, _ in FACTS:
            e.remember("fact", topic, f"The {topic} {attr} is {gold}.")
        for topic, attr, gold, missing in FACTS:
            for query, expected in [
                (f"What is the {topic} {attr}?", True),
                (f"Which {attr} is configured for the {topic}?", True),
                (f"What is the {topic} {missing}?", False),
                (f"Is the {topic} {attr} approved by the board?", False),
            ]:
                hits = e.search(query, k=20)
                for strict in (False, True):
                    packet = e._assemble(query, 192, hits, strict=strict)
                    yield {
                        "query": query,
                        "expected": expected,
                        "strict": strict,
                        "accepted": not packet["abstained"],
                        "contains_value": gold in packet["text"],
                        "pinned": "Keep customer names private." in packet["text"],
                        "reason": packet["support"]["reason"],
                    }


def graph():
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        e = Engine(root, models=None)
        gold = set()
        for i in range(12):
            (root / f"lib{i}.py").write_text(f"def parse(x): return x + {i}")
            for suffix, code in [
                (
                    "alias",
                    f"from lib{i} import parse as convert\ndef run(x): return convert(x)",
                ),
                ("direct", f"from lib{i} import parse\ndef run(x): return parse(x)"),
                (
                    "shadow",
                    f"from lib{i} import parse\ndef run(parse,x): return parse(x)",
                ),
                (
                    "missing",
                    f"from absent{i} import parse\ndef run(x): return parse(x)",
                ),
            ]:
                name = f"{suffix}{i}.py"
                (root / name).write_text(code)
                if suffix in {"alias", "direct"}:
                    gold.add((name, f"lib{i}.py"))
        e.index()
        paths = {r["id"]: r["anchor"] for r in e.history()}
        found = {
            (paths[i], paths[j])
            for i, j, role in e.network()["edges"]
            if role == "imported call"
        }
        return {"gold": sorted(gold), "found": sorted(found)}


if __name__ == "__main__":
    print(json.dumps({"graph": graph(), "answers": list(checks())}, indent=2))
