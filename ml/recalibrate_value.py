"""Fix the value's compressed absolute scale (L403/L406) by folding a recalibration into the output layer.

Measured: the champion's margin is monotone in the true lead but compressed ~2x and shifted by ~-6 points (a 15-25 point
lead is priced +1.4, a >=25 lead +7.3). The search only compares candidates, so its play is fine; everything ABSOLUTE is
wrong - the displayed win chance, `junkMargin=50`, any stop/build threshold.

A linear map `margin = a * (V*20) + c` is fitted by least squares on the corpus and folded into the exported model:
w3 *= a and b3 = a*b3 + c. The network's ranking is untouched (a > 0), and no inference code changes.

    py -3 ml/recalibrate_value.py --model D:/ares/bundles/2026-11-27_five_it1/models/value_1 --pack C:/ares/pack/rand20k --out C:/ares/runs/value/recal_s1
"""
import argparse
import json
import os
import shutil
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402
import value_oracle  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--pack", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--type", default="PICK_PHASE")
    parser.add_argument("--rows", type=int, default=200000)
    parser.add_argument("--margin-scale", type=float, default=20.0)
    args = parser.parse_args()

    model = value_oracle.load(args.model)
    data = ares_data.open_packed_type(args.pack, args.type, ares_data.open_pack(args.pack))
    total = len(data["obs"])
    take = np.linspace(0, total - 1, min(args.rows, total)).astype(np.int64)
    obs = np.asarray(data["obs"][take], dtype=np.float64)
    margin = np.asarray(data["margin"][take], dtype=np.float64)
    predicted = model(obs) * args.margin_scale
    design = np.column_stack([predicted, np.ones(len(predicted))])
    (a, c), *_ = np.linalg.lstsq(design, margin, rcond=None)
    print(f"{args.model} on {args.pack}: {len(obs)} rows")
    print(f"  fitted: margin = {a:.3f} * (V*{args.margin_scale:.0f}) + {c:.3f}")

    # Fold into the output layer: out = w3 . h + b3 -> (a*w3) . h + (a*b3 + c/scale)
    os.makedirs(args.out, exist_ok=True)
    for name in ("weights.bin", "model.json", "reference.json", "model.pt"):
        source = os.path.join(args.model, name)
        if os.path.exists(source):
            shutil.copy2(source, os.path.join(args.out, name))

    # Rewrite weights.bin: the layout is mean|std|w1|b1|w2|b2|w3|b3 (value_weight_layout).
    weights = np.fromfile(os.path.join(args.model, "weights.bin"), dtype="<f4")
    meta = json.load(open(os.path.join(args.model, "model.json"), encoding="utf-8"))
    n = meta["obsSize"]
    h1, h2 = meta["hidden"]
    pos_w3 = n + n + h1 * n + h1 + h2 * h1 + h2
    pos_b3 = pos_w3 + h2
    weights[pos_w3:pos_b3] = weights[pos_w3:pos_b3] * a
    # b3 is in margin/scale units: the intercept c is in margin points, so divide by the target scale
    weights[pos_b3] = weights[pos_b3] * a + c / args.margin_scale
    weights.tofile(os.path.join(args.out, "weights.bin"))

    import hashlib
    raw = open(os.path.join(args.out, "weights.bin"), "rb").read()
    meta["weightsSha256"] = hashlib.sha256(raw).hexdigest()
    meta["recalibration"] = {"a": float(a), "c": float(c), "pack": args.pack, "rows": int(len(obs))}
    json.dump(meta, open(os.path.join(args.out, "model.json"), "w", encoding="utf-8"), indent=1)

    # The reference logits must match the new weights: recompute them.
    reference = json.load(open(os.path.join(args.out, "reference.json"), encoding="utf-8"))
    inputs = np.asarray(reference["inputs"], dtype=np.float64)
    reference["logits"] = (value_oracle.ValueModel(args.out)(inputs)).tolist()
    json.dump(reference, open(os.path.join(args.out, "reference.json"), "w"), indent=1)
    check = value_oracle.ValueModel(args.out).check()
    print(f"  written to {args.out}; reference self-check {check:.3e}")


if __name__ == "__main__":
    main()
