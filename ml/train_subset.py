"""Train a value on a GAME SUBSET of an existing pack (the clean volume test, L368).

`--games-limit` exists only for raw chunks, and rand20k's raw chunks were deleted after packing, so the only way to ask
"what does a 2 000-game model look like on the SAME corpus as the champion" is to filter the pack by game id. This script
does exactly that: it keeps the rows of the first N game ids, trains the champion's recipe on them, and exports a
`value_mlp` the JVM loads.

    py -3 ml/train_subset.py --pack C:/ares/pack/rand20k --max-game 2000 --out C:/ares/runs/value/rand2k_s1
"""
import argparse
import json
import os
import sys
import time

import numpy as np
import torch
import torch.nn as nn

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402
import train_value as tv  # noqa: E402
import value_oracle  # noqa: E402

CLIP = 40.0
TEMPLATE = "D:/ares/bundles/2026-11-27_five_it1/models/value_1"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--max-game", type=int, required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--hidden", default="512,256")
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--batch", type=int, default=4096)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--weight-decay", type=float, default=1e-3)
    parser.add_argument("--margin-scale", type=float, default=20.0)
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()
    from plan_gate import require_launch_gate
    require_launch_gate(" ".join(sys.argv))

    torch.manual_seed(args.seed)
    rng = np.random.default_rng(args.seed)
    hidden = [int(x) for x in args.hidden.split(",")]
    template = json.load(open(os.path.join(TEMPLATE, "model.json"), encoding="utf-8"))

    manifest = ares_data.open_pack(args.pack)
    obs_blocks, margin_blocks, game_blocks = [], [], []
    for decision in sorted(manifest["types"]):
        data = ares_data.open_packed_type(args.pack, decision, manifest)
        if "margin" not in data:
            continue
        obs_blocks.append(np.asarray(data["obs"], dtype=np.float32))
        margin_blocks.append(np.asarray(data["margin"], dtype=np.float32))
        # uint64: pack game ids can exceed 2**63; casting to int64 would sort them negative and select a different
        # "first N" subset than nested_games_subset (the unsigned order documented above, L1031).
        game_blocks.append(np.asarray(data["game"], dtype=np.uint64))
    if not obs_blocks:
        raise SystemExit(f"{args.pack}: no labelled rows")
    obs = np.concatenate(obs_blocks)
    margin = np.concatenate(margin_blocks)
    game = np.concatenate(game_blocks)
    # The game ids are large opaque numbers (a base + an index), not 0..N: "the first N games" means the first N ids in
    # ascending order, the same rule `nested_games_subset` uses for the raw loader.
    first = np.sort(np.unique(game))[:args.max_game]
    keep = np.isin(game, first)
    obs, margin, game = obs[keep], margin[keep], game[keep]
    print(f"{args.pack}: {len(obs)} rows of games < {args.max_game} "
          f"({len(np.unique(game))} games, obsSize {obs.shape[1]})", flush=True)

    games = np.unique(game)
    rng.shuffle(games)
    cut = int(len(games) * 0.8)
    train_games = set(games[:cut].tolist())
    train_mask = np.isin(game, list(train_games))
    x_train, y_train = obs[train_mask], margin[train_mask]
    x_val, y_val = obs[~train_mask], margin[~train_mask]
    mean = x_train.mean(axis=0)
    std = x_train.std(axis=0)
    std[std < 1e-6] = 1.0

    model = tv.ValueNet(obs.shape[1], hidden, mean, std, clip=CLIP)
    opt = torch.optim.Adam(model.parameters(), lr=args.lr, weight_decay=args.weight_decay)
    mse = nn.MSELoss()
    x_t = torch.from_numpy(x_train)
    y_t = torch.from_numpy(np.clip(y_train / args.margin_scale, -3, 3))
    x_v = torch.from_numpy(x_val)
    y_v = torch.from_numpy(np.clip(y_val / args.margin_scale, -3, 3))
    best = (float("inf"), None)
    for epoch in range(args.epochs):
        model.train()
        order = rng.permutation(len(x_t))
        for start in range(0, len(order), args.batch):
            idx = order[start:start + args.batch]
            loss = mse(model(x_t[idx]), y_t[idx])
            opt.zero_grad()
            loss.backward()
            opt.step()
        model.eval()
        with torch.no_grad():
            val = float(mse(model(x_v), y_v))
            scores = model(x_v).numpy()
        r2 = 1 - float(((scores - y_v.numpy()) ** 2).mean()) / max(1e-9, float(y_v.numpy().var()))
        print(f"epoch {epoch + 1}: val mse {val:.4f}, R2 {r2:.4f}", flush=True)
        if val < best[0]:
            best = (val, {k: v.clone() for k, v in model.state_dict().items()})
    model.load_state_dict(best[1])

    sample = x_train[rng.choice(len(x_train), min(8, len(x_train)), replace=False)].astype(np.float64)
    model.eval()
    with torch.no_grad():
        logits = model(torch.from_numpy(sample.astype(np.float32))).numpy().astype(np.float64)
    params = {"mean": model.mean.detach().numpy(), "std": model.std.detach().numpy(),
              "w1": model.w1.weight.detach().numpy(), "b1": model.w1.bias.detach().numpy(),
              "w2": model.w2.weight.detach().numpy(), "b2": model.w2.bias.detach().numpy(),
              "w3": model.w3.weight.detach().numpy().ravel(), "b3": model.w3.bias.detach().numpy()}
    os.makedirs(args.out, exist_ok=True)
    reference = {"inputs": sample.astype(np.float32).tolist(), "logits": logits.tolist()}
    meta = tv.export_value(args.out, template["observationHash"], obs.shape[1], hidden, CLIP, params, reference)
    torch.save({"model": model.state_dict(), "hidden": hidden}, os.path.join(args.out, "model.pt"))
    metrics = {"pack": args.pack, "max_game": args.max_game, "rows": int(len(obs)), "games": int(len(games)),
               "val_mse": best[0], "epochs": args.epochs, "weightsSha256": meta["weightsSha256"],
               "seconds": round(time.time() - time.monotonic(), 1)}
    json.dump(metrics, open(os.path.join(args.out, "train_metrics.json"), "w", encoding="utf-8"), indent=1)
    print(f"exported to {args.out}; self-check {value_oracle.load(args.out).check()}")


if __name__ == "__main__":
    main()
