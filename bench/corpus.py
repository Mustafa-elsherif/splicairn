"""Generate comment-to-symbol queries without executing any repository code."""

import ast
import hashlib
import json
import re
import sys
from pathlib import Path

import requests

HERE = Path(__file__).parent
MANIFEST = json.loads((HERE / "corpus.json").read_text())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def materialize(root, download=False):
    for name, project in MANIFEST.items():
        for path, checksum in project["files"].items():
            dest = root / name / path
            if not dest.exists() and download:
                url = f"https://raw.githubusercontent.com/{project['repo']}/{project['history'][0][0]}/{path}"
                r = requests.get(url, timeout=60)
                r.raise_for_status()
                if sha(r.content) != checksum:
                    raise ValueError(path)
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(r.content)
            if sha(dest.read_bytes()) != checksum:
                raise ValueError(f"Source digest mismatch for {name}/{path}")


def extract(path):
    text = path.read_text("utf-8")
    lines = text.splitlines()
    if path.suffix == ".py":
        for n in ast.walk(ast.parse(text)):
            if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            doc = ast.get_docstring(n)
            if not doc or len(n.body) < 2:
                continue
            start = n.body[0].end_lineno
            code = [lines[n.lineno - 1].strip()] + lines[
                start : min(n.end_lineno, start + 18)
            ]
            yield (
                n.name,
                n.lineno,
                doc,
                "\n".join(line.split("#", 1)[0] for line in code),
            )
    else:
        pattern = (
            r"((?://[^\n]*\n)+)func (?:\([^)]*\) )?(\w+)"
            if path.suffix == ".go"
            else r"(/\*\*[^*]*(?:\*(?!/)[^*]*)*\*/)\s*function (\w+)"
        )
        for m in re.finditer(pattern, text):
            start = text.count("\n", 0, m.start(2))
            code = []
            for line in lines[start : start + 19]:
                if line.strip().startswith(("//", "/*")):
                    continue
                code.append(line.split("//", 1)[0])
                if line.strip() == "}":
                    break
            yield (
                m[2],
                start + 1,
                re.sub(r"(?m)^\s*[/*]+\s?", "", m[1]),
                "\n".join(code),
            )


def records(root):
    # Global query and symbol de-duplication in chronological split order.
    previous = []
    names = set()
    bodies = set()
    for project, info in MANIFEST.items():
        examples = []
        for rel in info["files"]:
            path = root / project / rel
            for key, line, doc, body in extract(path):
                if len(key) < 3 or len(body.strip()) < 40 or key.casefold() in names:
                    continue
                q = re.split(r"\n\s*\n|\.\s|@param|:param|>>>", doc.strip())[0]
                q = " ".join(q.split()).strip(" ./")[:250]
                q = re.sub(re.escape(key), "this operation", q, flags=re.IGNORECASE)
                bag = set(re.findall("[a-z]{3,}", q.lower()))
                h = sha("".join(body.split()).encode())
                if len(bag) < 6 or h in bodies or q.casefold() in body.casefold():
                    continue
                if any(len(bag & b) / len(bag | b) > 0.65 for b in previous):
                    continue
                names.add(key.casefold())
                bodies.add(h)
                previous.append(bag)
                examples.append(
                    {"key": key, "line": line, "path": rel, "query": q, "body": body}
                )
        examples.sort(key=lambda e: sha(e["query"].encode()))
        yield project, info["split"], examples[:110]


def load(root):
    materialize(root)
    groups = list(records(root))
    labels = [
        {
            "project": p,
            "split": s,
            "path": x["path"],
            "line": x["line"],
            "digest": sha(json.dumps(x, sort_keys=True).encode()),
        }
        for p, s, rows in groups
        for x in rows
    ]
    manifest = HERE / "labels.json"
    if not manifest.exists() and __name__ == "__main__" and "--freeze" in sys.argv:
        manifest.write_text(json.dumps(labels, indent=1) + "\n")
    if labels != json.loads(manifest.read_text()):
        raise ValueError("Frozen label mismatch. Use Python 3.12 and pinned sources.")
    return groups


if __name__ == "__main__":
    root = Path(sys.argv[1])
    materialize(root, True)
    for p, s, rows in load(root):
        print(s, p, len(rows))
