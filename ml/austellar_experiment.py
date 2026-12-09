"""Does TAKING Austellar pay? A natural experiment on the player's own variation.

The corporation is a delayed commitment: pick a milestone, complete it later, +3 TR. A one-ply search cannot value the commitment,
and the owner's point is that the player will not learn to take it without data where it was taken. The player already takes it in
half the offers, so the corpus contains BOTH branches: this compares the games where Austellar was taken with the games where it
was offered and declined.

    py -3 ml/austellar_experiment.py --raw C:/ares/data/austellar2k
"""
import argparse
import collections
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ares_data  # noqa: E402

AUSTELLAR = 10204


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw", required=True)
    parser.add_argument("--id", type=int, default=AUSTELLAR)
    args = parser.parse_args()
    margins = {}
    taken = {}
    offered = set()
    for path in ares_data.chunk_paths(args.raw, "PICK_CORPORATION"):
        _, rows = ares_data.read_decisions(path)
        for row in rows:
            key = (int(row["game"]), int(row["seat"]))
            margins[key] = float(row["margin"])
            candidates = [int(x) for x in row["ids"][:int(row["count"])]]
            if args.id in candidates:
                offered.add(key)
                if int(row["ids"][int(row["chosen"])]) == args.id:
                    taken[key] = True
    if not offered:
        raise SystemExit("Austellar was never offered in this corpus")
    taken_games = [margins[key] for key in offered if key in taken]
    declined_games = [margins[key] for key in offered if key not in taken]
    print(f"{args.raw}: Austellar offered in {len(offered)} seat-games, taken in {len(taken_games)}")
    print(f"  take rate: {100.0 * len(taken_games) / len(offered):.2f} % of offers, "
          f"offer rate: {100.0 * len(offered) / len(margins):.2f} % of seat-games")
    if len(taken_games) < 20:
        print(f"  {len(taken_games)} takes is too few for the margin comparison - the rate above is the readout")
        return
    mean_t = statistics.mean(taken_games)
    mean_d = statistics.mean(declined_games)
    sd_t = statistics.pstdev(taken_games)
    sd_d = statistics.pstdev(declined_games)
    se = (sd_t ** 2 / len(taken_games) + sd_d ** 2 / len(declined_games)) ** 0.5
    print(f"{args.raw}: Austellar offered in {len(offered)} seat-games, taken in {len(taken_games)}")
    print(f"  take rate: {100.0 * len(taken_games) / len(offered):.2f} % of offers, "
          f"offer rate: {100.0 * len(offered) / len(margins):.2f} % of seat-games")
    print(f"  mean final margin when TAKEN:    {mean_t:+7.2f}  (n={len(taken_games)}, sd {sd_t:.1f})")
    print(f"  mean final margin when DECLINED: {mean_d:+7.2f}  (n={len(declined_games)}, sd {sd_d:.1f})")
    print(f"  difference: {mean_t - mean_d:+7.2f} +- {1.96 * se:.2f} (95 %)")
    print("  reading: a difference clear of zero says the commitment pays in the games where it was taken - which would justify")
    print("  teaching the continuation weight; a difference inside the interval says the refusal is not the mistake.")


if __name__ == "__main__":
    main()
