"""Frozen symbol ranking experiment. Cache numeric features, never downloaded source."""

import json
import sys
import time
from pathlib import Path

import numpy as np
import psutil
import torch
from corpus import load
from encoders import EXTRA, Encoder
from rank_bm25 import BM25Okapi
from torch import nn
from torch.nn import functional as F

from splicairn.neural import Models
from splicairn.retrieve import words

SEEDS = (7, 41, 4060)


def positions(x):
    return (-x).argsort(axis=1, kind="stable").argsort(axis=1) + 1


def features(groups, out):
    torch.set_num_threads(4)
    for key in ["mini", "bge", *EXTRA]:
        model = None
        for project, _, rows in groups:
            path = out / f"{project}-{key}.npz"
            if path.exists():
                continue
            q = [e["query"] for e in rows]
            if key == "bge":
                q = [
                    "Represent this sentence for searching relevant passages: " + x
                    for x in q
                ]
            d = [e["key"] + " " + e["path"] + "\n" + e["body"] for e in rows]
            if model is None:
                model = Encoder(key) if key in EXTRA else Models(key, device="cuda")
            if key in EXTRA:
                vectors, seconds = model.encode(q + d)
            else:
                start = time.perf_counter()
                vectors = model.run(q + d)
                seconds = time.perf_counter() - start
            xs, ys = np.split(vectors, 2)
            print(project, key, seconds, flush=True)
            np.savez(path, q=xs, d=ys, seconds=seconds)
        del model
    model = Models(device="cuda")
    for project, _, rows in groups:
        path = out / f"{project}-teacher.npy"
        if path.exists():
            continue
        z = np.load(out / f"{project}-mini.npz")
        cosine = z["q"] @ z["d"].T
        result = np.zeros_like(cosine)
        for i, r in enumerate(rows):
            idx = np.argsort(-cosine[i])[:12]
            result[i, idx] = model.run(
                [rows[j]["key"] + " " + rows[j]["body"] for j in idx], r["query"]
            )
        np.save(path, result)
        print(project, "teacher", flush=True)


def signals(project, rows, out):
    data = {}
    times = {}
    for key in ["mini", "bge", *EXTRA]:
        z = np.load(out / f"{project}-{key}.npz")
        q, d = z["q"], z["d"]
        data[key] = q @ d.T
        times[key] = float(z["seconds"])
        if key == "mini":

            def sparse(v):
                keep = np.partition(np.abs(v), -32, axis=1)[:, -32:-31]
                values = np.where(np.abs(v) >= keep, v, 0)
                return values / np.linalg.norm(values, axis=1, keepdims=True)

            data["sparse32"] = sparse(q) @ sparse(d).T
    docs = [
        [
            w
            for piece in (e["key"] + " " + e["path"] + " " + e["body"]).split()
            for w in sorted(words(piece))
        ]
        for e in rows
    ]
    for name, k, b in [("okapi", 1.5, 0.75), ("bm25_short", 0.8, 0.25)]:
        index = BM25Okapi(docs, k1=k, b=b)
        data[name] = np.stack(
            [index.get_scores(sorted(words(e["query"]))) for e in rows]
        )
    data["rrf"] = sum(1 / (20 + positions(data[k])) for k in ("mini", "okapi"))
    teacher = np.load(out / f"{project}-teacher.npy")
    data["cross"] = data["mini"] + 0.13 * np.tanh(teacher / 5)
    data["blend"] = data["mini"] + 0.5 * data["bge"] + 0.3 * data["code"]
    return data, times


def inputs(p, rows, out):
    signals_by_name, _ = signals(p, rows, out)
    z = np.load(out / f"{p}-mini.npz")

    def tensor(x):
        return torch.as_tensor(x, dtype=torch.float32, device="cuda")

    f = np.stack(
        [
            signals_by_name[k]
            for k in ("mini", "bge", "code", "multi", "sparse32", "cross")
        ]
        + [1 / (1 + positions(signals_by_name["okapi"]))],
        -1,
    )
    return (
        tensor(z["q"]),
        tensor(z["d"]),
        tensor(f),
        tensor(np.load(out / f"{p}-teacher.npy")),
    )


class Adapter(nn.Module):
    def __init__(self, mode):
        super().__init__()
        self.mode = mode
        if mode == "fusion":
            self.layer = nn.Linear(7, 1, bias=False)
            with torch.no_grad():
                self.layer.weight.copy_(torch.tensor([[1.0, 0.5, 0.3, 0, 0, 0, 0]]))
        else:
            self.layer = nn.Sequential(
                nn.Linear(384, 32, bias=False), nn.Linear(32, 384, bias=False)
            )
            nn.init.zeros_(self.layer[1].weight)

    def forward(self, q, d, f):
        if self.mode == "fusion":
            return self.layer(f).squeeze(-1)
        return F.normalize(q + self.layer(q)) @ d.T


def fit(groups, out, seed, mode):
    torch.manual_seed(seed)
    model = Adapter(mode).cuda()
    opt = torch.optim.AdamW(model.parameters(), lr=0.02 if mode == "fusion" else 0.002)
    samples = [(s, inputs(p, r, out)) for p, s, r in groups if s in ("train", "dev")]
    log = []
    best = -1.0
    checkpoint = out / f"{mode}-{seed}.pt"
    for epoch in range(26):
        ranks = []
        with torch.no_grad():
            for split, (q, d, f, _) in samples:
                if split == "dev":
                    ranks.extend(
                        positions(model(q, d, f).cpu().numpy()).diagonal().tolist()
                    )
        mrr = np.mean([1 / r if r <= 10 else 0.0 for r in ranks])
        log.append(
            {"epoch": epoch, "mrr": mrr, "recall": float(np.mean(np.array(ranks) <= 5))}
        )
        if mrr > best:
            best = mrr
            chosen = epoch
            torch.save(model.state_dict(), checkpoint)
        if epoch - chosen >= 5 or epoch == 25:
            break
        for split, (q, d, f, teacher) in samples:
            if split != "train":
                continue
            # Positive and twelve hard negatives from the frozen MiniLM ranking.
            idx = torch.arange(len(q), device="cuda")
            candidates = f[:, :, 0].clone()
            candidates[idx, idx] = -10
            subset = torch.cat([idx[:, None], candidates.topk(12, dim=1).indices], 1)
            for batch in torch.randperm(len(q), device="cuda").split(32):
                opt.zero_grad()
                logits = model(q[batch], d, f[batch]).gather(1, subset[batch]) / 0.06
                labels = torch.zeros(len(batch), device="cuda", dtype=torch.long)
                loss = F.cross_entropy(logits, labels)
                if mode == "distill":
                    soft = F.softmax(teacher[batch].gather(1, subset[batch]) / 3, dim=1)
                    loss = 0.8 * loss + 0.2 * F.cross_entropy(logits, soft)
                loss.backward()
                opt.step()
    return {
        "mode": mode,
        "seed": seed,
        "selected": chosen,
        "parameters": sum(p.numel() for p in model.parameters()),
        "curve": log,
    }


def report(groups, out, stage):
    results = {}
    timings = {}
    models = {}
    for mode in ("fusion", "contrast", "distill"):
        for seed in SEEDS:
            m = Adapter(mode).cuda()
            m.load_state_dict(torch.load(out / f"{mode}-{seed}.pt", weights_only=True))
            models[f"{mode}_{seed}"] = m.eval()
    for p, s, rows in groups:
        scores, timings[p] = signals(p, rows, out)
        with torch.no_grad():
            args = inputs(p, rows, out)[:3]
            for key, m in models.items():
                scores[key] = m(*args).cpu().numpy()
        results[p] = {
            "split": s,
            "ranks": {k: positions(v).diagonal().tolist() for k, v in scores.items()},
            "peak": scores["mini"].max(1).tolist(),
        }
    record = {
        "results": results,
        "seconds": timings,
        "peak_mib": torch.cuda.max_memory_allocated() / 2**20,
        "rss_mib": psutil.Process().memory_info().rss / 2**20,
    }
    (out / f"{stage}.json").write_text(json.dumps(record, indent=1) + "\n")


if __name__ == "__main__":
    root, out, stage = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    out.mkdir(exist_ok=True, parents=True)
    if stage not in ("fit", "final"):
        raise SystemExit("Choose fit or final")
    groups = [g for g in load(root) if (g[1] == "test") == (stage == "final")]
    features(groups, out)
    if stage == "fit":
        results = [
            fit(groups, out, seed, mode)
            for mode in ("fusion", "contrast", "distill")
            for seed in SEEDS
        ]
        (out / "training.json").write_text(json.dumps(results, indent=1) + "\n")
    report(groups, out, stage)
