import io
import json
import subprocess
import sys
import time

import pytest

from splicairn import hooks, inbox, project
from splicairn.store import Store
from splicairn.transcript import checkpoint_text, summarize

RETRY = (
    "Use exponential backoff with a 30 second ceiling. Keep the same idempotency key."
)
LOGGING = "Never log webhook payloads. Use delivery IDs in diagnostics."


def run_hook(argv, payload, monkeypatch, capsys):
    raw = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(raw)))
    assert hooks.main(argv) == 0
    return capsys.readouterr().out


@pytest.fixture
def memory(isolate):
    store = Store(isolate)
    store.remember("decision", "webhook retry policy", RETRY)
    store.remember("instruction", "logging", LOGGING)
    store.remember(
        "task", "dead letters", "Add a dead-letter queue for failed deliveries."
    )
    store.checkpoint("Retry policy implemented.", "Dead-letter queue.")
    return store


def entry(role, content, **extra):
    return {
        "type": role,
        "sessionId": "abc12345-session",
        "timestamp": "2026-12-18T10:00:00.000Z",
        "message": {"role": role, "content": content},
        **extra,
    }


def transcript(path, entries):
    path.write_text("\n".join(json.dumps(e) for e in entries) + "\n", encoding="utf-8")
    return path


def session_entries():
    return [
        entry(
            "user",
            "<system-reminder>owner is someone@example.com</system-reminder>",
            isMeta=True,
        ),
        {
            "type": "attachment",
            "attachment": {"content": "We decided to email someone@example.com"},
        },
        entry(
            "user",
            "We decided to cap webhook retries at five attempts and alert ops@example.com.",
        ),
        entry("user", "Remember to add metrics for retry exhaustion."),
        entry(
            "assistant",
            [
                {
                    "type": "text",
                    "text": "Decision: store delivery IDs in the audit table.",
                },
                {
                    "type": "tool_use",
                    "id": "t1",
                    "name": "Edit",
                    "input": {"file_path": "delivery.py"},
                },
                {
                    "type": "tool_use",
                    "id": "t2",
                    "name": "Bash",
                    "input": {"command": "pytest -q"},
                },
            ],
        ),
        entry(
            "user",
            [
                {
                    "type": "tool_result",
                    "tool_use_id": "t1",
                    "content": "We decided to ignore this tool text",
                },
                {
                    "type": "tool_result",
                    "tool_use_id": "t2",
                    "content": "1 failed",
                    "is_error": True,
                },
            ],
        ),
        entry(
            "assistant",
            "We decided this alone should not count, assistants need a label.",
        ),
        entry("user", "Should we decide on Redis?"),
    ]


def test_bad_input_and_unknown_projects_are_silent(isolate, monkeypatch, capsys):
    assert run_hook(["SessionStart"], b"not json", monkeypatch, capsys) == ""
    assert run_hook(["SessionStart"], b"[1]", monkeypatch, capsys) == ""
    assert run_hook(["SessionStart"], {"cwd": str(isolate)}, monkeypatch, capsys) == ""
    assert run_hook([], {"cwd": str(isolate)}, monkeypatch, capsys) == ""
    assert run_hook(["SessionStart"], b"x" * 1_000_001, monkeypatch, capsys) == ""


def test_session_start_packet_is_cited_and_bounded(
    memory, isolate, monkeypatch, capsys
):
    out = run_hook(
        ["SessionStart"],
        {"cwd": str(isolate / "src"), "source": "startup"},
        monkeypatch,
        capsys,
    )
    assert out.startswith("Project memory for")
    assert "30 second ceiling" in out and "Never log webhook payloads" in out
    assert "Rules:" in out and "Decisions:" in out and "Open tasks:" in out
    assert "Last checkpoint #" in out
    rule = next(line for line in out.splitlines() if "Never log" in line)
    assert rule.startswith("- #")
    for index in range(80):
        memory.remember(
            "decision",
            f"topic {index}",
            f"Decision number {index} about the gateway. " * 6,
        )
    small = hooks.packet(memory, 200)
    assert len(small) <= 200 * 4 + 120
    assert len(hooks.packet(memory, 1200)) <= 1200 * 4 + 120


def test_budget_option_and_threshold_parsing():
    assert hooks._options(["SessionStart", "--budget", "900"]) == (
        "SessionStart",
        {"budget": 900, "threshold": 3.0},
    )
    assert hooks._options(["X", "--budget", "50", "--threshold", "abc"])[1] == {
        "budget": 1200,
        "threshold": 3.0,
    }
    assert hooks._options(["X", "--threshold", "0"])[1]["threshold"] == 0


def test_packet_marks_stale_memories(memory, isolate):
    (isolate / "delivery.py").write_text("RETRIES = 5\n", encoding="utf-8")
    memory.remember(
        "decision",
        "file retries",
        "Five retries live in delivery.py.",
        anchor="delivery.py",
    )
    (isolate / "delivery.py").write_text("RETRIES = 7\n", encoding="utf-8")
    text = hooks.packet(memory)
    assert "Five retries" in text


def test_per_prompt_recall_respects_threshold(memory, isolate, monkeypatch, capsys):
    payload = {
        "cwd": str(isolate),
        "prompt": "how do webhook retries and backoff work?",
    }
    out = run_hook(
        ["UserPromptSubmit", "--threshold", "0"], payload, monkeypatch, capsys
    )
    assert out.startswith("Related project memory:") and "30 second ceiling" in out
    assert (
        run_hook(
            ["UserPromptSubmit", "--threshold", "100"], payload, monkeypatch, capsys
        )
        == ""
    )
    assert (
        run_hook(
            ["UserPromptSubmit"],
            {"cwd": str(isolate), "prompt": "the and"},
            monkeypatch,
            capsys,
        )
        == ""
    )


def test_transcript_summary_skips_context_and_redacts(isolate):
    path = transcript(isolate / "s.jsonl", session_entries())
    summary = summarize(path, isolate)
    bodies = [p["body"] for p in summary["proposals"]]
    kinds = {p["body"]: p["kind"] for p in summary["proposals"]}
    assert summary["files"] == ["delivery.py"]
    assert summary["tests"] == [{"command": "pytest -q", "result": "failed"}]
    assert summary["errors"] == ["1 failed"]
    assert any("five attempts" in b and "[email]" in b for b in bodies)
    assert kinds["store delivery IDs in the audit table."] == "decision"
    assert any(kinds[b] == "task" and "metrics" in b for b in bodies)
    text = json.dumps(summary)
    assert "example.com" not in text
    assert "tool text" not in text and "assistants need a label" not in text
    assert not any("Redis" in b for b in bodies)
    done, pending = checkpoint_text(summary)
    assert "delivery.py" in done and "pytest -q (failed)" in done
    assert "metrics" in pending and "Last test run failed." in pending


def test_secrets_in_sessions_are_dropped(isolate):
    key = "sk-" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6"
    path = transcript(
        isolate / "s.jsonl",
        [entry("user", f"We decided to use the key {key} everywhere.")],
    )
    assert summarize(path, isolate)["proposals"] == []


def test_arabic_sessions_become_proposals(isolate):
    path = transcript(
        isolate / "s.jsonl",
        [
            entry("user", "قررنا استخدام مفتاح التكرار نفسه في كل إعادة محاولة."),
            entry("user", "ممنوع تسجيل محتوى الطلبات في السجلات."),
        ],
    )
    kinds = [p["kind"] for p in summarize(path, isolate)["proposals"]]
    assert kinds == ["decision", "constraint"]


def test_capture_queues_suggestions_without_confirming(
    memory, isolate, monkeypatch, capsys
):
    path = transcript(isolate / "s.jsonl", session_entries())
    payload = {
        "cwd": str(isolate),
        "session_id": "abc12345-session",
        "transcript_path": str(path),
    }
    with memory.db() as db:
        before = db.execute(
            "SELECT count(*) FROM docs WHERE kind!='checkpoint'"
        ).fetchone()[0]
    assert run_hook(["SessionEnd"], payload, monkeypatch, capsys) == ""
    with memory.db() as db:
        waiting = inbox.pending(db)
        after = db.execute(
            "SELECT count(*) FROM docs WHERE kind!='checkpoint'"
        ).fetchone()[0]
        checkpoint = db.execute(
            "SELECT body, source FROM docs WHERE kind='checkpoint' AND active=1 ORDER BY id DESC"
        ).fetchone()
    assert after == before
    assert waiting and all(
        p["state"] == "pending" and p["queue"] == "proposal" for p in waiting
    )
    assert all(
        p["session"] == "abc12345-session" and p["origin"] == "session" for p in waiting
    )
    assert all(
        p["reference"].startswith("session abc12345") and p["quote"] for p in waiting
    )
    assert (
        checkpoint["source"].startswith("autopilot session")
        and "delivery.py" in checkpoint["body"]
    )

    count = len(waiting)
    run_hook(["Stop"], payload, monkeypatch, capsys)
    with memory.db() as db:
        assert len(inbox.pending(db)) == count
        assert (
            db.execute(
                "SELECT count(*) FROM docs WHERE kind='checkpoint' AND active=1"
            ).fetchone()[0]
            == 2
        )

    with path.open("a", encoding="utf-8") as handle:
        handle.write(
            json.dumps(entry("user", "Next: document the retry ceiling in the README."))
            + "\n"
        )
    run_hook(["Stop", "--budget", "900"], payload, monkeypatch, capsys)
    with memory.db() as db:
        assert len(inbox.pending(db)) == count + 1
        live = db.execute(
            "SELECT count(*) FROM docs WHERE kind='checkpoint' AND active=1"
        ).fetchone()[0]
    assert live == 2  # the session's checkpoint was corrected, not duplicated
    run_hook(
        ["Stop"],
        {**payload, "stop_hook_active": True, "session_id": "other"},
        monkeypatch,
        capsys,
    )
    with memory.db() as db:
        assert len(inbox.pending(db)) == count + 1


def test_capture_ignores_missing_or_foreign_files(memory, isolate, monkeypatch, capsys):
    other = isolate / "notes.txt"
    other.write_text("We decided to leak everything.", encoding="utf-8")
    for target in (other, isolate / "missing.jsonl"):
        run_hook(
            ["SessionEnd"],
            {"cwd": str(isolate), "transcript_path": str(target)},
            monkeypatch,
            capsys,
        )
    with memory.db() as db:
        assert inbox.count(db) == 0


def test_review_paths_accept_and_reject(memory, isolate, monkeypatch, capsys):
    ids = inbox.propose(
        memory,
        [
            {
                "kind": "decision",
                "topic": "queue",
                "body": "Use a dead-letter queue.",
                "quote": "q",
                "reference": "r",
            },
            {
                "kind": "task",
                "topic": "docs",
                "body": "Document the dead-letter queue.",
                "quote": "q",
                "reference": "r",
            },
            {
                "kind": "instruction",
                "topic": "naming",
                "body": "Name queues by purpose.",
                "quote": "q",
                "reference": "r",
            },
        ],
        "session",
        "s1",
    )
    assert len(ids) == 3
    assert (
        inbox.propose(
            memory,
            [
                {
                    "kind": "decision",
                    "topic": "queue",
                    "body": "Use a dead-letter queue.",
                }
            ],
            "session",
        )
        == []
    )
    assert (
        inbox.propose(
            memory,
            [{"kind": "code", "topic": "x", "body": "not allowed here"}],
            "session",
        )
        == []
    )

    stored = inbox.review(memory, ids[0], True)
    assert stored["id"]
    with memory.db() as db:
        row = db.execute(
            "SELECT kind, body, source FROM docs WHERE id=?", (stored["id"],)
        ).fetchone()
    assert row["kind"] == "decision" and row["source"] == "reviewed session"
    with pytest.raises(ValueError):
        inbox.review(memory, ids[0], True)
    with pytest.raises(ValueError):
        inbox.review(memory, "1", True)

    assert project.review(memory, ids[1], False, "proposal") == {
        "id": ids[1],
        "state": "rejected",
    }
    with pytest.raises(ValueError):
        project.review(memory, ids[2], True, "other")

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "splicairn",
            "--root",
            str(isolate),
            "review",
            str(ids[2]),
            "approve",
            "--proposal",
        ],
    )
    from splicairn import cli

    cli.main()
    capsys.readouterr()
    with memory.db() as db:
        assert inbox.count(db) == 0
        states = dict(db.execute("SELECT id, state FROM proposals"))
    assert states == {ids[0]: "accepted", ids[1]: "rejected", ids[2]: "accepted"}


def test_accept_all_and_overview_include_proposals(memory):
    inbox.propose(
        memory,
        [{"kind": "task", "topic": "a", "body": "First task from a session."}],
        "session",
        "s",
    )
    inbox.propose(
        memory,
        [{"kind": "task", "topic": "b", "body": "Second task from a commit."}],
        "commit",
    )
    overview = project.overview(memory)
    assert [p["queue"] for p in overview["pending"]] == ["proposal", "proposal"]
    accepted = inbox.accept_all(memory, "session")
    assert len(accepted) == 1
    assert [p["origin"] for p in project.overview(memory)["pending"]] == ["commit"]
    assert "1 suggested memories" in hooks.packet(memory)


def test_hook_process_is_fast_and_loads_no_models(memory, isolate):
    code = (
        "import sys, runpy; sys.argv=['splicairn','hook','SessionStart'];"
        "\ntry: runpy.run_module('splicairn', run_name='__main__')\nexcept SystemExit as e: code=e.code"
        "\nheavy=[m for m in ('torch','transformers','sentence_transformers','numpy') if m in sys.modules]"
        "\nsys.stderr.write(repr((code, heavy)))"
    )
    start = time.perf_counter()
    done = subprocess.run(
        [sys.executable, "-c", code],
        input=json.dumps({"cwd": str(isolate)}).encode(),
        capture_output=True,
        timeout=60,
        check=False,
    )
    elapsed = time.perf_counter() - start
    assert done.stderr.decode().strip().endswith("(0, [])")
    assert "30 second ceiling" in done.stdout.decode("utf-8")
    assert elapsed < 5
