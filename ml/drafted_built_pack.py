"""Stage B, pack-based: drafted -> built from a pack that stores the candidates.

The raw corpora have `game = 0`, so the conversion cannot be joined from the raw. A pack built with `--candidates`
stores the chosen candidate index per row, while its labels carry the real game/seat/step; that is enough.

    py -3 ml/drafted_built_pack.py --pack C:/ares/pack/gate_off_cand
"""
import argparse
import collections
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ares_data  # noqa: E402


def chosen_cards(data):
    ids = data["ids"]
    chosen = np.asarray(data["chosen"], dtype=np.int64)
    out = np.full(len(chosen), -1, dtype=np.int64)
    for i in range(len(chosen)):
        row = ids[i]
        index = chosen[i]
        if 0 <= index < len(row):
            out[i] = int(row[index])
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    manifest = ares_data.open_pack(args.pack)
    if "candidates" not in manifest["types"].get("BUILD_CARD", {}):
        raise SystemExit(f"{args.pack}: BUILD_CARD has no candidates; pack it with --candidates")
    built_data = ares_data.open_packed_type(args.pack, "BUILD_CARD", manifest)
    built_cards = chosen_cards(built_data)
    built = collections.defaultdict(list)
    for i in range(len(built_cards)):
        card = int(built_cards[i])
        if card >= 0:
            built[(int(built_data["game"][i]), int(built_data["seat"][i]))].append(
                    (int(built_data["step"][i]), card))

    draft_data = ares_data.open_packed_type(args.pack, "DRAFT_CARDS", manifest)
    draft_cards = chosen_cards(draft_data)
    drafted = collections.Counter()
    converted = collections.Counter()
    rows_total = 0
    for i in range(len(draft_cards)):
        card = int(draft_cards[i])
        if card < 0:
            continue
        rows_total += 1
        drafted[card] += 1
        key = (int(draft_data["game"][i]), int(draft_data["seat"][i]))
        step = int(draft_data["step"][i])
        if any(s > step and c == card for s, c in built.get(key, [])):
            converted[card] += 1

    overall = sum(converted.values()) / max(1, rows_total)
    print(f"{args.pack}: {rows_total} DRAFT choices, {len(drafted)} cards, drafted->built {100 * overall:.1f} %")
    print("best cards (>= 50 drafts):")
    for card, n in sorted(drafted.items(), key=lambda kv: -converted[kv[0]] / kv[1])[:12]:
        if n >= 50:
            print(f"  {card:>4} drafts {n:>5} built {converted[card]:>5} {100 * converted[card] / n:5.1f} %")
    print("worst cards (>= 50 drafts):")
    for card, n in sorted(drafted.items(), key=lambda kv: converted[kv[0]] / kv[1])[:12]:
        if n >= 50:
            print(f"  {card:>4} drafts {n:>5} built {converted[card]:>5} {100 * converted[card] / n:5.1f} %")
    if args.out:
        json.dump({"rows": rows_total, "overall": overall,
                   "cards": {str(c): {"drafts": drafted[c], "converted": converted[c]} for c in drafted}},
                  open(args.out, "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
