"""Is the opening weakness a DEFECT (too few rows) or IRREDUCIBLE (a round-1 state says little about the final margin)?

The by-round measurement (round_band_error.py) says the deployed trio reads AUC 0.796 on rounds 1-3 and 0.972 on rounds 11+, with
R2 0.10 against 0.249. Two explanations, one experiment:

    train a SPECIALIST on the opening rows alone (rounds <= 6, ~60k rows) with the deployed recipe
    if it beats the trio's 0.796/0.863 on held-out opening rows, the general model is UNDER-FIT there and a round-weighted
      corpus (or an opening critic) has a mechanism;
    if it cannot, the opening's low AUC is its information ceiling and re-weighting would fit noise.

    py -3 ml/early_specialist.py --pack C:/ares/pack/it3 --cut 6
"""
import argparse
import json
import os
import sys

import numpy as np
import torch
import torch.nn as nn

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402
from train_value import auc  # noqa: E402

KINDS = ("BUILD_CARD", "DRAFT_CARDS", "PICK_PHASE", "STANDARD_ACTION", "PERFORM_BLUE_ACTION")


class Net(nn.Module):
    def __init__(self, size, mean, std):
        super().__init__()
        self.register_buffer("mean", torch.as_tensor(mean))
        self.register_buffer("std", torch.as_tensor(std))
        self.net = nn.Sequential(nn.Linear(size, 512), nn.ReLU(), nn.Linear(512, 256), nn.ReLU(), nn.Linear(256, 1))

    def forward(self, x):
        return self.net(torch.clamp((x - self.mean) / self.std, -40.0, 40.0)).squeeze(-1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", default="C:/ares/pack/it3")
    parser.add_argument("--cut", type=int, default=6)
    parser.add_argument("--rows", type=int, default=120000)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--out", default="C:/ares/tmp/early_specialist.json")
    args = parser.parse_args()

    manifest = ares_data.open_pack(args.pack)
    obs_parts, margin_parts, game_parts = [], [], []
    for kind in KINDS:
        if kind not in manifest["types"]:
            continue
        block = ares_data.open_packed_type(args.pack, kind, manifest)
        take = min(len(block["obs"]), args.rows // len(KINDS))
        rounds = np.asarray(block["round"][:take])
        keep = rounds <= args.cut
        obs_parts.append(np.asarray(block["obs"][:take], dtype=np.float32)[keep])
        margin_parts.append(np.asarray(block["margin"][:take], dtype=np.float32)[keep])
        game_parts.append(np.asarray(block["game"][:take])[keep])
    obs = np.concatenate(obs_parts)
    margin = np.concatenate(margin_parts)
    games = np.concatenate(game_parts)
    print("[EARLY] %d opening rows (rounds <= %d), %d games" % (len(obs), args.cut, len(np.unique(games))))

    rng = np.random.default_rng(args.seed)
    unique = np.unique(games)
    # Keep game ids in their own integer dtype: list(Python int > 2**53) becomes float64 in np.isin (L1027 class).
    val_games = unique[rng.choice(len(unique), size=max(1, int(0.15 * len(unique))), replace=False)]
    is_val = np.isin(games, val_games)
    val_idx = np.flatnonzero(is_val)
    train_idx = np.flatnonzero(~is_val)
    mean, std = obs[train_idx].mean(axis=0), obs[train_idx].std(axis=0) + 1e-6
    device = "cuda" if torch.cuda.is_available() else "cpu"
    x = torch.as_tensor(obs, device=device)
    y = torch.as_tensor(margin, device=device)
    model = Net(obs.shape[1], mean, std).to(device)
    optimiser = torch.optim.Adam(model.parameters(), lr=1e-3, weight_decay=1e-3)
    train_t = torch.as_tensor(train_idx, device=device)
    val_t = torch.as_tensor(val_idx, device=device)
    best = (float("inf"), None)
    for epoch in range(4):
        model.train()
        order = train_t[torch.randperm(len(train_t), device=device)]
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
            best = (val, {"epoch": epoch + 1, "r2": r2, "auc": area})
    payload = {"rows": int(len(obs)), "cut": args.cut, "specialist": best[1],
               "deployed_same_band": {"auc": 0.796, "r2": 0.101},
               "reading": ("the opening is UNDER-FIT: a specialist beats the deployed trio"
                           if best[1]["auc"] > 0.796 + 0.01 else
                           "the opening is at its information ceiling")}
    json.dump(payload, open(args.out, "w", encoding="utf-8"), indent=1)
    print(json.dumps(payload, indent=1))


if __name__ == "__main__":
    main()
