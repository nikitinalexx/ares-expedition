"""Does WHEN the builds happen matter? Early builds pay `23 - r` times, so the timing is a mechanism, not a detail.

Reads a raw corpus written with the row cap off, splits each seat-game's builds into the first/middle/last third of the game
(by the `round` label) and reports the mean realised margin by early-build quartile. If early builds carry the correlation and
late ones do not, the mechanism is "production compounds", not "more is always better".

    py -3 ml/builds_by_phase_vs_margin.py --raw C:/ares/data/profile200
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
    parser.add_argument("--raw", required=True)
    args = parser.parse_args()
    paths = ares_data.chunk_paths(args.raw, "BUILD_CARD")
    if not paths:
        raise SystemExit("no BUILD_CARD chunks: the corpus must be written with --max-rows-per-game-type 0")
    total_rounds = {}
    early = collections.Counter()
    late = collections.Counter()
    margin_of = {}
    for path in paths:
        _, rows = ares_data.read_decisions(path)
        for row in rows:
            key = (int(row["game"]), int(row["seat"]))
            margin_of[key] = float(row["margin"])
            rounds = int(row["round"])
            total_rounds[key] = max(total_rounds.get(key, 0), rounds)
            if int(row["ids"][int(row["chosen"])]) == STOP:
                continue
            if rounds <= 8:
                early[key] += 1
            elif rounds >= 16:
                late[key] += 1

    keys = [key for key in margin_of if early[key] + late[key] > 0]
    if len(keys) < 100:
        raise SystemExit("too few seat-games")

    def report(label, counts):
        ordered = sorted(counts[key] for key in keys)
        q1, q2, q3 = (ordered[int(len(ordered) * q) - 1] for q in (0.25, 0.5, 0.75))
        buckets = collections.OrderedDict()
        for name, low, high in (("<=%d" % q1, -1, q1), ("%d-%d" % (q1 + 1, q2), q1, q2),
                                ("%d-%d" % (q2 + 1, q3), q2, q3), (">%d" % q3, q3, 10 ** 6)):
            values = [margin_of[key] for key in keys if low < counts[key] <= high]
            if values:
                buckets[name] = (sum(values) / len(values), len(values))
        xs = [counts[key] for key in keys]
        ys = [margin_of[key] for key in keys]
        mean_x = sum(xs) / len(xs)
        mean_y = sum(ys) / len(ys)
        cov = sum((a - mean_x) * (b - mean_y) for a, b in zip(xs, ys))
        sx = sum((a - mean_x) ** 2 for a in xs) ** 0.5
        sy = sum((b - mean_y) ** 2 for b in ys) ** 0.5
        print(f"{label}: mean {mean_x:.2f} builds, correlation with margin {cov / (sx * sy):+.3f}")
        for name, (mean, n) in buckets.items():
            print(f"  {name:>10s}: {mean:+7.2f}  (n={n})")
        print()

    report("EARLY builds (rounds <= 8)", early)
    report("LATE builds (rounds >= 16)", late)


if __name__ == "__main__":
    main()
