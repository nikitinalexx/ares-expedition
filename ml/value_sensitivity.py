"""Where does the value's output come from: the aggregate table, the hand summary, or single card bits?

The owner's point (29/11): a single card's own effect is small because by the end there are dozens of cards on the table, and
the value's job is exactly that SUM - "it is sensitive enough, in the world it knows, to give a clear outcome for everything
on the table, including individual effects". This measures it instead of arguing it: how much of the value's OUTPUT
variation each block of the input explains, on real pack rows.

Blocks (from ObservationBuilder.names()):
  * context  - ctx:*, score, planet, phase, tags, incomes, counts: the aggregate world;
  * table    - cards:my_blue_* (a built blue card is a bit on the table);
  * hand     - cards:in_my_hand_* (the identity bits, masked in training);
  * handsum  - hand:cards, colours, tags, prices, affordable: the summary of the hand.

A high R2 for `context` and ~0 for `hand` is the measured form of "the value reads the situation, not the card". Note what
this can and cannot say: it compares INPUT BLOCKS, not card values; a block can matter while each of its columns is tiny.

    py -3 ml/value_sensitivity.py --pack C:/ares/pack/gate_off --model C:/ares/runs/value/gate_off_s1 --names C:/ares/tmp/obs_names.json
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


def block_of(name):
    name = str(name)
    if name.startswith("cards:in_my_hand_"):
        return "hand"
    if name.startswith("cards:my_blue_"):
        return "table"
    if name.startswith("hand:") or name.startswith("hand_"):
        return "handsum"
    return "context"


def r2(X, y):
    if X.shape[1] == 0:
        return 0.0
    design = np.column_stack([np.ones(len(y)), X])
    beta, *_ = np.linalg.lstsq(design, y, rcond=None)
    pred = design @ beta
    ss_res = float(((y - pred) ** 2).sum())
    ss_tot = float(((y - y.mean()) ** 2).sum())
    return 1.0 - ss_res / ss_tot if ss_tot > 0 else 0.0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--names", required=True)
    parser.add_argument("--type", default="PICK_PHASE")
    parser.add_argument("--rows", type=int, default=60000)
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    names = json.load(open(args.names, encoding="utf-8"))
    groups = {}
    for i, name in enumerate(names):
        groups.setdefault(block_of(name), []).append(i)
    model = value_oracle.load(args.model)
    data = ares_data.open_packed_type(args.pack, args.type, ares_data.open_pack(args.pack))
    total = len(data["obs"])
    take = np.linspace(0, total - 1, min(args.rows, total)).astype(np.int64)
    obs = np.asarray(data["obs"][take], dtype=np.float64)
    values = model(obs)
    print(f"{args.pack} {args.type}: {len(obs)} rows; model self-check {model.check()}")
    print(f"V: mean {values.mean():.3f}, SD {values.std():.3f}")
    result = {}
    for name, cols in sorted(groups.items()):
        print(f"  {name:8s} {len(cols):4d} columns, R2 alone {r2(obs[:, cols], values):.3f}")
        result[name] = {"columns": len(cols), "r2": round(r2(obs[:, cols], values), 4)}
    everything = np.arange(len(names))
    print(f"  all      {len(names):4d} columns, R2 {r2(obs, values):.3f}")
    for name, cols in sorted(groups.items()):
        rest = np.array([c for c in everything if c not in set(cols)])
        print(f"  without {name:8s}: R2 {r2(obs[:, rest], values):.3f} "
              f"(drop {r2(obs, values) - r2(obs[:, rest], values):.3f})")
    result["all"] = round(r2(obs, values), 4)
    if args.out:
        json.dump(result, open(args.out, "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
