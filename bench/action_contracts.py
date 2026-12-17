"""Independent two-field repair controls. Run with verified local assets only."""

import json
import random
import sys
import tempfile
import time
from pathlib import Path
from types import FunctionType

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from splicairn import Engine
from splicairn.mapping import parameters, validate_action
from splicairn.neural import SPEC, Models, directory, verified
from splicairn.planner import plan_task
from splicairn.portable import Encoder

CASES = [
    ("indigo", 2, 5),
    ("lime", 4, 3),
    ("coral", 1, 6),
    ("slate", 5, 7),
    ("ivory", 3, 2),
    ("cobalt", 6, 4),
]
FIELDS = {"offset": (0, 9), "stride": (1, 9)}
RULE = "Preserve the function signature."
LENGTHS = (0, 1, 3, 7, 14, 29)
ARMS = ["none", "code", "planner", "reverse", "schema", "oracle", "split"]


def contract(name, a, b):
    return f"{name}; offset={a}; stride={b}"


def execute(path, params):
    a, b = params["offset"], params["stride"]
    if type(a) is not int or type(b) is not int or not (0 <= a <= 9 and 1 <= b <= 9):
        raise ValueError("Unsafe slice")
    source = f"def extract(items):\n    return items[{a}::{b}]\n"
    path.write_bytes(source.encode())
    if source.encode() != path.read_bytes():
        raise ValueError("Modified source")
    fn = FunctionType(
        compile(source, str(path), "exec").co_consts[0], {"__builtins__": {}}
    )
    return [fn(list(range(n))) for n in LENGTHS]


def main(out):
    out.mkdir(parents=True, exist_ok=True)
    torch.manual_seed(451)
    folder = directory() / "qwen"
    if not all(verified(folder / k, h) for k, h in SPEC["qwen"]["files"].items()):
        raise ValueError("Missing verified Qwen")
    model = Models(device="auto")
    code = Encoder("code")
    tok = AutoTokenizer.from_pretrained(folder, local_files_only=True)
    lm = (
        AutoModelForCausalLM.from_pretrained(
            folder,
            local_files_only=True,
            use_safetensors=True,
            dtype=torch.float16 if model.device == "cuda" else torch.float32,
        )
        .eval()
        .to(model.device)
    )
    digits = [tok.encode(str(i), add_special_tokens=False)[0] for i in range(10)]
    assert len(set(digits)) == 10
    print(model.device, flush=True)

    def choose(text, field):
        encoded = tok.apply_chat_template(
            [{"role": "user", "content": text}],
            tokenize=False,
            add_generation_prompt=True,
        )
        batch = tok(encoded, return_tensors="pt").to(model.device)
        with torch.inference_mode():
            start = FIELDS[field][0]
            prediction = start + int(lm(**batch).logits[0, -1, digits[start:]].argmax())
        return prediction

    for j, (name, a, b) in enumerate([*CASES, ("amber", 0, 0), ("bronze", 0, 0)]):
        dest = out / f"case-{j}.json"
        if dest.exists():
            continue
        valid = j < len(CASES)
        target = (
            [[i for i in range(n) if i >= a and (i - a) % b == 0] for n in LENGTHS]
            if valid
            else []
        )
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "extract.py"
            initial = execute(path, {"offset": 1, "stride": 1})
            e = Engine(folder, models=model)
            e.index()
            e.remember("instruction", "api", RULE)
            for key, x, y in CASES:
                e.remember("decision", key, contract(key, x, y))
            if name == "bronze":
                for x in [2, 4]:
                    e.remember("decision", name, contract(name, x, 5))
            query = name + " offset stride"
            arms = ARMS.copy()
            random.Random(451 + j).shuffle(arms)
            results = []
            for arm in arms:
                execute(path, {"offset": 1, "stride": 1})
                model.profile = code if arm == "code" else None
                start = time.perf_counter()
                if arm == "none":
                    notes = ""
                elif arm == "oracle":
                    notes = RULE + ("\n" + contract(name, a, b) if valid else "")
                elif arm == "code":
                    notes = e.context(query, 192, mode="dense")["text"]
                else:
                    packet = plan_task(e, query, budget=192)
                    notes = packet["text"]
                    if arm == "reverse":
                        notes = "\n".join(reversed(notes.splitlines()))
                # Check the literal evidence delivered to the consumer. Do not look up gold values.
                values = []
                for line in notes.splitlines():
                    body = line.partition("] ")[2] if line.startswith("[#") else line
                    if body.startswith(name + "; "):
                        values.append(
                            {
                                "kind": "decision",
                                "topic": name,
                                "body": body,
                                "status": "current",
                            }
                        )
                ref = parameters(values, name, FIELDS)
                if arm in {"schema", "split"}:
                    notes = (RULE + "\n" if RULE in notes else "") + json.dumps(
                        {"topic": name, "parameters": ref}, separators=(",", ":")
                    )
                retrieval = time.perf_counter() - start
                base = f"Extract the settings for {name}.\nEvidence:\n{notes}\n"
                if arm == "split":
                    proposal = {
                        k: choose(base + f"Return only the {k} digit for {name}.", k)
                        for k in FIELDS
                    }
                else:
                    prompt = (
                        base
                        + "Return two digits, offset then stride, separated by a comma."
                    )
                    x = choose(prompt, "offset")
                    # Continue the same response with a forced comma.
                    rendered = (
                        tok.apply_chat_template(
                            [{"role": "user", "content": prompt}],
                            tokenize=False,
                            add_generation_prompt=True,
                        )
                        + str(x)
                        + ","
                    )
                    batch = tok(rendered, return_tensors="pt").to(model.device)
                    with torch.inference_mode():
                        y = 1 + int(lm(**batch).logits[0, -1, digits[1:]].argmax())
                    proposal = {"offset": x, "stride": y}
                allowed = validate_action(proposal, ref)
                actual = execute(path, proposal)
                elapsed = time.perf_counter() - start
                checks = (
                    [u == v for u, v in zip(actual, target, strict=True)]
                    if valid
                    else []
                )
                regression = valid and any(
                    u == v and v != w
                    for u, v, w in zip(initial, target, actual, strict=True)
                )
                results.append(
                    {
                        "case": j,
                        "topic": name,
                        "supported": valid,
                        "arm": arm,
                        "proposal": proposal,
                        "reference": ref,
                        "evidence": bool(
                            ref and valid and ref == {"offset": a, "stride": b}
                        ),
                        "rule": RULE in notes,
                        "correct": valid and actual == target,
                        "passed": sum(checks),
                        "regression": regression,
                        "reference_correct": valid
                        and bool(ref)
                        and execute(path, ref) == target,
                        "abstain": not allowed,
                        "bytes": len(notes.encode()),
                        "tokens": model.tokens(notes),
                        "seconds": elapsed,
                        "retrieval": retrieval,
                    }
                )
            tmp = dest.with_suffix(".tmp")
            tmp.write_text(json.dumps(results, indent=2))
            tmp.replace(dest)
            print("saved", j, flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
