"""What does the yield label actually measure? Per-card mean of every component, next to the realised advantage.

Why (11/12, L662): the yield's per-card ranking is stable (+0.998) but its agreement with the outcome side was negative. The label
`points + income x collections - price` has a mean of -7.8 points per build, and its price term alone is -13.3: a card's measured
return (+5.5 through points, resources and income) is smaller than what it costs. That is a PRICE LIST, and a price list ranks the
big cards low while the outcome ranks them high - which is exactly the negative sign. This tool makes the decomposition a table
instead of a story: for every card, the mean of each component and the mean realised advantage, written to JSON for later use.

    py -3 ml/card_yield_components.py --yields DIR --advantage DIR --value-model DIR --out JSON
"""
import argparse
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import card_yield_split as split  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--yields", required=True)
    parser.add_argument("--advantage", default="", help="corpus with BUILD_CARD rows (needs torch + a value model)")
    parser.add_argument("--value-model", default="D:/ares/runs/value/v_r17_after_margin")
    parser.add_argument("--minimum", type=int, default=40)
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    path = split.find_yields(args.yields)
    rows = split.read_rows(path)
    totals = collections.defaultdict(lambda: collections.defaultdict(float))
    counts = collections.Counter()
    for row in rows:
        card = int(row["cardId"])
        counts[card] += 1
        totals[card]["yield"] += split.yield_of(row)
        totals[card]["price"] += int(row["price"])
        totals[card]["points"] += int(row["points"])
        totals[card]["resourcePoints"] += int(row["resourcePoints"] or 0)
        totals[card]["resourcesOnCard"] += int(row["resourcesOnCard"] or 0)
        totals[card]["collectionsAfter"] += int(row["collectionsAfter"])
        income = sum(int(row[column]) for column in split.WEIGHTS)
        totals[card]["income"] += income * int(row["collectionsAfter"])

    cards = sorted(card for card in counts if counts[card] >= args.minimum)
    table = {}
    for card in cards:
        table[card] = {key: totals[card][key] / counts[card] for key in totals[card]}
        table[card]["builds"] = counts[card]

    if args.advantage:
        advantage_rows, error = split.advantage_rows(args.advantage, args.value_model)
        if advantage_rows is None:
            raise SystemExit("the advantage needs torch and a value model: " + error)
        per_card = split.advantage_per_card(advantage_rows, args.minimum)
        for card in cards:
            if card in per_card:
                table[card]["advantage"] = per_card[card]

    if args.out:
        json.dump(table, open(args.out, "w", encoding="utf-8"), indent=1)

    have_advantage = [card for card in cards if "advantage" in table[card]]
    print("%d cards with >= %d builds; %d also have an advantage" % (len(cards), args.minimum, len(have_advantage)))
    components = ["yield", "price", "points", "resourcePoints", "resourcesOnCard", "income", "collectionsAfter"]
    print("%-18s %10s" % ("component", "mean/card"))
    for component in components:
        values = [table[card][component] for card in cards]
        print("%-18s %+10.2f" % (component, sum(values) / len(values)))
    if len(have_advantage) >= 10:
        print("\n%-18s %8s" % ("component", "rho vs advantage"))
        for component in components:
            values = [table[card][component] for card in have_advantage]
            advantage = [table[card]["advantage"] for card in have_advantage]
            print("%-18s %+8.3f" % (component, split.spearman(values, advantage)))
        print("\nreading: a component that ranks the cards like the outcome does carries the card's value; one that ranks them the")
        print("other way (price, and the yield it dominates) measures what the card COSTS. A feature built from the yield teaches")
        print("the search to prefer cheap cards, which is not the same thing as a card that wins.")


if __name__ == "__main__":
    main()
