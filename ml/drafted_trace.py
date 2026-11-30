"""What happens to the cards a player DRAFTS? (the 2.1 % conversion, L398 - where do they go?)

On 200 uncapped games the player drafts 45.8 cards and builds 2.1 % of them. This traces each drafted card through the rest of
the game using the recorded BUILD_CARD menus:

  * BUILT      - it appears as the chosen card of a later build;
  * OFFERED    - it appeared in a later BUILD_CARD menu and was not chosen (a real rejection);
  * NEVER SEEN - it never appeared in a later menu at all (sold, discarded, or the menu was capped).

The split decides which hypothesis is right: a rejection is a value/judgement question, "never seen" is a hand/menu pipeline
question. Both are cheap to turn into a test; guessing between them is not.

    py -3 ml/drafted_trace.py --pack C:/ares/pack/fullrows200
"""
import argparse
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402


def rows_of(data):
    chosen = np.asarray(data["chosen"])
    ids = data["ids"]
    game = np.asarray(data["game"], dtype=np.int64)
    result = []
    for start in range(0, len(chosen), 2048):
        block = np.arange(start, min(start + 2048, len(chosen)))
        batch = ids[block]
        for local, row_index in enumerate(block):
            result.append((int(game[row_index]), batch[local], int(chosen[row_index])))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    args = parser.parse_args()

    manifest = ares_data.open_pack(args.pack)
    drafted = {}
    for g, row, pick in rows_of(ares_data.open_packed_type(args.pack, "DRAFT_CARDS", manifest)):
        value = int(row[pick])
        if value != 0xFFFF:
            drafted.setdefault(g, []).append(value)

    offered = {}
    built = {}
    for g, row, pick in rows_of(ares_data.open_packed_type(args.pack, "BUILD_CARD", manifest)):
        # the menu of one decision is the id row up to its count; count is not in this view, so use the row's non-sentinel
        # prefix. The pack stores the exact count per row in the `count` array, read here.
        pass

    build = ares_data.open_packed_type(args.pack, "BUILD_CARD", manifest)
    counts = np.asarray(build["count"])
    chosen_b = np.asarray(build["chosen"])
    ids_b = build["ids"]
    game_b = np.asarray(build["game"], dtype=np.int64)
    for start in range(0, len(chosen_b), 2048):
        block = np.arange(start, min(start + 2048, len(chosen_b)))
        batch = ids_b[block]
        for local, row_index in enumerate(block):
            g = int(game_b[row_index])
            offered.setdefault(g, set()).update(int(x) for x in batch[local][:int(counts[row_index])] if int(x) != 0xFFFF)
            pick = int(batch[local][int(chosen_b[row_index])])
            if pick != 0xFFFF:
                built.setdefault(g, set()).add(pick)

    total = hit_built = hit_offered = never = 0
    for g, cards in drafted.items():
        for card in set(cards):
            total += 1
            if card in built.get(g, set()):
                hit_built += 1
            elif card in offered.get(g, set()):
                hit_offered += 1
            else:
                never += 1
    print(f"{args.pack}: {len(drafted)} games, {total} distinct drafted cards")
    print(f"  built later          {hit_built:6d}  ({100.0 * hit_built / max(1, total):.1f} %)")
    print(f"  offered, not built   {hit_offered:6d}  ({100.0 * hit_offered / max(1, total):.1f} %)  <- a rejection")
    print(f"  never seen again     {never:6d}  ({100.0 * never / max(1, total):.1f} %)  <- sold/discarded/capped")


if __name__ == "__main__":
    main()
