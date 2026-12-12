"""Where does the aggregate reader mis-calibrate? (the review's next experiment, first half)

The value is an aggregate reader (L347/L351). The question that can still reopen the card line is whether some REGION of the
game is badly calibrated - a region where V's reading of the position does not match the final margin, i.e. where the
aggregates it relies on do not tell the truth. If such a region exists and a card menu lives there, forcing an alternative
card there is the only test that turns representation into play: a paired fork (same world, K worlds) in that region.

This script builds the map only (no training, no new games): for every region, R2 of margin ~ V (linear), slope, bias and
AUC. The worst region is then the fork target.

    py -3 ml/region_calibration.py --pack C:/ares/pack/gate_off --model D:/ares/bundles/2026-11-27_five_it1/models/value_1 --names C:/ares/tmp/obs_names.json --type BUILD_CARD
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


def auc(scores, labels):
    order = np.argsort(scores)
    ranks = np.empty(len(scores), dtype=np.float64)
    ranks[order] = np.arange(1, len(scores) + 1)
    positive = labels > 0.5
    n_pos, n_neg = int(positive.sum()), int((~positive).sum())
    if not n_pos or not n_neg:
        return float("nan")
    return float((ranks[positive].sum() - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg))


def fit(x, y):
    if len(x) < 50 or np.std(x) < 1e-9:
        return None
    design = np.column_stack([np.ones(len(x)), x])
    beta, *_ = np.linalg.lstsq(design, y, rcond=None)
    pred = design @ beta
    ss_res = float(((y - pred) ** 2).sum())
    ss_tot = float(((y - y.mean()) ** 2).sum())
    return {"n": len(x), "r2": 1 - ss_res / ss_tot if ss_tot > 0 else float("nan"),
            "slope": float(beta[1]), "bias": float(y.mean() - pred.mean()), "auc": auc(x, (y > 0).astype(float))}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--names", required=True)
    parser.add_argument("--type", default="BUILD_CARD")
    parser.add_argument("--rows", type=int, default=200000)
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    names = json.load(open(args.names, encoding="utf-8"))
    column = {str(n): i for i, n in enumerate(names)}
    model = value_oracle.load(args.model)
    data = ares_data.open_packed_type(args.pack, args.type, ares_data.open_pack(args.pack))
    total = len(data["obs"])
    take = np.linspace(0, total - 1, min(args.rows, total)).astype(np.int64)
    obs = np.asarray(data["obs"][take], dtype=np.float64)
    margin = np.asarray(data["margin"][take], dtype=np.float64)
    values = model(obs)
    print(f"{args.pack} {args.type}: {len(obs)} rows; model self-check {model.check()}; "
          f"V SD {values.std():.3f}, margin SD {margin.std():.2f}")

    def col(name, default=0.0):
        return obs[:, column[name]] if name in column else np.full(len(obs), default)

    regions = {
        "turns": col("turns") if "turns" in column else np.zeros(len(obs)),
        "mc": col("mc"),
        "hand": col("hand:cards/10"),
        "table": col("blue_cards_count"),
        "tr": col("ctx:my_terraforming_rating") if "ctx:my_terraforming_rating" in column else None,
    }
    overall = fit(values, margin)
    print(f"ALL: n {overall['n']}, R2 {overall['r2']:.3f}, slope {overall['slope']:.2f}, AUC {overall['auc']:.3f}")
    worst = None
    for name, values_axis in regions.items():
        if values_axis is None:
            continue
        edges = np.quantile(values_axis, [0, 0.25, 0.5, 0.75, 1.0])
        edges = np.unique(np.round(edges, 3))
        for i in range(len(edges) - 1):
            lo, hi = edges[i], edges[i + 1]
            mask = (values_axis >= lo) & (values_axis <= hi) if i == len(edges) - 2 else (values_axis >= lo) & (values_axis < hi)
            if mask.sum() < 200:
                continue
            result = fit(values[mask], margin[mask])
            if result is None:
                continue
            label = f"{name} [{lo:g},{hi:g}]"
            print(f"  {label:22s} n {result['n']:6d}  R2 {result['r2']:.3f}  slope {result['slope']:+6.2f}  "
                  f"bias {result['bias']:+6.2f}  AUC {result['auc']:.3f}")
            score = (1 - result["r2"]) * np.log(result["n"])
            if worst is None or score > worst[0]:
                worst = (score, label, result)
    if worst:
        print(f"WORST REGION by (1-R2)*log n: {worst[1]} -> R2 {worst[2]['r2']:.3f}, slope {worst[2]['slope']:.2f}, "
              f"AUC {worst[2]['auc']:.3f}, n {worst[2]['n']}")
    if args.out:
        json.dump({"overall": overall, "worst": worst[1] if worst else None},
                  open(args.out, "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
