"""How many EVENT cards does the player actually play per game? (the owner's question about VentureCapitalism)

VentureCapitalism pays 1 MC of income for every EVENT played. If the corpus contains almost no events, the card's payoff is
almost nothing, and a value trained on this corpus would be right to dislike it - the owner's point: the effect cannot be
bad in itself, it is just never realised.

Counts, from a candidates pack: builds per game and the share of builds whose card carries `Tag.EVENT` in its Java source.

    py -3 ml/event_rate.py --pack C:/ares/pack/fresh2k_c
"""
import argparse
import glob
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402
import card_offered as co  # noqa: E402

ROOT = os.path.dirname(HERE)
CARDS = os.path.join(ROOT, "src", "main", "java", "com", "terraforming", "ares", "cards")


def event_classes():
    """Card class names whose source declares Tag.EVENT."""
    result = set()
    for path in glob.glob(os.path.join(CARDS, "**", "*.java"), recursive=True):
        text = open(path, encoding="utf-8", errors="ignore").read()
        name = re.search(r"public\s+(?:abstract\s+)?class\s+(\w+)", text)
        if not name:
            continue
        if re.search(r"Tag\.EVENT", text):
            result.add(name.group(1))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", action="append", required=True)
    args = parser.parse_args()

    events = event_classes()
    names = co.id_to_name()
    event_ids = {cid for cid, name in names.items() if name in events}
    print(f"{len(events)} event classes, {len(event_ids)} event card ids")
    for pack in args.pack:
        manifest = ares_data.open_pack(pack)
        data = ares_data.open_packed_type(pack, "BUILD_CARD", manifest)
        chosen = np.asarray(data["chosen"])
        ids = data["ids"]
        game = np.asarray(data["game"], dtype=np.int64)
        built = 0
        built_event = 0
        games = set()
        for start in range(0, len(chosen), 2048):
            block = np.arange(start, min(start + 2048, len(chosen)))
            rows = ids[block]
            for local, row_index in enumerate(block):
                games.add(int(game[row_index]))
                pick = int(rows[local][int(chosen[row_index])])
                if pick == 0xFFFF:
                    continue
                built += 1
                if pick in event_ids:
                    built_event += 1
        per_game = built / max(1, len(games))
        print(f"{pack}: {len(games)} games, {per_game:.1f} builds/game, "
              f"{built_event / max(1, len(games)):.2f} EVENT cards/game "
              f"({100.0 * built_event / max(1, built):.0f}% of builds)")


if __name__ == "__main__":
    main()
