"""Win probability as a function of the ACTUAL final margin: "he is up 39 points, what should the display say?"

The owner's complaint (02/12): the agent won 112-73 and the UI showed 93%. This prints, for one or more critlcs, the mean
predicted probability in bands of the REAL final score difference, so the display can be judged where a human actually
looks at it - at the end of a won game.

    py -3 ml/probability_by_margin.py --pack C:/ares/pack/it1 \
        --model margin=value_1_dir,value_2_dir,value_3_dir --margin-scale 20 \
        --model outcome=C:/ares/runs/value/outcome_it1_s1

`margin_scale` applies a logistic to the model's output; an outcome-trained model needs `--margin-scale 0` style handling:
pass `outcome` models with `--margin-scale 0` (name it in the spec: NAME=dirs[:scale]).
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402
import value_calibration  # noqa: E402
import win_probability as wp  # noqa: E402

BANDS = [(-10_000, -40), (-40, -20), (-20, -10), (-10, 0), (0, 10), (10, 20), (20, 40), (40, 10_000)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--type", default="PICK_PHASE")
    parser.add_argument("--model", action="append", required=True,
                        help="NAME=dir1,dir2[|a|b] - the ensemble, then optional sigmoid coefficients (default: identity "
                             "for outcome models, 1.83/-0.29 for margin models)")
    parser.add_argument("--max-rows", type=int, default=60000)
    args = parser.parse_args()

    manifest = ares_data.open_pack(args.pack)
    data = ares_data.open_packed_type(args.pack, args.type, manifest)
    obs = np.asarray(data["obs"], dtype=np.float32)
    outcome = np.asarray(data["outcome"], dtype=np.float64)
    margin = np.asarray(data["margin"], dtype=np.float64)
    games = np.asarray(data["game"])
    if args.max_rows and len(outcome) > args.max_rows:
        keep = np.arange(0, len(outcome), int(np.ceil(len(outcome) / args.max_rows)))
        obs, outcome, margin, games = obs[keep], outcome[keep], margin[keep], games[keep]

    unique = np.unique(games)
    test = ~np.isin(games, unique[::2])  # keep the game dtype (L1027 uint64/float64 split class)
    print(f"{os.path.basename(args.pack)}: {len(outcome)} {args.type} rows, held-out {int(test.sum())} rows "
          f"over {len(unique) - len(unique[::2])} games")

    rows = []
    for spec in args.model:
        name, rest = spec.split("=", 1)
        # NOT a colon separator: Windows paths carry one ("C:/ares/..."). The coefficients are trailing `|a|b`.
        if "|" in rest:
            head, a_text, b_text = rest.split("|")[:3]
            paths = [path for path in head.split(",") if path]
            coefficients = (float(a_text), float(b_text))
        else:
            paths = [path for path in rest.split(",") if path]
            coefficients = None
        models = [value_calibration.load(path) for path in paths]
        logit = value_calibration.ensemble_logits(models, obs)
        if coefficients is None:
            coefficients = (1.0, 0.0) if "outcome" in name.lower() else (1.83, -0.29)
        probability = wp.sigmoid(coefficients[0] * logit + coefficients[1])
        rows.append((name, probability, coefficients, len(paths)))
        print(f"  {name:10s} ({len(paths)} model(s), mapping {coefficients[0]:.2f}*x {coefficients[1]:+.2f}) "
              f"held-out Brier {wp.brier(probability[test], outcome[test]):.4f} "
              f"AUC {wp.auc(logit[test], outcome[test]):.3f}")

    print(f"\n{'actual final margin':>22} {'rows':>6} " + " ".join(f"{name:>10s}" for name, *_ in rows))
    for low, high in BANDS:
        sel = (margin >= low) & (margin < high)
        if sel.sum() < 20:
            continue
        label = f"{low:+d}..{high:+d}" if abs(low) < 10_000 and abs(high) < 10_000 else (
            f"<= {high:+d}" if low < -9000 else f">= {low:+d}")
        print(f"{label:>22} {int(sel.sum()):>6} " + " ".join(
            f"{probability[sel].mean() * 100:>9.1f}%" for _, probability, _, _ in rows))

    print("\nthe owner's case: a +39 margin should read close to 100 %")
    sel = (margin >= 35) & (margin < 45)
    if sel.sum():
        print(f"  rows with a final margin in [35, 45): {int(sel.sum())}, " + ", ".join(
            f"{name} {probability[sel].mean() * 100:.1f}%" for name, probability, _, _ in rows))


if __name__ == "__main__":
    main()
