"""Which score channel DECIDES a game? The exchange-rate question, measured from the census.

The owner's point (09/12): the channels are substitutes, so "increase one channel" is not a lever - only the marginal exchange rate
matters. This reads `scores.csv` (one row per seat per game, with the channel breakdown) and reports, per channel:

  - its share of the variance of the margin between the two seats,
  - P(win the game | this seat scored more on this channel) against P(win | it scored less),

which is the empirical exchange rate: a channel that decides games shows a large conditional gap, a channel that is noise shows
none.

    py -3 ml/channel_exchange.py --scores C:/ares/data/census_net/scores.csv
"""
import argparse
import collections
import statistics


def load(path):
    rows = []
    with open(path, encoding="utf-8") as handle:
        header = handle.readline().strip().split(",")
        for line in handle:
            parts = line.strip().split(",")
            if len(parts) == len(header):
                rows.append(dict(zip(header, parts)))
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--scores", required=True)
    args = parser.parse_args()
    rows = load(args.scores)
    channels = ("terraformingRating", "forests", "cards", "resourceCards", "milestones", "awards", "extra")
    games = collections.defaultdict(dict)
    key_field = "uuid" if "uuid" in (rows[0] if rows else {}) else "seat"
    # Rows come in pairs (seat 0 and seat 1 of one game). Without a game id the pairs are consecutive.
    pairs = []
    for index in range(0, len(rows) - 1, 2):
        first, second = rows[index], rows[index + 1]
        if first[key_field] == second[key_field]:
            continue
        pairs.append((first, second))
    if len(pairs) < 50:
        raise SystemExit(f"only {len(pairs)} seat pairs - the file is not paired")

    diffs = {name: [] for name in channels}
    totals = []
    for first, second in pairs:
        total_first = sum(int(first[name]) for name in channels)
        total_second = sum(int(second[name]) for name in channels)
        totals.append(total_first - total_second)
        for name in channels:
            diffs[name].append(int(first[name]) - int(second[name]))
    variance_total = statistics.pvariance(totals)
    print(f"{len(pairs)} games; margin mean {statistics.mean(totals):+.2f}, sd {variance_total ** 0.5:.1f}")
    print()
    print("channel | share of the margin's variance | P(win | more) | P(win | less)")
    for name in channels:
        values = diffs[name]
        share = statistics.pvariance(values) / variance_total if variance_total else 0.0
        more = [t for t, d in zip(totals, values) if d > 0]
        less = [t for t, d in zip(totals, values) if d < 0]
        p_more = sum(1 for m in more if m > 0) / len(more) if more else float("nan")
        p_less = sum(1 for m in less if m > 0) / len(less) if less else float("nan")
        print(f"  {name:18s} {share:8.3f}            {p_more:5.2f}          {p_less:5.2f}")


if __name__ == "__main__":
    main()
