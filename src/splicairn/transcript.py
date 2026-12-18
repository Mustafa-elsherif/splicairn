"""Read a Claude Code session transcript and pull out what is worth keeping.

Only user and assistant messages are read. System context, attachments,
thinking and tool output are never turned into memory. Every string passes
the secret filter; anything that fails it is dropped, not stored.
"""

import json
import re
from pathlib import Path

from .security import clean

LIMIT = 8 * 1024 * 1024
TAG = re.compile(r"<([a-zA-Z][\w-]*)(?:\s[^>]*)?>.*?</\1>", re.DOTALL)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
TESTS = re.compile(
    r"\b(?:pytest|unittest|npm (?:run )?test|yarn test|pnpm test|go test|cargo test|"
    r"jest|vitest|mvn test|gradle test|dotnet test|playwright test|tox|nox)\b"
)
EDITS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
SHELLS = {"Bash", "PowerShell"}
LABELS = {
    "decision": "decision",
    "decided": "decision",
    "قرار": "decision",
    "rule": "instruction",
    "instruction": "instruction",
    "قاعدة": "instruction",
    "constraint": "constraint",
    "requirement": "requirement",
    "preference": "preference",
    "architecture": "architecture",
    "task": "task",
    "todo": "task",
    "next": "task",
    "follow up": "task",
    "مهمة": "task",
}
EXPLICIT = re.compile(
    r"^(" + "|".join(map(re.escape, LABELS)) + r")\s*[:：]\s*(.{8,})$", re.IGNORECASE
)
MARKER = re.compile(
    r"^(decision|requirement|task|preference|constraint|architecture|instruction)"
    r"\[([^\]]{1,160})\]:\s*(.{4,1000})$",
    re.IGNORECASE,
)
SPOKEN = (
    (
        re.compile(r"\b(?:we|i)(?:'ve| have)? (?:decided|agreed)\b", re.IGNORECASE),
        "decision",
    ),
    (
        re.compile(
            r"^let'?s (?:go with|use|stick with|standardi[sz]e on)\b", re.IGNORECASE
        ),
        "decision",
    ),
    (
        re.compile(
            r"\bwe(?:'ll| will) (?:use|go with|standardi[sz]e on)\b", re.IGNORECASE
        ),
        "decision",
    ),
    (re.compile(r"^from now on\b", re.IGNORECASE), "instruction"),
    (re.compile(r"^(?:always|never|don'?t|do not)\b", re.IGNORECASE), "instruction"),
    (re.compile(r"\bmust (?:never|not|always)\b", re.IGNORECASE), "constraint"),
    (
        re.compile(
            r"^(?:remember to|we still need to|still need to|we need to|next we need to)\b",
            re.IGNORECASE,
        ),
        "task",
    ),
    (re.compile(r"^(?:قررنا|اتفقنا)"), "decision"),
    (re.compile(r"^(?:من الآن|دائما|دائمًا|لا تقم|لا تستخدم)"), "instruction"),
    (re.compile(r"(?:يجب ألا|لا يجوز|ممنوع)"), "constraint"),
)
STOP = {
    "a",
    "an",
    "the",
    "to",
    "of",
    "and",
    "or",
    "for",
    "in",
    "on",
    "at",
    "by",
    "with",
    "from",
    "we",
    "i",
    "you",
    "it",
    "is",
    "are",
    "be",
    "will",
    "should",
    "must",
    "never",
    "always",
    "do",
    "not",
    "don't",
    "dont",
    "let's",
    "lets",
    "use",
    "that",
    "this",
    "our",
    "all",
    "decided",
    "agreed",
    "now",
}


def _safe(text, limit):
    text = EMAIL.sub("[email]", " ".join(str(text).split()))[:limit]
    try:
        return clean(text, limit)
    except ValueError:
        return ""


def _lines(path):
    path = Path(path)
    size = path.stat().st_size
    with path.open("rb") as handle:
        if size > LIMIT:
            handle.seek(size - LIMIT)
            handle.readline()
        for raw in handle:
            try:
                yield json.loads(raw)
            except (ValueError, UnicodeDecodeError):
                continue


def _text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(
            b.get("text", "")
            for b in content
            if isinstance(b, dict) and b.get("type") == "text"
        )
    return ""


def _sentences(text):
    text = TAG.sub(" ", text)
    for line in text.splitlines():
        line = re.sub(r"^\s*(?:[-*•>]+|\d+[.)])\s*", "", line).replace("**", "")
        line = line.replace("__", "").strip().strip("`").strip()
        if not line:
            continue
        if EXPLICIT.match(line) or MARKER.match(line):
            yield line
            continue
        for part in re.split(r"(?<=[.!?؟])\s+", line):
            if part.strip():
                yield part.strip()


def _topic(body):
    words = [
        w
        for w in re.findall(r"[\w'-]+", body.casefold())
        if w not in STOP and not w.isdigit()
    ]
    return " ".join(words[:5]) or "session"


def proposals_from(text, role):
    found = []
    for sentence in _sentences(text):
        if len(sentence) < 12 or sentence.endswith(("?", "؟")):
            continue
        marker = MARKER.match(sentence)
        explicit = EXPLICIT.match(sentence)
        if marker:
            kind, topic, body = (
                marker.group(1).lower(),
                marker.group(2),
                marker.group(3),
            )
        elif explicit:
            kind, body = LABELS[explicit.group(1).lower()], explicit.group(2)
            topic = _topic(body)
        elif role == "user":
            kind = next((k for pattern, k in SPOKEN if pattern.search(sentence)), "")
            if not kind:
                continue
            body = sentence
            topic = _topic(
                re.sub(
                    r"^(?:from now on|let'?s|remember to),?\s*",
                    "",
                    body,
                    flags=re.IGNORECASE,
                )
            )
        else:
            continue
        body = _safe(body.strip(), 400)
        if len(body) >= 8:
            found.append({"kind": kind, "topic": topic[:160], "body": body})
    return found


def _relative(value, root):
    try:
        path = Path(value)
        if not path.is_absolute():
            path = root / path
        return path.resolve().relative_to(root).as_posix()
    except (ValueError, OSError, TypeError):
        return ""


def summarize(path, root):
    """Return files, commands, tests, errors, proposals and the last request."""
    root = Path(root).resolve()
    files, commands, tests, errors, proposals = [], [], {}, [], []
    pending_tools = {}
    last_request, session = "", ""
    seen = set()
    for entry in _lines(path):
        role = entry.get("type")
        if role not in {"user", "assistant"} or entry.get("isMeta"):
            continue
        session = session or str(entry.get("sessionId", ""))
        content = (entry.get("message") or {}).get("content")
        stamp = str(entry.get("timestamp", ""))[:19]
        blocks = content if isinstance(content, list) else []
        results = [
            b for b in blocks if isinstance(b, dict) and b.get("type") == "tool_result"
        ]
        for block in results:
            command = pending_tools.pop(block.get("tool_use_id"), None)
            if block.get("is_error"):
                first = (
                    next(
                        (
                            s
                            for s in _text(block.get("content")).splitlines()
                            if s.strip()
                        ),
                        "",
                    )
                    or str(block.get("content", ""))[:200]
                )
                message = _safe(first, 200)
                if message:
                    errors.append(message)
            if command and command in tests:
                tests[command] = "failed" if block.get("is_error") else "passed"
        for block in blocks:
            if not isinstance(block, dict) or block.get("type") != "tool_use":
                continue
            data = block.get("input") or {}
            if block.get("name") in EDITS:
                rel = _relative(
                    data.get("file_path") or data.get("notebook_path"), root
                )
                if rel and rel not in files:
                    files.append(rel)
            elif block.get("name") in SHELLS and isinstance(data.get("command"), str):
                lines = data["command"].strip().splitlines()
                line = _safe(lines[0], 160) if lines else ""
                if line:
                    commands.append(line)
                    pending_tools[block.get("id")] = line
                    if TESTS.search(line):
                        tests.setdefault(line, "run")
        if results or entry.get("isSidechain"):
            continue
        text = _text(content)
        if not text.strip():
            continue
        if role == "user":
            request = _safe(TAG.sub(" ", text), 240)
            if request:
                last_request = request
        for item in proposals_from(text, role):
            key = (item["kind"], item["body"].casefold())
            if key in seen:
                continue
            seen.add(key)
            item["quote"] = item["body"][:300]
            item["reference"] = f"{role} message {stamp}".strip()
            proposals.append(item)
    return {
        "session": session,
        "files": files[:200],
        "commands": commands[-200:],
        "tests": [{"command": c, "result": r} for c, r in tests.items()][-20:],
        "errors": errors[-20:],
        "proposals": proposals[:50],
        "request": last_request,
    }


def checkpoint_text(summary):
    """Completed and pending text for one session checkpoint."""
    done = []
    if summary["request"]:
        done.append(f"Last request: {summary['request']}")
    if summary["files"]:
        shown = ", ".join(summary["files"][:12])
        more = len(summary["files"]) - 12
        done.append(
            f"Files changed: {shown}" + (f" (+{more} more)" if more > 0 else "")
        )
    if summary["tests"]:
        done.append(
            "Tests: "
            + "; ".join(
                f"{t['command']} ({t['result']})" for t in summary["tests"][-4:]
            )
        )
    elif summary["commands"]:
        done.append(f"Commands run: {len(summary['commands'])}")
    pending = [
        f"Task: {p['body']}" for p in summary["proposals"] if p["kind"] == "task"
    ]
    if any(t["result"] == "failed" for t in summary["tests"][-1:]):
        pending.append("Last test run failed.")
    if summary["errors"]:
        pending.append(f"Last error: {summary['errors'][-1]}")
    done_text = "\n".join(done) or "Session with no recorded changes."
    pending_text = "\n".join(pending[:8]) or "Nothing open was recorded."
    return done_text[:3500], pending_text[:3500]
