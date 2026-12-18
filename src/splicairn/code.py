"""Parse tracked code without importing it or launching repository tools."""

import importlib
import itertools
import os
import re
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

from tree_sitter import Language, Parser

if TYPE_CHECKING:
    from pathspec import GitIgnoreSpec

from .python_links import bindings
from .security import clean, digest, read_checked, source_bytes

LANG = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "tsx",
    ".go": "go",
    ".rs": "rust",
    ".java": "java",
}
SKIP = {
    "vendor",
    "node_modules",
    "build",
    "target",
    "dist",
    "__pycache__",
    "venv",
    "coverage",
    "out",
}
DEFS = {
    "function_definition",
    "class_definition",
    "method_definition",
    "function_declaration",
    "class_declaration",
    "interface_declaration",
    "method_declaration",
    "type_declaration",
    "type_alias_declaration",
    "lexical_declaration",
    "arrow_function",
    "function_item",
    "struct_item",
    "trait_item",
    "enum_item",
    "constructor_declaration",
    "record_declaration",
}


@lru_cache
def grammar(lang):
    module = importlib.import_module(
        "tree_sitter_" + ("typescript" if lang == "tsx" else lang)
    )
    return Language(
        getattr(
            module, "language_" + lang if lang in ("typescript", "tsx") else "language"
        )()
    )


def chunks(name: str, data: bytes):
    lang = LANG.get(Path(name).suffix)
    text = data.decode("utf-8")
    lines = text.splitlines()
    bound = bindings(name, text) if name.endswith(".py") else {}
    marks = {0: "module"}
    imports = set()
    calls: dict[int, set[str]] = {}
    if lang:
        stack = [Parser(grammar(lang)).parse(data).root_node]
        while stack:
            n = stack.pop()
            if n.type in (
                "import_statement",
                "import_from_statement",
                "import_declaration",
                "use_declaration",
            ):
                imports.update(
                    re.findall(
                        r"\b[a-zA-Z_]\w{2,}\b", data[n.start_byte : n.end_byte].decode()
                    )[:20]
                )
            if n.type in {"call", "call_expression", "method_invocation"}:
                fn = n.child_by_field_name("function") or n.child_by_field_name("name")
                if (
                    fn
                    and fn.type == "identifier"
                    and not n.child_by_field_name("object")
                ):
                    calls.setdefault(n.start_point.row, set()).add(
                        "call:" + data[fn.start_byte : fn.end_byte].decode()[:120]
                    )
            if n.type in DEFS:
                key = n.child_by_field_name("name")
                if (
                    key is None
                    and n.type in ("lexical_declaration", "type_declaration")
                    and n.named_child_count
                ):
                    key = n.named_children[0].child_by_field_name("name")
                if (
                    key
                    and key.type
                    in (
                        "identifier",
                        "type_identifier",
                        "field_identifier",
                        "property_identifier",
                        "private_property_identifier",
                    )
                    and (
                        n.type != "lexical_declaration"
                        or any(
                            c.type in ("arrow_function", "function_expression")
                            for c in n.named_children[0].named_children
                        )
                        or (
                            n.parent
                            and n.parent.type in ("program", "export_statement")
                        )
                    )
                ):
                    marks[n.start_point.row] = data[
                        key.start_byte : key.end_byte
                    ].decode()[:120]
            stack.extend(reversed(n.named_children))
    else:
        marks.update(
            {
                i: s.strip("# ")[:100]
                for i, s in enumerate(lines)
                if s.startswith("#") and s.strip("# ")
            }
        )
    positions = sorted(marks) + [len(lines)]
    for a, b in itertools.pairwise(positions):
        start = a
        while start < b:
            end = min(start + 45, b)
            while end > start + 1 and len("\n".join(lines[start:end])) > 3500:
                end -= 1
            body = "\n".join(lines[start:end]).strip()
            if body:
                if len(body) > 7000:
                    raise ValueError("Oversized line")
                yield (
                    start + 1,
                    end,
                    marks[a],
                    body,
                    sorted(
                        {
                            ref
                            for line in range(start, end)
                            for ref in bound.get(line, ())
                        }
                    )[:32]
                    + sorted(imports - {"import", "from", "require"})[:30]
                    + sorted(
                        {c for line in range(start, end) for c in calls.get(line, ())}
                    )[:32],
                )
            start = end


def head(root):
    git = root / ".git"

    def read(p):
        if (
            p.resolve() != p.absolute()
            or not p.is_file()
            or p.stat().st_nlink != 1
            or p.stat().st_size > 4096
        ):
            return ""
        return p.read_text("ascii").strip()

    try:
        h = read(git / "HEAD")
        if re.fullmatch(r"ref: refs/heads/[\w./-]+", h) and ".." not in h:
            ref = h[5:]
            try:
                h = read(git / ref)
            except FileNotFoundError:
                h = ""
            if not h:
                packed = git / "packed-refs"
                if (
                    packed.resolve() == packed
                    and packed.is_file()
                    and packed.stat().st_nlink == 1
                    and packed.stat().st_size <= 2**20
                ):
                    h = next(
                        (
                            s.split(" ")[0]
                            for s in packed.read_text("ascii").splitlines()
                            if s.endswith(" " + ref)
                        ),
                        "",
                    )
        if re.fullmatch("[a-f0-9]{40,64}", h):
            return h
    except (OSError, UnicodeError):
        pass
    return ""


CONFIG = {
    "pyproject.toml",
    "package.json",
    "requirements.txt",
    "Cargo.toml",
    "go.mod",
    "tsconfig.json",
    "pytest.ini",
    "ruff.toml",
}


def ignore_rules(here, local):
    from pathspec import GitIgnoreSpec

    ignore = here / ".gitignore"
    if ignore.exists():
        if (
            ignore.resolve() != ignore
            or not ignore.is_file()
            or ignore.stat().st_nlink != 1
            or ignore.stat().st_size > 65536
        ):
            raise ValueError("Unsafe ignore file")
        local = local + [
            (
                here,
                GitIgnoreSpec.from_lines(
                    read_checked(ignore, 65536).decode("utf8").splitlines()
                ),
            )
        ]
    return local


def check_visible(root, rel):
    """Recheck inherited excludes on the path to a previously indexed suggestion."""
    from .security import safe_path

    path = safe_path(root, rel)
    here = root
    rules = []
    for part in path.relative_to(root).parts:
        rules = ignore_rules(here, rules)
        here = here / part
        folder = here != path
        if (folder and (part.lower() in SKIP or (here / ".git").exists())) or any(
            spec.match_file(here.relative_to(base).as_posix() + ("/" if folder else ""))
            for base, spec in rules
        ):
            raise ValueError("Source is now excluded. Refresh project.")


def scan(root: Path, known: dict, *, tracker=None):
    changes = {}
    seen: set[str] = set()
    skipped = 0
    total = 0
    rules: dict[Path, list[tuple[Path, GitIgnoreSpec]]] = {}

    def fail(e):
        raise e

    visited = 0
    for folder, dirs, files in os.walk(root, onerror=fail):
        if tracker:
            tracker.check()
        visited += len(dirs) + len(files)
        if visited > 200000:
            raise RuntimeError("Too many directory entries. Narrow your project root.")
        here = Path(folder)
        local = rules.get(here.parent, [])
        local = ignore_rules(here, local)
        rules[here] = local

        def allowed(f, here=here, local=local):
            p = here / f
            return (
                not f.startswith(".")
                and not p.is_symlink()
                and not getattr(p.lstat(), "st_file_attributes", 0) & 1024
                and not any(
                    spec.match_file(
                        p.relative_to(base).as_posix() + ("/" if p.is_dir() else "")
                    )
                    for base, spec in local
                )
            )

        dirs[:] = sorted(
            d
            for d in dirs
            if d.lower() not in SKIP and allowed(d) and not (here / d / ".git").exists()
        )
        for f in sorted(files):
            if (
                Path(f).suffix not in (*LANG, ".md") and not (tracker and f in CONFIG)
            ) or not allowed(f):
                continue
            rel = (here / f).relative_to(root).as_posix()
            try:
                clean(rel, 500)
                if any(c in rel for c in "\n\r\t"):
                    raise ValueError("Unsafe filename")
                if re.search(
                    "secret|credential|private.key|password", rel, re.IGNORECASE
                ):
                    raise ValueError()
                st = (here / f).lstat()
                if st.st_size > 512000:
                    raise ValueError("Oversized source")
                total += st.st_size
                if total > 100_000_000 or len(seen) >= 10000:
                    raise RuntimeError(
                        "Index limit exceeded. Narrow your project root."
                    )
                if tracker and tracker.unchanged(rel, st, known.get(rel)):
                    seen.add(rel)
                    continue
                data = source_bytes(root, rel)
                h = digest(data)
                if known.get(rel) != h:
                    clean(data.decode(), 512000)
                    parts = [] if f in CONFIG else list(chunks(rel, data))
                    changes[rel] = (h, parts)
                if tracker:
                    tracker.record(rel, st, data, h)
                seen.add(rel)
            except (ValueError, UnicodeError):
                skipped += 1
    return changes, known.keys() - seen, skipped
