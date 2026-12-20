"""Which critic is calibrated for THIS policy's states? Read one decision type from a self-play corpus and score each
value model by AUC and log-loss against the game outcome. The search teacher is only as good as its critic: a critic
trained on a different distribution can rank our states worse than chance in the worst case, and distilling its choices
then teaches the policy a mistake.

    py -3 ml/value_auc.py --data D:/ares/data/pg_q10 --type PICK_PHASE --values DIR1,DIR2,...
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ares_data  # noqa: E402
import rank_metrics  # noqa: E402


def load_value_params(directory):
    meta = json.load(open(os.path.join(directory, "model.json"), encoding="utf-8"))
    if meta.get("kind") == "value_mlp_residual":
        raise SystemExit(f"{directory}: residual model unsupported; refusing raw scoring")
    if meta.get("kind") not in (None, "value_mlp"):
        raise SystemExit(f"{directory}: unsupported value model kind {meta.get('kind')!r}")
    raw = np.fromfile(os.path.join(directory, "weights.bin"), dtype="<f4")
    obs, (h1, h2), clip = meta["obsSize"], meta["hidden"], float(meta["clip"])
    pos = 0

    def take(n):
        nonlocal pos
        chunk = raw[pos:pos + n]
        pos += n
        return chunk

    return {"mean": take(obs), "std": take(obs), "w1": take(h1 * obs).reshape(h1, obs), "b1": take(h1),
            "w2": take(h2 * h1).reshape(h2, h1), "b2": take(h2), "w3": take(h2), "b3": take(1), "clip": clip}


def value_of(obs, v, batch=4096):
    out = []
    for i in range(0, len(obs), batch):
        x = obs[i:i + batch].astype(np.float32)
        z = np.clip((x - v["mean"]) / v["std"], -v["clip"], v["clip"])
        h1 = np.maximum(z @ v["w1"].T + v["b1"], 0)
        h2 = np.maximum(h1 @ v["w2"].T + v["b2"], 0)
        logit = h2 @ v["w3"] + v["b3"]
        out.append(1.0 / (1.0 + np.exp(-logit)))
    return np.concatenate(out)


def auc(y, p):
    # Shared draw-aware tie-averaged ordinal AUC (L911/L1006/L1033); y is the 0/0.5/1 outcome score.
    value = rank_metrics.auc(p, y)
    return 0.5 if not np.isfinite(value) else value


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--type", default="PICK_PHASE")
    ap.add_argument("--values", required=True)
    ap.add_argument("--limit", type=int, default=300000, help="rows to read (0 = all)")
    args = ap.parse_args()

    paths = ares_data.chunk_paths(args.data, args.type)
    if not paths:
        raise SystemExit(f"no {args.type} chunks in {args.data}")
    obs, outcome = [], []
    for p in paths:
        schema, rows = ares_data.read_decisions(p)
        obs.append(rows["obs"])
        outcome.append(rows["outcome"])
        if args.limit and sum(len(o) for o in obs) >= args.limit:
            break
    obs = np.concatenate(obs).astype(np.float32)
    outcome = np.concatenate(outcome).astype(np.float32)
    if args.limit and len(obs) > args.limit:
        obs, outcome = obs[:args.limit], outcome[:args.limit]
    # ordinal labels: win=1, draw=0.5, loss=0 (win+half-draw score, never draws-as-losses)
    y = outcome.astype(np.float32)
    print(f"{args.type}: {len(obs)} rows, score {y.mean():.3f}")

    for directory in args.values.split(","):
        directory = directory.strip()
        v = load_value_params(directory)
        if v["mean"].shape[0] != obs.shape[1]:
            print(f"{os.path.basename(directory):<16} obs {v['mean'].shape[0]} != {obs.shape[1]}, skipped")
            continue
        p = value_of(obs, v)
        eps = 1e-6
        ll = -np.mean(y * np.log(p + eps) + (1 - y) * np.log(1 - p + eps))
        print(f"{os.path.basename(directory):<16} AUC {auc(y, p):.4f}  logloss {ll:.4f}  meanV {p.mean():.3f}")


if __name__ == "__main__":
    main()

