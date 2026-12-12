"""Does the "I will not play phase 3, let HIM feed ME" rule pay? The owner's hypothesis, measured.

The owner (03/12): the player should reason "my phase 3 is fat, but his is fat too - if I pick it, I feed him; better to let
him pick it". That is a relative-gain argument, and the search's score already has the form `(V(me) - V(theirs))/2`, so the
rule is representable. What this measures is whether the DECISION is wrong in the games we have: split every phase pick by
whose phase-3 engine is stronger (own vs opponent blue cards on the table), then report how often each side picks phase 3
and what that pick is worth.

READ THE COLUMNS CAREFULLY (05/12, review 5): `won when picking 3` and `won when NOT picking 3` are two win rates, and
`difference` is the FIRST minus the SECOND - positive means picking 3 did better in that stratum. Two rows of the ledger
read them the other way round because the old header was ambiguous, so the header now spells the two rates out and every
difference carries a CLUSTER bootstrap interval over games (picks inside one game share an outcome, so a binomial interval
over picks is a fiction). The contrast is still confounded by selection - the phase is chosen by the policy, so "won when 3"
describes who picked 3, not what picking 3 would have caused - which is why a positive or negative difference here is a
description of the played games, never a causal claim.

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
BOOTSTRAP = 400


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


def cluster_interval(by_game, seed=7):
    """95 % interval of the POOLED difference, resampling GAMES (picks inside a game share one outcome)."""
    games = list(by_game.values())
    if len(games) < 20:
        return (float("nan"), float("nan"))
    rng = np.random.default_rng(seed)
    values = np.asarray(games, dtype=np.float64)  # [games, 4] = wins3, picks3, winsNot, picksNot
    draws = rng.integers(0, len(values), size=(BOOTSTRAP, len(values)))
    totals = values[draws].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        diffs = totals[:, 0] / np.maximum(totals[:, 1], 1) - totals[:, 2] / np.maximum(totals[:, 3], 1)
    diffs = diffs[np.isfinite(diffs)]
    return float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    args = parser.parse_args()

    manifest = ares_data.open_pack(args.pack)
    data = ares_data.open_packed_type(args.pack, "PICK_PHASE", manifest)
    rows = len(data["obs"])
    # per group: [picks, picked3, wins_when_3, picks_not3, wins_when_not3]
    groups = {"I am stronger at 3": [0, 0, 0, 0, 0], "HE is stronger at 3": [0, 0, 0, 0, 0], "equal": [0, 0, 0, 0, 0]}
    # per group and GAME: [wins when 3, picks when 3, wins when not 3, picks when not 3] - the cluster bootstrap's input
    by_game = {key: {} for key in groups}
    for start in range(0, rows, BLOCK):
        stop = min(start + BLOCK, rows)
        chosen = np.asarray(data["chosen"][start:stop], dtype=np.int64)
        ids = data["ids"]
        obs = np.asarray(data["obs"][start:stop], dtype=np.float32)
        outcomes = np.asarray(data["outcome"][start:stop], dtype=np.float64)
        game_ids = np.asarray(data["game"][start:stop], dtype=np.uint64)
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
            bucket = by_game[key].setdefault(int(game_ids[offset]), [0, 0, 0, 0])
            if picked_three:
                bucket[1] += 1
                bucket[0] += 1 if won else 0
            else:
                bucket[3] += 1
                bucket[2] += 1 if won else 0
    print(f"{os.path.basename(args.pack)}: {rows} phase picks")
    print(f"\n{'whose 3 is fatter':20s} {'picks':>7} {'picked 3':>9} {'won when picking 3':>19} "
          f"{'won when NOT picking 3':>23} {'difference (pp) [cluster 95 %]':>33}")
    for key, (total, threes, wins_three, nots, wins_not) in groups.items():
        if not total:
            continue
        rate_three = wins_three / max(threes, 1)
        rate_not = wins_not / max(nots, 1)
        low, high = cluster_interval(by_game[key])
        print(f"{key:20s} {total:>7} {threes / total:>8.1%} {rate_three:>18.1%} {rate_not:>22.1%} "
              f"{(rate_three - rate_not) * 100:>+9.1f} pp [{low * 100:+.2f}, {high * 100:+.2f}]")
    print("\n  reading: 'difference' is (won when picking 3) - (won when NOT picking 3). Positive = picking 3 did better.")
    print("  The contrast is a DESCRIPTION of the played games, not a causal effect: the phase is chosen by the policy, so")
    print("  who picks 3 differs from who does not. A sign that flips between samples is evidence of that selection, not of")
    print("  a rule (05/12: +2.6 on 200 games, -1.4 on 20 000 until the columns were read correctly).")


if __name__ == "__main__":
    main()
