"""Does the player's phase-3 call depend on the opponent's engine, or only on its own? The owner's question, measured.

Why (05/12, L501): the ledger first said the champion "trims phase 3 when the opponent's engine is up" (a three-way stratum
comparison) and then found the trim was a confound - own and opponent blue counts grow together. This prints the two
gradients separately, and then again inside round bands, because the early game has no blues on either side and a raw table
mixes that with the real decision.

A descriptive instrument: the phase is chosen by the policy, so a gradient is what the player DOES, not what it should do.
The engine world exists to change this number; if a trained candidate still shows a flat opponent gradient, its phase choice
did not learn the asymmetry.

    py -3 ml/phase_gradient.py --pack C:/ares/pack/it3
    py -3 ml/phase_gradient.py --pack C:/ares/pack/wife --seat our      # only our seat's rows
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
SCALE = 25.0     # `blue_cards_count` is played blues / 25 in the observation


def gradient(counts, picks, limit=6):
    for level in range(0, limit + 1):
        mask = counts == level
        if mask.sum() >= 200:
            yield level, int(mask.sum()), float((picks[mask] == 3).mean())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--seat", choices=("all", "our"), default="all",
                        help="`our` keeps seats 0/1 only (a world's opponent seat is 3)")
    args = parser.parse_args()

    manifest = ares_data.open_pack(args.pack)
    data = ares_data.open_packed_type(args.pack, "PICK_PHASE", manifest)
    rows = len(data["obs"])
    keep = []
    for start in range(0, rows, BLOCK):
        stop = min(start + BLOCK, rows)
        chosen = np.asarray(data["chosen"][start:stop], dtype=np.int64)
        ids = data["ids"]
        picked = np.asarray([int(ids[start + i][int(chosen[i])]) for i in range(stop - start)], dtype=np.int64)
        obs = np.asarray(data["obs"][start:stop], dtype=np.float32)
        rounds = np.asarray(data["round"][start:stop])
        seats = np.asarray(data["seat"][start:stop])
        mask = np.isin(seats, (0, 1)) if args.seat == "our" else np.ones(len(picked), dtype=bool)
        keep.append((picked[mask], (obs[mask, MINE_BLUE] * SCALE).round().astype(int),
                     (obs[mask, THEIR_BLUE] * SCALE).round().astype(int), rounds[mask]))
    picks = np.concatenate([part[0] for part in keep])
    mine = np.concatenate([part[1] for part in keep])
    theirs = np.concatenate([part[2] for part in keep])
    rounds = np.concatenate([part[3] for part in keep])
    print(f"{os.path.basename(args.pack)}: {len(picks)} phase picks ({args.seat} seats)")
    print("\nP(pick phase 3) by OUR blue cards")
    for level, count, rate in gradient(mine, picks):
        print(f"  own {level}: n {count:6d}  P(3)={rate:.3f}")
    print("\nP(pick phase 3) by THEIR blue cards")
    for level, count, rate in gradient(theirs, picks):
        print(f"  theirs {level}: n {count:6d}  P(3)={rate:.3f}")
    print("\nround-controlled, by THEIR blue cards (the early game has no blues on either side)")
    for low, high, label in ((1, 4, "rounds 1-4"), (5, 8, "rounds 5-8"), (9, 999, "rounds 9+")):
        band = (rounds >= low) & (rounds <= high)
        print(f"  {label} (n {int(band.sum())})")
        for level in range(0, 5):
            cell = band & (theirs == level)
            if cell.sum() >= 300:
                print(f"    theirs {level}: n {int(cell.sum()):6d}  P(3)={float((picks[cell] == 3).mean()):.3f}")
    print("\nreading: a player that prices the opponent's engine shows a FALL in the second table and in the round bands.")


if __name__ == "__main__":
    main()
