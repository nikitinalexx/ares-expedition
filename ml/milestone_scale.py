"""What the observation actually says about a milestone: its scale, its states, and whether every type in play is even encoded.

The owner's questions (10/12): is Gardener's progress 0, 1/3, 2/3, 3/3, and an income milestone's 1/10..10/10? Are those scales
separate parameters or one column that jumps between 1/3 and 1/10? This reads the pack, so the answers are counts, not a reading of
`MilestonesAwardsFeature` (which writes `value / maxValue`, clipped at 1, per milestone type).

    py -3 ml/milestone_scale.py --pack C:/ares/pack/fresh20k
"""
import argparse
import collections
import json
import os
import sys

import numpy as np


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--names", default="D:/ares/tmp/names_now.json")
    parser.add_argument("--types", default="PICK_PHASE,BUILD_CARD,DRAFT_CARDS,PICK_CORPORATION")
    parser.add_argument("--rows", type=int, default=40000)
    args = parser.parse_args()

    names = json.load(open(args.names, encoding="utf-8"))
    milestone = [i for i, name in enumerate(names) if name.startswith("milestone_")]
    types = [names[i][len("milestone_"):-len("_isInGame")] for i in milestone if names[i].endswith("_isInGame")]
    columns = {}
    for short in types:
        columns[short] = {
            "in_game": names.index("milestone_%s_isInGame" % short),
            "mine": names.index("milestone_%s_myProgress" % short),
            "theirs": names.index("milestone_%s_opponentProgress" % short),
            "token": names.index("milestone_%s_isAustellarPick" % short),
        }
    manifest = json.load(open(os.path.join(args.pack, "manifest.json"), encoding="utf-8"))

    in_play = collections.Counter()
    values = {short: collections.Counter() for short in types}
    rng = np.random.default_rng(3)
    for decision_type in [t.strip() for t in args.types.split(",") if t.strip()]:
        info = manifest["types"].get(decision_type)
        path = os.path.join(args.pack, decision_type + ".obs.f16")
        if not info or not os.path.exists(path):
            continue
        obs = np.memmap(path, dtype=np.float16, mode="r").reshape(int(info["rows"]), len(names))
        rows = int(info["rows"])
        take = np.arange(rows) if rows <= args.rows else rng.choice(rows, args.rows, replace=False)
        block = np.asarray(obs[np.sort(take), :], dtype=np.float32)
        counts = sum((block[:, columns[s]["in_game"]] > 0).astype(int) for s in types)
        for count in counts.astype(int):
            in_play[int(count)] += 1
        for short in types:
            live = block[:, columns[short]["in_game"]] > 0
            for value in block[live, columns[short]["mine"]]:
                values[short][round(float(value), 2)] += 1
        del obs

    print("milestone types ENCODED in the observation: %d (%s)" % (len(types), ", ".join(types)))
    print("\nhow many milestones were in play on a row (the encoded ones):")
    for count in sorted(in_play):
        print("  %d in play: %d rows" % (count, in_play[count]))

    print("\ndistinct progress values seen per milestone (value -> rows), top 8:")
    for short in types:
        if not values[short]:
            continue
        top = values[short].most_common(8)
        denom = max(1, values[short].most_common(1)[0][1])
        print("  %-12s %s" % (short, ", ".join("%.2f x%d" % (v, c) for v, c in top)))
        print("               %d distinct values over %d rows" % (len(values[short]), sum(values[short].values())))
    print("\nreading: one normalised column PER milestone type (value/target, clipped at 1) is what the encoder writes, so scales")
    print("are not mixed - but the count of milestones in play says whether every type a game uses is represented at all.")


if __name__ == "__main__":
    main()
