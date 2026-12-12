"""Does the player ADAPT when the opponent also has a phase-3 engine? The owner's refined hypothesis.

The owner (03/12): if the opponent's phase 3 is strong too, a good player stops investing in it, shifts to phases 1-2 (green,
blue/red builds) and plays phase 5 more - he changes the plan. The agent, the hypothesis goes, keeps going into 3 and
loses. This measures the adaptation directly: classify each player-game by the opponent's blue-card count EARLY (round 5),
then compare what that player did AFTERWARDS - builds by colour, phase mix - in the two groups, separately for our agent and
for the past champion it faced.

    py -3 ml/adaptation.py --pack C:/ares/pack/h2h1k [--round 5]
"""
import argparse
import json
import os
import sys
from collections import Counter

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402
import card_census  # noqa: E402
import card_shape  # noqa: E402

BLOCK = 50_000
STOP = 0xFFFF
NAMES = json.load(open("D:/ares/tmp/names_now.json", encoding="utf-8"))
INDEX = {name: position for position, name in enumerate(NAMES)}
ROUND = INDEX["extra:round/40"]
OPP_BLUE = INDEX["op_blue_cards_count"]
MY_BLUE = INDEX["blue_cards_count"]


def rows_of(pack, decision_type):
    manifest = ares_data.open_pack(pack)
    data = ares_data.open_packed_type(pack, decision_type, manifest)
    chosen = np.asarray(data["chosen"], dtype=np.int64)
    ids = data["ids"]
    obs = data["obs"]
    seats = np.asarray(data["seat"])
    games = np.asarray(data["game"]).astype("U32")
    outcomes = np.asarray(data["outcome"], dtype=np.float64)
    for start in range(0, len(chosen), BLOCK):
        stop = min(start + BLOCK, len(chosen))
        for offset in range(start, stop):
            yield {"obs": np.asarray(obs[offset], dtype=np.float32),
                   "picked": int(ids[offset][int(chosen[offset])]),
                   "seat": int(seats[offset]), "game": games[offset], "won": outcomes[offset] > 0.5}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--round", type=int, default=10)
    parser.add_argument("--threshold", type=float, default=0.2,
                        help="opponent blue count (normalised, x/10) at or above which the opponent counts as strong at 3")
    args = parser.parse_args()

    names = card_census.id_to_name()
    colours = card_shape.colour_of()

    # 1) the early state: the opponent's blue count at the round of interest, per player-game
    early = {}
    for row in rows_of(args.pack, "PICK_PHASE"):
        round_no = int(round(float(row["obs"][ROUND]) * 40))
        if round_no == args.round and (row["game"], row["seat"]) not in early:
            early[(row["game"], row["seat"])] = (float(row["obs"][OPP_BLUE]), float(row["obs"][MY_BLUE]))

    # 2) what each player did afterwards
    builds = {}
    phases = {}
    for row in rows_of(args.pack, "BUILD_CARD"):
        round_no = int(round(float(row["obs"][ROUND]) * 40))
        if round_no < args.round:
            continue
        key = (row["game"], row["seat"])
        colour = colours.get(names.get(row["picked"], ""), "?")
        builds.setdefault(key, Counter())[colour] += 1
    for row in rows_of(args.pack, "PICK_PHASE"):
        round_no = int(round(float(row["obs"][ROUND]) * 40))
        if round_no < args.round:
            continue
        key = (row["game"], row["seat"])
        phases.setdefault(key, Counter())[row["picked"]] += 1

    groups = {"strong": [], "weak": []}
    for key, (opp_blue, my_blue) in early.items():
        groups["strong" if opp_blue >= args.threshold else "weak"].append(key)

    print(f"{os.path.basename(args.pack)}: state read at round {args.round}, actions measured after it")
    labels = {"strong": f"opponent ALREADY strong at 3 (>= {args.threshold:.1f} blue)",
              "weak": "opponent not yet strong"}
    for name in ("strong", "weak"):
        keys = groups[name]
        if not keys:
            continue
        label = labels[name]
        blue = sum(builds.get(k, Counter()).get("blue", 0) for k in keys)
        green = sum(builds.get(k, Counter()).get("green", 0) for k in keys)
        red = sum(builds.get(k, Counter()).get("red", 0) for k in keys)
        total = max(blue + green + red, 1)
        picked = Counter()
        for key in keys:
            picked.update(phases.get(key, Counter()))
        picks = sum(picked.values()) or 1
        print(f"\n{label}: {len(keys)} player-games")
        print(f"  builds after round {args.round}: blue {blue / len(keys):.1f}/game ({blue / total:.0%}), "
              f"green {green / len(keys):.1f}/game ({green / total:.0%}), red {red / len(keys):.1f}/game "
              f"({red / total:.0%})")
        print("  phase mix: " + " ".join(f"{p}: {picked.get(p, 0) / picks:.1%}" for p in (1, 2, 3, 4, 5)))


if __name__ == "__main__":
    main()
