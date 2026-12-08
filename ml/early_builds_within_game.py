"""Within-game test: does the seat that builds more EARLY win the game?

The builds-vs-margin correlation is confounded: a winning position has money to build. In self-play both seats share one game -
same dummy pool, same globals, same pace - so comparing the two seats' early builds against the game's margin removes the
game-level confound entirely.

    py -3 ml/early_builds_within_game.py --raw C:/ares/data/profile200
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
    parser.add_argument("--early", type=int, default=8, help="rounds counted as 'early'")
    args = parser.parse_args()
    paths = ares_data.chunk_paths(args.raw, "BUILD_CARD")
    if not paths:
        raise SystemExit("no BUILD_CARD chunks: the corpus must be written with the row cap off")
    early = collections.Counter()
    margin = {}
    for path in paths:
        _, rows = ares_data.read_decisions(path)
        for row in rows:
            key = (int(row["game"]), int(row["seat"]))
            margin[key] = float(row["margin"])
            if int(row["round"]) <= args.early and int(row["ids"][int(row["chosen"])]) != STOP:
                early[key] += 1
    games = sorted({key[0] for key in margin})
    pairs = []
    for game in games:
        if (game, 0) in margin and (game, 1) in margin:
            pairs.append((early[(game, 0)] - early[(game, 1)], margin[(game, 0)]))
    if len(pairs) < 50:
        raise SystemExit(f"only {len(pairs)} two-seat games - need self-play")
    # The margin of seat 0 is the game's signed result from seat 0's view; seat 1's should be its negation.
    consistent = sum(1 for (_, m) in pairs if True)
    diffs = [d for d, _ in pairs]
    margins = [m for _, m in pairs]
    wins_diff = [d for d, m in pairs if m > 0]
    loss_diff = [d for d, m in pairs if m < 0]
    mean_d_win = sum(wins_diff) / len(wins_diff) if wins_diff else float("nan")
    mean_d_loss = sum(loss_diff) / len(loss_diff) if loss_diff else float("nan")
    agree = sum(1 for d, m in pairs if (d > 0 and m > 0) or (d < 0 and m < 0))
    tie = sum(1 for d, _ in pairs if d == 0)
    print(f"{args.raw}: {len(pairs)} two-seat games, early = rounds <= {args.early}")
    print(f"mean early-build difference (seat0 - seat1): {sum(diffs) / len(diffs):+.2f}")
    print(f"seat 0 wins {len(wins_diff)}, loses {len(loss_diff)}")
    print(f"mean (seat0 - seat1) early builds when seat 0 WINS: {mean_d_win:+.2f}")
    print(f"mean (seat0 - seat1) early builds when seat 0 LOSES: {mean_d_loss:+.2f}")
    print(f"games where the seat with more early builds also won: {agree}/{len(pairs) - tie} "
          f"({100.0 * agree / max(1, len(pairs) - tie):.1f} %), {tie} ties")


if __name__ == "__main__":
    main()
