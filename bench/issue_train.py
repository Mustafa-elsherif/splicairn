"""Three-seed GPU rankers and evidence-existence calibration on SWE-bench histories."""

import json
import sys
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

SEEDS = (7, 41, 4060)


def samples(folder, split):
    xs, ys, ids, repos = [], [], [], []
    for p in sorted((folder / "features").glob("*.npz")):
        with np.load(p) as d:
            if str(d["split"]) != split:
                continue
            xs.append(d["x"])
            ys.append(d["y"])
            ids.extend(d["ids"].tolist())
            repos.extend([str(d["repo"])] * len(d["ids"]))
    return (
        torch.tensor(np.concatenate(xs), device="cuda"),
        torch.tensor(np.concatenate(ys), device="cuda"),
        ids,
        repos,
    )


def score(model, x):
    return model(x[:, :, 1:]).squeeze(-1).masked_fill(x[:, :, 0] < 0, -100)


def ranks(s, y):
    ordering = s.argsort(dim=1, descending=True, stable=True)
    match = y.gather(1, ordering) > 0
    return torch.where(match.any(1), match.long().argmax(1) + 1, 0)


def metrics(r):
    v = r[r > 0].float()
    return {
        "recall": (v <= 5).float().mean().item(),
        "mrr10": ((v <= 10) / v).mean().item(),
    }


def fit(out, objective, seed, train, dev):
    dest = out / f"{objective}-{seed}.pt"
    model = nn.Sequential(nn.Linear(8, 24), nn.Tanh(), nn.Linear(24, 1)).cuda()
    if not dest.exists():
        torch.manual_seed(seed)
        for layer in [model[0], model[2]]:
            layer.reset_parameters()
        opt = torch.optim.AdamW(model.parameters(), lr=0.012)
        train_x, train_y = train[:2]
        eligible = torch.where(
            (train_y.sum(1) > 0) & (train_y.sum(1) < (train_x[:, :, 0] > 0).sum(1))
        )[0]
        curve = []
        best = -1
        selected = 0
        for epoch in range(25):
            for batch in eligible[torch.randperm(len(eligible), device="cuda")].split(
                128
            ):
                x, y = train_x[batch], train_y[batch]
                s = score(model, x)
                if objective == "list":
                    loss = -(y * F.log_softmax(s, dim=1)).sum(1).div(y.sum(1)).mean()
                else:
                    # Hardest non-positive versus every labeled positive.
                    negative = s.masked_fill(y > 0, -100).max(1, keepdim=True).values
                    loss = (F.softplus(negative - s) * y).sum(1).div(y.sum(1)).mean()
                opt.zero_grad()
                loss.backward()
                opt.step()
            with torch.no_grad():
                result = metrics(ranks(score(model, dev[0]), dev[1]))
                curve.append(result)
                if result["mrr10"] > best:
                    selected, best = epoch, result["mrr10"]
                    state = {
                        k: v.detach().cpu().clone()
                        for k, v in model.state_dict().items()
                    }
                elif epoch - selected >= 4:
                    break
        torch.save(
            {"state": state, "curve": curve, "selected": selected},
            dest.with_suffix(".tmp"),
        )
        dest.with_suffix(".tmp").replace(dest)
    checkpoint = torch.load(dest, weights_only=True)
    model.load_state_dict(checkpoint["state"])
    model.eval()
    return model, {"selected": checkpoint["selected"], "curve": checkpoint["curve"]}


def signals(x):
    invalid = x[:, :, 0] < 0
    bm = x[:, :, 1].masked_fill(invalid, -100)
    dense = x[:, :, 2].masked_fill(invalid, -100)

    def order(s):
        return s.argsort(descending=True, stable=True).argsort() + 1

    rrf = (1 / (20 + order(bm)) + 1 / (20 + order(dense))).masked_fill(invalid, -100)
    fixed = 0.4 * bm + 0.6 * dense
    exact = x[:, :, 3].max(1, keepdim=True).values > 0.5
    return {
        "okapi": bm,
        "mini": dense,
        "rrf": rrf,
        "blend": fixed,
        "route": torch.where(exact, bm, dense),
    }


def reliability(x):
    m = x[:, :, 1:].amax(1)
    return torch.cat([m, (x[:, :, 0] > 0).float().mean(1, keepdim=True)], 1)


def classifier(train, dev, cal, out):
    x = reliability(train[0])
    labels = (train[1].sum(1) > 0).float()
    models = []
    curves = {}
    for seed in SEEDS:
        torch.manual_seed(seed)
        net = nn.Sequential(
            nn.Linear(x.shape[1], 12), nn.Tanh(), nn.Linear(12, 1)
        ).cuda()
        path = out / f"exists-{seed}.pt"
        if not path.exists():
            opt = torch.optim.AdamW(net.parameters(), lr=0.01)
            curve = []
            selected = 0
            for epoch in range(50):
                for batch in torch.randperm(len(labels), device="cuda").split(128):
                    loss = F.binary_cross_entropy_with_logits(
                        net(x[batch]).flatten(), labels[batch]
                    )
                    opt.zero_grad()
                    loss.backward()
                    opt.step()
                with torch.no_grad():
                    p = net(reliability(dev[0])).flatten().sigmoid()
                    err = ((p - (dev[1].sum(1) > 0).float()) ** 2).mean().item()
                    curve.append(err)
                    if err <= min(curve):
                        state = {
                            k: v.detach().cpu().clone()
                            for k, v in net.state_dict().items()
                        }
                        selected = epoch
                    if epoch - selected >= 5:
                        break
            torch.save(
                {"state": state, "curve": curve, "selected": selected},
                path.with_suffix(".tmp"),
            )
            path.with_suffix(".tmp").replace(path)
        ckpt = torch.load(path, weights_only=True)
        net.load_state_dict(ckpt["state"])
        models.append(net)
        curves[seed] = {"curve": ckpt["curve"], "selected": ckpt["selected"]}

    def predict(x):
        return (
            torch.stack([m(reliability(x)).flatten() for m in models]).mean(0).detach()
        )

    # Fit slope and intercept on calibration only.
    logits = predict(cal[0])
    truth = (cal[1].sum(1) > 0).float()
    linear = nn.Linear(1, 1).cuda()
    opt = torch.optim.LBFGS(linear.parameters(), max_iter=50)

    def objective():
        opt.zero_grad()
        loss = F.binary_cross_entropy_with_logits(
            linear(logits[:, None]).flatten(), truth
        )
        loss.backward()
        return loss.detach()

    opt.step(objective)
    return predict, linear, curves


def run(out):
    train, dev, cal = [samples(out, s) for s in ("train", "dev", "cal")]
    trained = {}
    curves = {}
    for objective in ("list", "pair"):
        for seed in SEEDS:
            name = f"{objective}_{seed}"
            trained[name], curves[name] = fit(out, objective, seed, train, dev)
            print(name, curves[name]["selected"], flush=True)
    predict, linear, curves["exists"] = classifier(train, dev, cal, out)
    curves["platt"] = [linear.weight.item(), linear.bias.item()]
    (out / "curves.json").write_text(json.dumps(curves, indent=2))
    with torch.inference_mode():
        for split in ("dev", "cal", "test"):
            dest = out / f"issues-{split}.jsonl"
            if dest.exists():
                continue
            x, y, ids, repos = samples(out, split)
            scores = signals(x)
            for name, m in trained.items():
                scores[name] = score(m, x)
            for method in ("list", "pair"):
                scores[method] = torch.stack(
                    [scores[f"{method}_{s}"] for s in SEEDS]
                ).mean(0)
            rank = {k: ranks(v, y).tolist() for k, v in scores.items()}
            logits = predict(x)
            probs = {
                "overlap": x[:, :, 3].amax(1).tolist(),
                "uncalibrated": logits.sigmoid().tolist(),
                "platt": linear(logits[:, None]).sigmoid().flatten().tolist(),
            }
            with dest.with_suffix(".part").open("w") as f:
                for i, ident in enumerate(ids):
                    row = {
                        "id": ident,
                        "repo": repos[i],
                        "ranks": {k: v[i] for k, v in rank.items()},
                        "scores": {k: v[i] for k, v in probs.items()},
                    }
                    print(json.dumps(row), file=f)
            dest.with_suffix(".part").replace(dest)
            print(split, len(ids), flush=True)
    print("peak_mib", torch.cuda.max_memory_allocated() / 2**20)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
