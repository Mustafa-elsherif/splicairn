"""Historical regression ablations only. No tuning on the 42 queries."""

import sys
from pathlib import Path

import evaluate

if __name__ == "__main__":
    variants = {"adaptive": {"mode": "adaptive"}, "compact": {"compact": True}}
    evaluate.METHODS.update(variants)
    evaluate.evaluate(
        Path(sys.argv[1]),
        Path(sys.argv[2]),
        "test",
        sys.argv[3],
        ["top5", "lexical", "dense", "no_graph", "no_rerank", "full", *variants],
    )
