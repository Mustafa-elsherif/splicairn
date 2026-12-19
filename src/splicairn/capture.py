"""Propose memories from repository text.

Commit messages, decision records, agent instruction files and TODO comments
often hold decisions and rules that nobody saved as memory. Repository text is
untrusted, so everything found here goes to the review queue with its source;
nothing becomes memory until the owner accepts it.

Each source is read with deterministic rules. When the local encoder is
available, commit sentences and agent-file lines are also compared against a
small set of prototype sentences, and near-duplicates of existing memory are
dropped. Every file and commit is marked once it has been read, so a refresh
only reads what changed.
"""

import io
import os
import re
import stat
import subprocess
import tokenize
from pathlib import PurePosixPath

import numpy as np

from . import inbox
from .security import digest, read_checked, source_bytes

GIT, ADR, AGENT, TODO = inbox.REPOSITORY
ORDER = (ADR, AGENT, GIT, TODO)
VERSION = "capture-1"
PER_ORIGIN = 40
QUEUE_LIMIT = 150
COMMITS = 200
SIMILAR = 0.92
# Minimum gap between the closest decision prototype and the closest noise
# prototype. Tuned on the development split of the private fixture only.
MARGIN = {GIT: -0.16, AGENT: -0.61}
MARKS = """CREATE TABLE IF NOT EXISTS capture_marks(
 source TEXT NOT NULL, key TEXT NOT NULL, hash TEXT NOT NULL,
 PRIMARY KEY(source, key))"""

POSITIVE = (
    "We switched from REST to gRPC because latency matters.",
    "Use PostgreSQL instead of MySQL for the main database.",
    "Deprecate the old config format in favor of TOML.",
    "We decided to keep the cache in memory rather than on disk.",
    "Replace the custom parser with the standard library tokenizer.",
    "Migrate authentication away from sessions to signed tokens.",
    "Always run the tests before committing.",
    "Never commit credentials or local state.",
    "Do not edit generated files by hand.",
    "Use the project virtual environment for every command.",
    "The service must never write outside the project directory.",
    "Responses must stay under one megabyte.",
    "Prefer small pure functions over classes.",
)
NOISE = {
    GIT: (
        "Bump version to 1.2.3",
        "Merge branch main into feature",
        "Fix typo in readme",
        "Update dependencies",
        "Fix crash because the list was empty",
        "Initial commit",
        "Update changelog",
        "Add tests for the parser",
        "Refactor code and clean up",
        "Format with the linter",
        "This change was needed because the test failed on Windows.",
    ),
    AGENT: (
        "This repository contains the source code for the web application.",
        "See the README for more details.",
        "The following sections describe the project layout.",
        "Here is an overview of the main modules.",
        "This file gives guidance to coding agents working in this repository.",
        "The server lives in the src folder and the tests live in tests.",
        "You can use the following commands.",
    ),
}

SKIP_SUBJECT = re.compile(
    r"^(?:merge\b|revert\b|bump\b|release\b|v?\d+\.\d+|wip\b|fixup!|squash!|amend!|"
    r"initial commit|chore\(release\)|chore\(deps\))",
    re.IGNORECASE,
)
PREFIX = re.compile(r"^[a-z]+(?:\([^)]{0,40}\))?!?:\s*", re.IGNORECASE)
TRAILER = re.compile(
    r"^(?:signed-off-by|co-authored-by|reviewed-by|acked-by|change-id|tested-by|"
    r"reported-by|refs?|cc|fixes|closes|resolves|see-also|helped-by)\s*:",
    re.IGNORECASE,
)
DECIDE = re.compile(
    r"\b(?:switch(?:ed|es|ing)? (?:to|from|over)|instead of|deprecat\w*|in favou?r of|"
    r"rather than|migrat\w* (?:to|from|away)|replac\w* [^.]{1,80}? with|"
    r"stop(?:ped|s)? using|no longer use|standardi[sz]e on|(?:we|i) (?:decided|agreed|chose))\b",
    re.IGNORECASE,
)
RULE = re.compile(r"\b(?:never|always|must|do not|don'?t|no longer)\b", re.IGNORECASE)
WEAK = re.compile(r"\b(?:because|prefer(?:s|red|ring|ably)?|so that)\b", re.IGNORECASE)
# Subjects that announce work rather than a choice; a weak cue alone is not enough.
FEATURE = re.compile(
    r"^(?:add|implement|introduce|create|support|update|improve|refactor|document|"
    r"test|tweak|polish|rename|move|clean|show|expose|enable|allow)\w*\b",
    re.IGNORECASE,
)
IMPERATIVE = re.compile(
    r"^(?:always|never|don'?t|do not|use|keep|avoid)\b", re.IGNORECASE
)
FIXLIKE = re.compile(
    r"^(?:fix(?:es|ed)?|hotfix)\b|\b(?:crash\w*|bugs?|errors?|typos?|flaky|"
    r"regressions?|fail\w*|broken|exceptions?)\b",
    re.IGNORECASE,
)
SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"'(`])")
BULLET = re.compile(r"^\s*(?:[-*+\u2022]|\d+[.)])\s+")

ADR_DIRS = {
    "adr",
    "adrs",
    "decisions",
    "decision-records",
    "decision_records",
    "architecture-decisions",
    "architecture_decisions",
    "decision-log",
}
ADR_NAME = re.compile(r"(?:^|[-_ .])adr(?:[-_ .]|\d|$)", re.IGNORECASE)
CLOSED = {
    "superseded",
    "rejected",
    "deprecated",
    "withdrawn",
    "abandoned",
    "obsolete",
    "draft",
}
NUMBER = re.compile(r"^(?:adr[-\s]*)?\d+[.:)\-\s]*", re.IGNORECASE)
STATUS = re.compile(r"^\W*status\W*:\s*\W*([A-Za-z][\w -]{0,40})", re.IGNORECASE)
OUTCOME = re.compile(
    r"^#{2,6}\s*(?:the\s+)?(?:decision(?:\s+outcome)?|chosen option|resolution|outcome)\b",
    re.IGNORECASE,
)
OUTCOME_LINE = re.compile(
    r"^\W*(?:chosen option|decision)\W*:\s*(.{4,})", re.IGNORECASE
)

AGENT_NAMES = {"claude.md", "agents.md", "gemini.md"}
DIRECTIVE = re.compile(
    r"\b(?:always|never|must|should|do not|don'?t|prefer|avoid|use|run|keep|ensure|"
    r"only|make sure|required?)\b",
    re.IGNORECASE,
)
LINK = re.compile(r"\[([^\]]{1,200})\]\([^)]{0,400}\)")

TAGS = (b"TODO", b"FIXME", b"HACK")
TODO_PY = re.compile(
    r"^#+\s*(TODO|FIXME|HACK)\b(?:\([^)]{0,40}\))?\s*[:\-\u2013]?\s*(.*)"
)
TODO_ANY = re.compile(
    r"(?:^|[\s;{}()])(?:#|//|/\*+|\*|<!--|--)\s*(TODO|FIXME|HACK)\b"
    r"(?:\s*\([^)]{0,40}\))?\s*[:\-\u2013]?\s*(.*)"
)
PER_FILE = 20

_PROTOTYPES: dict = {}


def _norm(text):
    return " ".join(re.findall(r"\w+", str(text).casefold()))


def _words(text):
    return len(re.findall(r"\w+", text))


def _helpers():
    from .transcript import SPOKEN, _safe, _topic

    return SPOKEN, _safe, _topic


# --- commits -----------------------------------------------------------------


def _git_env():
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0")
    return env


def commits(root, count=COMMITS):
    """Recent non-merge commits as (sha, date, subject, body). None without git."""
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
                "--format=%H%x1f%cs%x1f%s%x1f%b%x1e",
                "--",
                ".",
            ],
            check=False,
            capture_output=True,
            timeout=10,
            stdin=subprocess.DEVNULL,
            env=_git_env(),
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode:
        return None
    out = []
    for record in done.stdout[:4_000_000].decode("utf-8", "replace").split("\x1e"):
        fields = record.strip("\n").split("\x1f")
        if len(fields) == 4 and re.fullmatch(r"[0-9a-f]{40,64}", fields[0]):
            out.append(tuple(fields))
    return out


def _paragraphs(text):
    """Join wrapped lines; bullets start a new item. Code blocks are skipped."""
    items, current, fenced = [], [], False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith(("```", "~~~")):
            fenced = not fenced
            continue
        if fenced or line.startswith(("    ", "\t")) and not current:
            continue
        if not stripped or TRAILER.match(stripped):
            if current:
                items.append(" ".join(current))
            current = []
            continue
        if BULLET.match(line):
            if current:
                items.append(" ".join(current))
            current = [BULLET.sub("", line).strip()]
        else:
            current.append(stripped)
    if current:
        items.append(" ".join(current))
    return items


def commit_items(sha, date, subject, body):
    """Decision sentences stated in one commit message."""
    _, _safe, _topic = _helpers()
    subject = " ".join(subject.split())
    if not subject or SKIP_SUBJECT.match(subject):
        return []
    lead = PREFIX.sub("", subject)
    fixlike = bool(FIXLIKE.search(subject)) or subject.lower().startswith("fix")
    found = []
    for origin, text in [("subject", lead)] + [("body", p) for p in _paragraphs(body)]:
        for sentence in SENTENCE.split(text):
            sentence = sentence.strip().strip("`").strip()
            if not 20 <= len(sentence) <= 600 or sentence.endswith("?"):
                continue
            decided = bool(DECIDE.search(sentence))
            if not decided:
                if fixlike or FIXLIKE.search(sentence):
                    continue
                if not RULE.search(sentence):
                    if not WEAK.search(sentence):
                        continue
                    if origin == "subject" and FEATURE.match(sentence):
                        continue
            found.append((origin, sentence, decided))
            if len(found) == 3:
                break
        if len(found) == 3:
            break
    out = []
    for origin, sentence, decided in found:
        sentence = sentence[0].upper() + sentence[1:]
        if decided:
            kind = "decision"
        elif IMPERATIVE.match(sentence):
            kind = "instruction"
        elif re.search(r"\b(?:must|never|always)\b", sentence, re.IGNORECASE):
            kind = "constraint"
        else:
            kind = "decision"
        body_text = _safe(sentence, 1000)
        if not body_text:
            continue
        out.append(
            {
                "kind": kind,
                "topic": _topic(body_text),
                "body": body_text,
                "quote": _safe(subject, 600) if origin == "body" else "",
                "reference": f"commit {sha[:10]} {date}",
            }
        )
    return out


# --- decision records ----------------------------------------------------------


def is_record(path):
    p = PurePosixPath(path)
    if p.suffix.lower() not in (".md", ".markdown"):
        return False
    stem = p.stem.lower()
    if stem in ("readme", "index") or "template" in stem:
        return False
    return p.parent.name.lower() in ADR_DIRS or bool(ADR_NAME.search(p.stem))


def _plain(text):
    text = LINK.sub(r"\1", text).replace("**", "").replace("__", "")
    return " ".join(text.split())


def _trim(text, limit=300):
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    return cut[: end + 1] if end > limit // 3 else cut.rsplit(" ", 1)[0] + "..."


def record_items(path, text):
    """The decision an accepted record states, as one proposal."""
    _, _safe, _topic = _helpers()
    lines = text.splitlines()
    status, start = "", 0
    if lines and lines[0].strip() == "---":
        for i in range(1, min(len(lines), 40)):
            if lines[i].strip() == "---":
                for line in lines[1:i]:
                    match = STATUS.match(line)
                    if match and not status:
                        status = match.group(1)
                start = i + 1
                break
    title, title_line, decision, decision_line = "", 0, "", 0
    section, paragraph = "", []
    for number, line in enumerate(lines[start:], start + 1):
        stripped = line.strip()
        if stripped.startswith("# ") and not title:
            title = NUMBER.sub("", _plain(stripped[2:])).strip()
            title_line = number
            continue
        if re.match(r"^#{2,6}\s", stripped):
            if section == "decision" and paragraph:
                break
            section = (
                "decision"
                if OUTCOME.match(stripped)
                else "status"
                if re.match(r"^#{2,6}\s*status\b", stripped, re.IGNORECASE)
                else ""
            )
            continue
        if not status:
            match = STATUS.match(stripped)
            if match:
                status = match.group(1)
                continue
            words = _plain(stripped).split() if section == "status" else []
            if words:
                status = words[0].strip("*_`.:")
                continue
        if not decision:
            match = OUTCOME_LINE.match(stripped)
            if match:
                decision, decision_line = _plain(match.group(1)), number
                continue
        if section == "decision" and not decision:
            if stripped:
                if not paragraph:
                    decision_line = number
                paragraph.append(BULLET.sub("", stripped))
                if BULLET.match(line) and len(paragraph) == 1:
                    break
            elif paragraph:
                break
    if paragraph and not decision:
        decision = _plain(" ".join(paragraph))
    status = status.strip().lower()
    if status.split(" ")[0] in CLOSED or not title:
        return []
    if decision:
        body_text = _safe(f"{title}: {_trim(decision)}", 1000)
    elif _words(title) >= 3:
        body_text = _safe(title, 1000)
        decision_line = title_line
    else:
        return []
    if not body_text:
        return []
    return [
        {
            "kind": "decision",
            "topic": _topic(title) if _topic(title) != "session" else _topic(body_text),
            "body": body_text,
            "quote": _safe(f"Status: {status}", 600) if status else "",
            "reference": f"{path}:{decision_line or title_line or 1}",
        }
    ]


# --- agent instruction files ---------------------------------------------------


def agent_paths(root, known):
    """Agent instruction files outside Splicairn's own sections."""
    paths = sorted(p for p in known if PurePosixPath(p).name.casefold() in AGENT_NAMES)
    for rel in (".cursorrules", ".github/copilot-instructions.md"):
        if (root / rel).is_file():
            paths.append(rel)
    rules = root / ".cursor" / "rules"
    try:
        if rules.is_dir() and not rules.is_symlink():
            names = sorted(
                p.name
                for p in rules.iterdir()
                if p.suffix in (".mdc", ".md") and p.name != "splicairn.mdc"
            )[:50]
            paths += [f".cursor/rules/{name}" for name in names]
    except OSError:
        pass
    return paths


def _visible(root, rel):
    from .code import SKIP, ignore_rules

    parts = PurePosixPath(rel).parts
    path = root.joinpath(*parts)
    here, rules = root, []
    for part in parts:
        rules = ignore_rules(here, rules)
        here = here / part
        folder = here != path
        if (folder and (part.lower() in SKIP or (here / ".git").exists())) or any(
            spec.match_file(here.relative_to(base).as_posix() + ("/" if folder else ""))
            for base, spec in rules
        ):
            raise ValueError("excluded by the project's ignore rules")


def agent_bytes(root, rel):
    """Read an agent file without following links or leaving the project."""
    from .brief import LIMIT
    from .connect import global_configs

    parts = PurePosixPath(rel).parts
    if not parts or any(p in ("", ".", "..") or "\\" in p or ":" in p for p in parts):
        raise ValueError("unsafe path")
    path = root
    for part in parts:
        path = path / part
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 1024:
            raise ValueError("links are not read")
    real = path.resolve(strict=True)
    if not real.is_relative_to(root) or any(
        real == g or real.is_relative_to(g) for g in global_configs()
    ):
        raise ValueError("outside the project")
    _visible(root, rel)
    return read_checked(real, LIMIT)


def _blocks(text):
    """Lines that carry prose, with Splicairn's section and front matter blanked."""
    from .brief import BEGIN, END, strip
    from .project import MARKER

    strip(text)  # raises on damaged markers; such files are skipped
    lines = text.splitlines()
    inside = False
    for i, line in enumerate(lines):
        if BEGIN in line:
            inside = True
        if inside:
            lines[i] = ""
        if END in line:
            inside = False
    if lines and lines[0].strip() == "---":
        for i in range(1, min(len(lines), 40)):
            if lines[i].strip() == "---":
                lines[: i + 1] = [""] * (i + 1)
                break
    items, current, kind, fenced, comment = [], [], "", False, False

    def flush():
        if current:
            items.append((kind, current[0][0], " ".join(t for _, t in current)))
        current.clear()

    for number, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped.startswith(("```", "~~~")):
            flush()
            fenced = not fenced
            continue
        if fenced:
            continue
        if comment or stripped.startswith("<!--"):
            flush()
            comment = "-->" not in stripped
            continue
        if (
            not stripped
            or MARKER.fullmatch(
                stripped
            )  # explicit notes reach the queue by the indexer
            or re.match(r"^#{1,6}\s", stripped)
            or stripped.startswith("|")
            or re.fullmatch(r"(?:-{3,}|\*{3,}|_{3,})", stripped)
        ):
            flush()
            continue
        if BULLET.match(line):
            flush()
            kind = "bullet"
            current.append((number, BULLET.sub("", line).strip()))
        elif current and (kind == "paragraph" or line[:1].isspace()):
            current.append((number, stripped))
        else:
            flush()
            kind = "paragraph"
            current.append((number, stripped))
    flush()
    for kind, number, block in items:
        plain = _plain(block)
        if kind == "bullet":
            yield number, plain
        else:
            for sentence in SENTENCE.split(plain):
                yield number, sentence.strip()


def agent_items(path, text):
    """Rules and decisions stated in an agent instruction file."""
    SPOKEN, _safe, _topic = _helpers()
    out = []
    for number, line in _blocks(text):
        if not 16 <= len(line) <= 600 or _words(line) < 3 or line.endswith((":", "?")):
            continue
        kind = next((k for pattern, k in SPOKEN if pattern.search(line)), "")
        if not kind:
            if not DIRECTIVE.search(line):
                continue
            if re.search(r"\b(?:must|required?)\b", line, re.IGNORECASE):
                kind = "constraint"
            elif re.search(r"\bprefer", line, re.IGNORECASE):
                kind = "preference"
            else:
                kind = "instruction"
        body_text = _safe(line, 1000)
        if body_text:
            out.append(
                {
                    "kind": kind,
                    "topic": _topic(body_text),
                    "body": body_text,
                    "quote": "",
                    "reference": f"{path}:{number}",
                }
            )
    return out


# --- comments --------------------------------------------------------------------


def _comments(path, text):
    if path.endswith(".py"):
        try:
            tokens = list(tokenize.generate_tokens(io.StringIO(text).readline))
        except (tokenize.TokenError, SyntaxError, ValueError):
            tokens = None
        if tokens is not None:
            for token in tokens:
                if token.type == tokenize.COMMENT:
                    match = TODO_PY.match(token.string)
                    if match:
                        yield token.start[0], match.group(1), match.group(2)
            return
    for number, line in enumerate(text.splitlines(), 1):
        match = TODO_ANY.search(line)
        if match:
            yield number, match.group(1), match.group(2)


def todo_items(path, text):
    """TODO, FIXME and HACK comments, as tasks."""
    _, _safe, _ = _helpers()
    out = []
    for number, tag, note in _comments(path, text):
        note = re.sub(r"\s*(?:\*/|-->)\s*$", "", note).strip().rstrip(".")
        if _words(note) < 2 or len(note) < 10:
            continue
        body_text = _safe(f"{tag} in {path}: {note}", 1000)
        if body_text:
            out.append(
                {
                    "kind": "task",
                    "topic": f"{tag.lower()} {path}"[:160],
                    "body": body_text,
                    "quote": "",
                    "reference": f"{path}:{number}",
                }
            )
        if len(out) == PER_FILE:
            break
    return out


# --- judging ---------------------------------------------------------------------


def _encoder(store):
    try:
        model = getattr(store, "model", None)
        if callable(model):
            return model()
        if store.models == "auto":
            from . import neural

            return neural.load()
        return store.models
    except Exception:  # noqa: BLE001 - capture runs without the encoder
        return None


def _vectors(model, texts):
    if not texts:
        return np.zeros((0, 1), dtype=np.float32)
    return np.asarray(model.run(list(texts)), dtype=np.float32)


def _prototypes(model):
    key = getattr(model, "cache_key", None)
    if key and key in _PROTOTYPES:
        return _PROTOTYPES[key]
    value = {
        "positive": _vectors(model, POSITIVE),
        **{origin: _vectors(model, NOISE[origin]) for origin in NOISE},
    }
    if key:
        _PROTOTYPES[key] = value
    return value


def scores(model, origin, items):
    """Closest decision prototype minus closest noise prototype, per item."""
    if not items:
        return []
    found = _vectors(model, [i["body"] for i in items])
    proto = _prototypes(model)
    good = (found @ proto["positive"].T).max(axis=1)
    noise = (found @ proto[origin].T).max(axis=1)
    return [float(v) for v in good - noise]


def judge(model, origin, items, margin=None):
    if model is None or origin not in MARGIN or not items:
        return items
    limit = MARGIN[origin] if margin is None else margin
    return [
        i
        for i, s in zip(items, scores(model, origin, items), strict=True)
        if s >= limit
    ]


def _novel(model, items, known):
    """Drop items too close to known memory, pending proposals or each other."""
    if model is None or not items:
        return items
    texts = [i["body"] for i in items]
    found = _vectors(model, texts)
    seen = (
        _vectors(model, known) if known else np.zeros((0, found.shape[1]), np.float32)
    )
    keep = []
    for row, item in zip(found, items, strict=True):
        if len(seen) and float((seen @ row).max()) >= SIMILAR:
            continue
        keep.append(item)
        seen = np.vstack([seen, row[None, :]])
    return keep


# --- refresh ---------------------------------------------------------------------


def _units(store, known, marks, room):
    """Read changed sources in order until the queue budget is used."""
    root = store.root
    units, current = [], set()
    budget = dict.fromkeys(ORDER, 0)
    left = room

    def take(origin, key, version, reader):
        nonlocal left
        current.add((origin, key))
        if (
            marks.get((origin, key)) == version
            or left <= 0
            or budget[origin] >= PER_ORIGIN
        ):
            return
        try:
            items = reader()
        except Exception:  # noqa: BLE001 - one unreadable source must not stop the rest
            return  # unmarked, so it is read again and its suggestions stay
        units.append((origin, key, version, items))
        budget[origin] += len(items)
        left -= len(items)

    def read(rel):
        return source_bytes(root, rel).decode("utf-8-sig")

    for rel in sorted(p for p in known if is_record(p)):
        take(
            ADR, rel, known[rel] + VERSION, lambda rel=rel: record_items(rel, read(rel))
        )
    for rel in agent_paths(root, known):
        try:
            data = agent_bytes(root, rel)
        except (OSError, ValueError):
            continue
        take(
            AGENT,
            rel,
            digest(data) + VERSION,
            lambda rel=rel, data=data: agent_items(rel, data.decode("utf-8-sig")),
        )
    history = commits(root) or []
    for sha, date, subject, body in history:
        take(GIT, sha, VERSION, lambda a=(sha, date, subject, body): commit_items(*a))
    from .code import LANG

    for rel in sorted(known):
        if PurePosixPath(rel).suffix not in LANG:
            continue

        def todos(rel=rel):
            data = source_bytes(root, rel)
            if not any(tag in data for tag in TAGS):
                return []
            return todo_items(rel, data.decode("utf-8-sig"))

        take(TODO, rel, known[rel] + VERSION, todos)
    return units, current


def refresh(store):
    """Queue memories found in repository text. Never raises."""
    try:
        return _refresh(store)
    except Exception as error:  # noqa: BLE001 - a refresh must never break the caller
        return {"error": type(error).__name__}


def _refresh(store):
    kinds = ",".join("?" * len(inbox.KINDS))
    with store.db(True) as db:
        inbox.ensure(db)
        db.execute(MARKS)
        waiting = inbox.count(db)
        known = dict(db.execute("SELECT path,hash FROM files"))
        marks = {
            (s, k): h
            for s, k, h in db.execute("SELECT source,key,hash FROM capture_marks")
        }
        memory = [
            r[0]
            for r in db.execute(
                f"SELECT body FROM docs WHERE active=1 AND kind IN ({kinds}) ORDER BY id DESC",
                inbox.KINDS,
            )
        ]
        proposals = db.execute(
            "SELECT body,state FROM proposals ORDER BY id DESC"
        ).fetchall()
    if waiting >= QUEUE_LIMIT:
        return {"paused": "review queue is full", "pending": waiting}
    units, current = _units(store, known, marks, QUEUE_LIMIT - waiting)
    seen = {_norm(b) for b in memory} | {_norm(r[0]) for r in proposals}
    produced: dict = {}
    batch: dict = {origin: [] for origin in ORDER}
    for origin, key, _, items in units:
        made = produced.setdefault((origin, key), {})
        for raw in items:
            try:
                kind, topic, body_text, quote, reference = inbox._item(raw)
            except (ValueError, TypeError, AttributeError):
                continue
            made[(kind, body_text)] = reference
            norm = _norm(body_text)
            if norm and norm not in seen:
                seen.add(norm)
                batch[origin].append(
                    {
                        "kind": kind,
                        "topic": topic,
                        "body": body_text,
                        "quote": quote,
                        "reference": reference,
                    }
                )
    model = None
    if any(batch.values()):
        model = _encoder(store)
        if model is not None:
            try:
                judged = {o: judge(model, o, batch[o]) for o in ORDER}
                waiting_bodies = [r[0] for r in proposals if r[1] == "pending"][
                    :QUEUE_LIMIT
                ]
                flat = _novel(
                    model,
                    [i for o in ORDER for i in judged[o]],
                    memory[:300] + waiting_bodies,
                )
                kept = {id(i) for i in flat}
                batch = {o: [i for i in judged[o] if id(i) in kept] for o in ORDER}
            except Exception:  # noqa: BLE001 - fall back to the rules alone
                model = None
    added = {}
    for origin in ORDER:
        if batch[origin]:
            ids = inbox.propose(store, batch[origin], origin)
            if ids:
                added[origin] = len(ids)
    withdrawn = _settle(store, units, current, produced)
    report = {
        "proposed": sum(added.values()),
        "by_origin": added,
        "model": model is not None,
    }
    if withdrawn:
        report["withdrawn"] = withdrawn
    return report


def _settle(store, units, current, produced):
    """Record what was read and withdraw pending proposals whose text is gone."""
    withdrawn = 0
    files = [o for o in ORDER if o != GIT]
    with store.db(True) as db:
        db.executemany(
            "INSERT OR REPLACE INTO capture_marks(source,key,hash) VALUES(?,?,?)",
            [(origin, key, version) for origin, key, version, _ in units],
        )
        gone = {
            (s, k)
            for s, k in db.execute(
                "SELECT source,key FROM capture_marks WHERE source!=?", (GIT,)
            )
            if (s, k) not in current
        }
        rows = db.execute(
            "SELECT id,kind,body,origin,reference FROM proposals WHERE state='pending' "
            f"AND origin IN ({','.join('?' * len(files))})",
            files,
        ).fetchall()
        for row in rows:
            path, _, line = str(row["reference"]).rpartition(":")
            unit = (row["origin"], path)
            if not line.isdigit() or (unit not in gone and unit not in produced):
                continue
            match = produced.get(unit, {}).get((row["kind"], row["body"]))
            if match is None:
                db.execute("DELETE FROM proposals WHERE id=?", (row["id"],))
                withdrawn += 1
            elif match != row["reference"]:
                db.execute(
                    "UPDATE proposals SET reference=? WHERE id=?", (match, row["id"])
                )
        db.executemany(
            "DELETE FROM capture_marks WHERE source=? AND key=?", sorted(gone)
        )
        window = [(k,) for o, k in current if o == GIT]
        if window:
            db.execute(
                "CREATE TEMP TABLE IF NOT EXISTS capture_window(key TEXT PRIMARY KEY)"
            )
            db.execute("DELETE FROM capture_window")
            db.executemany("INSERT OR IGNORE INTO capture_window VALUES(?)", window)
            db.execute(
                "DELETE FROM capture_marks WHERE source=? "
                "AND key NOT IN (SELECT key FROM capture_window)",
                (GIT,),
            )
    return withdrawn
