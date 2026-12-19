"""Living project brief: a cited summary that agents read from their own files.

The brief is built from the code index, confirmed memory and local git
history. Nothing leaves the machine. `sync` writes it into agent instruction
files, and only between the Splicairn markers; text outside them is never
changed. The owner can pin, hide, reword or add lines; those edits are stored
in the project memory and survive every rebuild.
"""

import difflib
import json
import os
import re
import sqlite3
import subprocess
import sys
import time
import tomllib
from collections import Counter
from pathlib import PurePosixPath

from .security import clean, digest, read_checked, source_bytes

BEGIN = "<!-- splicairn:begin -->"
END = "<!-- splicairn:end -->"
TARGETS = {
    "claude": "CLAUDE.md",
    "agents": "AGENTS.md",
    "cursor": ".cursor/rules/splicairn.mdc",
    "copilot": ".github/copilot-instructions.md",
    "gemini": "GEMINI.md",
}
FRONT = "---\ndescription: Project brief maintained by Splicairn\nalwaysApply: true\n---\n\n"
SECTIONS = {
    "purpose": ("Purpose", 3),
    "structure": ("Structure", 10),
    "conventions": ("Conventions", 8),
    "rules": ("Active rules", 12),
    "decisions": ("Current decisions", 12),
    "tasks": ("Open tasks", 8),
    "changes": ("Recent changes", 8),
    "pitfalls": ("Known pitfalls", 8),
}
NOTE = (
    "_Maintained by Splicairn from this project's memory, code index and git history. "
    "Edit it in Splicairn; text between these markers is replaced on the next sync._"
)
SCHEMA = (
    """CREATE TABLE IF NOT EXISTS brief_edits(key TEXT PRIMARY KEY, section TEXT NOT NULL,
 text TEXT, pinned INTEGER DEFAULT 0, hidden INTEGER DEFAULT 0, added INTEGER DEFAULT 0,
 created REAL NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS brief_targets(name TEXT PRIMARY KEY, path TEXT NOT NULL,
 synced REAL, hash TEXT, status TEXT)""",
)
MARKER = re.compile(r"<!--\s*splicairn:(?:begin|end)\s*-->", re.IGNORECASE)
LANGUAGES = {
    ".py": "Python",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".go": "Go",
    ".rs": "Rust",
    ".java": "Java",
    ".md": "Markdown",
}
ENTRY = (
    "__main__.py",
    "main.py",
    "cli.py",
    "app.py",
    "server.py",
    "manage.py",
    "main.go",
    "main.rs",
    "index.js",
    "index.ts",
    "server.js",
    "server.ts",
)
LIMIT = 1_000_000


def ensure(db):
    for statement in SCHEMA:
        db.execute(statement)


def _text(value, limit=240):
    value = " ".join(MARKER.sub("", str(value)).split())
    return value if len(value) <= limit else value[: limit - 1].rstrip() + "…"


def _safe(value, limit=240):
    """Normalized text, or None when it holds secrets or instructions to agents."""
    try:
        return clean(_text(value, limit), limit) or None
    except ValueError:
        return None


def key(section, text, owner=False):
    prefix = "owner\0" if owner else ""
    return digest(f"{prefix}{section}\0{text}".encode())[:16]


def _read(root, name, limit=512000):
    try:
        return source_bytes(root, name)[:limit].decode("utf-8-sig")
    except (OSError, ValueError, UnicodeError):
        return None


def _readme(root):
    text = _read(root, "README.md")
    if not text:
        return []
    title, para, fence = None, [], False
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith(("```", "~~~")):
            fence = not fence
            continue
        if fence:
            continue
        if title is None:
            match = re.match(r"#\s+(.+)", line)
            if match:
                title = re.sub(r"[*_`]", "", match.group(1)).strip()
            continue
        if not line:
            if para:
                break
            continue
        if line.startswith(("#", "<", "!", "[!", "|", ">", "---", "[![")) or re.match(
            r"^\[.*\]\(.*\)$", line
        ):
            if para:
                break
            continue
        para.append(line)
    if not title and not para:
        return []
    body = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", " ".join(para))
    body = re.sub(r"[*_`]", "", body)
    value = f"{title}: {body}" if title and body else title or body
    return [(value, "README.md")]


def _toml(root):
    text = _read(root, "pyproject.toml")
    if not text:
        return {}
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return {}


def _package(root):
    text = _read(root, "package.json")
    if not text:
        return {}
    try:
        data = json.loads(text)
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _memories(db, kinds, limit):
    marks = ",".join("?" * len(kinds))
    return db.execute(
        f"SELECT id,kind,body FROM docs WHERE active=1 AND kind IN ({marks}) "
        "AND (expires IS NULL OR expires>?) ORDER BY importance DESC, id DESC LIMIT ?",
        (*kinds, time.time(), limit),
    ).fetchall()


def git_log(root, count=8):
    """Recent commits that touched this folder, read from local git only."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_OPTIONAL_LOCKS"] = "0"
    try:
        done = subprocess.run(
            [
                "git",
                "-C",
                str(root),
                "-c",
                "core.fsmonitor=false",
                "-c",
                "log.showSignature=false",
                "--no-pager",
                "log",
                f"-n{count}",
                "--no-color",
                "--no-merges",
                "--format=%h%x1f%cs%x1f%s",
                "--",
                ".",
            ],
            check=False,
            capture_output=True,
            timeout=5,
            env=env,
            stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode:
        return None
    out = []
    for line in done.stdout.decode("utf-8", "replace").splitlines():
        parts = line.split("\x1f")
        if len(parts) == 3 and re.fullmatch(r"[0-9a-f]{4,40}", parts[0]):
            out.append(parts)
    return out


def _structure(db, root, project, package):
    paths = [r[0] for r in db.execute("SELECT path FROM files ORDER BY path")]
    if not paths:
        return [("Run `splicairn refresh` to map the code.", "")]
    from .project import role

    lines = []
    areas: dict[str, Counter] = {}
    names: dict[str, list[str]] = {}
    tests: Counter = Counter()
    for path in paths:
        parts = PurePosixPath(path).parts
        top = parts[0] + "/" if len(parts) > 1 else "(top level)"
        if role(path) == "test":
            tests[top] += 1
            continue
        areas.setdefault(top, Counter())[
            LANGUAGES.get(PurePosixPath(path).suffix, "")
        ] += 1
        names.setdefault(top, []).append(PurePosixPath(path).name)
    ranked = sorted(areas.items(), key=lambda item: (-sum(item[1].values()), item[0]))
    for top, langs in ranked[:5]:
        total = sum(langs.values())
        main = [name for name, _ in langs.most_common(2) if name]
        kind = f" ({', '.join(main)})" if main else ""
        count = f"{total} file{'s' * (total != 1)}"
        if top == "(top level)":
            listed = ", ".join(names[top][:4]) + (", …" if total > 4 else "")
            lines.append((f"Top-level files: {listed}{kind}", ""))
        else:
            lines.append((f"{top} — {count}{kind}", ""))
    for top, total in tests.most_common(2):
        lines.append((f"Tests: {top} — {total} file{'s' * (total != 1)}", ""))
    scripts = project.get("project", {}).get("scripts", {})
    if isinstance(scripts, dict):
        for name, target in list(scripts.items())[:3]:
            lines.append((f"Command `{name}` runs {target}", "pyproject.toml"))
    bins = package.get("bin")
    if isinstance(bins, str):
        bins = {package.get("name", "bin"): bins}
    if isinstance(bins, dict):
        for name, target in list(bins.items())[:3]:
            lines.append((f"Command `{name}` runs {target}", "package.json"))
    if isinstance(package.get("main"), str):
        lines.append((f"Package entry point: {package['main']}", "package.json"))
    entries = sorted(
        (p for p in paths if PurePosixPath(p).name in ENTRY),
        key=lambda p: (ENTRY.index(PurePosixPath(p).name), p.count("/"), p),
    )
    for path in entries[:2]:
        lines.append((f"Entry point: {path}", ""))
    return lines


def _conventions(db, root, project, package):
    lines = [(r["body"], f"#{r['id']}") for r in _memories(db, ("preference",), 8)]
    tool = project.get("tool", {})
    if isinstance(tool, dict):
        ruff = tool.get("ruff")
        if isinstance(ruff, dict):
            width = ruff.get("line-length")
            extra = f" (line length {width})" if isinstance(width, int) else ""
            lines.append((f"Lint and format with Ruff{extra}", "pyproject.toml"))
        pytest = tool.get("pytest", {}).get("ini_options")
        if isinstance(pytest, dict):
            where = pytest.get("testpaths")
            where = (
                f" in {', '.join(map(str, where))}" if isinstance(where, list) else ""
            )
            lines.append((f"Tests run with pytest{where}", "pyproject.toml"))
        if isinstance(tool.get("mypy"), dict):
            lines.append(("Type-check with mypy", "pyproject.toml"))
    scripts = package.get("scripts")
    if isinstance(scripts, dict):
        for name in ("test", "lint", "build", "typecheck"):
            if isinstance(scripts.get(name), str):
                lines.append(
                    (f"`npm run {name}` runs `{scripts[name]}`", "package.json")
                )
    for name, what in (
        ("CONTRIBUTING.md", "Contribution guide"),
        ("SECURITY.md", "Security policy"),
    ):
        if (
            db.execute("SELECT 1 FROM files WHERE path=?", (name,)).fetchone()
            or (root / name).is_file()
        ):
            lines.append((f"{what}: {name}", ""))
    return lines


def _changes(db, root):
    log = git_log(root)
    if log is not None:
        return [(f"{when} {subject}", f"commit {sha}") for sha, when, subject in log]
    try:
        rows = db.execute(
            "SELECT path, operation, max(created) AS at FROM changes "
            "GROUP BY path ORDER BY at DESC LIMIT 8"
        ).fetchall()
    except sqlite3.OperationalError:
        return []
    return [
        (
            f"{time.strftime('%Y-%m-%d', time.localtime(r['at']))} {r['operation']} {r['path']}",
            "",
        )
        for r in rows
    ]


def generate(store):
    """The machine-built lines per section, before owner edits."""
    root = store.root
    project, package = _toml(root), _package(root)
    out: dict[str, list] = {name: [] for name in SECTIONS}
    out["purpose"] = _readme(root)
    for source, data in (
        ()
        if out["purpose"]
        else (
            ("pyproject.toml", project.get("project", {})),
            ("package.json", package),
        )
    ):
        if isinstance(data, dict) and isinstance(data.get("description"), str):
            out["purpose"].append((data["description"], source))
    with store.db() as db:
        out["structure"] = _structure(db, root, project, package)
        out["conventions"] = _conventions(db, root, project, package)
        rules = _memories(db, ("instruction", "constraint", "requirement"), 24)
        decisions = _memories(db, ("decision", "architecture"), 24)
        tasks = _memories(db, ("task",), 16)
        corrections = _memories(db, ("correction",), 8)
        status = (
            store.rows(db, [r["id"] for r in rules + decisions])
            if rules or decisions
            else {}
        )
        out["changes"] = _changes(db, root)
    doubt = {i for i, r in status.items() if r.get("status") in {"stale", "conflict"}}
    out["rules"] = [(r["body"], f"#{r['id']}") for r in rules if r["id"] not in doubt]
    out["decisions"] = [
        (r["body"], f"#{r['id']}") for r in decisions if r["id"] not in doubt
    ]
    out["tasks"] = [(r["body"], f"#{r['id']}") for r in tasks]
    out["pitfalls"] = [(r["body"], f"#{r['id']}") for r in corrections]
    for r in rules + decisions:
        if r["id"] in doubt:
            what = (
                "conflicts with another record"
                if status[r["id"]]["status"] == "conflict"
                else "may be outdated: its source changed"
            )
            out["pitfalls"].append((f"{r['body']} — {what}", f"#{r['id']}"))
    result = {}
    for name, items in out.items():
        seen, lines = set(), []
        for text, cite in items:
            value = _safe(text)
            if value and value.casefold() not in seen:
                seen.add(value.casefold())
                lines.append((value, cite))
        result[name] = lines
    return result


def build(store):
    """The brief with owner edits applied: sections of lines, hidden ones included."""
    generated = generate(store)
    with store.db(True) as db:
        ensure(db)
        edits = {r["key"]: dict(r) for r in db.execute("SELECT * FROM brief_edits")}
    sections = []
    for name, (title, cap) in SECTIONS.items():
        lines = []
        for text, cite in generated[name]:
            k = key(name, text)
            edit = edits.get(k, {})
            lines.append(
                {
                    "key": k,
                    "section": name,
                    "text": edit.get("text") or text,
                    "original": text,
                    "cite": cite,
                    "pinned": bool(edit.get("pinned")),
                    "hidden": bool(edit.get("hidden")),
                    "edited": bool(edit.get("text")),
                    "added": False,
                }
            )
        for edit in sorted(edits.values(), key=lambda e: e["created"]):
            if edit["added"] and edit["section"] == name:
                lines.append(
                    {
                        "key": edit["key"],
                        "section": name,
                        "text": edit["text"],
                        "original": edit["text"],
                        "cite": "",
                        "pinned": True,
                        "hidden": bool(edit["hidden"]),
                        "edited": False,
                        "added": True,
                    }
                )
        pinned = [line for line in lines if line["pinned"]]
        rest = [line for line in lines if not line["pinned"]]
        shown = [line for line in rest if not line["hidden"]][:cap]
        keep = {id(line) for line in shown}
        rest = [line for line in rest if id(line) in keep or line["hidden"]]
        sections.append({"name": name, "title": title, "lines": pinned + rest})
    return {"root": str(store.root), "name": store.root.name, "sections": sections}


def render(brief):
    """Markdown for the agent files. No timestamps, so the same brief renders the same."""
    out = [BEGIN, "## Project brief", "", NOTE]
    for section in brief["sections"]:
        lines = [line for line in section["lines"] if not line["hidden"]]
        if not lines:
            continue
        out += ["", f"### {section['title']}"]
        for line in lines:
            text = _text(line["text"])
            out.append(f"- {text} ({line['cite']})" if line["cite"] else f"- {text}")
    out.append(END)
    return "\n".join(out)


def text(brief):
    return render(brief).split("\n", 1)[1].rsplit("\n", 1)[0]


def _apply(db, op, line, replacement):
    db.execute(
        "INSERT OR IGNORE INTO brief_edits(key,section,created) VALUES(?,?,?)",
        (line["key"], line["section"], time.time()),
    )
    if op in {"pin", "unpin"}:
        db.execute(
            "UPDATE brief_edits SET pinned=?, hidden=0 WHERE key=?",
            (int(op == "pin"), line["key"]),
        )
    elif op in {"hide", "unhide"}:
        db.execute(
            "UPDATE brief_edits SET hidden=?, pinned=CASE WHEN ? THEN 0 ELSE pinned END "
            "WHERE key=?",
            (int(op == "hide"), int(op == "hide" and not line["added"]), line["key"]),
        )
    else:
        db.execute(
            "UPDATE brief_edits SET text=?, pinned=1, hidden=0 WHERE key=?",
            (replacement, line["key"]),
        )
    db.execute(
        "DELETE FROM brief_edits WHERE key=? AND added=0 AND pinned=0 AND hidden=0 "
        "AND (text IS NULL OR text='')",
        (line["key"],),
    )


def change(store, op, ident=None, section=None, value=None):
    """Apply one owner edit: pin, unpin, hide, unhide, edit, add or reset."""
    if op not in {"pin", "unpin", "hide", "unhide", "edit", "add", "reset"}:
        raise ValueError("Unknown brief change")
    if op == "add":
        if section not in SECTIONS:
            raise ValueError("Unknown brief section")
        line = _text(value or "")
        if not line:
            raise ValueError("Write the line to add")
        line = clean(line, 240)
        with store.db(True) as db:
            ensure(db)
            count = "SELECT count(*) FROM brief_edits WHERE added=1"
            if db.execute(count).fetchone()[0] >= 60:
                raise ValueError("The brief holds at most 60 added lines")
            db.execute(
                "INSERT OR IGNORE INTO brief_edits(key,section,text,pinned,added,created) "
                "VALUES(?,?,?,1,1,?)",
                (key(section, line, owner=True), section, line, time.time()),
            )
        return build(store)
    current = {
        line["key"]: line for s in build(store)["sections"] for line in s["lines"]
    }
    line = current.get(str(ident))
    if line is None:
        raise ValueError("Unknown brief line")
    replacement = ""
    if op == "edit":
        replacement = _text(value or "")
        if not replacement:
            raise ValueError("Write the new text")
        replacement = clean(replacement, 240)
    with store.db(True) as db:
        ensure(db)
        if op == "reset":
            db.execute("DELETE FROM brief_edits WHERE key=?", (line["key"],))
        else:
            _apply(db, op, line, replacement)
    return build(store)


def _path(root, name):
    from .connect import global_configs

    if name not in TARGETS:
        raise ValueError(f"Unknown target {name}. Choose from: {', '.join(TARGETS)}")
    rel = TARGETS[name]
    p = root
    for part in rel.split("/"):
        p = p / part
        try:
            st = p.lstat()
        except FileNotFoundError:
            continue
        if p.is_symlink() or getattr(st, "st_file_attributes", 0) & 1024:
            raise ValueError(f"{rel} is a link; Splicairn does not write through links")
    out = p.resolve()
    if not out.is_relative_to(root):
        raise ValueError(f"{rel} resolves outside the project")
    if any(out == g or out.is_relative_to(g) for g in global_configs()):
        raise ValueError(f"{rel} is user-level agent configuration; refusing to write")
    return out


def _load(path):
    try:
        st = path.lstat()
    except FileNotFoundError:
        return None
    if not path.is_file() or st.st_nlink != 1:
        raise ValueError(f"{path.name} is not a regular file")
    if st.st_size > LIMIT:
        raise ValueError(f"{path.name} is larger than 1 MB")
    return read_checked(path, LIMIT)


def splice(before, block, front=""):
    """Put the block in place of the marked span, or append it. Outside text is kept."""
    nl = "\r\n" if "\r\n" in before else "\n"
    block = block.replace("\n", nl)
    starts, ends = before.count(BEGIN), before.count(END)
    if starts == ends == 0:
        if not before:
            return front.replace("\n", nl) + block + nl
        if not before.endswith(("\n", "\r")):
            before += nl
        return before + nl + block + nl
    if starts == ends == 1 and before.index(BEGIN) < before.index(END):
        start, stop = before.index(BEGIN), before.index(END) + len(END)
        return before[:start] + block + before[stop:]
    raise ValueError("damaged Splicairn markers; fix or remove them by hand")


def strip(before, front=""):
    """Remove the marked span and the spacing Splicairn added around it."""
    starts, ends = before.count(BEGIN), before.count(END)
    if starts == ends == 0:
        return before
    if not (starts == ends == 1 and before.index(BEGIN) < before.index(END)):
        raise ValueError("damaged Splicairn markers; fix or remove them by hand")
    nl = "\r\n" if "\r\n" in before else "\n"
    start, stop = before.index(BEGIN), before.index(END) + len(END)
    head, tail = before[:start], before[stop:]
    tail = tail.removeprefix(nl)
    if head.endswith(nl + nl) or (head == nl):
        head = head[: -len(nl)]
    after = head + tail
    if after.strip() == front.strip():
        return ""
    return after


def plan(store, name, remove=False, brief=None):
    root = store.root
    path = _path(root, name)
    data = _load(path)
    bom = data is not None and data.startswith(b"\xef\xbb\xbf")
    try:
        before = "" if data is None else data[3 if bom else 0 :].decode("utf-8")
    except UnicodeError:
        raise ValueError(f"{TARGETS[name]} is not UTF-8 text") from None
    front = FRONT if name == "cursor" else ""
    try:
        if remove:
            after = strip(before, front)
        else:
            after = splice(before, render(brief or build(store)), front)
    except ValueError as error:
        raise ValueError(f"{TARGETS[name]}: {error}") from None
    delete = remove and data is not None and after == ""
    rel = TARGETS[name]
    diff = "".join(
        difflib.unified_diff(
            before.splitlines(keepends=True),
            [] if delete else after.splitlines(keepends=True),
            "a/" + rel if data is not None else "/dev/null",
            "/dev/null" if delete else "b/" + rel,
        )
    )
    changed = (data is not None or not remove) and before != after or delete
    encoded = (b"\xef\xbb\xbf" if bom else b"") + after.encode("utf-8")
    return {
        "name": name,
        "path": path,
        "rel": rel,
        "original": data,
        "data": None if delete else encoded,
        "diff": diff,
        "changed": bool(changed),
    }


def write(result):
    path = result["path"]
    if _load(path) != result["original"]:
        raise ValueError(
            f"{result['rel']} changed while Splicairn was writing; try again"
        )
    if result["data"] is None:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".splicairn-tmp")
    try:
        temp.unlink()
    except FileNotFoundError:
        pass
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    fd = os.open(temp, flags, 0o644)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(result["data"])
        os.replace(temp, path)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise


def _record(store, result, remove):
    with store.db(True) as db:
        ensure(db)
        if remove:
            db.execute("DELETE FROM brief_targets WHERE name=?", (result["name"],))
        else:
            db.execute(
                "INSERT OR REPLACE INTO brief_targets VALUES(?,?,?,?,?)",
                (
                    result["name"],
                    result["rel"],
                    time.time(),
                    digest(result["data"] or b""),
                    "synced",
                ),
            )


def enabled(store):
    with store.db(True) as db:
        ensure(db)
        return [
            r[0] for r in db.execute("SELECT name FROM brief_targets ORDER BY name")
        ]


def preview(store, targets=None, remove=False):
    """The diff each chosen file would get, without writing anything."""
    names = _names(store, targets)
    brief = None if remove else build(store)
    return [
        {k: r[k] for k in ("name", "rel", "diff", "changed")}
        for r in (plan(store, name, remove, brief) for name in names)
    ]


def _names(store, targets):
    if targets is not None and (
        not isinstance(targets, list)
        or not all(isinstance(t, str) and t in TARGETS for t in targets)
    ):
        raise ValueError("Choose targets from: " + ", ".join(TARGETS))
    names = list(dict.fromkeys(targets or enabled(store)))
    if not names:
        raise ValueError(
            "Choose where to write the brief with --target: " + ", ".join(TARGETS)
        )
    return names


def sync(
    root=".", targets=None, remove=False, yes=False, ask=input, store=None, quiet=False
):
    """Show the changes for each chosen file, confirm once and write them."""
    if store is None:
        from .store import Store

        store = Store(root)
    names = _names(store, targets)
    brief = None if remove else build(store)
    results = [plan(store, name, remove, brief) for name in names]
    changed = [r for r in results if r["changed"]]
    files = ", ".join(r["rel"] for r in results)
    if not changed:
        for result in results:
            _record(store, result, remove)
        if remove:
            return {
                "files": files,
                "changed": False,
                "message": f"No brief found in {files}.",
            }
        return {
            "files": files,
            "changed": False,
            "message": f"The brief is up to date in {files}.",
        }
    for result in [] if quiet else changed:
        print(result["diff"], end="" if result["diff"].endswith("\n") else "\n")
    if not yes:
        where = ", ".join(r["rel"] for r in changed)
        try:
            answer = ask(f"Write these changes to {where}? [y/N] ")
        except EOFError:
            answer = ""
        if answer.strip().casefold() not in {"y", "yes"}:
            return {"files": files, "changed": False, "message": "No changes written."}
    for result in results:
        if result["changed"]:
            write(result)
        _record(store, result, remove)
    if remove:
        return {
            "files": files,
            "changed": True,
            "message": f"Removed the brief from {files}.",
        }
    return {
        "files": files,
        "changed": True,
        "message": f"The brief is in {files}. Splicairn keeps it current after each session "
        "and each refresh, and only ever rewrites the text between its markers.",
    }


def refresh(store):
    """Quietly rewrite the brief in every enabled file. Never raises."""
    try:
        names = enabled(store)
        if not names:
            return {}
        brief = build(store)
    except Exception:  # noqa: BLE001 - a refresh must never break the caller
        return {}
    report = {}
    for name in names:
        try:
            result = plan(store, name, False, brief)
            if result["changed"]:
                write(result)
            _record(store, result, False)
            report[name] = "synced"
        except Exception:  # noqa: BLE001
            report[name] = "damaged"
            try:
                with store.db(True) as db:
                    db.execute(
                        "UPDATE brief_targets SET status='damaged' WHERE name=?",
                        (name,),
                    )
            except Exception:  # noqa: BLE001, S110
                pass
    return report


def status(store, brief=None):
    """Per agent file: off, synced, stale (brief changed since), missing or damaged."""
    on = set(enabled(store))
    block = None
    out = []
    for name, rel in TARGETS.items():
        state = "off"
        if name in on:
            try:
                if block is None:
                    block = render(brief or build(store))
                data = _load(_path(store.root, name))
                if data is None:
                    state = "missing"
                else:
                    before = data.decode("utf-8-sig")
                    after = splice(before, block, FRONT if name == "cursor" else "")
                    state = "synced" if after == before else "stale"
            except (OSError, ValueError, UnicodeError):
                state = "damaged"
        out.append({"name": name, "path": rel, "state": state})
    return out


def show(store):
    print(text(build(store)), file=sys.stdout)
