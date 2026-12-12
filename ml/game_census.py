"""A census of one corpus: what each seat did, per game, by decision type - the table a direction needs (Review 27).

Review 27's first chapter is not a lever but a census: cards seen, kept, sold, built; how often a build was declined; how the
game ended. Without it, a build-count or phase-mix proposal is a guess about which constraint binds.

    py -3 ml/game_census.py --raw C:/ares/data/netprofile --label "vs NETWORK"
    py -3 ml/game_census.py --raw C:/ares/data/profile200 --label "self-play"

Reads RAW corpora written with the row cap off. Seat 0/1 are the two players; in `netprofile` seat 0 is ours and seat 1 is
NETWORK (bundle_vs_network runs --a AGENT --b NETWORK).
"""
import argparse
import collections
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ares_data  # noqa: E402

STOP = 65535
TYPES = ("BUILD_CARD", "STANDARD_ACTION", "SELL_CARDS", "SELL_CARDS_LAST_ROUND", "DRAFT_CARDS",
         "PERFORM_BLUE_ACTION", "BUILD_PAYMENT", "MULLIGAN")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw", required=True)
    parser.add_argument("--label", default="")
    args = parser.parse_args()
    counts = collections.defaultdict(collections.Counter)      # seat -> type -> decisions
    built = collections.defaultdict(collections.Counter)       # seat -> "build"/"stop"
    margins = collections.defaultdict(list)
    rounds = {}
    for decision in TYPES:
        paths = ares_data.chunk_paths(args.raw, decision)
        for path in paths:
            _, rows = ares_data.read_decisions(path)
            for row in rows:
                seat = int(row["seat"])
                counts[seat][decision] += 1
                rounds[(int(row["game"]), seat)] = max(rounds.get((int(row["game"]), seat), 0), int(row["round"]))
                margins[seat].append(float(row["margin"]))
                if decision == "BUILD_CARD":
                    pick = int(row["ids"][int(row["chosen"])])
                    built[seat]["stop" if pick == STOP else "build"] += 1

    games = len({key[0] for key in rounds})
    print(f"{args.label or args.raw}: {games} games, uncapped")
    header = "seat | " + " | ".join(name[:9] for name in TYPES) + " | builds/g | declined/g | mean rounds"
    print(header)
    for seat in sorted(counts):
        row = [f"{counts[seat][name] / games:9.2f}" for name in TYPES]
        print(f"  {seat}  | " + " | ".join(row)
              + f" | {built[seat]['build'] / games:8.2f} | {built[seat]['stop'] / games:11.2f}"
              + f" | {statistics.mean([v for (g, s), v in rounds.items() if s == seat]):.1f}")


if __name__ == "__main__":
    main()
