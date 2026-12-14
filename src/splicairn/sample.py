from pathlib import Path

from .retrieve import Engine


def seed(root):
    root = Path(root)
    if root.exists() and any(root.iterdir()):
        raise ValueError("Choose an empty sample directory")
    root.mkdir(parents=True, exist_ok=True)
    (root / "delivery.py").write_text(
        '''from backoff import delay

def deliver(job, gateway):
    """Send a webhook, retaining the same idempotency key on retries."""
    return gateway.send(job.payload, key=job.delivery_id, retry=delay)
''',
        encoding="utf8",
    )
    (root / "backoff.py").write_text(
        '''def delay(attempt):
    """Cap exponential backoff at thirty seconds."""
    return min(30, 2 ** attempt)
''',
        encoding="utf8",
    )
    e = Engine(root, "dispatch-01", None)
    e.index()
    e.remember(
        "instruction",
        "privacy",
        "Never log webhook payloads. Use delivery IDs in diagnostics.",
    )
    old = e.remember(
        "decision",
        "retry policy",
        "Retry every failed request immediately, up to ten attempts.",
        source="ADR-02",
    )
    e.remember(
        "event",
        "incident",
        "A retry storm overloaded the billing gateway during maintenance.",
        source="incident review",
    )
    e = Engine(root, "dispatch-02", None)
    new = e.remember(
        "decision",
        "retry policy",
        "Use exponential backoff with a 30 second ceiling. Keep the same idempotency key to prevent duplicate charges.",
        correct=old["id"],
        source="ADR-07",
        anchor="backoff.py",
    )
    e.remember(
        "fact",
        "delivery identity",
        "The deliver function reuses job.delivery_id across attempts.",
        source="review",
        anchor="delivery.py",
    )
    e.remember(
        "task",
        "retry tests",
        f"Test delay at the ceiling and check idempotency after timeout [#{new['id']}].",
    )
    e.checkpoint(
        "Replaced immediate retries with capped backoff.",
        "Add a timeout regression test and trace delivery IDs.",
    )
    return e.status()
