import hashlib
import json
import shutil
import subprocess

import numpy as np
import pytest

from splicairn import capture, inbox
from splicairn.browser import activity
from splicairn.cli import execute, main, parser
from splicairn.project import overview

needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="git is missing")

ADR_TEXT = """---
status: accepted
---
# 1. Use PostgreSQL for storage

## Context

The prototype outgrew a single file.

## Decision

We will use PostgreSQL instead of SQLite for production data.
"""


def git(root, *args):
    return subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "-c",
            "commit.gpgsign=false",
            *args,
        ],
        check=True,
        capture_output=True,
        env=capture._git_env(),
        stdin=subprocess.DEVNULL,
    )


def commit(root, subject, body=""):
    with (root / "history.txt").open("a", encoding="utf-8", newline="\n") as log:
        log.write(subject + "\n")
    git(root, "add", "history.txt")
    args = ["commit", "--no-verify", "-q", "-m", subject]
    if body:
        args += ["-m", body]
    git(root, *args)


def pending(engine, origin):
    with engine.db() as db:
        return inbox.by_origin(db, origin)


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode())


class Encoder:
    encoder, cache_key, calls = "mini", "fake:capture:v1", 0

    def run(self, items):
        Encoder.calls += len(items)
        out = []
        for text in items:
            seed = int.from_bytes(hashlib.sha256(text.encode()).digest()[:8], "little")
            v = np.random.default_rng(seed).standard_normal(16)
            out.append(v / np.linalg.norm(v))
        return np.array(out, dtype=np.float32)


def test_commit_rules():
    sha = "a" * 40
    (item,) = capture.commit_items(
        sha, "2026-01-02", "feat: switch to SQLite for the local store", ""
    )
    assert item == {
        "kind": "decision",
        "topic": item["topic"],
        "body": "Switch to SQLite for the local store",
        "quote": "",
        "reference": "commit aaaaaaaaaa 2026-01-02",
    }
    (item,) = capture.commit_items(
        sha,
        "2026-01-02",
        "Refactor the config loader",
        "We decided to keep YAML because TOML lacks comments in our tooling.",
    )
    assert item["kind"] == "decision"
    assert item["quote"] == "Refactor the config loader"
    assert "keep YAML" in item["body"]
    kinds = {
        "Never commit generated files to the repository": "instruction",
        "The cache key must include the model version": "constraint",
        "Fix flaky test by switching to a fake clock instead of sleeping": "decision",
    }
    for subject, kind in kinds.items():
        (item,) = capture.commit_items(sha, "2026-01-02", subject, "")
        assert item["kind"] == kind
    for subject in (
        "Add retry button because users asked",
        "Merge branch 'main' into feature",
        "Bump numpy from 1 to 2",
        "Initial commit",
        "v1.2.0",
        "Fix crash when the cache must be rebuilt",
    ):
        assert capture.commit_items(sha, "2026-01-02", subject, "") == []


def test_commit_bodies():
    sha = "b" * 40
    body = (
        "We switched to ruff instead of flake8. We migrated to uv from pip. "
        "We replaced the custom parser with tokenize. We stopped using tox in CI."
    )
    assert len(capture.commit_items(sha, "2026-01-03", "Tooling changes", body)) == 3
    trailer = "Refs: we switched to make instead of shell scripts"
    assert (
        capture.commit_items(sha, "2026-01-03", "Tidy the build scripts", trailer) == []
    )
    question = "Should we switch to Postgres instead of SQLite?"
    assert capture.commit_items(sha, "2026-01-03", "Notes", question) == []
    code = "```\nswitch to foo instead of bar\n```\n    we switched to x instead of y"
    assert capture.commit_items(sha, "2026-01-03", "Notes", code) == []
    found = capture.commit_items(
        sha,
        "2026-01-03",
        "Switch to the runner that test@example.invalid maintains",
        "",
    )
    assert found and all(
        "test@example.invalid" not in str(v) for v in found[0].values()
    )


def test_commits_outside_and_inside_a_repository(isolate):
    assert not capture.commits(isolate)
    if shutil.which("git") is None:
        pytest.skip("git is missing")
    git(isolate, "init", "-q")
    assert not capture.commits(isolate)
    commit(isolate, "Use SQLite instead of JSON files", "Smaller and atomic.")
    ((sha, date, subject, body),) = capture.commits(isolate)
    assert len(sha) == 40 and int(sha, 16) >= 0
    assert len(date) == 10 and date[4] == date[7] == "-"
    assert subject == "Use SQLite instead of JSON files"
    assert body.strip() == "Smaller and atomic."


def test_decision_records():
    for path in (
        "docs/adr/0001-use-postgres.md",
        "docs/decisions/2024-01-cache.md",
        "architecture/ADR-012 storage.md",
    ):
        assert capture.is_record(path), path
    for path in (
        "docs/adr/README.md",
        "docs/adr/0000-template.md",
        "docs/adr/0001-x.txt",
        "docs/guide.md",
        "src/adrenaline.md",
    ):
        assert not capture.is_record(path), path
    (item,) = capture.record_items("docs/adr/0001-use-postgres.md", ADR_TEXT)
    line = ADR_TEXT.splitlines().index(
        "We will use PostgreSQL instead of SQLite for production data."
    )
    assert item["kind"] == "decision"
    assert item["reference"] == f"docs/adr/0001-use-postgres.md:{line + 1}"
    assert item["body"].startswith("Use PostgreSQL for storage: ")
    assert item["quote"] == "Status: accepted"
    closed = (
        "# 2. Use MySQL\n\nStatus: Superseded by ADR 3\n\n## Decision\n\nUse MySQL.\n"
    )
    assert capture.record_items("docs/adr/0002-mysql.md", closed) == []
    draft = ADR_TEXT.replace("status: accepted", "status: draft")
    assert capture.record_items("docs/adr/0003-draft.md", draft) == []
    assert capture.record_items("docs/adr/0004-empty.md", "No heading here.\n") == []


def test_agent_files_skip_splicairn_sections():
    text = (
        "# Guide\n\n"
        "Never commit secrets to the repository.\n\n"
        "- The API must return JSON for every endpoint.\n"
        "- Prefer small functions over large classes.\n\n"
        "## Commands\n\n"
        "<!-- splicairn:begin -->\n"
        "- Always read the splicairn brief before work.\n"
        "<!-- splicairn:end -->\n"
    )
    items = capture.agent_items("CLAUDE.md", text)
    assert [(i["kind"], i["reference"]) for i in items] == [
        ("instruction", "CLAUDE.md:3"),
        ("constraint", "CLAUDE.md:5"),
        ("preference", "CLAUDE.md:6"),
    ]
    assert not any("splicairn brief" in i["body"] for i in items)
    with pytest.raises(ValueError):
        capture.agent_items("CLAUDE.md", "<!-- splicairn:begin -->\n- Always run x\n")


def test_agent_paths(isolate):
    write(isolate / ".cursorrules", "Always run the tests.\n")
    write(isolate / ".cursor/rules/style.mdc", "Prefer small functions.\n")
    write(isolate / ".cursor/rules/splicairn.mdc", "generated\n")
    known = {"CLAUDE.md": "h", "docs/AGENTS.md": "h", "README.md": "h"}
    assert capture.agent_paths(isolate, known) == [
        "CLAUDE.md",
        "docs/AGENTS.md",
        ".cursorrules",
        ".cursor/rules/style.mdc",
    ]


def test_code_comments():
    python = (
        'x = "TODO: this string is not a comment"\n'
        "# TODO: replace the retry loop with a backoff helper\n"
        "def f():\n"
        "    pass  # FIXME(owner): handle empty input lists gracefully\n"
        "# TODO: fix\n"
    )
    items = capture.todo_items("tool.py", python)
    assert [(i["kind"], i["topic"], i["reference"]) for i in items] == [
        ("task", "todo tool.py", "tool.py:2"),
        ("task", "fixme tool.py", "tool.py:4"),
    ]
    assert items[0]["body"] == (
        "TODO in tool.py: replace the retry loop with a backoff helper"
    )
    script = (
        "// TODO: move the token check into middleware\n"
        "/* HACK: work around the date parsing bug in old browsers */\n"
    )
    bodies = [i["body"] for i in capture.todo_items("app.ts", script)]
    assert bodies == [
        "TODO in app.ts: move the token check into middleware",
        "HACK in app.ts: work around the date parsing bug in old browsers",
    ]
    broken = "def f(:\n    # TODO: rewrite this broken function soon\n"
    assert len(capture.todo_items("bad.py", broken)) == 1
    many = "".join(f"# TODO: handle case number {n} properly\n" for n in range(30))
    assert len(capture.todo_items("many.py", many)) == capture.PER_FILE


@needs_git
def test_refresh_end_to_end(engine):
    r = engine.root
    git(r, "init", "-q")
    commit(r, "feat: switch to SQLite for the local store")
    commit(r, "Bump numpy from 1 to 2")
    write(r / "docs/adr/0001-use-postgres.md", ADR_TEXT)
    write(r / "CLAUDE.md", "# Notes\n\nNever commit secrets to the repository.\n")
    write(r / "app.ts", "// TODO: move the token check into middleware\nconst a = 1;\n")
    write(r / "tool.py", "# FIXME: handle empty input lists gracefully\nx = 1\n")
    engine.index(active=True)
    report = capture.refresh(engine)
    assert report["model"] is False
    assert report["by_origin"] == {
        capture.ADR: 1,
        capture.AGENT: 1,
        capture.GIT: 1,
        capture.TODO: 2,
    }
    assert report["proposed"] == 5
    (commit_row,) = pending(engine, capture.GIT)
    assert commit_row["reference"].startswith("commit ")
    assert sorted(x["reference"] for x in pending(engine, capture.TODO)) == [
        "app.ts:1",
        "tool.py:1",
    ]
    assert overview(engine)["sources"] == {
        capture.ADR: 1,
        capture.AGENT: 1,
        capture.GIT: 1,
        capture.TODO: 2,
    }
    assert capture.refresh(engine) == {"proposed": 0, "by_origin": {}, "model": False}
    commit(r, "Always run the linter before pushing changes")
    report = capture.refresh(engine)
    assert report["by_origin"] == {capture.GIT: 1}


def test_refresh_follows_edits(engine):
    p = engine.root / "tool.py"
    write(p, "# TODO: replace the retry loop with a backoff helper\n")
    engine.index(active=True)
    assert capture.refresh(engine)["proposed"] == 1
    write(p, "import os\n\n# TODO: replace the retry loop with a backoff helper\n")
    engine.index(active=True)
    assert capture.refresh(engine)["proposed"] == 0
    assert [x["reference"] for x in pending(engine, capture.TODO)] == ["tool.py:3"]
    write(p, "import os\n\n# TODO: cache the parsed settings between calls\n")
    engine.index(active=True)
    report = capture.refresh(engine)
    assert report["proposed"] == 1 and report["withdrawn"] == 1
    assert [x["body"] for x in pending(engine, capture.TODO)] == [
        "TODO in tool.py: cache the parsed settings between calls"
    ]
    p.unlink()
    engine.index(active=True)
    assert capture.refresh(engine)["withdrawn"] == 1
    assert pending(engine, capture.TODO) == []


def test_unreadable_source_keeps_suggestion(engine, monkeypatch):
    p = engine.root / "tool.py"
    write(p, "# TODO: replace the retry loop with a backoff helper\n")
    engine.index(active=True)
    capture.refresh(engine)
    write(p, "import os\n# TODO: replace the retry loop with a backoff helper\n")
    engine.index(active=True)

    def locked(root, rel):
        raise OSError("locked")

    with monkeypatch.context() as m:
        m.setattr(capture, "source_bytes", locked)
        report = capture.refresh(engine)
    assert "withdrawn" not in report and "error" not in report
    assert [x["reference"] for x in pending(engine, capture.TODO)] == ["tool.py:1"]
    capture.refresh(engine)
    assert [x["reference"] for x in pending(engine, capture.TODO)] == ["tool.py:2"]


def test_queue_budget_and_pause(engine, monkeypatch):
    monkeypatch.setattr(capture, "QUEUE_LIMIT", 2)
    three = "".join(f"# TODO: handle the case number {n} cleanly\n" for n in range(3))
    write(engine.root / "a.py", three)
    write(engine.root / "b.py", "# TODO: document the export format somewhere\n")
    engine.index(active=True)
    assert capture.refresh(engine)["proposed"] == 3
    assert capture.refresh(engine) == {"paused": "review queue is full", "pending": 3}
    for row in pending(engine, capture.TODO):
        inbox.review(engine, row["id"], False)
    report = capture.refresh(engine)
    assert report["proposed"] == 1
    assert [x["reference"] for x in pending(engine, capture.TODO)] == ["b.py:1"]


def test_known_and_rejected_text_is_not_proposed_again(engine):
    engine.remember(
        "task",
        "todo tool.py",
        "TODO in tool.py: replace the retry loop with a backoff helper",
    )
    p = engine.root / "tool.py"
    write(
        p,
        "# TODO: replace the retry loop with a backoff helper\n"
        "# TODO: cache the parsed settings between calls\n",
    )
    engine.index(active=True)
    assert capture.refresh(engine)["proposed"] == 1
    (row,) = pending(engine, capture.TODO)
    inbox.review(engine, row["id"], False)
    write(p, "\n" + p.read_text())
    engine.index(active=True)
    assert capture.refresh(engine)["proposed"] == 0


def test_refresh_never_raises(engine, monkeypatch):
    def broken(store):
        raise RuntimeError("boom")

    monkeypatch.setattr(capture, "_refresh", broken)
    assert capture.refresh(engine) == {"error": "RuntimeError"}


def test_encoder_filters_and_deduplicates(engine, monkeypatch):
    monkeypatch.setattr(capture, "_encoder", lambda store: Encoder())
    monkeypatch.setattr(capture, "_PROTOTYPES", {})
    monkeypatch.setattr(capture, "MARGIN", {capture.GIT: -9, capture.AGENT: 9})
    write(engine.root / "CLAUDE.md", "Never commit secrets to the repository.\n")
    write(
        engine.root / "tool.py",
        "# TODO: replace the retry loop with a backoff helper\n",
    )
    engine.index(active=True)
    report = capture.refresh(engine)
    assert report["model"] is True
    assert report["by_origin"] == {capture.TODO: 1}
    assert Encoder.calls > 0
    model = Encoder()
    items = [{"body": "Use one connection pool"}, {"body": "Keep the cache small"}]
    assert capture.judge(model, capture.GIT, items, margin=-9) == items
    assert capture.judge(model, capture.GIT, items, margin=9) == []
    assert capture.judge(model, capture.TODO, items) == items
    assert capture.judge(None, capture.GIT, items) == items
    assert capture._novel(model, items, ["Use one connection pool"]) == items[1:]
    assert capture._novel(model, items + items[:1], []) == items


def test_encoder_failure_falls_back_to_rules(engine, monkeypatch):
    class Broken:
        cache_key = None

        def run(self, items):
            raise RuntimeError("no device")

    monkeypatch.setattr(capture, "_encoder", lambda store: Broken())
    write(
        engine.root / "tool.py",
        "# TODO: replace the retry loop with a backoff helper\n",
    )
    engine.index(active=True)
    report = capture.refresh(engine)
    assert report["model"] is False and report["proposed"] == 1


def suggestions(engine):
    write(
        engine.root / "tool.py",
        "# TODO: replace the retry loop with a backoff helper\n"
        "# TODO: cache the parsed settings between calls\n",
    )
    write(engine.root / "CLAUDE.md", "Never commit secrets to the repository.\n")
    engine.index(active=True)
    capture.refresh(engine)
    return pending(engine, capture.TODO)


def test_accept_previewed_suggestions_with_provenance(engine):
    first, second = suggestions(engine)
    (agent,) = pending(engine, capture.AGENT)
    done = inbox.accept_all(engine, capture.TODO, ids=[first["id"], agent["id"]])
    assert len(done) == 1
    assert [x["id"] for x in pending(engine, capture.TODO)] == [second["id"]]
    assert len(pending(engine, capture.AGENT)) == 1
    with engine.db() as db:
        (source,) = db.execute(
            "SELECT source FROM docs WHERE body=?", (first["body"],)
        ).fetchone()
    assert source == "reviewed code comments: tool.py:1"
    for ids in ("1", [1.0], ["1"], list(range(201))):
        with pytest.raises(ValueError):
            inbox.accept_all(engine, capture.TODO, ids=ids)
    with engine.db() as db:
        assert inbox.origins(db) == {capture.TODO: 1, capture.AGENT: 1}


def run_cli(engine, *args):
    return execute(
        parser().parse_args(["--root", str(engine.root), "--lexical", *args])
    )


def test_cli_accept_source(engine, monkeypatch, capsys):
    suggestions(engine)
    assert run_cli(engine, "accept-source", "git history") == {
        "accepted": 0,
        "origin": "git history",
    }
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    with pytest.raises(ValueError, match="--yes"):
        run_cli(engine, "accept-source", "code comments")
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda _: "n")
    assert run_cli(engine, "accept-source", "code comments")["cancelled"] is True
    assert len(pending(engine, capture.TODO)) == 2
    assert "tool.py:1" in capsys.readouterr().err
    result = run_cli(engine, "accept-source", "code comments", "--yes")
    assert result == {"accepted": 2, "origin": "code comments"}
    assert pending(engine, capture.TODO) == []
    monkeypatch.setattr("builtins.input", lambda _: "y")
    assert run_cli(engine, "accept-source", "agent files")["accepted"] == 1


def test_cli_refresh_reports_capture(engine, monkeypatch, capsys):
    write(
        engine.root / "tool.py",
        "# TODO: replace the retry loop with a backoff helper\n",
    )
    monkeypatch.setattr(
        "sys.argv", ["splicairn", "--root", str(engine.root), "--lexical", "refresh"]
    )
    main()
    result = json.loads(capsys.readouterr().out)
    assert result["capture"]["by_origin"] == {capture.TODO: 1}


def test_browser_preview_and_accept_all(engine):
    first, second = suggestions(engine)
    shown = activity(
        engine, {"action": "source_preview", "origin": capture.TODO}, False
    )
    assert [x["id"] for x in shown["items"]] == [first["id"], second["id"]]
    request = {"action": "accept_all", "origin": capture.TODO, "ids": [first["id"]]}
    with pytest.raises(ValueError, match="--manage"):
        activity(engine, request, False)
    for ids in (None, [], "1"):
        with pytest.raises(ValueError, match="Preview"):
            activity(engine, {**request, "ids": ids}, True)
    assert activity(engine, request, True) == {"accepted": 1, "origin": capture.TODO}
    write(engine.root / "more.py", "# HACK: skip the slow import on startup\n")
    result = activity(engine, {"action": "refresh"}, True)
    assert result["capture"]["by_origin"] == {capture.TODO: 1}
