"""What is the OCEAN branch actually worth in final points? The owner's "20 points" claim, measured by the end-of-game judge.

`-Dares.agent.search.judgeAudit=true` plays EVERY candidate of a decision to the END of the game in several determinised
worlds and prints, per candidate, the final margin. With the candidate ids now in the line (`[JUDGE] ... ids=`), this script
finds the decisions where an ocean-flipping card was on the menu and reports:

  * the mean final margin of the ocean candidate against the mean margin of the BEST alternative (and against "stop"),
  * how often the ocean branch was the best branch,
  * the paired difference, which is the number the owner's argument needs.

    py -3 ml/ocean_audit.py --log C:/ares/tmp/ocean_audit.log
"""
import argparse
import re
import sys

import os

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import card_census  # noqa: E402
import ocean_race  # noqa: E402

STOP = 0xFFFF


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", required=True)
    args = parser.parse_args()

    names = card_census.id_to_name()
    ocean_ids = {card_id for card_id, name in names.items() if name in ocean_race.BUILD_OCEAN_CARDS}

    rows = []
    pattern = re.compile(r"\[JUDGE\] type=(\w+).*?mean=([^ ]+) v=([^ ]+) ids=([0-9,]+)")
    with open(args.log, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            match = pattern.search(line)
            if not match:
                continue
            kind, means, values, ids = match.group(1), match.group(2), match.group(3), match.group(4)
            if kind != "BUILD_CARD":
                continue
            mean = [None if part == "na" else float(part) for part in means.split(",")]
            ids = [int(part) for part in ids.split(",")]
            if len(mean) != len(ids):
                continue
            if not any(card in ocean_ids for card in ids):
                continue
            rows.append((ids, mean))

    print(f"{len(rows)} audited build decisions with an ocean-flipping candidate")
    if not rows:
        raise SystemExit("nothing to report - the log has no such [JUDGE] line")

    ocean_best = alternative_best = 0
    paired = []
    for ids, mean in rows:
        ocean = [value for card, value in zip(ids, mean) if card in ocean_ids and value is not None]
        other = [value for card, value in zip(ids, mean) if card not in ocean_ids and value is not None]
        if not ocean or not other:
            continue
        best_ocean = max(ocean)
        best_other = max(other)
        paired.append(best_ocean - best_other)
        ocean_best += best_ocean >= best_other
        alternative_best += best_other > best_ocean

    if not paired:
        raise SystemExit("no decision had both an ocean candidate and an alternative with a usable margin")

    mean_gap = sum(paired) / len(paired)
    variance = sum((value - mean_gap) ** 2 for value in paired) / max(len(paired) - 1, 1)
    error = 1.96 * (variance / len(paired)) ** 0.5
    print(f"  ocean branch was the best branch in {ocean_best} decisions, the alternative in {alternative_best}")
    print(f"  paired margin: ocean - best alternative = {mean_gap:+.1f} points [{mean_gap - error:+.1f}, "
          f"{mean_gap + error:+.1f}] (95 %, {len(paired)} decisions)")
    print("\n  reading: a positive number means the end-of-game judge says closing the oceans WINS points in these"
          "\n  positions - the owner's claim - and the size says how many. A number around 0 or negative means the"
          "\n  branch is not worth what it looked like.")


if __name__ == "__main__":
    main()
