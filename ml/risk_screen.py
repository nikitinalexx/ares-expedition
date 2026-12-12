"""The risk screen Review 40 signed: does the ACTION's own spread change which candidate the search would pick?

Why the state-level test was refused: within one decision the round and the deck are common to every candidate, so a
state-level sigma cancels; only the afterstate's sigma can move a ranking. The pack stores no candidate afterstates, so
`SelfPlayMain --mode dumpcandidates` dumps them, and this script trains mu + log-sigma offline and asks:
  * the within-decision spread of sigma (max/min over the candidates): ~1.0 means no action dependence -> close;
  * the disagreement share: argmax mu vs argmax (mu / sigma) (the P(win) ranking, monotone in mu/sigma);
  * rule: disagreement < 5 % closes, >= 10 % licenses, in between needs the decision-level judge.

    py -3 ml/risk_screen.py --pack C:/ares/pack/champ1282sp --dump C:/ares/tmp/candidates.bin
"""
import argparse
import json
import struct

import numpy as np
import torch
from torch import nn


def load_pack(pack, names, types, limit, seed):
    manifest = json.load(open(pack + "/manifest.json", encoding="utf-8"))
    rng = np.random.default_rng(seed)
    xs, ys = [], []
    for decision in types:
        info = manifest["types"].get(decision)
        path = pack + "/" + decision + ".obs.f16"
        if not info or not info.get("rows"):
            continue
        obs = np.memmap(path, dtype=np.float16, mode="r").reshape(int(info["rows"]), len(names))
        with np.load(pack + "/" + decision + ".lab.npz") as labels:
            margin = labels["margin"].astype(np.float32)
        take = np.arange(info["rows"]) if (not limit or info["rows"] <= limit) else \
            rng.choice(info["rows"], limit, replace=False)
        xs.append(np.asarray(obs[take], dtype=np.float32))
        ys.append(np.clip(margin[take] / 20.0, -3, 3))
        del obs
    return np.concatenate(xs), np.concatenate(ys)


def read_dump(path, width):
    with open(path, "rb") as handle:
        magic, limit = struct.unpack(">ii", handle.read(8))
        if magic != 0x5249534B:
            raise SystemExit("not a candidate dump")
        decisions = []
        while True:
            head = handle.read(8)
            if len(head) < 8:
                break
            kind, index = struct.unpack("<ii", head)
            count = struct.unpack(">i", handle.read(4))[0]
            candidates = []
            for _ in range(count):
                card = struct.unpack(">i", handle.read(4))[0]
                obs = np.frombuffer(handle.read(4 * width), dtype=">f4").astype(np.float32).copy()
                candidates.append((card, obs))
            decisions.append((kind, index, candidates))
            if len(decisions) >= limit:
                break
    return decisions


class TwoHead(nn.Module):
    def __init__(self, features):
        super().__init__()
        self.trunk = nn.Sequential(nn.Linear(features, 512), nn.ReLU(), nn.Linear(512, 256), nn.ReLU())
        self.mu = nn.Linear(256, 1)
        self.log_sigma = nn.Linear(256, 1)

    def forward(self, value):
        hidden = self.trunk(value)
        return self.mu(hidden).squeeze(-1), self.log_sigma(hidden).squeeze(-1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--dump", required=True)
    parser.add_argument("--names", default="D:/ares/tmp/names_2026-12a.json")
    parser.add_argument("--types", default="BUILD_CARD,PICK_PHASE,DRAFT_CARDS")
    parser.add_argument("--rows", type=int, default=60000)
    parser.add_argument("--epochs", type=int, default=6)
    parser.add_argument("--seed", type=int, default=11)
    args = parser.parse_args()

    names = json.load(open(args.names, encoding="utf-8"))
    keep = [i for i, name in enumerate(names) if not name.startswith("cards:in_my_hand_")]
    x, y = load_pack(args.pack, names, [t.strip() for t in args.types.split(",") if t.strip()], args.rows, args.seed)
    x = x[:, keep]
    print("train rows", len(x), "features", x.shape[1])
    mean = x.mean(axis=0)
    std = x.std(axis=0)
    std[std < 1e-6] = 1.0
    xt = torch.as_tensor((x - mean) / std, dtype=torch.float32)
    target = torch.as_tensor(y, dtype=torch.float32)

    model = TwoHead(x.shape[1])
    optimiser = torch.optim.Adam(model.parameters(), lr=1e-3, weight_decay=1e-3)
    for epoch in range(args.epochs):
        model.train()
        perm = torch.randperm(len(xt))
        total = 0.0
        for start in range(0, len(perm), 4096):
            index = perm[start:start + 4096]
            optimiser.zero_grad()
            mu, log_sigma = model(xt[index])
            sigma = torch.exp(torch.clamp(log_sigma, -4.0, 1.5))
            loss = (0.5 * ((target[index] - mu) / sigma) ** 2 + log_sigma).mean()
            loss.backward()
            optimiser.step()
            total += float(loss) * len(index)
        print("epoch", epoch + 1, "nll", round(total / len(xt), 4))

    model.eval()
    decisions = read_dump(args.dump, len(names))
    spreads, disagree, total = [], 0, 0
    gaps, ratio = [], []
    for _kind, _index, candidates in decisions:
        if len(candidates) < 2:
            continue
        rows = np.stack([obs[keep] for _card, obs in candidates])
        with torch.no_grad():
            mu, log_sigma = model(torch.as_tensor((rows - mean) / std, dtype=torch.float32))
        mu = mu.numpy().astype(np.float64)
        sigma = np.exp(np.clip(log_sigma.numpy().astype(np.float64), -4.0, 1.5))
        if not np.isfinite(mu).all() or not np.isfinite(sigma).all():
            continue
        total += 1
        spreads.append(float(sigma.max() / max(sigma.min(), 1e-9)))
        by_mu = int(np.argmax(mu))
        by_win = int(np.argmax(mu / sigma))
        if by_mu != by_win:
            disagree += 1
            # How big was the margin gap the win ranking overruled? A disagreement on a near-tie (|gap| tiny) is the noise
            # of mu around zero, not a risk signal - print it, so the number cannot be read as more than it is.
            ordered = np.sort(mu)[::-1]
            gaps.append(float(ordered[0] - ordered[1]))
            ratio.append(float(sigma[by_win] / max(sigma[by_mu], 1e-9)))
    spreads = np.array(spreads)
    share = 100.0 * disagree / max(total, 1)
    print(json.dumps({
        "decisions": total,
        "sigma_spread_median": round(float(np.median(spreads)), 3),
        "sigma_spread_p90": round(float(np.percentile(spreads, 90)), 3),
        "argmax_disagreement_pct": round(share, 2),
        "disagreement_mu_gap_median": round(float(np.median(gaps)), 4) if gaps else None,
        "disagreement_sigma_ratio_median": round(float(np.median(ratio)), 4) if ratio else None,
    }, indent=1))
    if np.median(spreads) < 1.10:
        print("[RISK] the action's spread is ~1 within a decision (median %.2f): the variance is the state's, it cancels, CLOSE"
              % np.median(spreads))
    elif share >= 10:
        print("[RISK] %.2f %% of decisions would be chosen differently by the win ranking - LICENSED to the judge/cells" % share)
    elif share < 5:
        print("[RISK] %.2f %% disagreement - CLOSE (the ranking is the margin's)" % share)
    else:
        print("[RISK] %.2f %% disagreement - the decision-level judge is needed before any cell" % share)


if __name__ == "__main__":
    main()
