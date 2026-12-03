"""Does the "I will not play phase 3, let HIM feed ME" rule pay? The owner's hypothesis, measured.

The owner (03/12): the player should reason "my phase 3 is fat, but his is fat too - if I pick it, I feed him; better to let
him pick it". That is a relative-gain argument, and the search's score already has the form `(V(me) - V(theirs))/2`, so the
rule is representable. What this measures is whether the DECISION is wrong in the games we have: split every phase pick by
whose phase-3 engine is stronger (own vs opponent blue cards on the table), then report how often each side picks phase 3
and what that pick is worth.

    py -3 ml/phase3_feeding.py --pack C:/ares/pack/h2h1k
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402

BLOCK = 20_000
NAMES = json.load(open("D:/ares/tmp/names_now.json", encoding="utf-8"))
INDEX = {name: position for position, name in enumerate(NAMES)}
MINE_BLUE = INDEX.get("blue_cards_count")
THEIR_BLUE = INDEX.get("op_blue_cards_count")


def wilson(wins, games):
    if not games:
        return (0.0, 0.0)
    import math
    z = 1.96
    p = wins / games
    denominator = 1 + z * z / games
    centre = (p + z * z / (2 * games)) / denominator
    half = z * math.sqrt(p * (1 - p) / games + z * z / (4 * games * games)) / denominator
    return centre - half, centre + half


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    args = parser.parse_args()

    manifest = ares_data.open_pack(args.pack)
    data = ares_data.open_packed_type(args.pack, "PICK_PHASE", manifest)
    rows = len(data["obs"])
    # per group: [picks, picked3, wins_when_3, picks_not3, wins_when_not3]
    groups = {"I am stronger at 3": [0, 0, 0, 0, 0], "HE is stronger at 3": [0, 0, 0, 0, 0], "equal": [0, 0, 0, 0, 0]}
    for start in range(0, rows, BLOCK):
        stop = min(start + BLOCK, rows)
        chosen = np.asarray(data["chosen"][start:stop], dtype=np.int64)
        ids = data["ids"]
        obs = np.asarray(data["obs"][start:stop], dtype=np.float32)
        outcomes = np.asarray(data["outcome"][start:stop], dtype=np.float64)
        for offset in range(stop - start):
            picked = int(ids[start + offset][int(chosen[offset])])
            mine = float(obs[offset][MINE_BLUE])
            theirs = float(obs[offset][THEIR_BLUE])
            key = "I am stronger at 3" if mine > theirs else ("HE is stronger at 3" if theirs > mine else "equal")
            entry = groups[key]
            entry[0] += 1
            picked_three = picked == 3
            won = outcomes[offset] > 0.5
            if picked_three:
                entry[1] += 1
                entry[2] += 1 if won else 0
            else:
                entry[3] += 1
                entry[4] += 1 if won else 0
    print(f"{os.path.basename(args.pack)}: {rows} phase picks")
    print(f"\n{'whose phase 3 is fatter':24s} {'picks':>7} {'picked 3':>9} {'won | 3':>9} {'won | NOT 3':>11} "
          f"{'difference':>11}")
    for key, (total, threes, wins_three, nots, wins_not) in groups.items():
        if not total:
            continue
        rate_three = wins_three / max(threes, 1)
        rate_not = wins_not / max(nots, 1)
        print(f"{key:24s} {total:>7} {threes / total:>8.1%} {rate_three:>8.1%} {rate_not:>10.1%} "
              f"{(rate_three - rate_not) * 100:>+10.1f} pp")
    print("\n  reading: the owner's rule says 'picked 3' should be LOWER and 'won when 3' WORSE in the second row"
          " (he is stronger at 3) than in the first - that is what feeding the opponent would look like.")


if __name__ == "__main__":
    main()
