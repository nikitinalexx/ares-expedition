"""Train a value on PAIRED card labels (METHOD 26): the same state, several cards, one world.

Why a second trainer: the margin loss is fitted per ROW, so two arms of one state whose margins differ by 4 are two
independent targets - nothing in the loss says "these two numbers came from the SAME world, and the difference between
them is the card". The pairwise term is that statement: `softplus(-sign(dM) * (V_a - V_b))`, weighted by |dM|.

The label is produced by `RelabelQ` (`--mode relabelq`): rows of state / candidate / observation / margin. The split is
by STATE, never by row - two arms of one state may not sit on opposite sides of the train/test line, or the held-out
accuracy is a memory of the state.

    py -3 ml/train_pairs.py --rows C:/ares/tmp/relabelq_b40.json --template C:/ares/runs/value/gate_off_s1 --out C:/ares/runs/pairs/p1
"""
import argparse
import hashlib
import json
import os
import sys
import time

import numpy as np
import torch
import torch.nn as nn

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import train_value as tv  # noqa: E402

CLIP = 40.0


def load_rows(paths):
    states = []
    for path in paths:
        rows = json.load(open(path, encoding="utf-8"))
        by_state = {}
        for row in rows:
            by_state.setdefault((path, int(row["state"])), []).append(row)
        states.extend(v for v in by_state.values() if len(v) > 1)
    return states


def pair_accuracy(values, margins):
    """|dM|-weighted pairwise accuracy of `values` against `margins` for one state."""
    correct = total = 0.0
    for i in range(len(margins)):
        for j in range(i + 1, len(margins)):
            dm = margins[i] - margins[j]
            if abs(dm) < 1e-9:
                continue
            total += abs(dm)
            dv = values[i] - values[j]
            if abs(dv) > 1e-9 and (dv > 0) == (dm > 0):
                correct += abs(dm)
    return correct, total


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rows", required=True, help="comma-separated RelabelQ json files")
    parser.add_argument("--template", required=True, help="an existing value model dir: its observationHash is reused")
    parser.add_argument("--out", required=True)
    parser.add_argument("--hidden", default="256,128")
    parser.add_argument("--epochs", type=int, default=60)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--weight-decay", type=float, default=1e-4)
    parser.add_argument("--batch", type=int, default=64)
    parser.add_argument("--pair-weight", type=float, default=1.0)
    parser.add_argument("--margin-scale", type=float, default=20.0)
    parser.add_argument("--val-fraction", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()
    from plan_gate import require_launch_gate
    require_launch_gate(" ".join(sys.argv))

    started = time.time()
    hidden = [int(x) for x in args.hidden.split(",")]
    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    template = json.load(open(os.path.join(args.template, "model.json"), encoding="utf-8"))
    obs_size = template["obsSize"]

    states = load_rows(args.rows.split(","))
    if len(states) < 20:
        raise SystemExit(f"only {len(states)} paired states: the pairwise loss cannot be measured on this")
    rng = np.random.default_rng(args.seed)
    order = rng.permutation(len(states))
    cut = max(1, int(len(states) * (1.0 - args.val_fraction)))
    train = [states[i] for i in order[:cut]]
    val = [states[i] for i in order[cut:]]

    train_obs = np.asarray([r["observation"] for s in train for r in s], dtype=np.float32)
    mean = train_obs.mean(axis=0)
    std = train_obs.std(axis=0)
    std[std < 1e-6] = 1.0

    model = tv.ValueNet(obs_size, hidden, mean, std, clip=CLIP).to("cpu")
    opt = torch.optim.Adam(model.parameters(), lr=args.lr, weight_decay=args.weight_decay)
    mse = nn.MSELoss()

    def state_tensors(group):
        obs = np.asarray([r["observation"] for r in group], dtype=np.float32)
        margins = np.asarray([r["margin"] for r in group], dtype=np.float64)
        return torch.from_numpy(obs), torch.from_numpy(np.clip(margins / args.margin_scale, -3, 3).astype(np.float32)), margins

    def evaluate(groups):
        model.eval()
        correct = total = 0.0
        regrets = []
        losses = []
        with torch.no_grad():
            for group in groups:
                obs, target, margins = state_tensors(group)
                values = model(obs).numpy().astype(np.float64)
                losses.append(float(((values - target.numpy()) ** 2).mean()))
                c, t = pair_accuracy(values, margins)
                correct += c
                total += t
                regrets.append(float(margins.max() - margins[int(np.argmax(values))]))
        model.train()
        return (correct / total if total > 0 else float("nan"), float(np.mean(losses)),
                float(np.mean(regrets)))

    spec = {"inputs": None, "logits": None}
    best = (float("inf"), None, -1)
    for epoch in range(args.epochs):
        model.train()
        permutation = rng.permutation(len(train))
        for start in range(0, len(train), args.batch):
            chunk = [train[i] for i in permutation[start:start + args.batch]]
            obs = torch.from_numpy(np.asarray([r["observation"] for g in chunk for r in g], dtype=np.float32))
            target = torch.from_numpy(np.clip(np.asarray([r["margin"] for g in chunk for r in g]) / args.margin_scale,
                                              -3, 3).astype(np.float32))
            values = model(obs)
            loss = mse(values, target)
            # The pairwise term: every pair inside every state of the batch, in the SAME world by construction.
            offset = 0
            pair_losses = []
            weights = []
            for group in chunk:
                n = len(group)
                if n < 2:
                    offset += n
                    continue
                margins = np.asarray([r["margin"] for r in group], dtype=np.float64)
                block = values[offset:offset + n]
                offset += n
                iu = torch.triu_indices(n, n, offset=1)
                dm = torch.from_numpy((margins[iu[0].numpy()] - margins[iu[1].numpy()])).float()
                keep = dm.abs() > 1e-9
                if not bool(keep.any()):
                    continue
                dv = block[iu[0][keep]] - block[iu[1][keep]]
                pair_losses.append((torch.nn.functional.softplus(-torch.sign(dm[keep]) * dv)
                                    * (dm[keep].abs() / args.margin_scale)).mean())
                weights.append(float(dm[keep].abs().sum()))
            if pair_losses:
                weight = np.asarray(weights)
                pair = (torch.stack(pair_losses) * torch.from_numpy(weight / weight.sum()).float()).sum()
                loss = loss + args.pair_weight * pair
            opt.zero_grad()
            loss.backward()
            opt.step()
        if epoch % 5 == 4 or epoch == args.epochs - 1:
            accuracy, val_loss, regret = evaluate(val)
            print(f"epoch {epoch + 1:3d}: val mse {val_loss:.4f}, pairwise accuracy {accuracy:.3f}, "
                  f"regret {regret:+.3f}")
            if val_loss < best[0]:
                best = (val_loss, {k: v.detach().clone() for k, v in model.state_dict().items()}, epoch)

    model.load_state_dict(best[1])
    accuracy, val_loss, regret = evaluate(val)
    base_accuracy = None
    if os.path.exists(os.path.join(args.template, "weights.bin")):
        # The deployed value on the SAME held-out states: the comparison the acceptance names.
        import value_oracle
        deployed = value_oracle.load(args.template)
        correct = total = 0.0
        for group in val:
            obs = np.asarray([r["observation"] for r in group], dtype=np.float64)
            margins = np.asarray([r["margin"] for r in group], dtype=np.float64)
            c, t = pair_accuracy(deployed(obs), margins)
            correct += c
            total += t
        base_accuracy = correct / total if total > 0 else float("nan")
        print(f"deployed value on the same held-out states: pairwise accuracy {base_accuracy:.3f}")

    rng2 = np.random.default_rng(args.seed + 1)
    sample = train_obs[rng2.choice(len(train_obs), min(8, len(train_obs)), replace=False)].astype(np.float64)
    model.eval()
    with torch.no_grad():
        logits = model(torch.from_numpy(sample.astype(np.float32))).numpy().astype(np.float64)
    reference = {"inputs": sample.astype(np.float32).tolist(), "logits": logits.tolist()}
    os.makedirs(args.out, exist_ok=True)
    params = {"mean": model.mean.detach().numpy().astype(np.float32), "std": model.std.detach().numpy().astype(np.float32),
              "w1": model.w1.weight.detach().numpy().astype(np.float32), "b1": model.w1.bias.detach().numpy().astype(np.float32),
              "w2": model.w2.weight.detach().numpy().astype(np.float32), "b2": model.w2.bias.detach().numpy().astype(np.float32),
              "w3": model.w3.weight.detach().numpy().ravel().astype(np.float32), "b3": model.w3.bias.detach().numpy().astype(np.float32)}
    meta = tv.export_value(args.out, template["observationHash"], obs_size, hidden, CLIP, params, reference)
    torch.save({"model": model.state_dict(), "hidden": hidden}, os.path.join(args.out, "model.pt"))
    worst = max(abs(float(tv.numpy_forward(params, CLIP, o)) - float(l)) for o, l in zip(sample, logits))
    metrics = {"rows": int(sum(len(g) for g in train) + sum(len(g) for g in val)),
               "states_train": len(train), "states_val": len(val),
               "pairwise_accuracy": round(accuracy, 4), "deployed_pairwise_accuracy": base_accuracy,
               "val_mse": round(val_loss, 4), "regret": round(regret, 4),
               "pair_weight": args.pair_weight, "hidden": hidden, "epochs": args.epochs,
               "export_check": worst, "weightsSha256": meta["weightsSha256"],
               "seconds": round(time.time() - started, 1)}
    json.dump(metrics, open(os.path.join(args.out, "train_metrics.json"), "w", encoding="utf-8"), indent=1)
    print(json.dumps(metrics, indent=1))


if __name__ == "__main__":
    main()
