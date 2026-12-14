"""Post-release experiment on missed edits. Do not execute generated text."""

import json
import sys
import tempfile
import time
from pathlib import Path

import torch
from evaluate import naive
from transformers import AutoModelForCausalLM, AutoTokenizer

from splicairn import Engine
from splicairn.neural import SPEC, Models, directory, verified
from splicairn.workflow import resume

CASES = [
    ("upload", "MAX_CHUNK_BYTES", 8192, 3072),
    ("billing", "GRACE_PERIOD_DAYS", 5, 13),
    ("notifications", "MAX_RETRIES", 2, 7),
    ("images", "THUMBNAIL_WIDTH", 128, 224),
    ("worker", "BATCH_SIZE", 50, 36),
    ("purge", "RETENTION_DAYS", 7, 21),
    ("gateway", "TIMEOUT_SECONDS", 90, 45),
    ("render", "MAX_COLUMNS", 80, 116),
]


def packets(root, model, case):
    name, key, old, new = case
    file = root / (name + ".py")
    file.write_text(f"{key} = {old}\n")
    engine = Engine(root, "initial", model)
    engine.index()
    engine.remember("instruction", "safety", "Keep customer records private.")
    for i in range(10):
        engine.remember(
            "event",
            f"Review {i}",
            f"Build {i} completed the integration suite. Review the release notes.",
        )
    engine.checkpoint(
        "Documented the module.", "Verify configuration before publishing."
    )
    file.write_text(f"{key} = {new}\n")
    engine = Engine(root, "review", model)
    q = f"What is the current integer value of {key} in {file.name}?"
    yield q, "none", "", 0.0
    for method in ("direct", "resume", "truncate", "lead", "top5"):
        start = time.perf_counter()
        if method == "direct":
            text = engine.context(q, 256)["text"]
        elif method == "resume":
            text = resume(engine, q, 256)["context"]["text"]
        else:
            rows = (
                engine.search(q, 5, mode="hybrid")
                if method == "top5"
                else engine.history()
            )
            text = "\n".join(naive(engine, rows, method)["excerpts"].values())
        yield q, method, text, time.perf_counter() - start


def run(out):
    torch.manual_seed(4060)
    path = directory() / "qwen"
    if not all(verified(path / f, h) for f, h in SPEC["qwen"]["files"].items()):
        raise ValueError("Install verified qwen weights")
    tok = AutoTokenizer.from_pretrained(path, local_files_only=True)
    lm = (
        AutoModelForCausalLM.from_pretrained(
            path, local_files_only=True, use_safetensors=True, dtype=torch.float16
        )
        .eval()
        .cuda()
    )
    model = Models(device="cuda")
    out.mkdir(exist_ok=True, parents=True)
    data = []
    for case in CASES:
        record = out / f"{case[0]}.json"
        if not record.exists():
            block = []
            with tempfile.TemporaryDirectory() as tmp:
                for q, method, text, elapsed in packets(Path(tmp), model, case):
                    chat = tok.apply_chat_template(
                        [
                            {
                                "role": "system",
                                "content": "Use only the evidence. Reply with a single decimal integer. If the value is missing, say unknown.",
                            },
                            {
                                "role": "user",
                                "content": f"Evidence:\n{text}\nQuestion: {q}",
                            },
                        ],
                        tokenize=False,
                        add_generation_prompt=True,
                    )
                    encoded = tok(chat, return_tensors="pt").to("cuda")
                    with torch.inference_mode():
                        output = lm.generate(
                            **encoded,
                            max_new_tokens=10,
                            do_sample=False,
                            pad_token_id=tok.eos_token_id,
                        )
                    answer = tok.decode(
                        output[0, encoded.input_ids.shape[1] :],
                        skip_special_tokens=True,
                    ).strip()
                    block.append(
                        {
                            "question": q,
                            "method": method,
                            "packet": text,
                            "expected": case[3],
                            "answer": answer,
                            "exact": answer == str(case[3]),
                            "contains": f"{case[1]} = {case[3]}" in text,
                            "seconds": elapsed,
                        }
                    )
            record.with_suffix(".part").write_text(json.dumps(block))
            record.with_suffix(".part").replace(record)
        data.extend(json.loads(record.read_text()))
        print(case[0], len(data), flush=True)
    (out / "continuity.json").write_text(json.dumps(data, indent=2) + "\n")
    for method in dict.fromkeys(r["method"] for r in data):
        subset = [r for r in data if r["method"] == method]
        print(
            method, sum(r["contains"] for r in subset), sum(r["exact"] for r in subset)
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
