"""Is building more actually better? The owner's question (L579/L580: our player builds ~25 a game, NETWORK ~42).

The record says a corpus inherits its generator's strength (L48), so a "build-heavy teacher" is only worth training if more
builds correlate with winning in games our player actually played. This reads an existing pack: the number of BUILD_CARD
decisions per (game, seat) against that row's realised margin. No games are played, no simulation, no new label.

    py -3 ml/builds_vs_margin.py --pack C:/ares/pack/policy_it7
"""
import argparse
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ares_data  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    args = parser.parse_args()
    manifest = ares_data.open_pack(args.pack)
    data = ares_data.open_packed_type(args.pack, "BUILD_CARD", manifest)
    games = [int(value) for value in data["game"]]
    seats = [int(value) for value in data["seat"]]
    margins = [float(value) for value in data["margin"]]
    chosen = data["chosen"]
    ids = data["ids"]

    builds = collections.Counter()
    margin_of = {}
    stopped = collections.Counter()
    for index in range(len(games)):
        key = (games[index], seats[index])
        pick = int(ids[index][int(chosen[index])])
        if pick == 65535:                      # the STOP candidate: declining a build
            stopped[key] += 1
        else:
            builds[key] += 1
        margin_of[key] = margins[index]

    rows = [(builds[key], stopped[key], margin_of[key]) for key in builds]
    if len(rows) < 100:
        raise SystemExit(f"only {len(rows)} seat-games - the pack is too small for this question")
    counts = [row[0] for row in rows]
    margins = [row[2] for row in rows]
    mean_c = sum(counts) / len(counts)
    mean_m = sum(margins) / len(margins)
    cov = sum((c - mean_c) * (m - mean_m) for c, m in zip(counts, margins))
    sc = sum((c - mean_c) ** 2 for c in counts) ** 0.5
    sm = sum((m - mean_m) ** 2 for m in margins) ** 0.5
    correlation = cov / (sc * sm) if sc and sm else float("nan")

    # Split the seat-games into build-count quartiles and report the mean margin of each: a flat profile means "builds do not
    # decide games", a rising one is the owner's hypothesis, a falling one says the player wins by NOT building.
    counts_sorted = sorted(counts)
    q1, q2, q3 = (counts_sorted[int(len(counts_sorted) * q) - 1] for q in (0.25, 0.5, 0.75))
    buckets = {"<=%d" % q1: [], "%d-%d" % (q1 + 1, q2): [], "%d-%d" % (q2 + 1, q3): [], ">%d" % q3: []}
    for c, _, m in rows:
        if c <= q1:
            buckets["<=%d" % q1].append(m)
        elif c <= q2:
            buckets["%d-%d" % (q1 + 1, q2)].append(m)
        elif c <= q3:
            buckets["%d-%d" % (q2 + 1, q3)].append(m)
        else:
            buckets[">%d" % q3].append(m)

    print(f"{args.pack}: {len(rows)} seat-games, {mean_c:.1f} builds a game on average")
    print(f"correlation(builds, realised margin) = {correlation:+.3f}")
    print()
    print("mean margin by build-count quartile:")
    for label, values in buckets.items():
        if values:
            print(f"  {label:>10s}: {sum(values) / len(values):+7.2f}  (n={len(values)})")
    print()
    print("stops (declined builds) per game: %.1f" % (sum(row[1] for row in rows) / len(rows)))


if __name__ == "__main__":
    main()
