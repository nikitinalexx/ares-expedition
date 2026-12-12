"""What is the board when the player takes phase 4 (income)? The owner's question: is he trying to climb out of a hole?

L445/L456 measured that the phase-4 share is 4.2x larger in the games the player LOSES (3.8 % in wins, 16.2 % in losses) and
that the phase vector is one compositional axis. That is a game-level correlation; it does not say whether income is chosen
BECAUSE he is behind, or whether he is behind because he takes income. This file reads the moment of the decision from the
recorded observation: the score difference, the round, the money, and how much he actually holds in hand at that instant.

    py -3 ml/phase4_state.py --pack C:/ares/pack/h2h [--seat new|both]

It prints, per chosen phase, the mean state (score difference, round, hand size, buildable cards by colour, megacredits),
then the probability of choosing income by score-difference bucket, then the win rate of income picks taken while ahead vs
while behind. If income is a "climb out" move, it must appear mostly at negative score differences; if it appears at POSITIVE
ones, the story is "wasting a lead", which is a different lesson.
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402
import card_shape  # noqa: E402

BLOCK = 20_000
NAMES = json.load(open("D:/ares/tmp/names_now.json", encoding="utf-8"))
INDEX = {name: position for position, name in enumerate(NAMES)}
HAND_PREFIX = "cards:in_my_hand_"
HAND = [(name[len(HAND_PREFIX):], position) for name, position in INDEX.items() if name.startswith(HAND_PREFIX)]
COLOURS = card_shape.colour_of()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--seat", default="both", choices=("both", "new"), help="both = every recorded seat")
    args = parser.parse_args()

    manifest = ares_data.open_pack(args.pack)
    data = ares_data.open_packed_type(args.pack, "PICK_PHASE", manifest)
    rows = len(data["obs"])
    my_score, opp_score = INDEX["score:my_winning_points"], INDEX["score:opponent_winning_points"]
    round_index = INDEX["extra:round/40"]
    mc_index = INDEX["mc"]

    per_phase = {}
    buckets = {}          # diff bucket -> {phase: count}
    income_outcome = {}   # (bucket, phase4?) -> [won...]
    for start in range(0, rows, BLOCK):
        stop = min(start + BLOCK, rows)
        chosen = np.asarray(data["chosen"][start:stop], dtype=np.int64)
        ids = data["ids"]
        seats = np.asarray(data["seat"][start:stop])
        outcomes = np.asarray(data["outcome"][start:stop], dtype=np.float64)
        obs = np.asarray(data["obs"][start:stop], dtype=np.float32)
        for offset in range(stop - start):
            seat = int(seats[offset])
            if args.seat == "new" and seat not in (0, 1):
                continue
            phase = int(ids[start + offset][int(chosen[offset])])
            vector = obs[offset]
            diff = float(vector[my_score] - vector[opp_score])
            hand = [vector[position] for name, position in HAND if vector[position] > 0]
            hand_names = [name for name, position in HAND if vector[position] > 0]
            green = sum(1 for name in hand_names if COLOURS.get(name) == "green")
            blue = sum(1 for name in hand_names if COLOURS.get(name) == "blue")
            red = sum(1 for name in hand_names if COLOURS.get(name) == "red")
            entry = per_phase.setdefault(phase, {"n": 0, "diff": 0.0, "round": 0.0, "hand": 0.0, "green": 0.0,
                                                 "blue": 0.0, "red": 0.0, "mc": 0.0, "won": 0.0})
            entry["n"] += 1
            entry["diff"] += diff
            entry["round"] += float(vector[round_index]) * 40.0
            entry["hand"] += len(hand)
            entry["green"] += green
            entry["blue"] += blue
            entry["red"] += red
            entry["mc"] += float(vector[mc_index])
            entry["won"] += 1.0 if outcomes[offset] > 0.5 else 0.0
            bucket = "behind (diff < 0)" if diff < 0 else ("level (diff = 0)" if diff == 0 else "ahead (diff > 0)")
            buckets.setdefault(bucket, {}).setdefault(phase, 0)
            buckets[bucket][phase] += 1
            income_outcome.setdefault((bucket, phase == 4), []).append(outcomes[offset])

    print(f"{os.path.basename(args.pack)}: {rows} phase decisions (seat filter: {args.seat})")
    print(f"\n{'phase':>5} {'picks':>6} {'share':>6} {'mean diff':>10} {'round':>6} {'hand':>5} {'green':>6} "
          f"{'blue':>5} {'red':>5} {'mc':>6} {'won':>5}")
    total = sum(entry["n"] for entry in per_phase.values())
    for phase in sorted(per_phase):
        entry = per_phase[phase]
        n = entry["n"]
        print(f"{phase:>5} {n:>6} {n / total:>6.2f} {entry['diff'] / n:>10.2f} {entry['round'] / n:>6.1f} "
              f"{entry['hand'] / n:>5.1f} {entry['green'] / n:>6.2f} {entry['blue'] / n:>5.2f} "
              f"{entry['red'] / n:>5.2f} {entry['mc'] / n:>6.1f} {entry['won'] / n:>5.3f}")

    print("\nhow often each phase is chosen, by score difference at that moment:")
    order = ["behind (diff < 0)", "level (diff = 0)", "ahead (diff > 0)"]
    print(f"{'state':>18} {'picks':>7} " + " ".join(f"{'phase ' + str(p):>8}" for p in sorted(per_phase)))
    for bucket in order:
        counts = buckets.get(bucket, {})
        n = sum(counts.values())
        if not n:
            continue
        print(f"{bucket:>18} {n:>7} " + " ".join(f"{counts.get(p, 0) / n:>8.3f}" for p in sorted(per_phase)))

    print("\nwin rate of income picks, by the score at that moment:")
    for bucket in order:
        for is_income, label in ((True, "phase 4 chosen"), (False, "something else")):
            values = income_outcome.get((bucket, is_income), [])
            if values:
                print(f"  {bucket:>18} / {label:16s} n {len(values):>5}  win rate {np.mean(values):.3f}")


if __name__ == "__main__":
    main()
