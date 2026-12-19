"""GAE pass over a play corpus: per-decision advantages from the margin critic.

Why: the first policy-gradient arm used A = outcome - V(s), one scalar per GAME, so every decision in a game got the same
credit and the effective sample was the number of games (row 138-139). GAE gives every DECISION its own advantage:
    delta_t = r_t + gamma * V(s_{t+1}) - V(s_t),   A_t = sum_k (gamma*lam)^k delta_{t+k}
with r = 0 except the terminal step (the shaped margin/20, or the win). The critic is the margin MLP ensemble; V is its raw
output (margin/20), the same units the terminal reward uses.

    py -3 ml/gae.py --data DIR --value DIR1,DIR2 --out advantages.npz [--target margin|outcome] [--gamma 1 --lam 0.95]
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ares_data  # noqa: E402

TYPES = ["BLUE_INPUT", "BUILD_CARD", "BUILD_INPUT", "BUILD_PAYMENT", "DISCARD_CARDS", "DRAFT_CARDS",
         "MULLIGAN", "PERFORM_BLUE_ACTION", "PICK_CORPORATION", "PICK_PHASE", "SELL_CARDS",
         "SELL_CARDS_LAST_ROUND", "STANDARD_ACTION", "UNMI_RT"]


def load_value_params(directory):
    meta = json.load(open(os.path.join(directory, "model.json"), encoding="utf-8"))
    if meta.get("kind") == "value_mlp_residual":
        raise SystemExit(f"{directory}: residual model unsupported; refusing raw scoring")
    if meta.get("kind") not in (None, "value_mlp"):
        raise SystemExit(f"{directory}: unsupported value model kind {meta.get('kind')!r}")
    target = meta.get("target", "margin")
    if target not in ("margin", "outcome"):
        raise SystemExit(f"{directory}: unsupported value target {target!r} for GAE")
    raw = np.fromfile(os.path.join(directory, "weights.bin"), dtype="<f4")
    obs, (h1, h2), clip = meta["obsSize"], meta["hidden"], float(meta["clip"])
    pos = 0

    def take(n):
        nonlocal pos
        chunk = raw[pos:pos + n]
        pos += n
        return chunk

    return {"mean": take(obs), "std": take(obs), "w1": take(h1 * obs).reshape(h1, obs), "b1": take(h1),
            "w2": take(h2 * h1).reshape(h2, h1), "b2": take(h2), "w3": take(h2), "b3": take(1), "clip": clip,
            "target": target, "directory": directory}


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -40.0, 40.0)))


def validate_targets(model_targets, reward_target):
    """The critic and the reward must be in the same units (audit L903/L913)."""
    unique = sorted(set(model_targets))
    if len(unique) != 1:
        raise SystemExit("GAE value ensemble mixes targets %s; use one homogeneous target" % unique)
    if unique[0] != reward_target:
        raise SystemExit("GAE --target %s needs a %s-trained critic, got %s; mixing raw margin/20 with outcome "
                         "probabilities (or vice versa) is invalid" % (reward_target, reward_target, unique[0]))
    return unique[0]


def value_for_reward(raw, reward_target):
    """V(s) in the reward's units: probability for outcome, margin/20 for margin."""
    return sigmoid(raw) if reward_target == "outcome" else raw


def raw_value(obs, v, batch=8192):
    out = []
    for i in range(0, len(obs), batch):
        x = obs[i:i + batch].astype(np.float32)
        z = np.clip((x - v["mean"]) / v["std"], -v["clip"], v["clip"])
        h1 = np.maximum(z @ v["w1"].T + v["b1"], 0)
        h2 = np.maximum(h1 @ v["w2"].T + v["b2"], 0)
        out.append(h2 @ v["w3"] + v["b3"])
    return np.concatenate(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--value", required=True, help="comma-separated value model dirs; raw outputs are averaged")
    ap.add_argument("--out", required=True)
    ap.add_argument("--target", choices=["margin", "outcome"], default="margin")
    ap.add_argument("--gamma", type=float, default=1.0)
    ap.add_argument("--lam", type=float, default=0.95)
    ap.add_argument("--margin-scale", type=float, default=20.0)
    args = ap.parse_args()

    values = [load_value_params(d.strip()) for d in args.value.split(",")]
    validate_targets([v["target"] for v in values], args.target)
    games, seats, steps, vs = [], [], [], []
    terminal = {}
    for t in TYPES:
        paths = ares_data.chunk_paths(args.data, t)
        for p in paths:
            _, rows = ares_data.read_decisions(p)
            if len(rows) == 0:
                continue
            obs = rows["obs"].astype(np.float32)
            v = value_for_reward(np.mean([raw_value(obs, m) for m in values], axis=0), args.target)
            g = rows["game"].astype(np.int64)
            s = rows["seat"].astype(np.int64)
            st = rows["step"].astype(np.int64)
            games.append(g); seats.append(s); steps.append(st); vs.append(v.astype(np.float32))
            for i in range(len(rows)):
                key = (int(g[i]), int(s[i]))
                if key not in terminal:
                    terminal[key] = (float(rows["margin"][i]) / args.margin_scale
                                     if args.target == "margin" else float(rows["outcome"][i]))
    games = np.concatenate(games); seats = np.concatenate(seats)
    steps = np.concatenate(steps); vs = np.concatenate(vs)
    print(f"rows {len(games)}, games/seat {len(terminal)}")

    order = np.lexsort((steps, seats, games))
    games, seats, steps, vs = games[order], seats[order], steps[order], vs[order]
    A = np.zeros(len(vs), dtype=np.float32)
    # walk each (game, seat) trajectory backwards
    start = 0
    n = len(games)
    while start < n:
        end = start + 1
        while end < n and games[end] == games[start] and seats[end] == seats[start]:
            end += 1
        g, s = int(games[start]), int(seats[start])
        r = terminal.get((g, s), 0.0)
        gae = 0.0
        for i in range(end - 1, start - 1, -1):
            next_v = vs[i + 1] if i + 1 < end else 0.0
            delta = (r if i == end - 1 else 0.0) + args.gamma * next_v - vs[i]
            gae = delta + args.gamma * args.lam * gae
            A[i] = gae
        start = end

    np.savez_compressed(args.out, game=games, seat=seats, step=steps, advantage=A)
    print(f"advantage mean {A.mean():+.3f}, std {A.std():.3f}, p05 {np.percentile(A,5):+.3f}, p95 {np.percentile(A,95):+.3f}")
    print(f"saved {args.out}")


if __name__ == "__main__":
    main()
