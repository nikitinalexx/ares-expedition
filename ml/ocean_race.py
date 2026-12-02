"""Does the agent close the last oceans in phase 2 when the opponent is committed to phase 3? (the owner's case)

The owner's case (02/12): two oceans left, he picks phase 2 and holds `IceAsteroid`/`GiantIceAsteroid` ("flip 2 ocean
tiles", red = phase 2), the opponent picked phase 3 with money for standard projects (15 MC per ocean) and animals that
trigger on ocean flips (`Fish`, `Herbivores`, `ArcticAlgae`, `Penguins`). Phase 2 resolves before phase 3, so playing the
card denies all of it.

The observation carries everything needed: `oceans_left`, `ctx:current_phase_N`, `ctx:opponent_pick_N`,
`ctx:picks_are_known`, `op_mc`, and the opponent's per-card animal counts (`op_fish_animal_count`,
`op_herbivores_animal_count`, ...). This measures whether the agent TAKES the ocean card in those states.

    py -3 ml/ocean_race.py --pack C:/ares/pack/it1
    py -3 ml/ocean_race.py --pack C:/ares/pack/it2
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

NAMES = json.load(open("D:/ares/tmp/names_now.json", encoding="utf-8"))
INDEX = {name: position for position, name in enumerate(NAMES)}
OCEANS = INDEX["oceans_left"]
PICKS_KNOWN = INDEX["ctx:picks_are_known"]
OPP_PICK3 = INDEX["ctx:opponent_pick_3"]
CURRENT_PHASE2 = INDEX["ctx:current_phase_2"]
OP_MC = INDEX["op_mc"]
OP_ANIMALS = [INDEX[name] for name in ("op_fish_animal_count", "op_herbivores_animal_count",
                                       "op_penguins_animal_count", "op_arctic_algae_animal_count")
              if name in INDEX]

# Cards that flip an ocean when BUILT (green = phase 1, red = phase 2), read from the card definitions on 02/12.
BUILD_OCEAN_CARDS = {"BedrockWellbore", "InvasiveIrrigation", "PrivateInvestorBeach", "TrappedHeat",
                     "ArtificialLake", "Comet", "ConvoyFromEuropa", "Crater", "GiantIceAsteroid", "IceAsteroid",
                     "DeimosDown", "ImportOfAdvancedGHG"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--limit", type=int, default=0, help="stop after N BUILD_CARD rows (0 = all)")
    args = parser.parse_args()

    names = card_census.id_to_name()
    ocean_ids = {card_id for card_id, name in names.items() if name in BUILD_OCEAN_CARDS}
    manifest = ares_data.open_pack(args.pack)
    data = ares_data.open_packed_type(args.pack, "BUILD_CARD", manifest)
    chosen = np.asarray(data["chosen"], dtype=np.int64)
    ids = data["ids"]
    obs = data["obs"]
    outcomes = np.asarray(data["outcome"], dtype=np.float64)
    rows = len(chosen) if not args.limit else min(args.limit, len(chosen))

    situations = took = opportunities = 0
    wins_took, wins_passed = [], []
    for index in range(rows):
        vector = np.asarray(obs[index], dtype=np.float32)
        if vector[OCEANS] > 2 or vector[PICKS_KNOWN] < 0.5 or vector[OPP_PICK3] < 0.5:
            continue
        candidates = [int(x) for x in np.atleast_1d(ids[index])]
        ocean_available = [card_id for card_id in candidates if card_id in ocean_ids]
        if not ocean_available:
            continue
        situations += 1
        opportunities += 1
        picked = int(ids[index][int(chosen[index])])
        if picked in ocean_ids:
            took += 1
            wins_took.append(outcomes[index] > 0.5)
        else:
            wins_passed.append(outcomes[index] > 0.5)

    print(f"{os.path.basename(args.pack)}: BUILD_CARD rows scanned {rows}")
    print(f"  states with <=2 oceans, picks known, OPPONENT ON PHASE 3, and an ocean-flipping card in the candidates: "
          f"{opportunities}")
    if opportunities:
        print(f"  the agent took it: {took} ({took / opportunities:.0%})")
    total_situations = situations
    print(f"  (total such states, including the ones without an ocean card: {total_situations})")
    if wins_took:
        print(f"  win rate when it took the ocean card: {np.mean(wins_took):.3f} ({len(wins_took)} decisions)")
    if wins_passed:
        print(f"  win rate when it did not:            {np.mean(wins_passed):.3f} ({len(wins_passed)} decisions)")
    print("\n  caveat: decisions are not independent (many per game) and the corpus is capped at 8 rows per type per game, "
          "so these are rates over a SAMPLE of build decisions, not per-game counts.")


if __name__ == "__main__":
    main()
