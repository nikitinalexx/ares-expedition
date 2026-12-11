"""What a card actually yielded, per game it was built: the label a card critic needs (L615/L616).

The engine cannot teach a card through the end of the game (sd(level) ~25 points against a 0.2-0.4 point effect, so ~600 worlds
per candidate, L615), and a card's value is bound to the player and the opponent (L616). The low-noise, on-policy object is the
card's own realised yield in the games our player actually played - `card_yields.csv`, written next to a corpus by
`CardYieldWriter`.

    py -3 ml/card_yield_report.py --yields D:/ares/data/policy_it7/card_yields.csv

Reports, per card: builds, mean winning points, mean price, mean `points - price`, the sd, and the correlation of that yield with
the card's PRINTED points across the catalogue (the deployed critic reads +0.093 on the state side, L208 - this is the outcome
side of the same question).
"""
import argparse
import collections
import glob
import json
import os
import re
import statistics

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARDS = os.path.join(ROOT, "src", "main", "java", "com", "terraforming", "ares", "cards")


def card_names():
    """{card id: class name} from the card service's registry order is not available offline; use the printed-points scan for
    names and let the caller map ids through `--id-map` when one exists."""
    names = {}
    for path in glob.glob(os.path.join(CARDS, "**", "*.java"), recursive=True):
        text = open(path, encoding="utf-8", errors="ignore").read()
        name = re.search(r"public\s+(?:abstract\s+)?class\s+(\w+)", text)
        if not name:
            continue
        points = 0
        block = re.search(r"getWinningPoints\(\)\s*\{(.*?)\}", text, re.S)
        if block:
            numbers = [int(x) for x in re.findall(r"return\s+(\d+)", block.group(1))]
            points = numbers[0] if numbers else 0
        names[name.group(1)] = points
    return names


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--yields", required=True)
    parser.add_argument("--id-map", default="", help="JSON {cardId: name} (optional; without it cards are printed by id)")
    parser.add_argument("--top", type=int, default=15)
    parser.add_argument("--out", default="")
    args = parser.parse_args()
    if os.path.isdir(args.yields):
        # a corpus directory or a pack: the instrument's file is inside (card_yields.csv, or <corpus>_card_yields.csv in a merged pack)
        inside = [os.path.join(args.yields, name) for name in os.listdir(args.yields) if name.endswith("card_yields.csv")]
        if len(inside) != 1:
            raise SystemExit("%s holds %d card_yields files - pass the file explicitly" % (args.yields, len(inside)))
        args.yields = inside[0]
    if not os.path.exists(args.yields):
        raise SystemExit(f"{args.yields} does not exist: run a corpus with the CardYieldWriter instrument first")
    id_map = json.load(open(args.id_map, encoding="utf-8")) if args.id_map else {}

    rows = []
    with open(args.yields, encoding="utf-8") as handle:
        header = handle.readline().strip().split(",")
        for line in handle:
            parts = line.strip().split(",")
            if len(parts) != len(header):
                continue
            row = dict(zip(header, parts))
            rows.append(row)
    if not rows:
        raise SystemExit("the yield file has no rows: the instrument did not fire (check [SELFPLAY] card yields)")

    # The yield (L615/L618): points + sum(income delta x rounds left) - price. The weights are the analyst's choice and are
    # stated rather than hidden: one unit of each income is counted as one point, which is the game's own rough exchange rate
    # (a card is 3 MC, steel 2 MC, titanium 3 MC, a plant ~1 point of greening).
    weights = {"dMc": 1.0, "dPlants": 1.0, "dHeat": 1.0, "dCards": 1.0, "dSteel": 1.0, "dTitanium": 1.0}
    per_card = collections.defaultdict(list)
    # v3 (L661): `collectionsAfter` is the OBSERVED number of income collections after the build (rounds overstate by ~2.5x,
    # L620), and `resourcePoints` is the engine's own per-card resource rule (the 33 % channel, L622). A v2 file has neither and
    # is read the old way, loudly.
    v3 = "collectionsAfter" in header
    for row in rows:
        card = int(row["cardId"])
        points = int(row["points"])
        price = int(row["price"])
        total = int(row["totalRounds"])
        built = int(row["roundBuilt"])
        periods = int(row["collectionsAfter"]) if v3 else max(0, total - built)
        income = 0.0
        for column, weight in weights.items():
            if column in row and row[column] not in ("", "None"):
                income += weight * int(row[column]) * periods
        resources = int(row["resourcePoints"]) if row.get("resourcePoints") else 0
        per_card[card].append(points + resources + income - price)

    summary = []
    for card, yields in per_card.items():
        summary.append({"card": card, "name": id_map.get(str(card), ""), "builds": len(yields),
                        "mean_points_minus_price": round(statistics.mean(yields), 3),
                        "sd": round(statistics.pstdev(yields), 3) if len(yields) > 1 else None,
                        "min": min(yields), "max": max(yields)})
    summary.sort(key=lambda item: item["mean_points_minus_price"])

    has_income = "dMc" in header
    print(f"{len(rows)} built cards over {len(per_card)} identities"
          + (" [v3: observed collections + resource points]" if v3 else "")
          + ("" if has_income else "  (v1 file: no income deltas - points-minus-price only, sd is zero by construction)"))
    print()
    print("worst cards by realised points-minus-price:")
    for item in summary[:args.top]:
        label = item["name"] or f"id {item['card']}"
        print(f"  {label:32s} builds {item['builds']:5d}  mean {item['mean_points_minus_price']:+7.2f}  "
              f"sd {item['sd'] if item['sd'] is not None else float('nan'):6.2f}")
    print()
    print("best cards by realised points-minus-price:")
    for item in summary[::-1][:args.top]:
        label = item["name"] or f"id {item['card']}"
        print(f"  {label:32s} builds {item['builds']:5d}  mean {item['mean_points_minus_price']:+7.2f}  "
              f"sd {item['sd'] if item['sd'] is not None else float('nan'):6.2f}")

    # The same question the state-side check asked (L208): does the catalogue's printed points predict what the card actually
    # yielded in our games? A high correlation means "printed points are a fair proxy"; a low one means the player's own play
    # prices cards by something else.
    if args.id_map:
        printed = card_names()
        xs, ys = [], []
        for item in summary:
            name = item["name"]
            if name and name in printed:
                xs.append(printed[name])
                ys.append(item["mean_points_minus_price"])
        if len(xs) >= 10:
            mean_x = sum(xs) / len(xs)
            mean_y = sum(ys) / len(ys)
            cov = sum((a - mean_x) * (b - mean_y) for a, b in zip(xs, ys))
            sx = sum((a - mean_x) ** 2 for a in xs) ** 0.5
            sy = sum((b - mean_y) ** 2 for b in ys) ** 0.5
            print()
            print(f"correlation(printed points, realised points-minus-price) = {cov / (sx * sy):+.3f}  (n={len(xs)})")

    if args.out:
        json.dump(summary, open(args.out, "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
