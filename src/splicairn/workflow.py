"""Bounded resume pipeline. Persist timings and counts only, never the query."""

import json
import sqlite3
import time
from tempfile import NamedTemporaryFile
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .retrieve import Engine


def resume(engine: "Engine", query: str, budget: int = 512):
    steps = []
    start = time.monotonic()

    def record(stage, **meta):
        steps.append(
            {
                "stage": stage,
                "elapsed_ms": round(1000 * (time.monotonic() - start), 2),
                **meta,
            }
        )
        with NamedTemporaryFile(
            mode="w", dir=engine.home, encoding="utf8", delete=False
        ) as f:
            json.dump(steps, f)
        from pathlib import Path

        Path(f.name).replace(engine.home / "last-run.json")

    for attempt in range(2):
        record("indexing", attempt=attempt + 1)
        try:
            stats = engine.index()
            record("consolidating", **stats)
            purged = engine.compact()
            record("retrieving", **purged)
            packet = engine.context(query, budget)
            record("verifying", citations=len(packet["ids"]))
            history = engine.history()
            if any(
                r["kind"] in {"instruction", "constraint"}
                and r["status"] in {"conflict", "stale"}
                for r in history
            ):
                raise ValueError(
                    "Resolve stale or conflicting instructions before resuming"
                )
            current = {r["id"]: r for r in history if r["status"] == "current"}
            required = {
                i
                for i, r in current.items()
                if r["kind"] in {"instruction", "constraint"}
            }
            if required.issubset(packet["ids"]) and set(packet["ids"]).issubset(
                current
            ):
                record("abstained" if packet["abstained"] else "ready")
                return {"steps": steps, "context": packet}
            record("revision_changed")
        except (FileNotFoundError, sqlite3.OperationalError) as exc:
            record("interrupted", error=type(exc).__name__)
            if attempt:
                raise
        except (ValueError, RuntimeError) as exc:
            record("blocked", error=type(exc).__name__)
            raise
        time.sleep(0.1)
    raise RuntimeError(
        "Workspace changed during both attempts. Retry on a stable checkout."
    )
