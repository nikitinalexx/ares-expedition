"""The ocean race, part 2: does the agent take the ocean card LESS when flipping it would FEED the opponent?

Flipping an ocean triggers the on-flip effects of who owns them (`ArcticAlgae` 4 plants, `Fish`/`Herbivores`/`Penguins`
animals, `Zetacal` money+plants). So closing the last oceans before the opponent's phase 3 is not pure denial: it can pay
the opponent's engine. If the agent models the opponent, its take-rate in that situation should be LOWER when the opponent
holds an on-flip card with animals/plants on it - and the observation has exactly those features
(`op_fish_animal_count`, `op_herbivores_animal_count`, `op_penguins_animal_count`, `op_arctic_algae_animal_count`).

    py -3 ml/ocean_race_engine.py --pack C:/ares/pack/it2
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402
import card_census  # noqa: E402
import ocean_race  # noqa: E402

NAMES = ocean_race.NAMES
INDEX = ocean_race.INDEX
OCEANS = ocean_race.OCEANS
PICKS_KNOWN = ocean_race.PICKS_KNOWN
OPP_PICK3 = ocean_race.OPP_PICK3
OP_MC = INDEX.get("op_mc")
OP_ONFLIP = [INDEX[name] for name in ("op_fish_animal_count", "op_herbivores_animal_count",
                                      "op_penguins_animal_count", "op_arctic_algae_animal_count")
             if name in INDEX]
OP_ONFLIP_TAG = [INDEX[name] for name in ("op_table_played_animal",) if name in INDEX]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    args = parser.parse_args()

    names = card_census.id_to_name()
    ocean_ids = {card_id for card_id, name in names.items() if name in ocean_race.BUILD_OCEAN_CARDS}
    manifest = ares_data.open_pack(args.pack)
    data = ares_data.open_packed_type(args.pack, "BUILD_CARD", manifest)
    chosen = np.asarray(data["chosen"], dtype=np.int64)
    ids = data["ids"]
    obs = data["obs"]
    outcomes = np.asarray(data["outcome"], dtype=np.float64)

    groups = {"opponent HAS an on-flip engine": [0, 0], "opponent has NONE": [0, 0]}
    for index in range(len(chosen)):
        vector = np.asarray(obs[index], dtype=np.float32)
        if vector[OCEANS] > 2 or vector[PICKS_KNOWN] < 0.5 or vector[OPP_PICK3] < 0.5:
            continue
        candidates = [int(x) for x in np.atleast_1d(ids[index])]
        if not any(card_id in ocean_ids for card_id in candidates):
            continue
        engine = any(vector[position] > 0.5 for position in OP_ONFLIP + OP_ONFLIP_TAG)
        label = "opponent HAS an on-flip engine" if engine else "opponent has NONE"
        groups[label][0] += 1
        if int(ids[index][int(chosen[index])]) in ocean_ids:
            groups[label][1] += 1

    print(f"{os.path.basename(args.pack)}: ocean card available, <=2 oceans, opponent on phase 3")
    for label, (total, took) in groups.items():
        if total:
            print(f"  {label:34s} {total:>6} decisions, took the ocean card {took:>5} ({took / total:.0%})")
    print("\n  reading: a lower take-rate in the first row means the agent treats the flip as a GIFT to the opponent's "
          "on-flip engine, not only as denial. A higher or equal rate means it does not distinguish.")


if __name__ == "__main__":
    main()
