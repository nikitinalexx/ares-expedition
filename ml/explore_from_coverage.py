"""Turn a measured per-type coverage into the exploration flags of the NEXT corpus.

Why it exists (owner, 27/11): a self-play loop optimises and shrinks - it stops visiting the menus it has stopped
liking, and nothing notices. Exploration develops it, but a fixed rate is a guess. This reads `ml/action_coverage.py`
output and sets the per-type probability from the measured gap:

    p = clamp(scale * (1 - coverage), floor, cap)

so a type the player ignores is explored hard, a well-covered type is nearly greedy, and the floor keeps the corpus
from collapsing into one option.

    py -3 ml/explore_from_coverage.py D:/ares/tmp/coverage_cycle2.json [--floor 0.05] [--cap 0.30]
    -> BUILD_CARD:0.28,BLUE_INPUT:0.30,...

The printed spec is passed as `-Dares.agent.explore=<spec>` with
`-Dares.agent.explore.guided=<the same types>:1.0` so the sampled move stays near the value's own ranking instead of
being uniformly random.
"""
import argparse
import json
import math
import sys

SKIP = {"AFTERSTATE", "COLLECT_INCOME", "UNMI_RT"}
# Types whose menu is a forced order (the value orders, it does not decide) are explored less: a random discard or a
# random end-of-round sale teaches the value nothing about a strategy.
FORCED = {"DISCARD_CARDS", "SELL_CARDS", "SELL_CARDS_LAST_ROUND"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("coverage")
    parser.add_argument("--floor", type=float, default=0.05)
    parser.add_argument("--cap", type=float, default=0.30)
    parser.add_argument("--scale", type=float, default=0.5)
    parser.add_argument("--forced-factor", type=float, default=0.4)
    args = parser.parse_args()

    data = json.load(open(args.coverage))
    parts = []
    for decision, row in sorted(data.items()):
        if decision in SKIP:
            continue
        # `coverage` in the JSON is entropy / log(mean menu size), which exceeds 1 when the menu size varies; the
        # normalised value that answers "how much of the catalogue does the player use" is entropy / log(#values).
        entropy = float(row.get("entropy", 0.0))
        values = max(2.0, float(row.get("values", 2.0)))
        coverage = entropy / math.log(values) if values > 1 else 1.0
        coverage = max(0.0, min(1.0, coverage))
        p = max(args.floor, min(args.cap, args.scale * (1.0 - coverage)))
        if decision in FORCED:
            p *= args.forced_factor
        parts.append("%s:%.3f" % (decision, round(p, 3)))
    if not parts:
        print("", end="")
        return 0
    print(",".join(parts))
    return 0


if __name__ == "__main__":
    sys.exit(main())
