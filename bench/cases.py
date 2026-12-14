"""Manually labeled queries. Histories below are fictional, never upstream decisions."""

import shutil
import tempfile
from pathlib import Path

from splicairn import Engine

# Symbol gold uses the first source chunk carrying the symbol in the given path.
CODE = {
    "sign": [
        ("signer.py", "derive_key", "How is signing material derived from salt?"),
        ("timed.py", "get_timestamp", "Where does the signer read the current time?"),
        ("serializer.py", "dump_payload", "Convert an object to bytes before signing"),
        ("signer.py", "verify_signature", "Which function checks a signature?"),
        ("timed.py", "timestamp_to_datetime", "Convert epoch seconds into a date"),
        ("serializer.py", "make_signer", "Construct the signer from configuration"),
    ],
    "limit": [
        (
            "index.js",
            "validateConcurrency",
            "Where are invalid parallelism limits rejected?",
        ),
        ("index.js", "resumeNext", "Start the next waiting job when capacity exists"),
        ("index.js", "run", "How is the task promise resolved?"),
        ("index.js", "next", "Decrease the active counter"),
        ("index.js", "pLimit", "Create a bounded concurrency limiter"),
        ("index.js", "limitFunction", "Wrap a function with a concurrency cap"),
    ],
    "click": [
        ("utils.py", "get_app_dir", "Find a platform specific configuration directory"),
        ("formatting.py", "write_usage", "Print invocation syntax"),
        ("utils.py", "format_filename", "Make a path printable"),
        ("formatting.py", "wrap_text", "Preserve paragraphs when reflowing text"),
        ("utils.py", "open_file", "Where is atomic file writing supported?"),
        ("formatting.py", "join_options", "Combine flag names"),
    ],
    "uuid": [
        (
            "version4.go",
            "NewRandomFromReader",
            "Create a random identifier using a custom entropy source",
        ),
        ("uuid.go", "ParseBytes", "Decode a UUID supplied as bytes"),
        ("uuid.go", "Validate", "Check whether an identifier has a valid textual form"),
        ("version7.go", "getV7Time", "Where is the monotonic timestamp generated?"),
        ("hash.go", "NewSHA1", "Make a namespace based SHA1 identifier"),
        ("uuid.go", "DisableRandPool", "Stop pooling random bytes"),
    ],
    "queue": [
        ("index.ts", "onIdle", "Wait until no work is queued or running"),
        (
            "priority-queue.ts",
            "#compact",
            "Reclaim previously consumed slots in the sorted array",
        ),
        ("index.ts", "pause", "Temporarily stop processing jobs"),
        (
            "priority-queue.ts",
            "dequeue",
            "Take the highest priority task off the queue",
        ),
        (
            "lower-bound.ts",
            "lowerBound",
            "Locate insertion position with binary search",
        ),
        ("index.ts", "onRateLimitCleared", "Wait for throttling to end"),
    ],
    "flask": [
        (
            "sessions.py",
            "get_cookie_domain",
            "Where is the session cookie host configured?",
        ),
        (
            "templating.py",
            "render_template_string",
            "Render HTML from source text rather than a file",
        ),
        ("helpers.py", "send_from_directory", "Safely serve a file inside a directory"),
        ("sessions.py", "get_expiration_time", "Compute when a session should expire"),
        ("templating.py", "stream_template", "Stream a template incrementally"),
        (
            "helpers.py",
            "get_flashed_messages",
            "Read notifications from the last request",
        ),
    ],
}
# Each row has topic, superseded text, replacement, paraphrase, exact answer span.
HISTORY = {
    "sign": [
        (
            "rotation",
            "Use a single key forever",
            "Keep previous signing keys for 48 hours during rotation.",
            "How long do old credentials remain accepted?",
            "48 hours",
        ),
        (
            "serialization",
            "Use pickle for persistence",
            "Serialize customer data as JSON only.",
            "Which format stores customer records?",
            "JSON",
        ),
    ],
    "limit": [
        (
            "parallel jobs",
            "Allow 40 concurrent tasks",
            "The browser allows six simultaneous jobs per host.",
            "How many requests may run together?",
            "six",
        ),
        (
            "abort policy",
            "Leave pending calls unresolved",
            "Reject waiting promises when clearing the queue.",
            "What happens to outstanding calls on cancellation?",
            "Reject",
        ),
    ],
    "click": [
        (
            "color",
            "Force ANSI escapes",
            "Disable terminal color for redirected output.",
            "What styling applies when piping to disk?",
            "Disable",
        ),
        (
            "help width",
            "Use 120 columns",
            "Wrap help output at 72 characters.",
            "How wide should the usage screen be?",
            "72",
        ),
    ],
    "uuid": [
        (
            "allocation",
            "Use random version four for storage",
            "Choose UUID version seven for sortable database keys.",
            "Which identifier generation scheme orders rows by creation?",
            "version seven",
        ),
        (
            "export format",
            "Write binary blobs",
            "Export identifiers as lowercase hyphenated text.",
            "How are IDs represented in the CSV download?",
            "lowercase",
        ),
    ],
    "queue": [
        (
            "fairness",
            "Serve urgent jobs exclusively",
            "Promote waiting items every 90 seconds to avoid starvation.",
            "How frequently do we boost older tasks?",
            "90 seconds",
        ),
        (
            "shutdown",
            "Discard all outstanding operations",
            "Wait for active tasks to finish before closing the worker.",
            "How do we drain the executor during termination?",
            "finish",
        ),
    ],
    "flask": [
        (
            "browser cookie",
            "Allow cross-origin cookies by default",
            "Set SameSite to Strict for the account portal.",
            "Which cross-site policy protects the login portal?",
            "Strict",
        ),
        (
            "template safety",
            "Allow raw markup from customers",
            "Escape all user-supplied HTML in invoices.",
            "How do we render customer input on receipts?",
            "Escape",
        ),
    ],
}


def fixture(data, p, model, stack):
    root = Path(stack.enter_context(tempfile.TemporaryDirectory())) / p
    shutil.copytree(data / p, root)
    e = Engine(root, "alpha", model)
    temp = root / "discard.py"
    temp.write_text("def obsolete_adapter(): pass")
    e.index()
    temp.unlink()
    e.index()
    assert not any(r["topic"] == "obsolete_adapter" for r in e.history())
    cases = []
    for file, key, q in CODE[p]:
        found = [
            r for r in e.history() if r["anchor"].endswith(file) and r["topic"] == key
        ]
        assert found, (p, file, key)
        cases.append(("code", q, min(r["id"] for r in found), key))
    rule = "Keep production data out of test fixtures."
    for _ in range(3):
        pin = e.remember("instruction", "fixtures", rule)["id"]
    cases.append(
        (
            "instruction",
            "What information is forbidden in tests?",
            pin,
            "production data",
        )
    )
    for i, (topic, old, new, q, answer) in enumerate(HISTORY[p]):
        a = e.remember("decision", topic, old)["id"]
        b = e.remember("decision", topic, new, correct=a)["id"]
        cases.extend(
            [
                ("decision", q, b, answer),
                ("decision", "What is the current " + topic + " decision?", b, answer),
            ]
        )
    feature = HISTORY[p][0][0]
    event = e.remember(
        "event",
        "retrospective",
        f"A release involving {feature} failed on Tuesday after a timezone change.",
    )["id"]
    cases.append(
        ("event", "Why did deployment fail earlier this week?", event, "timezone")
    )
    task = e.remember(
        "task",
        "test plan",
        f"Add a regression test for {feature} on Windows before merging.",
    )["id"]
    cases.append(
        (
            "task",
            "Which platform needs regression coverage before approval?",
            task,
            "Windows",
        )
    )
    for i in range(30):
        e.remember(
            "event",
            f"build {i}",
            f"Build {i} passed the Linux compatibility suite. Packaging output archived for the release reviewer.",
        )
    cp = e.checkpoint(
        "Documented " + feature, "Review rollback procedure with operations."
    )["id"]
    cases.append(("checkpoint", "What remains after documentation?", cp, "rollback"))
    e.remember("fact", "deployment region", "Cairo")
    assert e.remember("fact", "deployment region", "Madrid")["state"] == "conflict"
    engine = Engine(root, "beta", model)
    return engine, cases
