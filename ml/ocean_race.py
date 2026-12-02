"""The ocean race: does the agent close the last oceans in phase 2 when the opponent has committed to phase 3?

The owner's case (02/12): two oceans left, the opponent picked phase 3 (money + animals that trigger on oceans), we picked
phase 2 and hold a card that places oceans. Phase 2 resolves BEFORE phase 3, so closing them denies the opponent the tiles.
This measures, on an UNCAPPED corpus:

  * which cards actually place oceans (detected from the data: the drop in `oceans_left` between a build decision and the
    player's next decision, attributed to the card that was built);
  * how often the agent, in that situation, had such a card among its candidates and whether it took it;
  * the win rate of the games where the last oceans were closed by the player who was NOT the one on phase 3.

    py -3 ml/ocean_race.py --data C:/ares/data/h2h
"""
import argparse
import glob
import json
import os
import sys
from collections import Counter, defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402
import card_census  # noqa: E402

NAMES = json.load(open("D:/ares/tmp/names_now.json", encoding="utf-8"))
INDEX = {name: position for position, name in enumerate(NAMES)}
OCEANS = INDEX["oceans_left"]
OPP_PICK3 = INDEX["ctx:opponent_pick_3"]
PICKS_KNOWN = INDEX["ctx:picks_are_known"]
CURRENT_PHASE2 = INDEX["ctx:current_phase_2"]


def load(directory, decision_type):
    rows = []
    for path in sorted(glob.glob(os.path.join(directory, f"{decision_type}.*.ares"))):
        _, chunk = ares_data.read_decisions(path)
        obs = np.asarray(chunk["obs"], dtype=np.float32)
        chosen = np.asarray(chunk["chosen"]).astype(int)
        games = np.asarray(chunk["game"]).astype("U32")
        seats = np.asarray(chunk["seat"]).astype(int)
        steps = np.asarray(chunk["step"]).astype(int)
        outcomes = np.asarray(chunk["outcome"]).astype(float)
        ids = chunk["ids"]
        for index in range(len(games)):
            picked = int(ids[index][chosen[index]])
            rows.append({"game": games[index], "seat": seats[index], "step": steps[index], "obs": obs[index],
                         "picked": picked, "candidates": [int(x) for x in np.atleast_1d(ids[index])],
                         "won": outcomes[index] > 0.5})
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True)
    args = parser.parse_args()

    builds = load(args.data, "BUILD_CARD")
    phases = load(args.data, "PICK_PHASE")
    names = card_census.id_to_name()

    # 1) detect which cards place oceans, from the data
    # KNOWN LIMITATION (02/12): the delta between a build and the player's NEXT decision can be caused by something else
    # in between (a standard project, an activation), so this detector is noisy - the first run attributed oceans to cards
    # that do not place any. The reliable version reads the card definitions (an action that flips an ocean, or a build
    # effect that does), which is the next step; until then treat the first table as a hypothesis, not a measurement.
    timeline = defaultdict(list)
    for row in builds + phases:
        timeline[(row["game"], row["seat"])].append((row["step"], row["picked"]))
    for key in timeline:
        timeline[key].sort()
    ocean_gain = Counter()
    by_key = defaultdict(dict)
    for row in builds:
        by_key[(row["game"], row["seat"])][row["step"]] = row
    for key, entries in timeline.items():
        for position, (step, _) in enumerate(entries):
            row = by_key[key].get(step)
            if row is None or position + 1 >= len(entries):
                continue
            next_step = entries[position + 1][0]
            later = next((r for r in builds + phases if False), None)  # placeholder, never used
            # find the observation of the next decision of this seat
            candidate = None
            for other in builds + phases:
                if other["game"] == key[0] and other["seat"] == key[1] and other["step"] == next_step:
                    candidate = other
                    break
            if candidate is None:
                continue
            before = float(row["obs"][OCEANS])
            after = float(candidate["obs"][OCEANS])
            if after < before:
                ocean_gain[row["picked"]] += int(round(before - after))

    print("cards that placed oceans (detected from the data), by id:")
    for card_id, count in ocean_gain.most_common(10):
        print(f"   {str(names.get(card_id, card_id)):34s} {count} ocean(s) over the corpus")

    # 2) the race: our phase-2 decision while the opponent is on phase 3 and the last oceans are open
    ocean_cards = set(ocean_gain)
    situations = [row for row in builds
                  if float(row["obs"][OCEANS]) <= 2 and float(row["obs"][OPP_PICK3]) > 0.5
                  and float(row["obs"][PICKS_KNOWN]) > 0.5]
    with_option = [row for row in situations if ocean_cards & set(row["candidates"])]
    took = [row for row in with_option if row["picked"] in ocean_cards]
    print(f"\nbuild decisions with <=2 oceans left and the opponent on phase 3: {len(situations)}")
    print(f"  of those, an ocean-placing card was among the candidates: {len(with_option)}")
    print(f"  and it took one: {len(took)} ({len(took) / max(len(with_option), 1):.0%} of the opportunities)")
    if situations:
        won_here = [row["won"] for row in situations]
        print(f"  win rate in these situations: {np.mean(won_here):.3f} ({len(won_here)} decisions)")
    for label, group in (("took an ocean card", took), ("did not", [r for r in with_option if r not in took])):
        if group:
            print(f"  {label:20s} {len(group):>4} decisions, player won {np.mean([r['won'] for r in group]):.3f}")


if __name__ == "__main__":
    main()
