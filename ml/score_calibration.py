"""Is the value CALIBRATED on the scoreboard? (the owner's game, 30/11)

He led 36-11 at turn 18 and the player showed a 54 % chance. That is a calibration question with a corpus answer: on the
champion's own corpus, what happens to players who lead by 25 points at that stage, and what does the value say about them?
If the corpus says 90 % and the value says 54 %, the model is miscalibrated where it matters most (the scoreboard), and the
owner's profile (a rare income mix) is the likely cause.

    py -3 ml/score_calibration.py --pack C:/ares/pack/rand20k --model D:/ares/bundles/2026-11-27_five_it1/models/value_1
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402
import value_oracle  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--names", default="C:/ares/tmp/obs_names.json")
    parser.add_argument("--type", default="PICK_PHASE")
    parser.add_argument("--rows", type=int, default=200000)
    parser.add_argument("--min-score", type=float, default=25.0)
    args = parser.parse_args()

    names = json.load(open(args.names, encoding="utf-8"))
    index = {str(n): i for i, n in enumerate(names)}
    mine = index["score:my_winning_points"]
    theirs = index["score:opponent_winning_points"]
    model = value_oracle.load(args.model)
    data = ares_data.open_packed_type(args.pack, args.type, ares_data.open_pack(args.pack))
    total = len(data["obs"])
    take = np.linspace(0, total - 1, min(args.rows, total)).astype(np.int64)
    obs = np.asarray(data["obs"][take], dtype=np.float64)
    margin = np.asarray(data["margin"][take], dtype=np.float64)
    lead = obs[:, mine] - obs[:, theirs]
    values = model(obs)
    # win+half-draw score; a drawn game is 0.5, not a loss (owner objective/win-rate convention)
    win = np.where(margin > 0, 1.0, np.where(margin < 0, 0.0, 0.5))
    print(f"{args.pack}: {len(obs)} rows, self-check {model.check()}")
    print(f"{'lead':>12s} {'rows':>7s} {'V mean':>8s} {'P(win)':>8s}  {'gap':>7s}")
    edges = [-999, -25, -15, -8, -3, 3, 8, 15, 25, 999]
    for lo, hi in zip(edges[:-1], edges[1:]):
        mask = (lead >= lo) & (lead < hi)
        if mask.sum() < 100:
            continue
        v = values[mask].mean()
        # the value is a logit-like score; convert to probability the same way the UI does if it is a logit
        p_model = 1.0 / (1.0 + np.exp(-v))
        p_real = win[mask].mean()
        print(f"[{lo:4.0f},{hi:4.0f}) {int(mask.sum()):7d} {v:+8.3f} {p_real:8.2f}  {p_model - p_real:+7.2f}")
    big = lead >= args.min_score
    if big.sum() > 50:
        v = values[big]
        print(f"\nlead >= {args.min_score:.0f}: {int(big.sum())} rows, mean logit {v.mean():+.3f}, "
              f"mean P(win) from the value {1.0 / (1.0 + np.exp(-v.mean())):.2f}, "
              f"realised win rate {win[big].mean():.2f}")


if __name__ == "__main__":
    main()
