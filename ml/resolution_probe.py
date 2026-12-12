"""Resolution gate for a value: does it still SEE a difference at the top of a monotone dimension?

The owner's concern (30/11): NETWORK's strength was telling 200 from 300 coins; any compression that flattens that is a
defect. This probe changes ONE column at fixed states and reports the marginal dV per step, so a saturating curve is visible
without any training. It is a GATE, not an acceptance: the league still decides whether a scale change helps the player.

For each dimension it prints the raw step, the input at the largest step (to compare with the clip), the slope per step and
the ratio of the top slope to the first - the review's criterion is >= 0.6 for money.

    py -3 ml/resolution_probe.py --model D:/ares/bundles/2026-11-27_five_it1/models/value_1 --pack C:/ares/pack/gate_off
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

# column -> (steps in raw units, the raw unit per one point of the column's internal scale)
# The steps must stay INSIDE the training distribution: a probe at 40 heat when the corpus never exceeds 5 is measuring
# extrapolation, not resolution (measured: heat max 5, plants max 6, mc p99 173 in rand20k). Ranges below are the observed
# ranges of the reference corpus, so the slopes answer "can the value tell these states apart", not "what does it guess
# outside its data".
# The divisor of each column is the encoder's own scale (ObservationBuilder divides the raw value by
# AiConstants.NORMALIZATION_VECTOR[column]): mc / 400, plants / 100, heat / 100. The probe must use these, not a guess -
# guessing 10 for heat made "5 heat" out of a corpus that actually holds up to 50 (the third scale error of the day).
DIMENSIONS = {
    "mc": (list(range(40, 440, 40)), 400.0),
    "plants": (list(range(10, 70, 10)), 100.0),
    "heat": (list(range(10, 60, 10)), 100.0),
    "score:my_winning_points": (list(range(10, 90, 10)), 1.0),
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--pack", required=True)
    parser.add_argument("--type", default="PICK_PHASE")
    parser.add_argument("--rows", type=int, default=4000)
    parser.add_argument("--names", default="C:/ares/tmp/obs_names.json")
    args = parser.parse_args()

    names = json.load(open(args.names, encoding="utf-8"))
    index = {str(n): i for i, n in enumerate(names)}
    model = value_oracle.load(args.model)
    data = ares_data.open_packed_type(args.pack, args.type, ares_data.open_pack(args.pack))
    total = len(data["obs"])
    take = np.linspace(0, total - 1, min(args.rows, total)).astype(np.int64)
    obs = np.asarray(data["obs"][take], dtype=np.float64)
    print(f"{args.model} on {args.pack}: {len(obs)} states, self-check {model.check()}")
    print(f"{'dimension':26s} {'step':>6s} {'input':>8s} {'dV':>9s} {'slope':>9s}")
    print("(step is the RAW game quantity: mc coins, plants, heat, printed points)")
    for name, (steps, unit) in DIMENSIONS.items():
        if name not in index:
            print(f"{name:26s} (no column)")
            continue
        column = index[name]
        base = obs.copy()
        base[:, column] = 0.0
        previous = model(base)
        first_slope = None
        slopes = []
        for step in steps:
            probe = obs.copy()
            probe[:, column] = step / unit
            value = model(probe)
            delta = float((value - previous).mean())
            slope = delta / (steps[1] - steps[0]) if len(steps) > 1 else delta
            slopes.append(slope)
            if first_slope is None:
                first_slope = slope
            print(f"{name:26s} {step:6d} {step / unit:8.3f} {delta:+9.4f} {slope:+9.5f}")
            previous = value
        if first_slope and abs(first_slope) > 1e-9:
            print(f"{'':26s} top/first slope ratio {slopes[-1] / first_slope:.2f} "
                  f"({'flat' if slopes[-1] / first_slope < 0.6 else 'ok'})")


if __name__ == "__main__":
    main()
