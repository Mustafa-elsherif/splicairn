"""Exercise interrupted transfer of repository revision pointers. No generated code runs."""

import json
import tempfile
from pathlib import Path

from splicairn import Engine

HERE = Path(__file__).parent


def replay():
    projects = json.loads((HERE / "corpus.json").read_text())
    for project, meta in projects.items():
        with tempfile.TemporaryDirectory() as tmp:
            topic = "snapshot/" + project
            history = list(reversed(meta["history"]))
            reader = Engine(tmp, "reader", None)
            reader.remember("instruction", "privacy", "Never publish local state.")
            for i, (rev, date) in enumerate(history, 1):
                writer = Engine(tmp, "producer", None)
                writer.remember(
                    "fact",
                    topic,
                    f"Checkout {rev} dated {date}",
                    source=meta["repo"],
                    sequence=i,
                )
            restarted = Engine(tmp, "consumer", None)
            rejected = False
            try:
                restarted.remember(
                    "fact",
                    topic,
                    "Late revision " + history[0][0],
                    source=meta["repo"],
                    sequence=1,
                )
            except ValueError as err:
                rejected = "Sequence" in str(err)
            packet = restarted.context("checkout snapshot", 256, scope=topic)
            timeline = restarted.timeline(scope=topic)
            yield {
                "project": project,
                "updates": len(history),
                "invalid_rejected": rejected,
                "count": len(timeline),
                "applied_latest": history[-1][0] in packet["text"],
                "stale": any(r in packet["text"] for r, d in history[:-1]),
                "pinned": "Never publish local state." in packet["text"],
            }


if __name__ == "__main__":
    print(json.dumps(list(replay()), indent=2))
