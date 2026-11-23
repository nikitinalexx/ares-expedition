"""A/B of value-network architectures on one packed corpus, same split, same normalisation, same seed.

The owner's NETWORK (23/11) is 321 -> 321 (dropout 0.5) -> 256 (0.2) -> 128 -> 64 -> 1: a WIDE first layer that keeps every
input feature before compressing, with the strong dropout on it. Our critic is 1256 -> 512 -> 256 -> 1 with no dropout, and
the Java MlpValueModel reads exactly three layers - so this script measures whether the owner's shape is worth the loader
change, before any Java is touched.

    py -3 ml/arch_probe.py --pack D:/ares/pack/1123_champ20k --configs
"""
import argparse
import json
import os
import sys

import numpy as np
import torch
import torch.nn as nn

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from train_value import auc, load_packed, scale_by_max, standardize  # noqa: E402


class DeepValueNet(nn.Module):
    """obs -> logit; a list of hidden widths, each with its own dropout (the export does not exist yet)."""

    def __init__(self, obs_size, layers, dropouts, mean, std, clip=40.0):
        super().__init__()
        self.clip = float(clip)
        self.register_buffer("mean", torch.as_tensor(mean))
        self.register_buffer("std", torch.as_tensor(std))
        blocks, width = [], obs_size
        for layer, rate in zip(layers, dropouts):
            blocks.append(nn.Linear(width, layer))
            blocks.append(nn.ReLU())
            if rate > 0:
                blocks.append(nn.Dropout(rate))
            width = layer
        blocks.append(nn.Linear(width, 1))
        self.net = nn.Sequential(*blocks)

    def forward(self, x):
        z = (x - self.mean) / self.std
        if self.clip > 0:
            z = torch.clamp(z, -self.clip, self.clip)
        return self.net(z).squeeze(-1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--layers", default="512,256", help="hidden widths after the optional wide input")
    parser.add_argument("--dropouts", default="0,0", help="one rate per hidden layer (including the wide input)")
    parser.add_argument("--wide-input", action="store_true", help="prepend a same-width layer (the owner's 321->321)")
    parser.add_argument("--epochs", type=float, default=4.0)
    parser.add_argument("--batch", type=int, default=4096)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--weight-decay", type=float, default=1e-3)
    parser.add_argument("--scale", default="max99", choices=("max99", "mean"))
    parser.add_argument("--val-fraction", type=float, default=0.1)
    parser.add_argument("--seen-games", type=int, default=200)
    parser.add_argument("--seed", type=int, default=3)
    parser.add_argument("--device", default="auto")
    parser.add_argument("--out", default="")
    parser.add_argument("--tag", default="")
    args = parser.parse_args()

    rng = np.random.default_rng(args.seed)
    torch.manual_seed(args.seed)
    device = torch.device("cuda" if (args.device == "auto" and torch.cuda.is_available()) else
                          (args.device if args.device != "auto" else "cpu"))

    print(f"reading {args.pack}", flush=True)
    pool = load_packed(args.pack, 0, rng, args.val_fraction)
    obs = pool["obs"]
    if hasattr(obs, "to_ram"):
        obs = obs.to_ram()
    outcome = pool["outcome"].astype(np.float32)
    game = pool["game"].astype(np.int64)
    split = pool["validation"].astype(bool)
    train_idx, val_idx = np.flatnonzero(~split), np.flatnonzero(split)
    print(f"  {len(obs)} rows, {len(np.unique(game))} games, obs {obs.shape[1]}, "
          f"train {len(train_idx)}, val {len(val_idx)}", flush=True)

    stats = rng.choice(train_idx, size=min(200_000, len(train_idx)), replace=False)
    if args.scale == "max99":
        mean, std = scale_by_max(obs, stats, percentile=99.9)
        clip = 1e6
    else:
        mean, std = standardize(obs, stats)
        clip = 40.0

    layers = [int(x) for x in args.layers.split(",") if x]
    dropouts = [float(x) for x in args.dropouts.split(",") if x != ""]
    if args.wide_input:
        layers = [obs.shape[1]] + layers
        dropouts = [dropouts[0] if dropouts else 0.0] + dropouts[1:] if dropouts else [0.0]
    if len(dropouts) < len(layers):
        dropouts = dropouts + [0.0] * (len(layers) - len(dropouts))
    dropouts = dropouts[:len(layers)]
    print(f"  architecture {obs.shape[1]} -> {' -> '.join(str(x) for x in layers)} -> 1, "
          f"dropout {dropouts}", flush=True)

    model = DeepValueNet(obs.shape[1], layers, dropouts, mean, std, clip=clip).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=args.lr, weight_decay=args.weight_decay)
    loss_fn = nn.BCEWithLogitsLoss()

    if not np.all(np.diff(game) >= 0):
        order = np.argsort(game, kind="stable")
        obs, outcome, game, split = obs[order], outcome[order], game[order], split[order]
        train_idx, val_idx = np.flatnonzero(~split), np.flatnonzero(split)
    starts = np.r_[0, np.flatnonzero(np.diff(game)) + 1]
    ends = np.r_[starts[1:], len(game)]
    ranges = {int(g): (int(s), int(e)) for g, s, e in zip(game[starts], starts, ends)}
    train_games = np.asarray([g for g in game[starts] if not split[ranges[int(g)][0]]], dtype=np.int64)
    seen_games = rng.choice(train_games, size=min(args.seen_games, len(train_games)), replace=False)
    seen_idx = np.concatenate([np.arange(*ranges[int(g)]) for g in seen_games]) if len(seen_games) else train_idx[:4096]

    def tensor(idx):
        return torch.from_numpy(np.asarray(obs[idx], dtype=np.float32)).to(device)

    def evaluate(idx):
        model.eval()
        parts = []
        with torch.no_grad():
            for start in range(0, len(idx), 1 << 16):
                parts.append(model(tensor(idx[start:start + 65536])).float().cpu().numpy())
        model.train()
        return np.concatenate(parts)

    steps = int(len(train_idx) / args.batch * args.epochs)
    history = []
    best = (float("inf"), 0)
    for epoch in range(1, 1 + max(1, int(round(args.epochs)))):
        model.train()
        perm = rng.permutation(train_idx)
        running, seen = 0.0, 0
        epoch_steps = steps if args.epochs < 1 else len(perm) // args.batch
        for b in range(epoch_steps):
            idx = perm[b * args.batch:(b + 1) * args.batch]
            if len(idx) < 2:
                break
            y = torch.from_numpy(outcome[idx]).to(device)
            loss = loss_fn(model(tensor(idx)), y)
            optimizer.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            optimizer.step()
            running += float(loss.detach()) * len(idx)
            seen += len(idx)
        val_logits = evaluate(val_idx)
        val_loss = float(nn.functional.binary_cross_entropy_with_logits(
            torch.from_numpy(val_logits).float(), torch.from_numpy(outcome[val_idx])))
        seen_logits = evaluate(seen_idx)
        seen_loss = float(nn.functional.binary_cross_entropy_with_logits(
            torch.from_numpy(seen_logits).float(), torch.from_numpy(outcome[seen_idx])))
        row = {"epoch": epoch, "train_loss": running / max(seen, 1), "val_loss": val_loss,
               "val_auc": auc(val_logits, outcome[val_idx]),
               "seen_loss": seen_loss, "seen_auc": auc(seen_logits, outcome[seen_idx])}
        history.append(row)
        best = min(best, (val_loss, epoch))
        print(json.dumps({k: round(v, 4) for k, v in row.items()}), flush=True)

    result = {"tag": args.tag, "obs": int(obs.shape[1]), "layers": layers, "dropouts": dropouts,
              "scale": args.scale, "dropout": dropouts, "history": history,
              "best_val_loss": best[0], "best_epoch": best[1], "seed": args.seed}
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=1)
    print(f"BEST {args.tag or ''} val {best[0]:.4f} at epoch {best[1]}", flush=True)


if __name__ == "__main__":
    main()
