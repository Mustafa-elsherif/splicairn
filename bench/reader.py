"""Frozen local generative reader. Score only exact answer containment in generated text."""

import json
import sys
import time
from contextlib import ExitStack
from pathlib import Path

import torch
from cases import fixture
from download import SOURCES
from evaluate import naive
from transformers import AutoModelForCausalLM, AutoTokenizer

from splicairn.neural import SPEC, Models, directory, verified


def evaluate(data, out, split):
    torch.manual_seed(4060)
    folder = directory() / "qwen"
    if not all(verified(folder / f, h) for f, h in SPEC["qwen"]["files"].items()):
        raise ValueError("Install qwen first")
    tokenizer = AutoTokenizer.from_pretrained(folder, local_files_only=True)
    lm = (
        AutoModelForCausalLM.from_pretrained(
            folder,
            local_files_only=True,
            use_safetensors=True,
            torch_dtype=torch.float16,
        )
        .eval()
        .cuda()
    )
    model = Models(device="cuda")
    out.mkdir(exist_ok=True, parents=True)
    rows = []
    for p, details in SOURCES.items():
        if details[0] != split:
            continue
        with ExitStack() as stack:
            e, cases = fixture(data, p, model, stack)
            for i, (kind, q, gold, answer) in enumerate(cases):
                if kind == "code":
                    continue
                packets = {
                    "none": "",
                    "history": "\n".join(
                        naive(e, e.history(), "truncate")["excerpts"].values()
                    ),
                    "lexical": e.context(q, 256, mode="lexical")["text"],
                    "full": e.context(q, 256)["text"],
                }
                for method, text in packets.items():
                    path = out / f"{p}-{i}-{method}.json"
                    if path.exists():
                        rows.append(json.loads(path.read_text()))
                        continue
                    prompt = tokenizer.apply_chat_template(
                        [
                            {
                                "role": "system",
                                "content": "Answer the project question in one short sentence using only the supplied evidence. Copy the relevant phrase exactly. Say unknown when the answer is missing.",
                            },
                            {
                                "role": "user",
                                "content": f"Evidence:\n{text}\nQuestion: {q}",
                            },
                        ],
                        tokenize=False,
                        add_generation_prompt=True,
                    )
                    inputs = tokenizer(prompt, return_tensors="pt").to("cuda")
                    start = time.perf_counter()
                    with torch.inference_mode():
                        output = lm.generate(
                            **inputs,
                            max_new_tokens=42,
                            do_sample=False,
                            pad_token_id=tokenizer.eos_token_id,
                        )
                    prediction = tokenizer.decode(
                        output[0, inputs.input_ids.shape[1] :], skip_special_tokens=True
                    )
                    row = {
                        "project": p,
                        "method": method,
                        "q": q,
                        "target": answer,
                        "prediction": prediction,
                        "match": int(answer.casefold() in prediction.casefold()),
                        "seconds": time.perf_counter() - start,
                    }
                    path.write_text(json.dumps(row))
                    rows.append(row)
        print(p, len(rows), flush=True)
    result = {
        k: sum(r["match"] for r in rows if r["method"] == k)
        / sum(r["method"] == k for r in rows)
        for k in packets
    }
    print(result)
    (out / "reader.json").write_text(
        json.dumps(
            {
                "gpu": torch.cuda.get_device_name(),
                "peak_mib": torch.cuda.max_memory_allocated() / 2**20,
                "accuracy": result,
                "rows": rows,
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    evaluate(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
