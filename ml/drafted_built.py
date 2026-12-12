"""Stage B of the hand-visible line: drafted -> built, with the pack's game/seat/step and the raw chosen ids.

The raw tree10k decision files have `game = 0` (the writer of that corpus did not fill the field), but the packed
labels carry the real game/seat/step; the pack is built from the same chunks in the same order, so the chosen id is
joined by row index. The rate per card says which cards the player drafts and then uses, and which it drafts and wastes.

    py -3 ml/drafted_built.py --data C:/ares/data/tree10k --pack C:/ares/pack/tree10k \
        --cards C:/ares/tmp/cards_table.ids.json
"""
import argparse
import collections
import glob
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ares_data  # noqa: E402


def raw_chosen(data, decision_type, expected):
    parts = []
    for path in sorted(glob.glob(os.path.join(data, f"{decision_type}.*.ares"))):
        _, rows = ares_data.read_decisions(path)
        chosen = rows["chosen"].astype(np.int64)
        count = rows["count"].astype(np.int64)
        valid = (count > 0) & (chosen < count)
        ids = rows["ids"].astype(np.int64)
        out = np.full(len(rows), -1, dtype=np.int64)
        idx = np.nonzero(valid)[0]
        out[idx] = ids[idx, chosen[idx]]
        parts.append(out)
    joined = np.concatenate(parts) if parts else np.zeros(0, dtype=np.int64)
    if expected and len(joined) != expected:
        raise SystemExit(f"{decision_type}: {len(joined)} raw rows, the pack has {expected}; the join by index is invalid")
    return joined


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True)
    parser.add_argument("--pack", required=True)
    parser.add_argument("--cards", required=True)
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    by_id = {int(k): v for k, v in json.load(open(args.cards, encoding="utf-8")).items()}
    card_ids = set(by_id)
    built_labels = np.load(os.path.join(args.pack, "BUILD_CARD.lab.npz"))
    draft_labels = np.load(os.path.join(args.pack, "DRAFT_CARDS.lab.npz"))
    built_chosen = raw_chosen(args.data, "BUILD_CARD", len(built_labels["game"]))
    draft_chosen = raw_chosen(args.data, "DRAFT_CARDS", len(draft_labels["game"]))

    built = collections.defaultdict(list)
    for i in range(len(built_chosen)):
        card = int(built_chosen[i])
        if card in card_ids:
            built[(int(built_labels["game"][i]), int(built_labels["seat"][i]))].append(
                    (int(built_labels["step"][i]), card))

    drafted = collections.Counter()
    converted = collections.Counter()
    rows_total = 0
    for i in range(len(draft_chosen)):
        card = int(draft_chosen[i])
        if card not in card_ids:
            continue
        rows_total += 1
        drafted[card] += 1
        key = (int(draft_labels["game"][i]), int(draft_labels["seat"][i]))
        step = int(draft_labels["step"][i])
        if any(s > step and c == card for s, c in built.get(key, [])):
            converted[card] += 1

    def name(card):
        return by_id.get(card, str(card))

    overall = sum(converted.values()) / max(1, rows_total)
    print(f"{args.pack}: {rows_total} DRAFT choices, {len(drafted)} cards, drafted->built {100 * overall:.1f} %")
    print("by card (>= 50 drafts):")
    for card, n in sorted(drafted.items(), key=lambda kv: (converted[kv[0]] / kv[1], -kv[1])):
        if n < 50:
            continue
        print(f"  {name(card):<32} drafts {n:>5}  built later {converted[card]:>5}  "
              f"{100 * converted[card] / n:5.1f} %")
    if args.out:
        json.dump({"rows": rows_total, "overall": overall,
                   "cards": {name(c): {"drafts": drafted[c], "converted": converted[c]} for c in drafted}},
                  open(args.out, "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
