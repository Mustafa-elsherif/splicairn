"""Local constrained editing loop. Model actions index five trusted patches only."""

import json
import random
import sys
import tempfile
import time
from pathlib import Path
from types import FunctionType

import psutil
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from splicairn import Engine
from splicairn.neural import SPEC, Models, directory, verified
from splicairn.portable import Encoder

# name, implementation template, independent executable oracle
FAMILIES = [
    ("chunk_count", "(x + {k} - 1) // {k}", lambda x, k: -(-x // k)),
    ("truncate_label", "x[:{k}]", lambda x, k: x[:k]),
    ("quota_reached", "x >= {k}", lambda x, k: not x < k),
    ("retry_cap", "min(x, {k})", min),
    ("batch_offset", "x * {k}", lambda x, k: sum([x] * k)),
    ("round_down", "x - x % {k}", lambda x, k: x // k * k),
    ("shard_for", "x % {k}", lambda x, k: divmod(x, k)[1]),
    ("reserve_room", "max(0, x - {k})", lambda x, k: x - k if x >= k else 0),
    ("complete_pages", "x // {k}", lambda x, k: divmod(x, k)[0]),
    ("minimum_pool", "max(x, {k})", max),
    ("expiry_day", "x + {k}", lambda x, k: k + x),
    ("is_periodic", "x % {k} == 0", lambda x, k: x // k * k == x),
    ("scale_window", "x << {k}", lambda x, k: x * (2**k)),
    ("low_bits", "x & ((1 << {k}) - 1)", lambda x, k: x % (2**k)),
    ("keep_suffix", "x[-{k}:]", lambda x, k: x[max(0, len(x) - k) :]),
    ("trim_header", "x[{k}:]", lambda x, k: x[k:]),
    (
        "take_stride",
        "x[::{k}]",
        lambda x, k: "".join(c for j, c in enumerate(x) if j % k == 0),
    ),
    ("left_pad", "x.zfill({k})", lambda x, k: "0" * max(0, k - len(x)) + x),
    ("clip_history", "x[:-{k}]", lambda x, k: x[: max(0, len(x) - k)]),
    ("skip_initial", "x > {k}", lambda x, k: x >= k + 1),
]
STRINGS = {1, 14, 15, 16, 17, 18}
LETTERS = "ABCDE"
ARMS = ("none", "lexical", "dense", "code", "adaptive")
VALUES = (2, 3, 5, 7, 11)


def execute(path, name, expr, inputs):
    # All code comes from this module's constants. Never compile model text,
    # external task files or content read back from disk.
    source = f"def {name}(x):\n    return {expr}\n"
    path.write_text(source, encoding="utf8")
    scope = {"__builtins__": {"min": min, "max": max}}
    if not any(
        name == n and expr in {t.format(k=k) for k in (*VALUES, 4)}
        for n, t, _ in FAMILIES
    ):
        raise ValueError("Unsupported edit")
    function = FunctionType(compile(source, "patch.py", "exec").co_consts[0], scope)
    return [function(x) for x in inputs]


def run(out):
    out.mkdir(exist_ok=True, parents=True)
    torch.manual_seed(4060)
    path = directory() / "qwen"
    if not all(verified(path / f, h) for f, h in SPEC["qwen"]["files"].items()):
        raise ValueError("Verify qwen")
    tok = AutoTokenizer.from_pretrained(path, local_files_only=True)
    lm = (
        AutoModelForCausalLM.from_pretrained(
            path, local_files_only=True, use_safetensors=True, dtype=torch.float16
        )
        .eval()
        .cuda()
    )
    ids = [tok.encode(c, add_special_tokens=False) for c in LETTERS]
    assert all(len(i) == 1 for i in ids)
    model = Models(device="cuda")
    code = Encoder("code")

    def edit(prompt):
        text = tok.apply_chat_template(
            [{"role": "user", "content": prompt}],
            tokenize=False,
            add_generation_prompt=True,
        )
        inputs = tok(text, return_tensors="pt").to("cuda")
        with torch.inference_mode():
            logits = lm(**inputs).logits[0, -1, [x[0] for x in ids]]
            return int(logits.argmax()), inputs.input_ids.shape[1]

    for f, (name, template, oracle) in enumerate(FAMILIES):
        dest = out / f"{f}.json"
        if dest.exists():
            continue
        results = []
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "target.py"
            samples = (
                ["", "q", "abc", "12345678", "xyz" * 8]
                if f in STRINGS
                else list(range(24)) + [47, 255, 1024]
            )
            # The initial broken implementation uses a retired contract.
            initial = execute(path, name, template.format(k=4), samples)
            producer = Engine(root, "producer", None)
            producer.index()
            producer.remember(
                "instruction",
                "scope",
                "Keep the function name and signature unchanged.",
            )
            for j in range(5):
                key = f"{name} tenant{j}"
                old = producer.remember("decision", key, "The retired parameter is 4.")
                producer.remember(
                    "decision",
                    key,
                    f"For {key}, use parameter {VALUES[j]}.",
                    correct=old["id"],
                )
            producer.checkpoint(
                "Updated five contracts.",
                "Repair the parameter for the requested tenant.",
            )
            for j, k in enumerate(VALUES):
                gold = [oracle(x, k) for x in samples]
                assert initial != gold
                choices = list(VALUES)
                rng = random.Random(4060 + f * 5 + j)
                rng.shuffle(choices)
                task = f"{name} tenant{j}"
                question = f"Which parameter should {task} use?"
                patches = [template.format(k=v) for v in choices]
                menu = "\n".join(
                    f"{c}. return {p}" for c, p in zip(LETTERS, patches, strict=True)
                )
                arms = list(ARMS)
                rng.shuffle(arms)
                for arm in arms:
                    execute(path, name, template.format(k=4), samples)
                    session = Engine(root, "editor", model)
                    model.profile = code if arm == "code" else None
                    start = time.perf_counter()
                    evidence = ""
                    if arm != "none":
                        packet = session.context(
                            question, 160, mode="dense" if arm == "code" else arm
                        )
                        evidence = packet["text"]
                    elapsed = time.perf_counter() - start
                    base = f"Repair {task}. Use the current parameter from the notes. Preserve the signature.\nNotes: {evidence}\nBroken: def {name}(x): return {template.format(k=4)}\n{menu}\nReply with just one patch letter A, B, C, D or E."
                    feedback = ""
                    actions = []
                    tokens = 0
                    for _ in range(2):
                        action, size = edit(base + feedback)
                        actions.append(LETTERS[action])
                        tokens += size + 1
                        actual = execute(path, name, patches[action], samples)
                        smoke = len(samples) // 2
                        if actual[smoke] == gold[smoke]:
                            break
                        feedback = f"\nPatch {LETTERS[action]} failed the example for {samples[smoke]!r}. Expected {gold[smoke]!r} but got {actual[smoke]!r}. Try again. Answer one letter."
                    results.append(
                        {
                            "task": task,
                            "family": name,
                            "arm": arm,
                            "actions": actions,
                            "correct": actual == gold,
                            "first_correct": choices[LETTERS.index(actions[0])] == k,
                            "contract": choices[action] == k,
                            "regression": any(
                                a == g and b != g
                                for a, b, g in zip(initial, actual, gold, strict=True)
                            ),
                            "tests": len(gold),
                            "passed": sum(
                                a == g for a, g in zip(actual, gold, strict=True)
                            ),
                            "delivered": f"For {task}, use parameter {k}." in evidence,
                            "tokens": tokens,
                            "context": model.tokens(evidence),
                            "seconds": time.perf_counter() - start,
                            "retrieve_s": elapsed,
                            "tools": 2 * len(actions) + int(arm != "none"),
                            "same_retry": len(actions) == 2
                            and actions[0] == actions[1],
                            "peak_mib": torch.cuda.max_memory_allocated() / 2**20,
                            "rss_mib": psutil.Process().memory_info().rss / 2**20,
                        }
                    )
        dest.with_suffix(".part").write_text(json.dumps(results))
        dest.with_suffix(".part").replace(dest)
        print(name, len(results), flush=True)
    rows = [
        r
        for f in range(len(FAMILIES))
        for r in json.loads((out / f"{f}.json").read_text())
    ]
    (out / "editor.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))


if __name__ == "__main__":
    run(Path(sys.argv[1]))
