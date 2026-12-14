"""Controlled pairwise adaptation of the TinyBERT relevance head. Training split only."""

import json
import sys
import time
from contextlib import ExitStack
from pathlib import Path

import numpy as np
import torch
from cases import fixture
from download import SOURCES
from safetensors.torch import load_file, save_file
from torch.nn import functional as F

from splicairn.neural import Models
from splicairn.retrieve import render


def extract(model, data, split):
    features = []
    for project, details in SOURCES.items():
        if details[0] != split:
            continue
        with ExitStack() as stack:
            e, cases = fixture(data, project, model, stack)
            for kind, q, gold, answer in cases:
                hard = [r for r in e.search(q, 10, mode="hybrid") if r["id"] != gold][
                    :5
                ]
                rows = [e.evidence(gold)] + hard
                tokens = model.cross_tok(
                    [q] * len(rows),
                    [render(r) for r in rows],
                    padding=True,
                    truncation=True,
                    max_length=320,
                    return_tensors="pt",
                ).to(model.device)
                with torch.no_grad():
                    features.append(model.cross.bert(**tokens).pooler_output.detach())
    return features


def adapt(data, out):
    torch.manual_seed(4060)
    assert torch.cuda.is_available()
    m = Models("mini", "tiny", "cuda")
    out.mkdir(exist_ok=True, parents=True)
    head = m.cross.classifier
    train = extract(m, data, "dev")
    valid = extract(m, data, "validation")
    test = extract(m, data, "test")
    start = time.perf_counter()

    def measure(xs):
        with torch.no_grad():
            scores = [head(x).flatten() for x in xs]
            return {
                "mrr": float(
                    np.mean([1 / (1 + int((s[1:] >= s[0]).sum())) for s in scores])
                ),
                "top1": float(np.mean([int(s[0] > s[1:].max()) for s in scores])),
            }

    def loss(x):
        scores = head(x).flatten()
        return F.softplus(scores[1:] - scores[0]).mean()

    base = measure(test)
    log = []
    for epoch in range(13):
        path = out / f"epoch-{epoch}.safetensors"
        if path.exists():
            head.load_state_dict(load_file(path, device="cuda:0"))
        elif epoch:
            head.zero_grad()
            objective = torch.stack([loss(x) for x in train]).mean()
            objective.backward()
            with torch.no_grad():
                for p in head.parameters():
                    p.sub_(0.08 * p.grad)
        if not path.exists():
            save_file(head.state_dict(), path)
        log.append(
            {
                "epoch": epoch,
                "loss": float(torch.stack([loss(x) for x in train]).mean().detach()),
                "valid": measure(valid),
            }
        )
    selected = max(log[1:], key=lambda r: r["valid"]["mrr"])["epoch"]
    head.load_state_dict(
        load_file(out / f"epoch-{selected}.safetensors", device="cuda:0")
    )
    result = {
        "gpu": torch.cuda.get_device_name(),
        "train": len(train),
        "validation": len(valid),
        "test": len(test),
        "epochs": log,
        "selected": selected,
        "pretrained": base,
        "adapted": measure(test),
        "seconds": time.perf_counter() - start,
        "peak_mib": torch.cuda.max_memory_allocated() / 2**20,
    }
    (out / "adaptation.json").write_text(json.dumps(result, indent=2) + "\n")
    print(result)


if __name__ == "__main__":
    adapt(Path(sys.argv[1]), Path(sys.argv[2]))
