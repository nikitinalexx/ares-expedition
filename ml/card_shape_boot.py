"""Cluster bootstrap for the card-shape comparison: resample GAMES, not rows.

The 02/12 shape numbers (entropy 0.895 vs 0.901, top-5 19.0 vs 20.7, tail-half 12.4 vs 15.1, rank correlation 0.48) came
from one 200-game corpus with no interval, and the adversarial review (docs/CRITIQUES.md) pointed out that at 200 games
none of the differences is distinguishable from zero: rows inside a game are not independent, so the unit must be the
GAME. This resamples games with replacement, recomputes both players' distributions from the resampled games and reports
the 95 % interval of each difference. An interval that contains zero is a null result, however many rows it was computed
from.

    py -3 ml/card_shape_boot.py --pack C:/ares/pack/h2h --colour green --seats-old 3 --seats-new 0,1 --resamples 3000
"""
import argparse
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


def histograms(pack, colour):
    """{(game, seat): {card: count}} over the pack's BUILD_CARD rows of one colour."""
    manifest = ares_data.open_pack(pack)
    data = ares_data.open_packed_type(pack, "BUILD_CARD", manifest)
    chosen = np.asarray(data["chosen"], dtype=np.int64)
    rows = len(chosen)
    names = card_census.id_to_name()
    colours = card_shape.colour_of()
    keep = {card for card, name in names.items() if colours.get(name, "") == colour}
    ids = data["ids"]
    result = {}
    for start in range(0, rows, BLOCK):
        stop = min(start + BLOCK, rows)
        index = np.arange(start, stop)
        seats = np.asarray(data["seat"][start:stop])
        games = np.asarray(data["game"][start:stop])
        picked = [int(ids[int(row)][int(column)]) for row, column in zip(index, chosen[start:stop])]
        for card, seat, game in zip(picked, seats.tolist(), games.tolist()):
            if card == STOP or card not in keep:
                continue
            entry = result.setdefault((int(game), int(seat)), {})
            entry[card] = entry.get(card, 0) + 1
    return result


def shape_of(histograms, games, seats):
    pooled = {}
    for game in games:
        for seat in seats:
            for card, count in histograms.get((game, seat), {}).items():
                pooled[card] = pooled.get(card, 0) + count
    return card_shape.shape(pooled), pooled


def spearman(a, b):
    rank_a = np.argsort(np.argsort(a))
    rank_b = np.argsort(np.argsort(b))
    return float(np.corrcoef(rank_a, rank_b)[0, 1])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--colour", default="green")
    parser.add_argument("--seats-old", default="3")
    parser.add_argument("--seats-new", default="0,1")
    parser.add_argument("--resamples", type=int, default=3000)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()

    old_seats = {int(part) for part in args.seats_old.split(",") if part.strip()}
    new_seats = {int(part) for part in args.seats_new.split(",") if part.strip()}
    histograms_by_seat = histograms(args.pack, args.colour)
    games = sorted({game for game, _ in histograms_by_seat})
    print(f"{os.path.basename(args.pack)}: {len(games)} games, {sum(sum(h.values()) for h in histograms_by_seat.values())} "
          f"{args.colour} builds in the sample")

    old_shape, old_counts = shape_of(histograms_by_seat, games, old_seats)
    new_shape, new_counts = shape_of(histograms_by_seat, games, new_seats)
    cards = sorted(set(old_counts) | set(new_counts))
    point = {"entropy_of_max": new_shape["entropy_of_max"] - old_shape["entropy_of_max"],
             "top5_share": new_shape["top5_share"] - old_shape["top5_share"],
             "head10_share": new_shape["head10_share"] - old_shape["head10_share"],
             "tail_half_share": new_shape["tail_half_share"] - old_shape["tail_half_share"],
             "distinct": new_shape["distinct"] - old_shape["distinct"]}

    rng = np.random.default_rng(args.seed)
    draws = {key: [] for key in point}
    rhos = []
    for _ in range(args.resamples):
        sample = [games[index] for index in rng.integers(0, len(games), len(games))]
        old_s, old_c = shape_of(histograms_by_seat, sample, old_seats)
        new_s, new_c = shape_of(histograms_by_seat, sample, new_seats)
        if not old_s or not new_s:
            continue
        for key in point:
            key_name = "distinct" if key == "distinct" else key
            draws[key].append(new_s[key_name] - old_s[key_name])
        a = np.asarray([old_c.get(card, 0) for card in cards], dtype=float)
        b = np.asarray([new_c.get(card, 0) for card in cards], dtype=float)
        rhos.append(spearman(a, b))

    print(f"\n{'metric':18s} {'new - old':>12s} {'95% interval (games resampled)':>32s}  verdict")
    for key, value in point.items():
        values = np.asarray(draws[key], dtype=float)
        low, high = np.percentile(values, [2.5, 97.5])
        verdict = "NULL (interval contains 0)" if low <= 0 <= high else "outside zero"
        print(f"{key:18s} {value:+12.3f} {f'[{low:+.3f}, {high:+.3f}]':>32s}  {verdict}")
    rhos = np.asarray(rhos, dtype=float)
    print(f"{'rank correlation':18s} {spearman(np.asarray([old_counts.get(c, 0) for c in cards], dtype=float), np.asarray([new_counts.get(c, 0) for c in cards], dtype=float)):+12.3f} "
          f"{f'[{np.percentile(rhos, 2.5):+.3f}, {np.percentile(rhos, 97.5):+.3f}]':>32s}")

    # top-k correlations: the low overall rho can come from the mid-tail while the favourites agree
    print("\ntop-k agreement (tie-corrected Spearman over the k most-built cards of the pool):")
    order = np.argsort(-(np.asarray([old_counts.get(c, 0) for c in cards], dtype=float)
                         + np.asarray([new_counts.get(c, 0) for c in cards], dtype=float)))
    for k in (5, 10, 20, 30, 50, len(cards)):
        chosen = order[:k]
        if len(chosen) < 3:
            continue
        a = np.asarray([old_counts.get(cards[i], 0) for i in chosen], dtype=float)
        b = np.asarray([new_counts.get(cards[i], 0) for i in chosen], dtype=float)
        print(f"  top-{k:<3d} rho {spearman(a, b):+.3f}")


if __name__ == "__main__":
    main()
