"""Persist only reference hints. Resolve them against the current eligible set."""

import json
import re
import sqlite3
from collections import defaultdict
from pathlib import Path


def hints(body: str, refs: str) -> list[tuple[str, str]]:
    explicit = [("cites", i) for i in re.findall(r"\[#(\d{1,12})\]", body)[:32]]
    syntax = [
        ("binding", ref[8:])
        if ref.startswith("binding:")
        else ("calls", ref[5:])
        if ref.startswith("call:")
        else ("imports", ref)
        for ref in json.loads(refs)
        if not ref.startswith("defines:")
    ]
    mentions = [
        ("mentions", term)
        for term in sorted(set(re.findall(r"\b\w{3,100}\b", body)))[:96]
    ]
    return list(dict.fromkeys(explicit + syntax + mentions))


def index_references(
    db: sqlite3.Connection, ident: int, body: str, refs: str = "[]"
) -> None:
    db.execute(
        "INSERT INTO reference_cache VALUES(?,?)",
        (ident, json.dumps(hints(body, refs))),
    )


def migrate(db: sqlite3.Connection) -> None:
    # Recheck after acquiring the writer lock for simultaneous first opens.
    db.commit()
    db.execute("BEGIN IMMEDIATE")
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version == 2:
        return
    if version != 1:
        raise RuntimeError("Unexpected database revision")
    db.execute("ALTER TABLE docs ADD COLUMN sequence INTEGER")
    db.execute("ALTER TABLE docs ADD COLUMN importance REAL NOT NULL DEFAULT 0.5")
    db.execute(
        "CREATE TABLE reference_cache(id INTEGER PRIMARY KEY REFERENCES docs ON DELETE CASCADE, hints TEXT NOT NULL)"
    )
    db.execute(
        "CREATE TABLE moves(id INTEGER PRIMARY KEY REFERENCES docs ON DELETE CASCADE, old_path TEXT NOT NULL, old_line INTEGER NOT NULL, old_rev TEXT NOT NULL)"
    )
    for r in db.execute("SELECT id,body,refs FROM docs"):
        index_references(db, *r)
    db.execute("PRAGMA user_version=2")


def graph(
    rows: dict, db: sqlite3.Connection, *, restricted=False
) -> list[tuple[int, int, str]]:
    files = defaultdict(list)
    modules = defaultdict(set)
    symbols = defaultdict(list)
    declarations = defaultdict(list)
    edges = set()
    for i, r in rows.items():
        if r["kind"] == "code":
            if (
                r["anchor"].endswith(".py")
                and r["status"] == "current"
                and "defines:" + r["topic"] in json.loads(r["refs"])
            ):
                declarations[r["anchor"] + ":" + r["topic"]].append(i)
            if r["anchor"]:
                files[r["anchor"]].append(i)
                modules[Path(r["anchor"]).stem].add(r["anchor"])
            if r["topic"] != "module":
                symbols[r["topic"]].append(i)

    def link(i, ids, role):
        for j in ids[:8]:
            if i != j and j in rows:
                edges.add((i, j, role))

    cache = (
        dict(
            db.execute(
                "SELECT id,hints FROM reference_cache WHERE id IN (SELECT value FROM json_each(?))",
                (json.dumps(list(rows)),),
            )
        )
        if restricted
        else dict(db.execute("SELECT id,hints FROM reference_cache"))
    )
    for i, r in rows.items():
        if r["anchor"]:
            link(i, files[r["anchor"]], "file" if r["kind"] == "code" else "bound to")
        if r["previous"] in rows:
            link(i, [r["previous"]], "corrects")
        references = json.loads(cache[i]) if i in cache else hints(r["body"], r["refs"])
        budget = 32
        for role, key in references:
            if budget <= 0:
                break
            if role == "cites":
                link(i, [int(key)], role)
            elif restricted:
                continue  # Partial scope cannot prove a unique symbol.
            elif (
                role == "binding"
                and len(declarations.get(key, ())) == 1
                and r["status"] == "current"
            ):
                link(i, declarations[key], "imported call")
            elif role == "imports" and len(modules.get(key, ())) == 1:
                link(i, files[next(iter(modules[key]))], "import candidate")
            elif (
                role in ("mentions", "calls")
                and key != r["topic"]
                and len(symbols.get(key, ())) == 1
            ):
                link(
                    i, symbols[key], "call candidate" if role == "calls" else "mentions"
                )
            else:
                continue
            budget -= 1
    return sorted(edges)
