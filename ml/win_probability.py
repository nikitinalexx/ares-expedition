"""How accurate is the win probability the UI shows, and can it be made more accurate?

The GameController line `float agentProbability = onePlySearch.winProbability(game, aiComputer)` shows
`sigmoid(1.76 * logit - 0.83)`, where `logit` is the mean of the trio's raw output. The critics are trained with
`--target margin`, so their raw output is a predicted SCORE DIFFERENCE divided by the trainer's `margin_scale` (20) - not a
log-odds. That is why a plain `sigmoid(logit)` is wrong, and why a two-coefficient map was fitted. The owner's question
(02/12): "can we compute and display it more precisely - e.g. just the value, is that accurate enough?"

This answers it in the only honest way: on held-out GAMES (rows inside a game are not independent), report Brier, log-loss
and AUC for
  * `sigmoid(logit)` - the raw value (what "just use the value" would show),
  * the deployed pair (1.76, -0.83),
  * a pair REFITTED on today's corpus,
  * an isotonic (monotone) map fitted on the same rows - the most any monotone map can get out of this signal.
If the deployed pair is already at the isotonic Brier, the display is as accurate as the critic allows and the remaining
error is the critic's, not the formula's.

    py -3 ml/win_probability.py --data C:/ares/data/h2h --models <trio dirs> --margin-scale 20
    py -3 ml/win_probability.py --pack C:/ares/pack/it1 --models <trio dirs> --margin-scale 20 --type PICK_PHASE
"""
import argparse
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402
import value_calibration  # noqa: E402

DEPLOYED = (1.76, -0.83)


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


def brier(p, y):
    return float(np.mean((p - y) ** 2))


def log_loss(p, y):
    p = np.clip(p, 1e-9, 1 - 1e-9)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def auc(scores, labels):
    """Rank AUC; a monotone map cannot change it, so it measures the SIGNAL, not the mapping."""
    order = np.argsort(scores)
    ranks = np.empty(len(scores), dtype=np.float64)
    sorted_scores = scores[order]
    start = 0
    for index in range(1, len(scores) + 1):
        if index == len(scores) or sorted_scores[index] != sorted_scores[start]:
            ranks[order[start:index]] = (start + 1 + index) / 2.0
            start = index
    positives = labels > 0.5
    n_pos, n_neg = int(positives.sum()), int((~positives).sum())
    if not n_pos or not n_neg:
        return float("nan")
    return float((ranks[positives].sum() - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg))


def fit_logistic(x, y, iterations=200):
    """(a, b) for sigmoid(a*x + b) by Newton on the log-likelihood."""
    a, b = 1.0, 0.0
    for _ in range(iterations):
        p = sigmoid(a * x + b)
        weight = p * (1 - p)
        gradient = np.array([np.sum((p - y) * x), np.sum(p - y)])
        hessian = np.array([[np.sum(weight * x * x), np.sum(weight * x)],
                            [np.sum(weight * x), np.sum(weight)]]) + 1e-9 * np.eye(2)
        step = np.linalg.solve(hessian, gradient)
        a -= step[0]
        b -= step[1]
        if np.max(np.abs(step)) < 1e-10:
            break
    return float(a), float(b)


def fit_isotonic(x, y, bins=25):
    """(edges, values): a monotone step curve fitted by pooling adjacent violators, for the ceiling of any monotone map."""
    order = np.argsort(x)
    xs, ys = x[order], y[order]
    groups = np.array_split(np.arange(len(xs)), bins)
    means = np.asarray([ys[group].mean() for group in groups], dtype=np.float64)
    weights = np.asarray([len(group) for group in groups], dtype=np.float64)
    centres = np.asarray([xs[group].mean() for group in groups], dtype=np.float64)
    # pool adjacent violators
    blocks = [[means[i], weights[i], centres[i]] for i in range(len(means))]
    merged = True
    while merged:
        merged = False
        for i in range(len(blocks) - 1):
            if blocks[i][0] > blocks[i + 1][0] + 1e-12:
                total_w = blocks[i][1] + blocks[i + 1][1]
                value = (blocks[i][0] * blocks[i][1] + blocks[i + 1][0] * blocks[i + 1][1]) / total_w
                centre = (blocks[i][2] * blocks[i][1] + blocks[i + 1][2] * blocks[i + 1][1]) / total_w
                blocks[i:i + 2] = [[value, total_w, centre]]
                merged = True
                break
    return np.asarray([block[2] for block in blocks]), np.asarray([block[0] for block in blocks])


def apply_isotonic(edges, values, x):
    return np.interp(x, edges, values, left=values[0], right=values[-1])


def load_rows(args):
    if args.pack:
        manifest = ares_data.open_pack(args.pack)
        data = ares_data.open_packed_type(args.pack, args.type, manifest)
        return (np.asarray(data["obs"], dtype=np.float32), np.asarray(data["outcome"], dtype=np.float64),
                np.asarray(data["game"]))
    import glob
    files = sorted(glob.glob(os.path.join(args.data, f"{args.type}.*.ares")))
    if not files:
        raise SystemExit(f"no {args.type} chunks in {args.data}")
    obs, won, games = [], [], []
    for path in files:
        _, chunk = ares_data.read_decisions(path)
        obs.append(np.asarray(chunk["obs"], dtype=np.float32))
        won.append(np.asarray(chunk["outcome"], dtype=np.float64))
        games.append(np.asarray(chunk["game"]))
    return np.concatenate(obs), np.concatenate(won), np.concatenate(games)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", default="")
    parser.add_argument("--pack", default="")
    parser.add_argument("--models", required=True, help="comma-separated trio")
    parser.add_argument("--type", default="PICK_PHASE")
    parser.add_argument("--margin-scale", type=float, default=20.0)
    parser.add_argument("--max-rows", type=int, default=0,
                        help="keep every k-th row when the corpus is large (the split is still by game)")
    args = parser.parse_args()
    if not args.data and not args.pack:
        raise SystemExit("pass --data DIR or --pack DIR")

    models = [value_calibration.load(path.strip()) for path in args.models.split(",") if path.strip()]
    obs, won, games = load_rows(args)
    if args.max_rows and len(won) > args.max_rows:
        stride = int(np.ceil(len(won) / args.max_rows))
        keep = np.arange(0, len(won), stride)
        obs, won, games = obs[keep], won[keep], games[keep]
    logit = value_calibration.ensemble_logits(models, obs)
    margin = logit * args.margin_scale

    unique_games = np.unique(games)
    train_games = unique_games[::2]  # keep the game dtype (L1027 uint64/float64 split class)
    train = np.isin(games, train_games)
    test = ~train
    if test.sum() < 100 or train.sum() < 100:
        raise SystemExit(f"split too small: {int(train.sum())} train / {int(test.sum())} test rows")

    x_train, y_train = logit[train], won[train]
    x_test, y_test = logit[test], won[test]
    a, b = fit_logistic(x_train, y_train)
    edges, values = fit_isotonic(x_train, y_train)

    print(f"{args.pack or args.data}: {len(won)} {args.type} rows over {len(unique_games)} games "
          f"({int(train.sum())} train / {int(test.sum())} test rows)")
    print(f"  actual win rate {won.mean() * 100:.1f} %, mean predicted margin {margin.mean():+.1f} points")
    print(f"\n  {'mapping':28s} {'Brier':>7} {'log-loss':>9} {'AUC':>6}   (held-out games)")
    candidates = [("raw value: sigmoid(logit)", 1.0, 0.0),
                  (f"deployed ({DEPLOYED[0]:.2f}, {DEPLOYED[1]:.2f})", *DEPLOYED),
                  (f"refitted ({a:.2f}, {b:.2f})", a, b)]
    for name, aa, bb in candidates:
        p = sigmoid(aa * x_test + bb)
        print(f"  {name:28s} {brier(p, y_test):>7.4f} {log_loss(p, y_test):>9.4f} {auc(x_test, y_test):>6.3f}")
    p_iso = apply_isotonic(edges, values, x_test)
    print(f"  {'isotonic (monotone ceiling)':28s} {brier(p_iso, y_test):>7.4f} {log_loss(p_iso, y_test):>9.4f} "
          f"{auc(x_test, y_test):>6.3f}")

    print("\n  reliability of the deployed pair on held-out games:")
    p = sigmoid(DEPLOYED[0] * x_test + DEPLOYED[1])
    for low, high in ((0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.01)):
        sel = (p >= low) & (p < high)
        if sel.sum() > 20:
            print(f"    shown {low * 100:>3.0f}-{min(high, 1) * 100:>3.0f} %: {int(sel.sum()):>5} rows, "
                  f"shown {p[sel].mean() * 100:>5.1f} %, actually won {y_test[sel].mean() * 100:>5.1f} %")

    print("\n  ceiling check: Brier of a constant prediction at the base rate "
          f"{brier(np.full_like(y_test, y_test.mean()), y_test):.4f} (a mapping that knows nothing)")


if __name__ == "__main__":
    main()
