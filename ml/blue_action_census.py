"""Which blue actions does a player actually build and use? The owner's observation (02/12) as a measurement.

The owner's wife built `SoftwareStreamlining` ("draw two, then discard two") and `RedraftedContracts` ("discard up to three,
draw that many") - a card-selection engine that turns five bad cards into five good ones every round - while the agent had
only a single "draw one" action and therefore kept entering phase 3 for very little. This counts, per 1 000 games, how often
a corpus BUILDS those cards and how often it USES them, and what the most frequent blue actions actually are.

    py -3 ml/blue_action_census.py --pack C:/ares/pack/it2
    py -3 ml/blue_action_census.py --pack C:/ares/pack/it1
"""
import argparse
import os
import sys
from collections import Counter

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402
import card_census  # noqa: E402

STOP = 0xFFFF
BLOCK = 50_000
WATCHED = ("SoftwareStreamlining", "RedraftedContracts", "AssetLiquidation", "AdvancedScreeningTechnology",
           "BrainstormingSession", "MatterGenerator")


def chosen_ids(pack, manifest, decision_type):
    data = ares_data.open_packed_type(pack, decision_type, manifest)
    chosen = np.asarray(data["chosen"], dtype=np.int64)
    ids = data["ids"]
    picked = np.empty(len(chosen), dtype=np.int64)
    for start in range(0, len(chosen), BLOCK):
        stop = min(start + BLOCK, len(chosen))
        picked[start:stop] = [int(ids[row][int(chosen[row])]) for row in range(start, stop)]
    return picked[picked != STOP]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--top", type=int, default=12)
    args = parser.parse_args()

    manifest = ares_data.open_pack(args.pack)
    names = card_census.id_to_name()
    games = max(manifest["types"].get("PICK_CORPORATION", {}).get("rows", 0) // 2, 1)
    print(f"{os.path.basename(args.pack)}: {games} games")

    builds = chosen_ids(args.pack, manifest, "BUILD_CARD")
    actions = chosen_ids(args.pack, manifest, "PERFORM_BLUE_ACTION")

    print(f"\n{'card':30s} {'built /1000 games':>18} {'used /1000 games':>18}")
    for card in WATCHED:
        card_id = next((ident for ident, name in names.items() if name == card), None)
        if card_id is None:
            continue
        built = int((builds == card_id).sum())
        used = int((actions == card_id).sum())
        print(f"{card:30s} {built / games * 1000:>18.1f} {used / games * 1000:>18.1f}")

    print(f"\nmost frequent blue actions (of {len(actions)} activations, {len(actions) / games:.2f} per game):")
    for card_id, count in Counter(actions.tolist()).most_common(args.top):
        print(f"  {names.get(card_id, card_id):34s} {count:>6}  {count / games * 1000:>8.1f} per 1000 games "
              f"({count / max(len(actions), 1) * 100:>4.1f} % of activations)")

    print(f"\nmost built blue cards (of {len(builds)} builds, {len(builds) / games:.2f} per game):")
    colour_by_name = {}
    for colour in ("blue", "green", "red"):
        import glob
        for path in glob.glob(os.path.join(HERE, "..", "src", "main", "java", "com", "terraforming", "ares", "cards",
                                           colour, "*.java")):
            colour_by_name[os.path.splitext(os.path.basename(path))[0]] = colour
    blue_builds = [card_id for card_id in builds.tolist() if colour_by_name.get(names.get(card_id, "")) == "blue"]
    for card_id, count in Counter(blue_builds).most_common(args.top):
        print(f"  {names.get(card_id, card_id):34s} {count:>6}  {count / games * 1000:>8.1f} per 1000 games")


if __name__ == "__main__":
    main()
