"""The card catalogue, parsed from the sources: what the cards are, by class, price, points, income and colour.

Review 28's missing piece 1: the owner asked for an understanding of the cards, and the document was economics. This table is the
catalogue - name, colour, price, printed points, incomes, tags, whether it is a blue action - plus the summary a strategy needs:
how many cards of each kind exist, and what a card is worth at round r if it only pays income (`23 - r` collections).

    py -3 ml/card_catalogue.py --out C:/ares/tmp/card_catalogue.json
"""
import argparse
import collections
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARDS = os.path.join(ROOT, "src", "main", "java", "com", "terraforming", "ares", "cards")
COLOURS = {"green": "GREEN", "blue": "BLUE", "red": "RED", "corporations": "CORPORATION",
           "buffedCorporations": "CORPORATION", "crysis": "CRISIS"}


def parse_card(path, colour):
    text = open(path, encoding="utf-8", errors="ignore").read()
    name = re.search(r'\.name\("([^"]+)"\)', text)
    price = re.search(r"public int getPrice\(\)\s*\{\s*return\s+(\d+);", text)
    points = re.search(r"public int getWinningPoints\(\)\s*\{\s*return\s+(\d+);", text)
    incomes = re.findall(r"Gain\.of\(GainType\.(\w+),\s*(-?\d+)\)", text)
    tags = re.findall(r"Tag\.(\w+)", text)
    return {
        "class": os.path.splitext(os.path.basename(path))[0],
        "name": name.group(1) if name else os.path.splitext(os.path.basename(path))[0],
        "colour": colour,
        "price": int(price.group(1)) if price else None,
        "printed_points": int(points.group(1)) if points else 0,
        "incomes": {kind: int(amount) for kind, amount in incomes},
        "tags": sorted(set(tags)),
        "blue_action": "BlueCard" in text or "isActiveCard" in text,
        "event": colour in ("RED",) or "Event" in text,
        "has_pay_again": "payAgain" in text,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="C:/ares/tmp/card_catalogue.json")
    parser.add_argument("--top", type=int, default=10)
    args = parser.parse_args()
    cards = []
    for folder, colour in COLOURS.items():
        for path in glob.glob(os.path.join(CARDS, folder, "**", "*.java"), recursive=True):
            if os.path.basename(path) in ("package-info.java",):
                continue
            cards.append(parse_card(path, colour))
    cards = [card for card in cards if card["price"] is not None]
    if len(cards) < 100:
        raise SystemExit(f"only {len(cards)} cards parsed - the source layout changed?")

    by_colour = collections.Counter(card["colour"] for card in cards)
    print(f"{len(cards)} cards parsed: " + ", ".join(f"{colour} {count}" for colour, count in sorted(by_colour.items())))
    print()
    print("by colour: mean price, mean printed points, share with income, share blue actions")
    for colour in sorted(by_colour):
        group = [card for card in cards if card["colour"] == colour]
        mean_price = sum(card["price"] for card in group) / len(group)
        mean_points = sum(card["printed_points"] for card in group) / len(group)
        with_income = sum(1 for card in group if card["incomes"]) / len(group)
        blue = sum(1 for card in group if card["blue_action"]) / len(group)
        print(f"  {colour:12s} {mean_price:6.1f}  {mean_points:6.2f}  {with_income:6.0%}  {blue:6.0%}")

    # The `23 - r` law, made numeric: a card whose only payoff is one unit of income per generation is worth `23 - r` units if
    # built in round r, and its price buys that. This is the table a build decision is actually choosing from.
    print()
    print("income-only value by build round (collections = 23 - r):")
    print("  " + "  ".join(f"r{r}={23 - r}" for r in (3, 8, 15, 20)))
    best = sorted(cards, key=lambda card: -(card["printed_points"] / max(1, card["price"])))[:args.top]
    print()
    print("best printed points per MC (point cards):")
    for card in best:
        print(f"  {card['name']:34s} price {card['price']:3d}  points {card['printed_points']:3d}  "
              f"{card['printed_points'] / max(1, card['price']):.3f}")
    income = sorted(cards, key=lambda card: -sum(card["incomes"].values()))[:args.top]
    print()
    print("biggest income cards (units per generation):")
    for card in income:
        total = sum(card["incomes"].values())
        print(f"  {card['name']:34s} price {card['price']:3d}  income {total:2d} {card['incomes']}")

    json.dump(cards, open(args.out, "w", encoding="utf-8"), indent=1)
    print()
    print("written: " + args.out)


if __name__ == "__main__":
    main()
