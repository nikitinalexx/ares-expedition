"""Which milestone and which tag does the player actually pick when it takes Austellar?

The corporation's on-built effect needs TWO inputs: a tag (10 real tags) and one of the milestones in play. `CorporationDecisions`
enumerates every pair (tag, milestone) as its own candidate, so the choice is made by `OnePlySearch.chooseCorporation`, which
scores each option by V of the AFTERSTATE observation. That means the milestone can be valued (the observation carries
`milestone_X_isAustellarPick` and the progress of every milestone), but the TAG cannot: the afterstate observation is identical
for all ten tags (`cardToTag` is not an observation feature), so the first candidate wins every tie - which is SPACE, the first
real tag, unless the milestone part changes the score.

This decodes the candidate features of the chosen option in logged games, so the claim is a count and not a reading of the code.

    py -3 ml/austellar_choice.py --raw C:/ares/data/austellar2k
"""
import argparse
import collections
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ares_data  # noqa: E402

AUSTELLAR = 10204
TAGS = ["SPACE", "EARTH", "EVENT", "SCIENCE", "PLANT", "ENERGY", "BUILDING", "ANIMAL", "JUPITER", "MICROBE"]


def layout(names):
    """Offsets of the corporation / tag / milestone blocks inside the candidate features."""
    corporation = names.index("corporation_") if "corporation_" in names else 0
    return corporation


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw", required=True)
    parser.add_argument("--id", type=int, default=AUSTELLAR)
    args = parser.parse_args()

    # The candidate layout: [corporation one-hot(SIGNATURE)][phase upgrade(10)][tag(10)][slot(8)][milestone type(15)].
    # SIGNATURE is the number of corporation CLASSES, so it is derived from the feature width and the known tail sizes.
    width, upgrade, tags, slots, types = None, 10, 10, 8, 15
    chosen_tags = collections.Counter()
    chosen_types = collections.Counter()
    offered_milestones = collections.Counter()
    rows_offered = 0
    rows_taken = 0
    for path in ares_data.chunk_paths(args.raw, "PICK_CORPORATION"):
        _, rows = ares_data.read_decisions(path)
        for row in rows:
            feat = np.asarray(row["feat"], dtype=np.float32)
            count = int(row["count"])
            if width is None:
                width = feat.shape[1]
            signature = width - (upgrade + tags + slots + types)
            # corporation ids are not the one-hot index, so "is Austellar offered" is read from the choice ids
            ids = [int(x) for x in row["ids"][:count]]
            if args.id not in ids:
                continue
            rows_offered += 1
            index = int(row["chosen"])
            if ids[index] != args.id:
                continue
            rows_taken += 1
            chosen = feat[index]
            tag_part = chosen[signature + upgrade:signature + upgrade + tags]
            slot_part = chosen[signature + upgrade + tags:signature + upgrade + tags + slots]
            type_part = chosen[signature + upgrade + tags + slots:]
            if tag_part.sum() > 0:
                chosen_tags[int(np.argmax(tag_part))] += 1
            if type_part.sum() > 0:
                chosen_types[int(np.argmax(type_part))] += 1
            for position in np.flatnonzero(type_part):
                offered_milestones[int(position)] += 1

    if not rows_offered:
        raise SystemExit("Austellar was never offered in this corpus")
    print("%s: Austellar offered in %d seat-games, taken in %d (%.1f %%)"
          % (args.raw, rows_offered, rows_taken, 100.0 * rows_taken / rows_offered))
    print("candidate feature width %d, corporation block %d, tag block %d..%d, type block %d..%d"
          % (width, signature, signature + upgrade, signature + upgrade + tags - 1,
             signature + upgrade + tags + slots, width - 1))
    print("\nthe TAG chosen on every take:")
    for index, count in chosen_tags.most_common():
        name = TAGS[index] if index < len(TAGS) else "tag %d" % index
        print("  %-9s %3d  (%.0f %%)" % (name, count, 100.0 * count / max(rows_taken, 1)))
    print("distinct tags used: %d of %d" % (len(chosen_tags), len(TAGS)))
    print("\nthe MILESTONE TYPE the cue was placed on:")
    for index, count in chosen_types.most_common():
        print("  type %2d  %3d" % (index, count))
    print("distinct milestone types used: %d" % len(chosen_types))
    print("\nreading: a tag distribution concentrated on one value while ten are legal is the blindness the observations imply")
    print("(the afterstate observation has no feature for the tag), and it is not a judgement of the milestone choice.")


if __name__ == "__main__":
    main()
