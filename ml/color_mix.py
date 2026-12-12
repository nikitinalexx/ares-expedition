"""Cards built per game by COLOUR for one seat of a play corpus. The BUILD_CARD rows carry the chosen card id; ids.json names
it; the colour comes from the card's source package (cards/blue, cards/green, cards/red). Used to compare the agent and
NETWORK on the owner's question: how many cards of each colour does each player actually build?"""
import collections
import glob
import json
import os
import sys

sys.path.insert(0, "ml")
import ares_data


def colour_map():
    out = {}
    for colour in ("blue", "green", "red"):
        for path in glob.glob(f"src/main/java/com/terraforming/ares/cards/{colour}/*.java"):
            out[os.path.splitext(os.path.basename(path))[0]] = colour
    return out


def main():
    data, games, seat = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    ids = json.load(open("D:/ares/tmp/cards_probe.ids.json", encoding="utf-8"))
    colours = colour_map()
    counts = collections.Counter()
    unknown = collections.Counter()
    for p in ares_data.chunk_paths(data, "BUILD_CARD"):
        _, rows = ares_data.read_decisions(p)
        for i in range(len(rows)):
            if int(rows["seat"][i]) != seat:
                continue
            idx = int(rows["chosen"][i])
            cid = str(int(rows["ids"][i][idx]))
            name = ids.get(cid)
            colour = colours.get(name) if name else None
            if colour:
                counts[colour] += 1
            else:
                unknown[name or cid] += 1
    total = sum(counts.values())
    print(f"seat {seat}: {total} builds in {games} games = {total/games:.1f}/game")
    for colour in ("green", "blue", "red"):
        print(f"  {colour:<6} {counts[colour]:5d}  {counts[colour]/games:5.2f}/game")
    if unknown:
        print("  unknown:", dict(list(unknown.items())[:8]))


if __name__ == "__main__":
    main()
