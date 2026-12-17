"""New paired edits. Generate two numbers freely, never execute model text."""

import json
import random
import re
import sys
import tempfile
import time
from pathlib import Path
from types import FunctionType

import psutil
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from splicairn import Engine
from splicairn.continuity import HANDOFF, append, latest, ranking_preview
from splicairn.neural import SPEC, Models, directory, verified
from splicairn.planner import plan_task
from splicairn.portable import Encoder

CASES = [
    ("freight", "cargo transport", 3, 17),
    ("lodging", "hotel stay", 8, 21),
    ("printing", "paper copies", 4, 13),
]
ARMS = [
    "none",
    "lexical",
    "dense",
    "code",
    "hybrid",
    "focus",
    "planner",
    "explicit",
    "active",
    "reverse",
]
RULE = "Keep the signature unchanged."
INPUTS = (0, 1, 2, 7, 18, 50)


def edit(path, rate, fee):
    assert type(rate) is type(fee) is int and 0 <= rate < 100 and 0 <= fee < 100

    source = f"def cost(n):\n    return {rate} * n + {fee}\n"
    path.write_bytes(source.encode("ascii"))
    if path.read_bytes() != source.encode():
        raise ValueError("Source changed")
    # Only the fixed template and two validated ints in this private temporary directory.
    cost = FunctionType(
        compile(source, str(path), "exec").co_consts[0], {"__builtins__": {}}
    )
    return [cost(n) for n in INPUTS]


def run(out, grammar=False):
    cases = (
        [
            ("tolls", "road charge", 6, 3),
            ("tailoring", "clothing alteration", 2, 9),
            ("catering", "meal service", 7, 4),
        ]
        if grammar
        else CASES
    )
    out.mkdir(parents=True, exist_ok=True)
    torch.manual_seed(408)
    folder = directory() / "qwen"
    if not all(verified(folder / f, h) for f, h in SPEC["qwen"]["files"].items()):
        raise ValueError("Cached Qwen required")
    tok = AutoTokenizer.from_pretrained(folder, local_files_only=True)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = Models(device=device)
    code = Encoder("code")
    lm = (
        AutoModelForCausalLM.from_pretrained(
            folder,
            local_files_only=True,
            use_safetensors=True,
            dtype=torch.float16 if device == "cuda" else torch.float32,
        )
        .eval()
        .to(device)
    )
    print(device, SPEC["qwen"]["revision"], flush=True)
    for number in range(6):
        dest = out / f"pair-{number}.json"
        if dest.exists():
            continue
        topic, alias, rate, fee = cases[number % 3]
        query = (alias if number >= 3 else topic) + " rate fee"
        gold = [sum([rate] * n) + fee for n in INPUTS]
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            path = root / "cost.py"
            initial = edit(path, 1, fee + rate - 1)
            # One previously correct input detects regressions.
            e = Engine(root, "producer", model)
            e.index(active=True)
            e.remember("instruction", "scope", RULE)
            facts = {}
            ids = {}
            for name, _, r, f in cases:
                facts[name] = f"{name} rate {r} fee {f}."
                ids[name] = e.remember("decision", name, facts[name])["id"]
            handoff = dict.fromkeys(HANDOFF, "none")
            handoff.update(objective=query, decisions=topic, next="Update cost.py")
            append(e, "handoff", handoff)
            e = Engine(root, "editor", model)
            vectors = model.run([query] + list(facts))
            semantic = list(facts)[int((vectors[1:] @ vectors[0]).argmax())]
            arms = ARMS + ["semantic"] if grammar else ARMS.copy()
            random.Random(408 + number).shuffle(arms)
            results = []
            for arm in arms:
                edit(path, 1, fee + rate - 1)
                model.profile = code if arm == "code" else None
                start = time.perf_counter()
                notes = ""
                route = None
                if arm in {"planner", "explicit", "active", "semantic"}:
                    scope = (
                        semantic
                        if arm == "semantic"
                        else topic
                        if arm == "explicit"
                        else latest(e)["handoff"]["decisions"]
                        if arm == "active"
                        else ""
                    )
                    packet = plan_task(e, query, budget=192, scope=scope)
                    notes = packet["text"]
                    route = packet["topic"]
                elif arm != "none":
                    mode = {"code": "dense", "reverse": "lexical"}.get(arm, arm)
                    notes = e.context(query, 192, mode=mode)["text"]
                    if arm == "reverse":
                        notes = "\n".join(reversed(notes.splitlines()))
                retrieved = time.perf_counter() - start
                prompt = f"Repair cost(n) = rate * n + fee. Task: {query}.\nEvidence:\n{notes}\nReturn two integers, rate then fee, separated by a comma. No explanation."
                chat = tok.apply_chat_template(
                    [{"role": "user", "content": prompt}],
                    tokenize=False,
                    add_generation_prompt=True,
                )
                batch = tok(chat, return_tensors="pt").to(device)
                constraints = {}
                if grammar:
                    digits = [
                        tok.encode(str(i), add_special_tokens=False)[0]
                        for i in range(10)
                    ]
                    comma = tok.encode(",", add_special_tokens=False)
                    assert len(set(digits)) == 10 and len(comma) == 1

                    def restrict(
                        _,
                        tokens,
                        digits=digits,
                        comma=comma,
                        start=batch.input_ids.shape[1],
                    ):
                        return comma if len(tokens) == start + 1 else digits

                    constraints["prefix_allowed_tokens_fn"] = restrict
                with torch.inference_mode():
                    output = lm.generate(
                        **batch,
                        do_sample=False,
                        max_new_tokens=3 if grammar else 12,
                        **constraints,
                        pad_token_id=tok.eos_token_id,
                    )
                reply = tok.decode(
                    output[0, batch.input_ids.shape[1] :], skip_special_tokens=True
                ).strip()
                match = re.fullmatch(r"([0-9]{1,2})\s*,\s*([0-9]{1,2})", reply)
                actual = edit(path, int(match[1]), int(match[2])) if match else initial
                results.append(
                    {
                        "arm": arm,
                        "query": query,
                        "topic": topic,
                        "route": route,
                        "semantic_top": semantic,
                        "reply": reply,
                        "edited": bool(match),
                        "correct": actual == gold,
                        "passed": sum(
                            a == b for a, b in zip(actual, gold, strict=True)
                        ),
                        "regression": any(
                            a == b != c
                            for a, b, c in zip(initial, gold, actual, strict=True)
                        ),
                        "rule": RULE in notes,
                        "evidence": facts[topic] in notes,
                        "distractors": sum(
                            v in notes for k, v in facts.items() if k != topic
                        ),
                        "context": model.tokens(notes),
                        "bytes": len(notes.encode()),
                        "prompt": batch.input_ids.shape[1],
                        "operations": 1
                        + int(arm != "none")
                        + int(arm == "active")
                        + int(bool(match))
                        + 1,
                        "seconds": time.perf_counter() - start,
                        "retrieval": retrieved,
                        "rss": psutil.Process().memory_info().rss,
                        "cuda_peak": torch.cuda.max_memory_allocated()
                        if device == "cuda"
                        else 0,
                    }
                )
            # Synthetic utility test after all edits, independent of model prompts.
            baseline = list(ids.values())
            append(
                e,
                "outcome",
                {
                    "task": topic + " contract",
                    "outcome": "success",
                    "selected": baseline,
                    "used": [ids[topic]],
                    "incorrect": [],
                    "unnecessary": [],
                    "missing": "none",
                    "tests": "synthetic",
                    "conflicts": "none",
                    "corrections": "none",
                },
            )
            feedback = ranking_preview(e, query, baseline)
            result = {
                "rows": results,
                "baseline": baseline[0] == ids[topic],
                "preview": feedback[0] == ids[topic],
            }
            temp = dest.with_suffix(".tmp")
            temp.write_text(json.dumps(result, indent=2))
            temp.replace(dest)
            print("saved", number, flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), "--grammar" in sys.argv)
