"""Precision and recall of repository capture on a labelled fixture.

Usage: python bench/capture_eval.py FIXTURE.jsonl REPORT.md [--lexical]

Each fixture line is one source unit: a commit (sha, date, subject, body) or a
file (path, text), its source (git, adr, agent or todo), the normalised
sentences a reviewer would want proposed ("positives") and its split (dev or
test). The script runs the same rules and judge as refresh. Margins for the
MiniLM judge are chosen on the dev split only; the test split is scored once
with the chosen margins. The fixture itself is not part of the repository.
"""

import json
import math
import re
import sys
import time
from pathlib import Path

from splicairn import capture, inbox

SOURCES = {
    "git": capture.GIT,
    "adr": capture.ADR,
    "agent": capture.AGENT,
    "todo": capture.TODO,
}
CANDIDATES = [round(-1.00 + 0.01 * step, 2) for step in range(131)]
BETA = 0.5


def norm(text):
    return " ".join(re.findall(r"\w+", str(text).casefold()))


def contains(outer, inner):
    return bool(inner) and f" {inner} " in f" {outer} "


def matches(body, positive):
    return contains(body, positive) or contains(positive, body)


def raw_items(unit):
    source = unit["source"]
    try:
        if source == "git":
            return capture.commit_items(
                unit["sha"], unit["date"], unit["subject"], unit["body"]
            )
        if source == "adr":
            if not capture.is_record(unit["path"]):
                return []
            return capture.record_items(unit["path"], unit["text"])
        if source == "agent":
            return capture.agent_items(unit["path"], unit["text"])
        return capture.todo_items(unit["path"], unit["text"])
    except (OSError, ValueError, UnicodeDecodeError):
        return []


def items(unit):
    """Proposals for one unit after validation and exact deduplication."""
    found, seen = [], set()
    for raw in raw_items(unit):
        try:
            kind, topic, body, _quote, _reference = inbox._item(raw)
        except (ValueError, TypeError, AttributeError):
            continue
        key = norm(body)
        if key and key not in seen:
            seen.add(key)
            found.append({"kind": kind, "topic": topic, "body": body, "key": key})
    return found


def score_units(units, model):
    """Attach the judge score to every git and agent item."""
    for origin in (capture.GIT, capture.AGENT):
        batch = [i for u in units if u["origin"] == origin for i in u["items"]]
        if model is None or not batch:
            continue
        for item, value in zip(
            batch, capture.scores(model, origin, batch), strict=True
        ):
            item["score"] = value


def kept(item, margins):
    margin = margins.get(item["origin"])
    if margin is None or "score" not in item:
        return True
    return item["score"] >= margin


def tally(units, margins):
    proposed = correct = total = found = 0
    for unit in units:
        chosen = [i for i in unit["items"] if kept(i, margins)]
        proposed += len(chosen)
        correct += sum(
            any(matches(i["key"], p) for p in unit["positives"]) for i in chosen
        )
        total += len(unit["positives"])
        found += sum(
            any(matches(i["key"], p) for i in chosen) for p in unit["positives"]
        )
    return {"proposed": proposed, "correct": correct, "total": total, "found": found}


def precision(t):
    return t["correct"] / t["proposed"] if t["proposed"] else 0.0


def recall(t):
    return t["found"] / t["total"] if t["total"] else 0.0


def f_beta(t, beta=BETA):
    p, r = precision(t), recall(t)
    if not p and not r:
        return 0.0
    return (1 + beta**2) * p * r / (beta**2 * p + r)


def wilson(hits, n, z=1.96):
    if not n:
        return (0.0, 0.0)
    phat = hits / n
    centre = phat + z * z / (2 * n)
    spread = z * math.sqrt(phat * (1 - phat) / n + z * z / (4 * n * n))
    low = (centre - spread) / (1 + z * z / n)
    high = (centre + spread) / (1 + z * z / n)
    return (low, high)


def choose(dev, origin):
    """Margin with the best F0.5 on dev; ties keep the lower margin."""
    subset = [u for u in dev if u["origin"] == origin]
    best = None
    rows = []
    for margin in CANDIDATES:
        t = tally(subset, {origin: margin})
        value = f_beta(t)
        rows.append((margin, t, value))
        if best is None or value > best[2] + 1e-12:
            best = (margin, t, value)
    return best, rows


def load(path):
    units = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        unit = json.loads(line)
        unit["origin"] = SOURCES[unit["source"]]
        unit["positives"] = [norm(p) for p in unit["positives"]]
        unit["items"] = items(unit)
        for item in unit["items"]:
            item["origin"] = unit["origin"]
        units.append(unit)
    return units


def cell(t):
    low, high = wilson(t["correct"], t["proposed"])
    return (
        f"{t['correct']}/{t['proposed']} = {precision(t):.2f} "
        f"[{low:.2f}, {high:.2f}] | {t['found']}/{t['total']} = {recall(t):.2f}"
    )


def table(units, margins, title):
    lines = [
        f"### {title}",
        "",
        (
            "| Source | Units | Rules only: precision [95% CI] / recall"
            " | Rules + judge: precision [95% CI] / recall |"
        ),
        "|---|---|---|---|",
    ]
    for source, origin in [*SOURCES.items(), ("all", None)]:
        subset = [u for u in units if origin is None or u["origin"] == origin]
        synthetic = sum(bool(u.get("synthetic")) for u in subset)
        lines.append(
            f"| {source} | {len(subset)} ({synthetic} synthetic) "
            f"| {cell(tally(subset, {}))} | {cell(tally(subset, margins))} |"
        )
    return lines


def main(argv):
    if len(argv) < 2:
        raise SystemExit(__doc__)
    fixture, report = argv[0], Path(argv[1])
    started = time.time()
    units = load(fixture)
    model = None
    if "--lexical" not in argv:
        from splicairn import neural

        model = neural.load()
    score_units(units, model)
    dev = [u for u in units if u["split"] == "dev"]
    test = [u for u in units if u["split"] == "test"]
    margins, sweeps = {}, {}
    if model is not None:
        for origin in (capture.GIT, capture.AGENT):
            best, rows = choose(dev, origin)
            margins[origin] = best[0]
            sweeps[origin] = rows
    lines = [
        "# Repository capture evaluation",
        "",
        f"Fixture units: {len(units)} (dev {len(dev)}, test {len(test)}).",
        f"Encoder: {getattr(model, 'cache_key', None) or 'none (rules only)'}.",
        f"Margins chosen on dev (F{BETA} objective): "
        + (", ".join(f"{o} {m:+.2f}" for o, m in margins.items()) or "none"),
        "",
        (
            "Cells: correct/proposed = precision [Wilson 95% interval]"
            " | positives found/total = recall."
        ),
        "",
        *table(dev, margins, "Dev split (used for the margin choice)"),
        "",
        *table(test, margins, "Test split (scored once with the dev margins)"),
        "",
        "### Dev sweep",
        "",
    ]
    for origin, rows in sweeps.items():
        lines.append(f"{origin}:")
        lines.append("")
        lines.append("| Margin | Proposed | Precision | Recall | F0.5 |")
        lines.append("|---|---|---|---|---|")
        for margin, t, value in rows:
            lines.append(
                f"| {margin:+.2f} | {t['proposed']} | {precision(t):.3f} "
                f"| {recall(t):.3f} | {value:.3f} |"
            )
        lines.append("")
    if model is not None:
        lines += ["### Dev judge scores", "", "| Source | Score | Correct | Body |"]
        lines.append("|---|---|---|---|")
        for unit in dev:
            for item in unit["items"]:
                if "score" not in item:
                    continue
                good = any(matches(item["key"], p) for p in unit["positives"])
                body = item["body"][:90].replace("|", "/")
                lines.append(
                    f"| {unit['source']} | {item['score']:+.3f} | {good} | {body} |"
                )
        lines.append("")
    lines.append(f"Run time: {time.time() - started:.1f} s.")
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    summary = {
        "margins": margins,
        "test_rules": tally(test, {}),
        "test_judged": tally(test, margins),
    }
    print(json.dumps(summary))


if __name__ == "__main__":
    main(sys.argv[1:])
