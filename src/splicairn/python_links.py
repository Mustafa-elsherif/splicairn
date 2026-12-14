"""Restricted static evidence. Never import code from the indexed project."""

import ast
import hashlib
import textwrap
from collections import Counter
from pathlib import PurePosixPath


def fingerprint(text: str, name: str):
    """Match only a standalone Python function with an unchanged syntax tree except for its name."""
    try:
        tree = ast.parse(textwrap.dedent(text))
        if len(tree.body) != 1 or not isinstance(
            tree.body[0], (ast.FunctionDef, ast.AsyncFunctionDef)
        ):
            return None
        fn = tree.body[0]
        if fn.name != name or len(list(ast.walk(fn))) < 10:
            return None
        fn.name = "_"
        return hashlib.sha256(ast.dump(fn).encode()).hexdigest()
    except (SyntaxError, ValueError, RecursionError):
        return None


def bindings(path: str, text: str) -> dict[int, list[str]]:
    """Module-level explicit from-imports and simple unshadowed name calls only."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError, RecursionError):
        return {}
    imports = {}
    blocked = set()
    counts: Counter[str] = Counter()
    top = set(tree.body)
    refs: dict[int, list[str]] = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                if alias.name == "*":
                    return {}
                label = alias.asname or alias.name.split(".")[0]
                counts[label] += 1
                if node in top and isinstance(node, ast.ImportFrom) and node.module:
                    parents = list(PurePosixPath(path).parts[:-1])
                    if node.level > len(parents):
                        continue
                    prefix = (
                        parents[: len(parents) - node.level + 1] if node.level else []
                    )
                    anchor = "/".join(prefix + node.module.split(".")) + ".py"
                    imports[label] = (node.lineno, anchor, alias.name)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            blocked.add(node.name)
            if node in top:
                refs.setdefault(node.lineno - 1, []).append("defines:" + node.name)
        elif isinstance(node, ast.arg):
            blocked.add(node.arg)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            blocked.add(node.id)
        elif (
            isinstance(node, ast.ExceptHandler)
            and node.name
            or isinstance(node, (ast.MatchAs, ast.MatchStar))
            and node.name
        ):
            blocked.add(node.name)
    for call in ast.walk(tree):
        if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Name):
            continue
        key = call.func.id
        if key not in imports or key in blocked or counts[key] != 1:
            continue
        line, target, name = imports[key]
        if call.lineno > line:
            refs.setdefault(call.lineno - 1, []).append(
                "binding:" + target + ":" + name
            )
    return refs
