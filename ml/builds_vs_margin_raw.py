"""Is building more actually better? The owner's question, measured on an UNCAPPED corpus.

A packed corpus is written with `--max-rows-per-game-type 8`, so counting BUILD_CARD rows per game inside a pack measures the
sampling, not the play (L387's defect). This reads a RAW corpus written with `--max-rows-per-game-type 0` and counts the real
build decisions per seat-game against the realised margin.

    py -3 ml/builds_vs_margin.py --raw C:/ares/data/profile200 --games 200
"""
import argparse
import collections
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ares_data  # noqa: E402

STOP = 65535


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw", required=True, help="a raw corpus directory written with --max-rows-per-game-type 0")
    parser.add_argument("--games", type=int, default=0, help="games in the corpus (0 = infer from the rows)")
    args = parser.parse_args()
    paths = ares_data.chunk_paths(args.raw, "BUILD_CARD")
    if not paths:
        raise SystemExit(f"no BUILD_CARD chunks in {args.raw} - was it written with the row cap off?")
    counts = collections.Counter()
    stops = collections.Counter()
    margin_of = {}
    games_seen = set()
    for path in paths:
        _, rows = ares_data.read_decisions(path)
        for row in rows:
            key = (int(row["game"]), int(row["seat"]))
            games_seen.add(key[0])
            pick = int(row["ids"][int(row["chosen"])])
            if pick == STOP:
                stops[key] += 1
            else:
                counts[key] += 1
            margin_of[key] = float(row["margin"])
    rows_out = [(counts[key], stops[key], margin_of[key]) for key in counts]
    if len(rows_out) < 100:
        raise SystemExit(f"only {len(rows_out)} seat-games - too small")
    build_values = [row[0] for row in rows_out]
    margins = [row[2] for row in rows_out]
    mean_c = sum(build_values) / len(build_values)
    mean_m = sum(margins) / len(margins)
    cov = sum((c - mean_c) * (m - mean_m) for c, m in zip(build_values, margins))
    sc = sum((c - mean_c) ** 2 for c in build_values) ** 0.5
    sm = sum((m - mean_m) ** 2 for m in margins) ** 0.5
    correlation = cov / (sc * sm) if sc and sm else float("nan")

    ordered = sorted(build_values)
    q1, q2, q3 = (ordered[int(len(ordered) * q) - 1] for q in (0.25, 0.5, 0.75))
    buckets = collections.OrderedDict()
    for label, low, high in (("<=%d" % q1, -1, q1), ("%d-%d" % (q1 + 1, q2), q1, q2),
                             ("%d-%d" % (q2 + 1, q3), q2, q3), (">%d" % q3, q3, 10 ** 6)):
        buckets[label] = [m for c, _, m in rows_out if low < c <= high]

    print(f"{args.raw}: {len(rows_out)} seat-games over {len(games_seen)} games")
    print(f"builds per seat-game: mean {mean_c:.2f}, median {ordered[len(ordered) // 2]}, max {max(build_values)}")
    print(f"declined build opportunities per seat-game: {sum(stops.values()) / len(rows_out):.2f}")
    print(f"correlation(builds, realised margin) = {correlation:+.3f}")
    print()
    print("mean realised margin by build-count quartile:")
    for label, values in buckets.items():
        if values:
            print(f"  {label:>10s}: {sum(values) / len(values):+7.2f}  (n={len(values)})")


if __name__ == "__main__":
    main()
