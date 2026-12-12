"""E0 of the phase-1 line: the chosen phase and the realised margin, straight from the raw decisions.

The packed value corpus keeps no chosen id, so the phase of a row cannot be recovered from the pack. This reads the
raw PICK_PHASE chunks (the source the pack was built from) and answers the cheap question before any training: how many
rows are there per chosen phase, and what margin did the player who chose each phase actually earn? Confounded by the
policy's own selection, so it is a description of our games, not a causal effect (E1 is the fork).

    py -3 ml/phase_e0.py --data C:/ares/data/tree10k --chunks 4
"""
import argparse
import glob
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ares_data  # noqa: E402

PHASES = 5


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True, help="directory with PICK_PHASE.*.ares chunks")
    parser.add_argument("--chunks", type=int, default=0, help="0 = all")
    parser.add_argument("--bands", default="1-3,4-6,7-9,10-12,13-99")
    args = parser.parse_args()

    files = sorted(glob.glob(os.path.join(args.data, "PICK_PHASE.*.ares")))
    if args.chunks:
        files = files[: args.chunks]
    if not files:
        raise SystemExit(f"{args.data}: no PICK_PHASE.*.ares")

    total = 0
    counts = np.zeros(PHASES + 1, dtype=np.int64)
    margin = np.zeros(PHASES + 1, dtype=np.float64)
    wins = np.zeros(PHASES + 1, dtype=np.float64)
    band_edges = [tuple(int(x) for x in b.split("-")) for b in args.bands.split(",")]
    band_counts = np.zeros((len(band_edges), PHASES + 1), dtype=np.int64)
    band_margin = np.zeros((len(band_edges), PHASES + 1), dtype=np.float64)

    for path in files:
        _, rows = ares_data.read_decisions(path)
        n = len(rows)
        chosen = rows["chosen"].astype(np.int64)
        count = rows["count"].astype(np.int64)
        valid = (count > 0) & (chosen < count)
        phase = np.zeros(n, dtype=np.int64)
        idx = np.nonzero(valid)[0]
        phase[idx] = rows["ids"][idx, chosen[idx]]
        round_no = rows["round"].astype(np.int64)
        for p in range(1, PHASES + 1):
            sel = phase == p
            counts[p] += int(sel.sum())
            if sel.any():
                margin[p] += float(rows["margin"][sel].sum())
                wins[p] += float(rows["outcome"][sel].sum())
        for b, (lo, hi) in enumerate(band_edges):
            in_band = (round_no >= lo) & (round_no <= hi)
            for p in range(1, PHASES + 1):
                sel = in_band & (phase == p)
                band_counts[b, p] += int(sel.sum())
                band_margin[b, p] += float(rows["margin"][sel].sum())
        total += n
        print(f"{os.path.basename(path)}: {n} rows")

    print(f"\n{args.data}: {total} PICK_PHASE rows, {len(files)} chunks")
    header = "phase  " + "  ".join(f"{p:>9}" for p in range(1, PHASES + 1))
    print("\nshare / mean margin / win rate")
    shares = counts[1:] / max(1, counts[1:].sum())
    means = np.divide(margin[1:], counts[1:], out=np.zeros(PHASES), where=counts[1:] > 0)
    rates = np.divide(wins[1:], counts[1:], out=np.zeros(PHASES), where=counts[1:] > 0)
    print("phase   share    margin    win")
    for p in range(1, PHASES + 1):
        print(f"{p:>5}  {100 * shares[p - 1]:6.1f}%  {means[p - 1]:+8.3f}  {100 * rates[p - 1]:5.1f}%")
    print("\nmargin by round band")
    print(header)
    for b, (lo, hi) in enumerate(band_edges):
        cells = []
        for p in range(1, PHASES + 1):
            if band_counts[b, p] > 0:
                cells.append(f"{band_margin[b, p] / band_counts[b, p]:+9.3f}")
            else:
                cells.append(f"{'-':>9}")
        print(f"{lo:>2}-{hi:<2}  " + "  ".join(cells))


if __name__ == "__main__":
    main()
