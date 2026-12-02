"""Did a player's CARD distribution get wider or narrower? The shape of the builds, not just the count.

The owner's question (02/12): the new champion builds a little more in phase 1, but did it become more DIVERSE (a wider
range of green cards) or more CONCENTRATED (the same few strong cards, more often)? And did mass move from the tail to the
head - the rare cards played even less, the frequent ones even more?

Reads two packs of BUILD_CARD rows (chosen card id per row), filters by the card's source package colour, and prints, per
pack: builds, distinct cards, normalised entropy, the top-5 share, the tail share (everything outside the 20 most built),
and the head/tail split by card rank. Then it compares the two: rank correlation over the union of cards, and the biggest
movers by build share.

    py -3 ml/card_shape.py --old C:/ares/pack/fresh20k --new C:/ares/pack/it1 --colour green
"""
import argparse
import glob
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402
import card_census  # noqa: E402

STOP = 0xFFFF


def colour_of():
    out = {}
    for colour in ("blue", "green", "red"):
        for path in glob.glob(os.path.join(HERE, "..", "src", "main", "java", "com", "terraforming", "ares", "cards",
                                           colour, "*.java")):
            out[os.path.splitext(os.path.basename(path))[0]] = colour
    return out


def counts(pack, colour="", seats=None):
    manifest = ares_data.open_pack(pack)
    data = ares_data.open_packed_type(pack, "BUILD_CARD", manifest)
    chosen = np.asarray(data["chosen"], dtype=np.int64)
    ids = data["ids"]
    picked = np.empty(len(chosen), dtype=np.int64)
    for start in range(0, len(chosen), 8192):
        block = np.arange(start, min(start + 8192, len(chosen)))
        rows = np.asarray(ids[block])
        picked[block] = rows[np.arange(len(block)), chosen[block]]
    if seats is not None:
        # paired mode: one pack, two players - the seat labels identify who built what. 0/1 = our agent, 3 = a league
        # member (DecisionLogs.seatOf), so the same games give both distributions and the opponent cancels.
        row_seats = np.asarray(data["seat"])
        picked = picked[np.isin(row_seats, list(seats))]
    picked = picked[picked != STOP]
    if colour:
        names = card_census.id_to_name()
        colour_of_name = colour_of()
        keep = [card_id for card_id in picked.tolist()
                if colour_of_name.get(names.get(card_id, ""), "") == colour]
        picked = np.asarray(keep, dtype=np.int64)
    unique, found = np.unique(picked, return_counts=True)
    return {int(card): int(count) for card, count in zip(unique, found)}


def shape(counts_by_card):
    total = sum(counts_by_card.values())
    if not total:
        return {}
    counts_sorted = np.sort(np.asarray(list(counts_by_card.values()), dtype=np.float64))[::-1]
    distinct = len(counts_sorted)
    share = counts_sorted / total
    entropy = float(-(share * np.log2(share)).sum())
    head10 = max(1, int(round(0.10 * distinct)))
    top1 = max(1, int(round(0.01 * distinct)))
    # "played seriously" counts: with a few thousand builds, a card seen once or twice is noise, so the number of cards
    # built >= 5 and >= 10 times is the honest measure of how many cards a player actually USES.
    return {"builds": int(total), "distinct": int(distinct),
            "entropy_bits": round(entropy, 2), "entropy_of_max": round(entropy / np.log2(distinct), 3),
            "top1pct_share": round(float(share[:top1].sum()), 3),
            "top5_share": round(float(share[:5].sum()), 3),
            "head10_share": round(float(share[:head10].sum()), 3),
            "tail_half_share": round(float(share[distinct // 2:].sum()), 3),
            "cards_built_once_or_twice": int((counts_sorted <= 2).sum()),
            "cards_built_5plus": int((counts_sorted >= 5).sum()),
            "cards_built_10plus": int((counts_sorted >= 10).sum())}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--old", default="")
    parser.add_argument("--new", default="")
    parser.add_argument("--colour", default="", choices=["", "green", "blue", "red"])
    parser.add_argument("--top", type=int, default=12)
    parser.add_argument("--pack", default="", help="paired mode: one corpus, split by seat")
    parser.add_argument("--seats-old", default="3", help="seat labels of the OLD player (comma separated)")
    parser.add_argument("--seats-new", default="0,1", help="seat labels of the NEW player (comma separated)")
    args = parser.parse_args()

    def seat_set(spec):
        return {int(part) for part in spec.split(",") if part.strip()}

    if args.pack:
        old = counts(args.pack, args.colour, seat_set(args.seats_old))
        new = counts(args.pack, args.colour, seat_set(args.seats_new))
    else:
        old, new = counts(args.old, args.colour), counts(args.new, args.colour)
    names = card_census.id_to_name()
    colours = colour_of()
    so, sn = shape(old), shape(new)
    label = args.colour or "all colours"
    print(f"== {label} ==")
    for name, s in (("old", so), ("new", sn)):
        print(f"{name:4s} builds {s['builds']:>7}  distinct {s['distinct']:>4}  entropy {s['entropy_bits']} bits "
              f"({s['entropy_of_max']} of max)  top1% {s['top1pct_share']}  top5 {s['top5_share']}  "
              f"head10 {s['head10_share']}  tail-half {s['tail_half_share']}  "
              f"built<=2x {s['cards_built_once_or_twice']}  >=5x {s['cards_built_5plus']}  "
              f">=10x {s['cards_built_10plus']}")

    # rank correlation over the union
    cards = sorted(set(old) | set(new))
    if len(cards) > 2:
        a = np.asarray([old.get(c, 0) for c in cards], dtype=np.float64)
        b = np.asarray([new.get(c, 0) for c in cards], dtype=np.float64)
        rank_a = np.argsort(np.argsort(a))
        rank_b = np.argsort(np.argsort(b))
        rho = float(np.corrcoef(rank_a, rank_b)[0, 1])
        print(f"rank correlation over {len(cards)} cards both ever built: {rho:.3f}")

    total_old, total_new = max(so.get('builds', 0), 1), max(sn.get('builds', 0), 1)
    movers = []
    for card in cards:
        share_old = old.get(card, 0) / total_old
        share_new = new.get(card, 0) / total_new
        movers.append((share_new - share_old, card, old.get(card, 0), new.get(card, 0)))
    movers.sort()
    print(f"\nbiggest LOSERS (share of builds, old -> new):")
    for delta, card, before, after in movers[:args.top]:
        print(f"  {names.get(card, card):34s} {before:>5} -> {after:>5}  ({delta * 100:+.2f} pp)")
    print(f"\nbiggest GAINERS:")
    for delta, card, before, after in movers[-args.top:][::-1]:
        print(f"  {names.get(card, card):34s} {before:>5} -> {after:>5}  ({delta * 100:+.2f} pp)")


if __name__ == "__main__":
    main()
