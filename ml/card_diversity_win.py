"""Does building MORE DIFFERENT greens go with winning, inside the same game?

The owner's question (02/12) ended with a hypothesis about the mechanism: the new champion won because it plays a
different spread of green cards. Diversity and strength are two facts measured separately so far (`card_shape.py`,
`seat_phases.py`); this file asks whether they travel together WITHIN a game, where the opponent, the deck and the
dice are held fixed by construction.

For every (game, seat) it builds that seat's green-card histogram from the BUILD_CARD rows, then reports:
  * the win rate by tercile of "distinct green cards built", separately for each player (so a strong player's extra
    wins cannot be mistaken for its diversity);
  * the within-game contrast: the seat that built more distinct greens, and whether it won.

    py -3 ml/card_diversity_win.py --pack C:/ares/pack/h2h --colour green --seats-new 0,1 --seats-old 3
    py -3 ml/card_diversity_win.py --pack C:/ares/pack/h2h --colour green --seats-new 0 --seats-old 1   # within one player
"""
import argparse
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402
import card_census  # noqa: E402
import card_shape  # noqa: E402

STOP = 0xFFFF
BLOCK = 100_000


def seat_games(pack, colour):
    """{(game, seat): {"distinct": n, "builds": m, "won": 0/1/0.5}} for green builds."""
    manifest = ares_data.open_pack(pack)
    data = ares_data.open_packed_type(pack, "BUILD_CARD", manifest)
    chosen = np.asarray(data["chosen"], dtype=np.int64)
    rows = len(chosen)
    names = card_census.id_to_name()
    colours = card_shape.colour_of()
    green = {card for card, name in names.items() if colours.get(name, "") == colour}
    histograms = {}
    for start in range(0, rows, BLOCK):
        stop = min(start + BLOCK, rows)
        index = np.arange(start, stop)
        # ids is a per-row list of candidate ids (ragged between chunks), so index it row by row; the chosen column is
        # one integer per row and can stay vectorised.
        chosen_block = chosen[start:stop]
        seats = np.asarray(data["seat"][start:stop])
        games = np.asarray(data["game"][start:stop])
        outcomes = np.asarray(data["outcome"][start:stop], dtype=np.float64)
        ids = data["ids"]
        picked = [int(ids[int(row)][int(column)]) for row, column in zip(index, chosen_block)]
        for card, seat, game, outcome in zip(picked, seats.tolist(), games.tolist(), outcomes.tolist()):
            if card == STOP or card not in green:
                continue
            entry = histograms.setdefault((int(game), int(seat)), {})
            entry[card] = entry.get(card, 0) + 1
            entry.setdefault("_won", outcome)
            entry.setdefault("_rows", 0)
            entry["_rows"] = entry.get("_rows", 0) + 1
    result = {}
    for (game, seat), entry in histograms.items():
        won = entry.get("_won", 0.0)
        counts = {card: count for card, count in entry.items() if not isinstance(card, str)}
        result[(game, seat)] = {"distinct": len(counts), "builds": sum(counts.values()), "won": float(won)}
    return result


def terciles(values):
    values = sorted(values)
    if len(values) < 3:
        return None, None
    low, high = values[len(values) // 3], values[2 * len(values) // 3]
    return low, high


def report(seats, labels):
    by_label = {}
    for key, entry in seats.items():
        label = labels(key[1])
        by_label.setdefault(label, []).append(entry)
    for label in sorted(by_label):
        entries = by_label[label]
        if not entries:
            continue
        distinct = [entry["distinct"] for entry in entries]
        low, high = terciles(distinct)
        print(f"\n{label}: {len(entries)} player-games, distinct greens mean {np.mean(distinct):.1f} "
              f"(median {np.median(distinct):.0f}, range {min(distinct)}-{max(distinct)})")
        if low is None:
            continue
        buckets = {"low": [], "mid": [], "high": []}
        for entry in entries:
            key = "low" if entry["distinct"] <= low else ("high" if entry["distinct"] > high else "mid")
            buckets[key].append(entry["won"])
        for name, bucket in buckets.items():
            if bucket:
                print(f"   {name:4s} distinct {len(bucket):>5} games, win rate {np.mean(bucket):.3f}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--colour", default="green")
    parser.add_argument("--seats-new", default="0,1")
    parser.add_argument("--seats-old", default="3")
    args = parser.parse_args()

    new_set = {int(part) for part in args.seats_new.split(",") if part.strip()}
    old_set = {int(part) for part in args.seats_old.split(",") if part.strip()}
    seats = seat_games(args.pack, args.colour)

    def labels(seat):
        if seat in new_set:
            return "new champion"
        if seat in old_set:
            return "old champion / league member"
        return f"seat {seat}"

    report(seats, labels)

    # the within-game contrast: in each game both seats are known, so the opponent is held fixed
    games = {}
    for (game, seat), entry in seats.items():
        games.setdefault(game, {})[seat] = entry
    pairs = []
    for game, by_seat in games.items():
        sides = list(by_seat.items())
        if len(sides) != 2:
            continue
        (seat_a, a), (seat_b, b) = sides
        if a["won"] == b["won"] == 0.5:
            continue
        pairs.append((a["distinct"] - b["distinct"], a["won"] - b["won"], a["distinct"], b["distinct"]))
    if pairs:
        delta_distinct = np.asarray([pair[0] for pair in pairs], dtype=np.float64)
        delta_won = np.asarray([pair[1] for pair in pairs], dtype=np.float64)
        print(f"\nwithin-game pairs: {len(pairs)}")
        print(f"correlation(distinct-green difference, win difference): {np.corrcoef(delta_distinct, delta_won)[0, 1]:+.3f}")
        # ORIENTATION (critic 02/12): `a` is whichever seat the dict happened to list first, so "delta > 0" is not "the
        # seat that built more distinct greens won" - it is "the first-listed seat won". The honest contrast asks of each
        # pair: did the MORE-DISTINCT seat win? That is `a`'s outcome when it built more, `b`'s when it built fewer.
        more = delta_distinct > 0
        fewer = delta_distinct < 0
        more_won = int((delta_won[more] > 0).sum() + (delta_won[fewer] < 0).sum())
        decided = int(more.sum() + fewer.sum())
        if decided:
            share = more_won / decided
            error = 1.96 * math.sqrt(share * (1 - share) / decided)
            print(f"   the MORE-distinct seat won {more_won}/{decided} = {share:.3f} "
                  f"[{share - error:.3f}, {share + error:.3f}]")
            print(f"   the FEWER-distinct seat won {decided - more_won}/{decided} = "
                  f"{(decided - more_won) / decided:.3f}")

        # CONTROL (the obvious confound): more distinct greens usually means MORE BUILDS, and more builds means a longer
        # engine. Hold the number of builds fixed by stratifying the pairs by their total green builds.
        totals = np.asarray([pair[2] + pair[3] for pair in pairs], dtype=np.float64)
        cuts = np.quantile(totals, [1 / 3, 2 / 3])
        print("\n   held fixed: pairs grouped by TOTAL green builds in the game")
        for name, keep in (("few builds", totals <= cuts[0]), ("mid builds", (totals > cuts[0]) & (totals <= cuts[1])),
                           ("many builds", totals > cuts[1])):
            if keep.sum() == 0:
                continue
            keep_more = delta_distinct[keep] > 0
            keep_fewer = delta_distinct[keep] < 0
            keep_won = delta_won[keep]
            decided_here = int(keep_more.sum() + keep_fewer.sum())
            line = f"   {name:12s} {int(keep.sum()):>3} games (total {totals[keep].min():.0f}-{totals[keep].max():.0f})"
            if decided_here:
                wins = int((keep_won[keep_more] > 0).sum() + (keep_won[keep_fewer] < 0).sum())
                line += f", more-distinct won {wins}/{decided_here} = {wins / decided_here:.3f}"
            print(line)

        # and the same question as a RATIO, which does not grow with the number of builds at all
        ratios = []
        for pair in pairs:
            a_distinct, b_distinct = pair[2], pair[3]
            share = a_distinct / max(a_distinct + b_distinct, 1) - b_distinct / max(a_distinct + b_distinct, 1)
            ratios.append((share, pair[1]))
        spread = np.asarray([item[0] for item in ratios], dtype=np.float64)
        print(f"\ncorrelation(share-of-distinct-greens difference, win difference): "
              f"{np.corrcoef(spread, delta_won)[0, 1]:+.3f}")


if __name__ == "__main__":
    main()
