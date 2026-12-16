"""Does the critic price the opponent's engine by its SIZE or by its COMPOSITION? (owner, 05/12 evening)

The owner: "the number of blue cards says nothing - strength comes from specific combinations, some cards are stronger than
others". The observation DOES carry the identities (`cards:opponent_blue_<Name>`, 83 columns) and a quality proxy
(`ctx:opponent_activated_blue_cards`, `ctx:opponent_blue_red_builds`), so this is a question about what the deployed critic
learned, not about what it can see.

Two readings, both on the champion's own corpus:
  * the ACTUAL outcome: among rows with the same opponent blue COUNT, does the win rate move with the quality proxy?
  * the CRITIC: regress the trio's mean value on the same features and compare standardized effects - if the count dominates
    and the quality proxy adds nothing, the player prices quantity, not engines.

    py -3 ml/engine_quality.py --pack C:/ares/pack/it3
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402
import value_rows  # noqa: E402

BLOCK = 20_000
NAMES = json.load(open("D:/ares/tmp/names_now.json", encoding="utf-8"))
INDEX = {name: position for position, name in enumerate(NAMES)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--value", default="D:/ares/bundles/2026-12-05_phase1/models")
    args = parser.parse_args()

    manifest = ares_data.open_pack(args.pack)
    data = ares_data.open_packed_type(args.pack, "PICK_PHASE", manifest)
    rows = len(data["obs"])
    mine = INDEX["blue_cards_count"]
    theirs = INDEX["op_blue_cards_count"]
    their_acts = INDEX["ctx:opponent_activated_blue_cards"]
    their_builds = INDEX["ctx:opponent_blue_red_builds"]
    rounds = INDEX["extra:round/40"]
    frames = []
    for start in range(0, rows, BLOCK):
        stop = min(start + BLOCK, rows)
        obs = np.asarray(data["obs"][start:stop], dtype=np.float32)
        frames.append((obs[:, [mine, theirs, their_acts, their_builds, rounds]],
                       np.asarray(data["outcome"][start:stop], dtype=np.float64)))
    features = np.concatenate([part[0] for part in frames])
    outcome = np.concatenate([part[1] for part in frames])
    print(f"{os.path.basename(args.pack)}: {len(features)} phase rows")
    my_blue = (features[:, 0] * 25).round().astype(int)
    their_blue = (features[:, 1] * 25).round().astype(int)
    their_activated = features[:, 2]
    their_builds = features[:, 3]

    print("\nactual win rate, opponent blue count held FIXED, split by activated blue actions (engine quality)")
    for level in (2, 3, 4, 5):
        cell = their_blue == level
        if cell.sum() < 500:
            continue
        values = their_activated[cell]
        low = cell & (their_activated <= np.quantile(values, 0.33))
        high = cell & (their_activated >= np.quantile(values, 0.67))
        if low.sum() > 200 and high.sum() > 200:
            print(f"  their blues {level}: activated low {outcome[low].mean():.3f} (n {int(low.sum())}) | "
                  f"high {outcome[high].mean():.3f} (n {int(high.sum())}) | difference "
                  f"{(outcome[low].mean() - outcome[high].mean()) * 100:+.1f} pp")

    # the critic's own reading: standardised linear fit of the trio's mean value on the same features
    model_dirs = [os.path.join(args.value, f"value_{index}") for index in (1, 2, 3)]
    predictions = []
    for start in range(0, rows, BLOCK):
        stop = min(start + BLOCK, rows)
        obs = np.asarray(data["obs"][start:stop], dtype=np.float32)
        loaded = [value_rows.load_value_params(directory) for directory in model_dirs]
        per_model = [value_rows.predict(p, obs, meta=p.get("meta")) for p in loaded]
        predictions.append(np.mean(per_model, axis=0))
    value = np.concatenate(predictions)
    design = np.column_stack([my_blue, their_blue, their_activated, their_builds])
    design = (design - design.mean(axis=0)) / np.maximum(design.std(axis=0), 1e-9)
    design = np.column_stack([np.ones(len(value)), design])
    coefficients, *_ = np.linalg.lstsq(design, value, rcond=None)
    labels = ["intercept", "own blues", "opponent blues", "opponent activated blues", "opponent blue/red builds"]
    print("\nthe trio's mean value on standardised features (a bigger |coefficient| = more weight)")
    for label, coefficient in zip(labels, coefficients):
        print(f"  {label:30s} {coefficient:+.3f}")
    correlation = np.corrcoef(value, outcome)[0, 1]
    print(f"\ncorrelation of the trio's value with the actual outcome: {correlation:.3f}")


if __name__ == "__main__":
    main()
