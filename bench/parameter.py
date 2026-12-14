"""Follow-up using a single restricted parameter action. See PARAMETER.md."""

import json
import random
import sys
import tempfile
import time
from pathlib import Path

import psutil
import torch
from editor import ARMS, FAMILIES, STRINGS, VALUES, execute
from transformers import AutoModelForCausalLM, AutoTokenizer

from splicairn import Engine
from splicairn.neural import SPEC, Models, directory, verified
from splicairn.portable import Encoder


def run(out, scoped=False):
    out.mkdir(parents=True, exist_ok=True)
    torch.manual_seed(171)
    folder = directory() / "qwen"
    if not all(verified(folder / f, h) for f, h in SPEC["qwen"]["files"].items()):
        raise ValueError("Verify qwen")
    tok = AutoTokenizer.from_pretrained(folder, local_files_only=True)
    lm = (
        AutoModelForCausalLM.from_pretrained(
            folder, local_files_only=True, use_safetensors=True, dtype=torch.float16
        )
        .eval()
        .cuda()
    )
    first = [tok.encode(str(v), add_special_tokens=False)[0] for v in VALUES]
    assert len(set(first)) == len(VALUES)
    model = Models(device="cuda")
    code = None if scoped else Encoder("code")
    prefix = "scoped" if scoped else "parameter"
    customers = ["Orchid", "Cedar", "Elm", "Willow", "Rose"]
    for i, (name, template, oracle) in enumerate(FAMILIES):
        dest = out / f"{prefix}-{i}.json"
        if dest.exists():
            continue
        rng = random.Random(171 + i)
        values = list(VALUES)
        rng.shuffle(values)
        rows = []
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "target.py"
            inputs = (
                ["", "q", "abc", "12345678", "xyz" * 8]
                if i in STRINGS
                else [*range(24), 47, 255, 1024]
            )
            initial = execute(path, name, template.format(k=4), inputs)
            producer = Engine(root, "producer", None)
            producer.index()
            producer.remember("instruction", "scope", "Keep the signature unchanged.")
            policies = {}
            for client, v in zip(customers, values, strict=True):
                topic = f"{name} {client}"
                old = producer.remember(
                    "decision", topic, "The retired parameter is 4."
                )
                policies[client] = f"{client} requires {name} parameter {v}."
                producer.remember(
                    "decision", topic, policies[client], correct=old["id"]
                )
            producer.checkpoint(
                "Revised customer contracts.", "Update the indicated parameter."
            )
            for client, v in zip(customers, values, strict=True):
                target = [oracle(x, v) for x in inputs]
                assert initial != target
                task = f"{name} {client}"
                query = f"Which parameter should {task} use?"
                arms = list(ARMS)
                rng.shuffle(arms)
                for arm in ["scoped"] if scoped else arms:
                    execute(path, name, template.format(k=4), inputs)
                    session = Engine(root, "editor", model)
                    model.profile = code if arm == "code" else None
                    start = time.perf_counter()
                    notes = ""
                    if arm == "scoped":
                        packet = session.context(query, 160, mode="lexical", scope=task)
                        notes = packet["text"]
                        assert "Keep the signature unchanged." in notes
                    elif arm != "none":
                        notes = session.context(
                            query, 160, mode="dense" if arm == "code" else arm
                        )["text"]
                    retrieve = time.perf_counter() - start
                    prompt = f"Repair {name} for {client}. The edit tool sets the parameter without changing the signature. Choose the current number from 2, 3, 5, 7, 11.\nNotes:\n{notes}\nWhat parameter does {client} require for {name}? Reply with the number only."
                    chat = tok.apply_chat_template(
                        [{"role": "user", "content": prompt}],
                        tokenize=False,
                        add_generation_prompt=True,
                    )
                    batch = tok(chat, return_tensors="pt").to("cuda")
                    with torch.inference_mode():
                        chosen = VALUES[int(lm(**batch).logits[0, -1, first].argmax())]
                    actual = execute(path, name, template.format(k=chosen), inputs)
                    elapsed = time.perf_counter() - start
                    rows.append(
                        {
                            "family": name,
                            "task": task,
                            "arm": arm,
                            "expected": v,
                            "chosen": chosen,
                            "delivered": policies[client] in notes,
                            "correct": actual == target,
                            "contract": chosen == v,
                            "regression": any(
                                a == c and b != c
                                for a, b, c in zip(initial, actual, target, strict=True)
                            ),
                            "passed": sum(
                                a == b for a, b in zip(actual, target, strict=True)
                            ),
                            "tests": len(inputs),
                            "context": model.tokens(notes),
                            "prompt_tokens": batch.input_ids.shape[1],
                            "tools": 2 + int(arm != "none"),
                            "seconds": elapsed,
                            "retrieve_s": retrieve,
                            "peak_mib": torch.cuda.max_memory_allocated() / 2**20,
                            "rss_mib": psutil.Process().memory_info().rss / 2**20,
                        }
                    )
        dest.with_suffix(".part").write_text(json.dumps(rows))
        dest.with_suffix(".part").replace(dest)
        print(name, len(rows), flush=True)
    rows = [
        r
        for i in range(len(FAMILIES))
        for r in json.loads((out / f"{prefix}-{i}.json").read_text())
    ]
    (out / f"{prefix}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))


if __name__ == "__main__":
    run(Path(sys.argv[1]), scoped="--scoped" in sys.argv[2:])
