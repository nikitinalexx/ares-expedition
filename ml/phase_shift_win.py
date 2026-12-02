"""Does picking ONE PHASE MORE actually win the game? The owner's hypothesis, measured inside the same games.

The owner's reading of the two champions (02/12) was that a small shift towards phase 1 is what wins against an opponent
who shifts less. That is a claim about a WITHIN-GAME contrast - in the games the two played, did the seat that picked more
phase 1 win more? - so it can be measured on the paired corpus without a new cell: same opponent, same deck, same dice.

For each phase it reports, over the games where the two seats differ:
  * the seat with the HIGHER share of that phase, how many games it won, and a Wilson interval;
  * the same split by the SIZE of the difference (a small shift vs a large one), because the claim is about a small shift.

    py -3 ml/phase_shift_win.py --pack C:/ares/pack/h2h
    py -3 ml/phase_shift_win.py --pack C:/ares/pack/h2h1k
"""
import argparse
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402

BLOCK = 50_000
PHASES = (1, 2, 3, 4, 5)


def wilson(wins, games):
    if not games:
        return (0.0, 0.0)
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
    picks = {}          # (game, seat) -> {phase: count}
    outcome = {}        # (game, seat) -> won
    for start in range(0, rows, BLOCK):
        stop = min(start + BLOCK, rows)
        index = np.arange(start, stop)
        chosen = np.asarray(data["chosen"][start:stop], dtype=np.int64)
        ids = data["ids"]
        seats = np.asarray(data["seat"][start:stop])
        games = np.asarray(data["game"][start:stop])
        outcomes = np.asarray(data["outcome"][start:stop], dtype=np.float64)
        picked = [int(ids[int(row)][int(column)]) for row, column in zip(index, chosen)]
        for phase, seat, game, won in zip(picked, seats.tolist(), games.tolist(), outcomes.tolist()):
            key = (int(game), int(seat))
            entry = picks.setdefault(key, {})
            entry[phase] = entry.get(phase, 0) + 1
            outcome[key] = float(won)

    # only two-player games are usable for a within-game contrast
    games = {}
    for key in picks:
        games.setdefault(key[0], []).append(key)
    pairs = []
    for game, keys in games.items():
        if len(keys) != 2:
            continue
        (key_a, key_b) = keys
        if outcome[key_a] == outcome[key_b] == 0.5:
            continue
        pairs.append((keys, outcome[key_a], outcome[key_b]))
    print(f"{os.path.basename(args.pack)}: {len(pairs)} two-player games with a winner")

    def share(key, phase):
        total = sum(picks[key].values()) or 1
        return picks[key].get(phase, 0) / total

    table = []
    for phase in PHASES:
        differing = 0
        advantage_wins = 0
        small = [0, 0]
        large = [0, 0]
        for keys, won_a, won_b in pairs:
            (key_a, key_b) = keys
            delta = share(key_a, phase) - share(key_b, phase)
            if delta == 0:
                continue
            # the ADVANTAGED seat is the one that gave this phase the larger share; did it win?
            won = won_a if delta > 0 else won_b
            differing += 1
            advantage_wins += won > 0.5
            bucket = small if abs(delta) <= 0.05 else large
            bucket[0] += 1
            bucket[1] += won > 0.5
        low, high = wilson(advantage_wins, differing)
        table.append((phase, differing, advantage_wins, low, high, small, large))

    print(f"\n{'phase':>5} {'games':>6} {'larger-share seat wins':>22} {'95% interval':>18}   "
          f"{'small shift (<=5pp)':>20} {'large shift':>18}")
    for phase, differing, wins, low, high, small, large in table:
        small_text = f"{small[1]}/{small[0]} ({small[1] / small[0]:.2f})" if small[0] else "-"
        large_text = f"{large[1]}/{large[0]} ({large[1] / large[0]:.2f})" if large[0] else "-"
        print(f"{phase:>5} {differing:>6} {wins:>22}   [{low:.2f}, {high:.2f}]   {small_text:>20} {large_text:>18}")

    print("\nA phase whose interval contains 0.50 is NOT evidence that picking it more wins; the corpus is paired, so a "
          "real effect would show as the higher-share seat winning consistently above half.")


if __name__ == "__main__":
    main()
