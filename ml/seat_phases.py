"""Per-seat phase mix and score of a recorded corpus: who picked which phases, and who won how many.

The seat labels are the engine's (`DecisionLogs.seatOf`): 0/1 = OUR seat in that game (zero-based position, seats swap
every game), 2 = a non-agent opponent, **3 = a league member (AGENT_V2)** - a policy the corpus must not mix with ours.

    py -3 ml/seat_phases.py --pack C:/ares/pack/h2h
    # seats 0 and 1 are combined into "our agent"; seat 3 is the league member (the old champion here)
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
LABELS = {2: "non-agent opponent", 3: "league member (AGENT_V2)"}


def label_of(seat):
    if seat in (0, 1):
        return "our agent (AGENT)"
    return LABELS.get(seat, f"seat {seat}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    manifest = ares_data.open_pack(args.pack)
    data = ares_data.open_packed_type(args.pack, "PICK_PHASE", manifest)
    rows = len(data["obs"])
    picks, seen = {}, {}
    for start in range(0, rows, BLOCK):
        stop = min(start + BLOCK, rows)
        chosen = np.asarray(data["chosen"][start:stop], dtype=np.int64)
        ids = np.asarray(data["ids"][np.arange(start, stop)])
        picked = ids[np.arange(stop - start), chosen]
        seats = np.asarray(data["seat"][start:stop])
        games = np.asarray(data["game"][start:stop])
        outcomes = np.asarray(data["outcome"][start:stop], dtype=np.float64)
        for phase, seat in zip(picked.tolist(), seats.tolist()):
            picks.setdefault(label_of(seat), {})
            picks[label_of(seat)][phase] = picks[label_of(seat)].get(phase, 0) + 1
        for game, seat, outcome in zip(games.tolist(), seats.tolist(), outcomes.tolist()):
            seen.setdefault(label_of(seat), {})[(int(game), int(seat))] = outcome

    report = {"pack": args.pack, "players": {}}
    for label in sorted(picks):
        total = sum(picks[label].values()) or 1
        mix = {int(phase): round(count / total, 4) for phase, count in sorted(picks[label].items())}
        outcomes = list(seen.get(label, {}).values())
        wins = float(sum(1.0 for outcome in outcomes if outcome > 0.5))
        draws = float(sum(1.0 for outcome in outcomes if outcome == 0.5))
        report["players"][label] = {"picks": int(total), "phase_mix": mix, "positions": len(outcomes),
                                    "wins": int(wins), "draws": int(draws), "score": round((wins + 0.5 * draws) / max(len(outcomes), 1), 4)}
        print(f"{label:26s} phase mix {mix}")
        print(f"{label:26s} player-games {len(outcomes)}: {int(wins)} won, {int(draws)} drawn "
              f"-> score {report['players'][label]['score']}")
    if args.out:
        json.dump(report, open(args.out, "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
