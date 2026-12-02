"""Per-seat phase mix and score of a recorded corpus: who picked which phases, and who won how many.

For a two-bundle corpus (`ml/head_to_head.py`) the `seat` label identifies the player, so this answers the owner's
question directly: seat A (the new bundle) vs seat B (the old champion) - the phase distribution of each, and the wins.

    py -3 ml/seat_phases.py --pack C:/ares/pack/h2h [--label-a new --label-b old]
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402

BLOCK = 50_000


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--label-a", default="seat A (new)")
    parser.add_argument("--label-b", default="seat B (old champion)")
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    manifest = ares_data.open_pack(args.pack)
    data = ares_data.open_packed_type(args.pack, "PICK_PHASE", manifest)
    rows = len(data["obs"])
    picks = {0: {}, 1: {}}          # seat -> phase -> count
    seen = {0: {}, 1: {}}           # seat -> game -> outcome
    for start in range(0, rows, BLOCK):
        stop = min(start + BLOCK, rows)
        chosen = np.asarray(data["chosen"][start:stop], dtype=np.int64)
        ids = np.asarray(data["ids"][np.arange(start, stop)])
        picked = ids[np.arange(stop - start), chosen]
        seats = np.asarray(data["seat"][start:stop])
        games = np.asarray(data["game"][start:stop])
        outcomes = np.asarray(data["outcome"][start:stop], dtype=np.float64)
        for phase, seat in zip(picked.tolist(), seats.tolist()):
            picks[seat][phase] = picks[seat].get(phase, 0) + 1
        for game, seat, outcome in zip(games.tolist(), seats.tolist(), outcomes.tolist()):
            seen[seat].setdefault(game, outcome)

    report = {"pack": args.pack, "seats": {}}
    for seat, label in ((0, args.label_a), (1, args.label_b)):
        total = sum(picks[seat].values()) or 1
        mix = {int(phase): round(count / total, 4) for phase, count in sorted(picks[seat].items())}
        games = list(seen[seat].values())
        wins = float(sum(1.0 for outcome in games if outcome > 0.5))
        draws = float(sum(1.0 for outcome in games if outcome == 0.5))
        losses = len(games) - wins - draws
        report["seats"][label] = {"picks": int(total), "phase_mix": mix,
                                  "games": len(games), "wins": int(wins), "draws": int(draws), "losses": int(losses),
                                  "score": round((wins + 0.5 * draws) / max(len(games), 1), 4)}
        print(f"{label:24s} phase mix {mix}")
        print(f"{label:24s} games {len(games)}: {int(wins)} won, {int(draws)} drawn, {int(losses)} lost "
              f"-> score {report['seats'][label]['score']}")
    if args.out:
        json.dump(report, open(args.out, "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
