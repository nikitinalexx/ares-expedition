"""Train a critic on the PHASE decision only and export it in the format the engine loads.

Why: `-Dares.agent.valueModel.phase=DIR` lets the phase search use its own critic. The card critic taught the phase
badly (ledger 141: distilling the phase search cost 8 points), and "entering a phase" is a different question from
"which card is worth more". This script trains on the PICK_PHASE rows of a self-play corpus (obs -> game outcome) and
exports model.json + weights.bin, the layout `NNService`/`train_policy_ce.load_value_params` expect.

    py -3 ml/train_phase_value.py --data D:/ares/data/search2 --out D:/ares/runs/value/v_phase1
"""
import argparse
import json
import os
import sys

import numpy as np
import torch
from torch import nn

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ares_data  # noqa: E402


def auc(y, p):
    order = np.argsort(p)
    y = y[order]
    ranks = np.arange(1, len(p) + 1)
    pos, neg = y.sum(), len(y) - y.sum()
    if pos == 0 or neg == 0:
        return 0.5
    return float((ranks[y == 1].sum() - pos * (pos + 1) / 2) / (pos * neg))


class Net(nn.Module):
    def __init__(self, obs, hidden=(512, 256)):
        super().__init__()
        h1, h2 = hidden
        self.fc1 = nn.Linear(obs, h1)
        self.fc2 = nn.Linear(h1, h2)
        self.out = nn.Linear(h2, 1)

    def forward(self, x):
        return self.out(torch.relu(self.fc2(torch.relu(self.fc1(x))))).squeeze(-1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="")
    ap.add_argument("--packed", default="", help="a pack made by ml/pack_dataset.py: the dataset, no raw chunks needed")
    ap.add_argument("--out", required=True)
    ap.add_argument("--type", default="PICK_PHASE")
    ap.add_argument("--epochs", type=int, default=6)
    ap.add_argument("--batch", type=int, default=1024)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--val-fraction", type=float, default=0.1)
    ap.add_argument("--hidden", default="512,256")
    ap.add_argument("--clip", type=float, default=40.0)
    ap.add_argument("--reference", default="D:/ares/runs/value/v_pop4k_s1/model.json",
                    help="model.json to copy kind/version/observationHash from: the Java loader refuses a model "
                         "without the encoder hash, and the hash is the same for every 1256-value")
    ap.add_argument("--seed", type=int, default=1)
    args = ap.parse_args()
    from plan_gate import require_launch_gate
    require_launch_gate(" ".join(sys.argv))

    torch.manual_seed(args.seed)
    if args.packed:
        # The pack is the dataset (AGENTS.md): one sequential read, no padded candidate block, and the world pipeline
        # deletes the raw chunks as soon as the pack exists.
        manifest = ares_data.open_pack(args.packed)
        if args.type not in manifest.get("types", {}):
            raise SystemExit(f"no {args.type} rows in {args.packed}")
        data = ares_data.open_packed_type(args.packed, args.type, manifest)
        obs = np.asarray(data["obs"], dtype=np.float32)
        outcome = np.asarray(data["outcome"], dtype=np.float32)
        game = np.asarray(data["game"])
        rows = len(obs)
        if rows == 0:
            raise SystemExit(f"no {args.type} rows in {args.packed}")
        y = (outcome > 0.5).astype(np.float32)
        print(f"{args.type}: {rows} rows, win rate {y.mean():.3f}, games {len(np.unique(game))}", flush=True)
        return train(obs, outcome, game, args)

    # comma-separated directories, so a corpus split over arms trains one critic (the world pipeline keeps its arms
    # separate on disk and needs one phase critic for the whole world)
    paths = []
    for directory in [part.strip() for part in args.data.split(",") if part.strip()]:
        paths.extend(ares_data.chunk_paths(directory, args.type))
    if not paths:
        raise SystemExit(f"no {args.type} chunks in {args.data}")
    obs, outcome, game = [], [], []
    for p in paths:
        _, rows = ares_data.read_decisions(p)
        obs.append(rows["obs"])
        outcome.append(rows["outcome"])
        game.append(rows["game"])
    obs = np.concatenate(obs).astype(np.float32)
    outcome = np.concatenate(outcome).astype(np.float32)
    game = np.concatenate(game)
    return train(obs, outcome, game, args)


def train(obs, outcome, game, args):
    y = (outcome > 0.5).astype(np.float32)
    print(f"{args.type}: {len(obs)} rows, win rate {y.mean():.3f}, games {len(np.unique(game))}", flush=True)

    games = np.unique(game)
    rng = np.random.default_rng(args.seed)
    rng.shuffle(games)
    val_games = set(games[:max(1, int(len(games) * args.val_fraction))].tolist())
    val_mask = np.array([g in val_games for g in game])
    train_idx = np.where(~val_mask)[0]
    val_idx = np.where(val_mask)[0]

    mean = obs[train_idx].mean(axis=0)
    std = obs[train_idx].std(axis=0) + 1e-6
    def prep(idx):
        z = np.clip((obs[idx] - mean) / std, -args.clip, args.clip)
        return torch.as_tensor(z), torch.as_tensor(y[idx])
    xtr, ytr = prep(train_idx)
    xva, yva = prep(val_idx)

    hidden = tuple(int(h) for h in args.hidden.split(","))
    net = Net(obs.shape[1], hidden)
    opt = torch.optim.Adam(net.parameters(), lr=args.lr)
    loss_fn = nn.BCEWithLogitsLoss()
    best = {"auc": -1.0, "state": None}
    for epoch in range(1, args.epochs + 1):
        net.train()
        order = torch.randperm(len(xtr))
        total = 0.0
        for i in range(0, len(order), args.batch):
            idx = order[i:i + args.batch]
            opt.zero_grad()
            loss = loss_fn(net(xtr[idx]), ytr[idx])
            loss.backward()
            opt.step()
            total += float(loss) * len(idx)
        net.eval()
        with torch.no_grad():
            p = torch.sigmoid(net(xva)).numpy()
        a = auc(yva.numpy(), p)
        ll = -np.mean(yva.numpy() * np.log(p + 1e-6) + (1 - yva.numpy()) * np.log(1 - p + 1e-6))
        if a > best["auc"]:
            best = {"auc": a, "state": {k: v.clone() for k, v in net.state_dict().items()}}
        print(f"epoch {epoch}: train {total/len(xtr):.4f}  val AUC {a:.4f}  val logloss {ll:.4f}")

    net.load_state_dict(best["state"])
    os.makedirs(args.out, exist_ok=True)
    w1 = net.fc1.weight.detach().numpy()
    b1 = net.fc1.bias.detach().numpy()
    w2 = net.fc2.weight.detach().numpy()
    b2 = net.fc2.bias.detach().numpy()
    w3 = net.out.weight.detach().numpy().reshape(-1)
    b3 = net.out.bias.detach().numpy()
    weights_path = os.path.join(args.out, "weights.bin")
    with open(weights_path, "wb") as f:
        for arr in (mean, std, w1, b1, w2, b2, w3, b3):
            np.asarray(arr, dtype="<f4").tofile(f)
    ref = json.load(open(args.reference, encoding="utf-8"))
    if ref.get("kind") == "value_mlp_residual":
        raise SystemExit(f"{args.reference}: residual model unsupported as phase-value reference; refusing raw scoring")
    # The encoder hash must describe the ROWS this critic was trained on. A hardcoded reference hash loads and misreads
    # every feature if the encoder is re-ordered at the same width (critic 01/12, section 5 item 6).
    observation_hash = ref["observationHash"]
    if args.packed:
        packed_hash = ares_data.open_pack(args.packed).get("observationHash")
        if packed_hash:
            observation_hash = packed_hash
    meta = {"kind": ref.get("kind", "value_mlp"), "version": ref.get("version", 1),
            "observationHash": observation_hash, "obsSize": int(obs.shape[1]),
            "hidden": list(hidden), "clip": float(args.clip)}
    import hashlib
    raw = open(weights_path, "rb").read()
    meta["weightsCount"] = len(raw) // 4
    meta["weightsSha256"] = hashlib.sha256(raw).hexdigest()
    json.dump(meta, open(os.path.join(args.out, "model.json"), "w"), indent=1)
    print(f"saved {args.out}, best val AUC {best['auc']:.4f}")


if __name__ == "__main__":
    main()
