"""The decision-gap arm's read-out (L374): did the nudge reach the menu, and did it cost anything?

The arm: with `planRandom=true` and `preferCardBit=1`, the games whose plan code carries bit 1 build the 56 rarely-built
cards whenever they are offered; the games without it are the control, in the same run. The plan code is in the last four
observation columns (ObservationBuilder writes `plan:my_code_bit_0..3` at the tail), so the split needs no extra label.

Reports, per group: offers and builds of the gap cards (conversion), builds per game, and the mean margin with a
game-clustered bootstrap. Acceptance (pre-declared): treated conversion >= 0.30, paired margin >= -2.

    py -3 ml/gap_arm.py --pack C:/ares/pack/gaparm2k --bit 1
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402

GAP_CARDS = [375, 100, 76, 1, 63, 52, 24, 56, 14, 373, 316, 315, 333, 171, 327, 75, 95, 314, 217, 91, 379, 319,
             340, 323, 66, 320, 30, 23, 62, 29, 98, 125, 332, 42, 187, 338, 318, 376, 378, 329, 372, 79, 16, 330,
             93, 324, 195, 341, 342, 88, 317, 48, 196, 189, 334, 73]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--bit", type=int, default=1)
    parser.add_argument("--boot", type=int, default=2000)
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    manifest = ares_data.open_pack(args.pack)
    data = ares_data.open_packed_type(args.pack, "BUILD_CARD", manifest)
    if "chosen" not in data:
        raise SystemExit(f"{args.pack}: packed without --candidates")
    chosen = np.asarray(data["chosen"])
    count = np.asarray(data["count"])
    ids = data["ids"]
    obs = np.asarray(data["obs"])
    margin = np.asarray(data["margin"], dtype=np.float64)
    game = np.asarray(data["game"], dtype=np.int64)
    column = obs.shape[1] - 4 + args.bit
    treated = obs[:, column] != 0

    gap = set(GAP_CARDS)
    stats = {True: {"offers": 0, "builds": 0, "gap_offers": 0, "gap_builds": 0},
             False: {"offers": 0, "builds": 0, "gap_offers": 0, "gap_builds": 0}}
    per_group_margin = {True: [], False: []}
    per_group_game = {True: set(), False: set()}
    for start in range(0, len(chosen), 2048):
        block = np.arange(start, min(start + 2048, len(chosen)))
        rows = ids[block]
        for local, row_index in enumerate(block):
            group = bool(treated[row_index])
            entry = stats[group]
            n = int(count[row_index])
            offered = rows[local][:n]
            for cid in offered:
                entry["offers"] += 1
                if int(cid) in gap:
                    entry["gap_offers"] += 1
            pick = int(rows[local][int(chosen[row_index])])
            if pick != 0xFFFF:
                entry["builds"] += 1
                if pick in gap:
                    entry["gap_builds"] += 1
            per_group_margin[group].append(margin[row_index])
            per_group_game[group].add(int(game[row_index]))

    names = {True: "treated (bit set)", False: "control"}
    print(f"{args.pack}: BUILD_CARD rows {len(chosen)}, plan-bit {args.bit}")
    for group in (True, False):
        entry = stats[group]
        games = max(1, len(per_group_game[group]))
        conversion = entry["gap_builds"] / max(1, entry["gap_offers"])
        print(f"  {names[group]:18s} games {len(per_group_game[group]):5d}  builds/game "
              f"{entry['builds'] / games:6.1f}  gap offers {entry['gap_offers']:6d}  gap builds "
              f"{entry['gap_builds']:5d}  conversion {conversion:.3f}")
    treated_margin = np.asarray(per_group_margin[True])
    control_margin = np.asarray(per_group_margin[False])
    if len(treated_margin) and len(control_margin):
        diff = float(treated_margin.mean() - control_margin.mean())
        # The cluster is the GAME (rows of one game are not independent), so the CI resamples games.
        by_game = {True: {}, False: {}}
        for start_row in range(0, len(chosen), 2048):
            block = np.arange(start_row, min(start_row + 2048, len(chosen)))
            rows = ids[block]
            for local, row_index in enumerate(block):
                group = bool(treated[row_index])
                by_game[group].setdefault(int(game[row_index]), []).append(margin[row_index])
        games = np.asarray(sorted(set(by_game[True]) | set(by_game[False])))
        rng = np.random.default_rng(7)
        boots = []
        for _ in range(args.boot):
            take = rng.choice(games, len(games))
            t = [np.mean(by_game[True][g]) for g in take if g in by_game[True]]
            c = [np.mean(by_game[False][g]) for g in take if g in by_game[False]]
            if t and c:
                boots.append(float(np.mean(t) - np.mean(c)))
        boots = np.asarray(boots)
        low, high = (np.percentile(boots, [2.5, 97.5]) if len(boots) else (float("nan"), float("nan")))
        print(f"  margin: treated {treated_margin.mean():+.2f}, control {control_margin.mean():+.2f}, "
              f"difference {diff:+.2f} CI95 [{low:+.2f}, {high:+.2f}] (game-clustered)")
    if args.out:
        json.dump({"stats": {str(k): v for k, v in stats.items()},
                   "marginTreated": float(treated_margin.mean()) if len(treated_margin) else None,
                   "marginControl": float(control_margin.mean()) if len(control_margin) else None},
                  open(args.out, "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
