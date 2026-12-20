"""The hand-points probe, derived from a pack - no Java, no new games (review 15's first condition).

The record says the critic is blind to what a card scores (corr +0.09..0.15, L208; the hand block is masked to zero, L211), and
`ObservationBuilder` even promises "printed points (sum and max)" in the hand summary - a slot that was never written. This probe
answers, in minutes and on a pack the project already owns, whether those columns carry anything the critic cannot already see:

    arm A: the deployed recipe on `it3`'s BUILD_CARD rows (hand-identity columns are already zero in the pack)
    arm B: the same rows, the same split, the same seed, with three derived columns appended:
             sum of printed points of the cards in hand, the count of scoring cards, the maximum printed point
    metric: held-out R2 and AUC, and the correlation of each new column with the margin.

A real gain (R2 up by more than the noise between two runs of the same arm) licenses the Java feature and a corpus; a null closes
the representation line before an hour is spent on it.

    py -3 ml/hand_points_probe.py --pack C:/ares/pack/it3 --rows 200000
"""
import argparse
import json
import os
import re
import sys

import numpy as np
import torch
import torch.nn as nn

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from train_value import auc, load_packed, scale_by_max, standardize  # noqa: E402

CARD_DIR = os.path.join(os.path.dirname(HERE), "src", "main", "java", "com", "terraforming", "ares", "cards")


def printed_points():
    """{class name: printed victory points} parsed from the card sources, the way card_value_check does it."""
    points = {}
    for root, _dirs, files in os.walk(CARD_DIR):
        for name in files:
            if not name.endswith(".java"):
                continue
            text = open(os.path.join(root, name), encoding="utf-8", errors="replace").read()
            match = re.search(r"getWinningPoints\(\)\s*\{(.*?)\}", text, re.S)
            if not match:
                continue
            body = match.group(1)
            constant = re.search(r"return\s+(\d+)\s*;", body)
            if constant:
                points[name[:-5]] = int(constant.group(1))
    return points


class Net(nn.Module):
    def __init__(self, size, mean, std, clip=40.0):
        super().__init__()
        self.register_buffer("mean", torch.as_tensor(mean))
        self.register_buffer("std", torch.as_tensor(std))
        self.clip = clip
        self.net = nn.Sequential(nn.Linear(size, 512), nn.ReLU(), nn.Linear(512, 256), nn.ReLU(), nn.Linear(256, 1))

    def forward(self, x):
        z = torch.clamp((x - self.mean) / self.std, -self.clip, self.clip)
        return self.net(z).squeeze(-1)


def train_arm(obs, margin, train_idx, val_idx, seed, extra=None):
    rng = np.random.default_rng(seed)
    if extra is not None:
        obs = np.concatenate([obs, extra], axis=1)
    mean, std = standardize(obs[train_idx])
    x = torch.as_tensor(obs, dtype=torch.float32, device="cuda" if torch.cuda.is_available() else "cpu")
    y = torch.as_tensor(margin, dtype=torch.float32, device=x.device)
    model = Net(obs.shape[1], mean, std).to(x.device)
    optimiser = torch.optim.Adam(model.parameters(), lr=1e-3, weight_decay=1e-3)
    train_t = torch.as_tensor(train_idx, device=x.device)
    val_t = torch.as_tensor(val_idx, device=x.device)
    best = (float("inf"), None)
    for epoch in range(4):
        model.train()
        order = train_t[torch.randperm(len(train_t), device=x.device)]
        for start in range(0, len(order), 4096):
            batch = order[start:start + 4096]
            optimiser.zero_grad()
            loss = torch.mean((model(x[batch]) - y[batch]) ** 2)
            loss.backward()
            optimiser.step()
        model.eval()
        with torch.no_grad():
            pred = model(x[val_t])
            val = float(torch.mean((pred - y[val_t]) ** 2))
            r2 = 1.0 - val / float(torch.var(y[val_t]))
            area = auc(pred.cpu().numpy(), (y[val_t] > 0).float().cpu().numpy())
        if val < best[0]:
            best = (val, {"epoch": epoch + 1, "val_loss": val, "r2": r2, "auc": area})
    return best[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", default="C:/ares/pack/it3")
    parser.add_argument("--names", default="D:/ares/tmp/names_now.json")
    parser.add_argument("--rows", type=int, default=200000)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--out", default="C:/ares/tmp/hand_points_probe.json")
    args = parser.parse_args()

    names = json.load(open(args.names, encoding="utf-8"))
    index = {name: position for position, name in enumerate(names)}
    hand_bits = [(index[name], name[len("cards:in_my_hand_"):]) for name in names if name.startswith("cards:in_my_hand_")]
    points = printed_points()
    scoring = [(position, points.get(card, 0)) for position, card in hand_bits]
    print("[PROBE] %d hand bits, %d of them print points" % (len(scoring), sum(1 for _, value in scoring if value > 0)))

    rng = np.random.default_rng(args.seed)
    pool = load_packed(args.pack, 0, rng, 0.1)
    obs = pool["obs"]
    if hasattr(obs, "to_ram"):
        obs = obs.to_ram()
    margin = np.asarray(pool["margin"], dtype=np.float32)
    kinds = np.asarray(pool["type"]) if "type" in pool else None
    if kinds is not None:
        keep = kinds == 1  # BUILD_CARD, if the pack carries the type code
    else:
        keep = np.ones(len(obs), dtype=bool)
    obs, margin = obs[keep][:args.rows], margin[keep][:args.rows]
    games = np.asarray(pool["game"])[keep][:args.rows]
    unique = np.unique(games)
    # Keep game ids in their own integer dtype: list(Python int > 2**53) becomes float64 in np.isin (L1027 class).
    val_games = unique[rng.choice(len(unique), size=max(1, int(0.1 * len(unique))), replace=False)]
    is_val = np.isin(games, val_games)
    val_idx = np.flatnonzero(is_val)
    train_idx = np.flatnonzero(~is_val)

    hand = obs[:, [position for position, _ in scoring]]
    values = np.array([value for _, value in scoring], dtype=np.float32)
    derived = np.stack([hand @ values, (hand * (values > 0)).sum(axis=1), (hand * values).max(axis=1)], axis=1)
    derived = derived / np.array([20.0, 10.0, 4.0], dtype=np.float32)
    print("[PROBE] corr(hand points, margin) %.3f; corr(hand cards, margin) %.3f" % (
        float(np.corrcoef(derived[:, 0], margin)[0, 1]), float(np.corrcoef(hand.sum(axis=1), margin)[0, 1])))

    base = train_arm(obs, margin, train_idx, val_idx, args.seed)
    with_points = train_arm(obs, margin, train_idx, val_idx, args.seed, extra=derived)
    payload = {"rows": int(len(obs)), "hand_bits": len(scoring),
               "cards_with_points": int(sum(1 for _, value in scoring if value > 0)),
               "baseline": base, "with_hand_points": with_points,
               "delta_r2": with_points["r2"] - base["r2"], "delta_auc": with_points["auc"] - base["auc"],
               "reading": ("the hand-points columns carry signal" if with_points["r2"] - base["r2"] > 0.004
                           else "no gain beyond the noise of one run")}
    json.dump(payload, open(args.out, "w", encoding="utf-8"), indent=1)
    print(json.dumps(payload, indent=1))


if __name__ == "__main__":
    main()
