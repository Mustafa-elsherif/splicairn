"""Install or remove Splicairn's Claude Code hooks: `splicairn autopilot claude-code`.

The hooks live in the project's own Claude Code settings. Existing hooks are
kept as they are; only entries that run `splicairn hook` are added or removed.
"""

import difflib
import json
import os
import sys
from pathlib import Path

from .connect import global_configs

MARK = "splicairn hook"
FILES = {False: ".claude/settings.local.json", True: ".claude/settings.json"}
TIMEOUTS = {
    "SessionStart": 10,
    "UserPromptSubmit": 5,
    "PreCompact": 30,
    "Stop": 30,
    "SessionEnd": 30,
}


def command(event, extra=()):
    python = Path(sys.executable).as_posix()
    return " ".join([f'"{python}"', "-P", "-m", "splicairn", "hook", event, *extra])


def wanted(per_prompt=False, threshold=None, budget=None):
    events = {
        "SessionStart": command(
            "SessionStart", ["--budget", str(budget)] if budget else []
        )
    }
    if per_prompt:
        extra = ["--threshold", f"{threshold:g}"] if threshold is not None else []
        events["UserPromptSubmit"] = command("UserPromptSubmit", extra)
    for event in ("PreCompact", "Stop", "SessionEnd"):
        events[event] = command(event)
    return events


def target(root, shared=False):
    out = (root / FILES[bool(shared)]).resolve()
    if any(out == g or out.is_relative_to(g) for g in global_configs()):
        raise ValueError("Refusing to write user-level Claude Code settings")
    if not out.is_relative_to(root):
        raise ValueError("Claude Code settings must stay inside the project root")
    return out


def ours(hook):
    return isinstance(hook, dict) and MARK in str(hook.get("command", ""))


def strip(settings):
    """Settings with every Splicairn hook removed and nothing else touched."""
    hooks = settings.get("hooks")
    if not isinstance(hooks, dict):
        return settings
    kept = {}
    for event, groups in hooks.items():
        if not isinstance(groups, list):
            kept[event] = groups
            continue
        left = []
        for group in groups:
            if isinstance(group, dict) and isinstance(group.get("hooks"), list):
                inner = [h for h in group["hooks"] if not ours(h)]
                if not inner and group["hooks"]:
                    continue
                group = {**group, "hooks": inner}
            left.append(group)
        if left or not groups:
            kept[event] = left
    out = {**settings, "hooks": kept}
    if not kept:
        out.pop("hooks")
    return out


def merged(settings, events):
    out = strip(settings)
    hooks = dict(out.get("hooks") or {})
    for event, line in events.items():
        group = {
            "hooks": [{"type": "command", "command": line, "timeout": TIMEOUTS[event]}]
        }
        groups = hooks.get(event)
        hooks[event] = [*(groups if isinstance(groups, list) else []), group]
    out["hooks"] = hooks
    return out


def plan(
    root=".", shared=False, remove=False, per_prompt=False, threshold=None, budget=None
):
    """The file, its current and new text and a unified diff. Writes nothing."""
    if threshold is not None and not 0 <= threshold <= 100:
        raise ValueError("Choose a threshold between 0 and 100")
    if budget is not None and not 200 <= budget <= 8000:
        raise ValueError("Choose a budget between 200 and 8000 tokens")
    root = Path(root).resolve(strict=True)
    out = target(root, shared)
    before = out.read_text("utf-8") if out.is_file() else ""
    settings = json.loads(before) if before.strip() else {}
    if not isinstance(settings, dict):
        raise ValueError(out.name + " must contain a JSON object")  # noqa: TRY004
    if remove:
        after_data = strip(settings)
    else:
        after_data = merged(settings, wanted(per_prompt, threshold, budget))
    after = (
        json.dumps(after_data, indent=2, ensure_ascii=False) + "\n"
        if after_data
        else ""
    )
    if remove and not after_data and not before:
        after = ""
    name = out.relative_to(root).as_posix()
    diff = "".join(
        difflib.unified_diff(
            before.splitlines(keepends=True),
            after.splitlines(keepends=True),
            "a/" + name,
            "b/" + name,
        )
    )
    changed = (before or "{}\n") != (after or "{}\n") and not (remove and not before)
    return {
        "root": root,
        "path": out,
        "before": before,
        "after": after,
        "diff": diff,
        "changed": changed,
    }


def write(result):
    out = result["path"]
    out.parent.mkdir(parents=True, exist_ok=True)
    temp = out.with_name(out.name + ".splicairn-tmp")
    with open(temp, "w", encoding="utf-8", newline="\n") as f:
        f.write(result["after"] or "{}\n")
    os.replace(temp, out)


def run(
    root=".",
    shared=False,
    remove=False,
    per_prompt=False,
    threshold=None,
    budget=None,
    yes=False,
    ask=input,
):
    """Show the change, confirm it and apply it. Returns a short report."""
    result = plan(root, shared, remove, per_prompt, threshold, budget)
    where = str(result["path"])
    if not result["changed"]:
        return {
            "path": where,
            "changed": False,
            "message": "Claude Code hooks are already up to date.",
        }
    print(result["diff"], end="" if result["diff"].endswith("\n") else "\n")
    if not yes:
        try:
            answer = ask(f"Write these changes to {where}? [y/N] ")
        except EOFError:
            answer = ""
        if answer.strip().casefold() not in {"y", "yes"}:
            return {"path": where, "changed": False, "message": "No changes written."}
    if not remove:
        from .store import Store

        Store(result["root"])
    write(result)
    if remove:
        return {"path": where, "changed": True, "message": "Splicairn hooks removed."}
    return {
        "path": where,
        "changed": True,
        "message": "Autopilot is on. New Claude Code sessions in this project start with its memory, "
        "and each session's checkpoint and suggested memories are recorded for review.",
    }
