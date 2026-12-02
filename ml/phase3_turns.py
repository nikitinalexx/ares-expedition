"""A phase-3 entry that does nothing: how often, and does it cost games?

The owner's observation (02/12): his wife had an exchange engine in phase 3, the agent had a single "draw one" action, and
the agent kept entering phase 3 anyway. This reconstructs each phase-3 TURN from an UNCAPPED recorded corpus - a corpus
generated with the default 8-rows-per-type cap cannot be aligned across decision types - and asks, per entry:

  * did the player activate any blue card in that turn?
  * did it buy any standard project?
  * if neither, the entry was EMPTY: a whole phase pick spent on nothing.

It then reports the share of empty entries and the win rate by how many empty entries the player had.

    py -3 ml/phase3_turns.py --data C:/ares/data/h2h
"""
import argparse
import glob
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402

STOP = 0xFFFF
TURN_WINDOW = 8   # a phase turn holds a handful of decisions; a pick and its actions are within a few steps


def load(directory, types):
    """{(game, seat): [(step, type, chosen_id, option_count)]}"""
    by_player = {}
    for decision_type in types:
        for path in sorted(glob.glob(os.path.join(directory, f"{decision_type}.*.ares"))):
            _, chunk = ares_data.read_decisions(path)
            games = np.asarray(chunk["game"]).astype("U32")
            seats = np.asarray(chunk["seat"]).astype(int)
            steps = np.asarray(chunk["step"]).astype(int)
            chosen = np.asarray(chunk["chosen"]).astype(int)
            counts = np.asarray(chunk["count"]).astype(int)
            outcomes = np.asarray(chunk["outcome"]).astype(float)
            ids = chunk["ids"]
            for index in range(len(games)):
                picked = int(ids[index][chosen[index]])
                key = (games[index], seats[index])
                by_player.setdefault(key, {"rows": [], "won": outcomes[index]})
                by_player[key]["rows"].append((steps[index], decision_type, picked, counts[index]))
    return by_player


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True)
    args = parser.parse_args()

    types = ("PICK_PHASE", "PERFORM_BLUE_ACTION", "STANDARD_ACTION")
    by_player = load(args.data, types)

    entries = []          # (game, seat, productive, won)
    for key, entry in by_player.items():
        rows = sorted(entry["rows"])
        won = entry["won"] > 0.5
        for index, (step, kind, picked, count) in enumerate(rows):
            if kind != "PICK_PHASE" or picked != 3:
                continue
            productive = False
            for later_step, later_kind, later_pick, _ in rows[index + 1:]:
                if later_step > step + TURN_WINDOW:
                    break
                if later_kind == "PERFORM_BLUE_ACTION" and later_pick != STOP:
                    productive = True
                if later_kind == "STANDARD_ACTION" and later_pick not in (0, STOP):
                    productive = True
            entries.append((key[0], key[1], productive, won))

    if not entries:
        raise SystemExit(f"no phase-3 entries in {args.data}")
    productive = sum(1 for entry in entries if entry[2])
    print(f"{os.path.basename(args.data)}: {len(entries)} phase-3 entries - {productive} productive "
          f"({productive / len(entries):.0%}), {len(entries) - productive} EMPTY "
          f"({(len(entries) - productive) / len(entries):.0%})")
    print(f"  window: decisions within {TURN_WINDOW} steps of the pick; productive = a blue card activated or a standard "
          f"project bought")

    # win rate by the player's own empty share, per player, so a stronger player's extra wins cannot masquerade as the effect
    per_player = {}
    for game, seat, is_productive, won in entries:
        per_player.setdefault((game, seat), []).append((is_productive, won))
    buckets = {"no empty": [], "some empty": [], "all empty": []}
    for key, values in per_player.items():
        empty = sum(1 for is_productive, _ in values if not is_productive)
        won = values[0][1]
        label = "no empty" if empty == 0 else ("all empty" if empty == len(values) else "some empty")
        buckets[label].append(won)
    print("\n  win rate by how many of the player's phase-3 entries were empty:")
    for label, values in buckets.items():
        if values:
            print(f"    {label:12s} {len(values):>4} player-games, won {np.mean(values):.3f}")


if __name__ == "__main__":
    main()
