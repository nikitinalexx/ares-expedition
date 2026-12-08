"""The census, chapter 1 of the direction (Review 28): what each seat actually did, and where the card gap lives.

Reads a raw corpus (row cap off) plus the three sidecar files the instrument writes (`scores.csv`, `card_draws.csv`,
`card_yields.csv`) and prints the table that decides the three-way fork:

  not seen          -> cards the draft/reveal/income never offered, or offered and dropped
  seen, unaffordable-> affordable cards in hand at a build decision we declined
  seen, chosen wrong-> a build chosen but worth little

    py -3 ml/census_report.py --raw C:/ares/data/census_net --names C:/ares/tmp/obs_names.json
"""
import argparse
import collections
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ares_data  # noqa: E402

STOP = 65535


def read_csv(path):
    if not os.path.exists(path):
        return []
    rows = []
    with open(path, encoding="utf-8") as handle:
        header = handle.readline().strip().split(",")
        for line in handle:
            parts = line.strip().split(",")
            if len(parts) == len(header):
                rows.append(dict(zip(header, parts)))
    return rows


def chunks(raw, decision):
    return ares_data.chunk_paths(raw, decision)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw", required=True)
    parser.add_argument("--names", default="C:/ares/tmp/obs_names.json")
    args = parser.parse_args()

    # --- scores: the channel-by-channel table -------------------------------------------------
    scores = read_csv(os.path.join(args.raw, "scores.csv"))
    by_seat = collections.defaultdict(list)
    for row in scores:
        by_seat[row["seat"]].append({key: int(value) for key, value in row.items() if key != "seat"})
    print("final score by channel (mean over games):")
    channels = ("terraformingRating", "forests", "cards", "resourceCards", "milestones", "awards", "extra")
    header = "seat | " + " | ".join(name[:10] for name in channels) + " | total"
    print(header)
    for seat in sorted(by_seat):
        group = by_seat[seat]
        values = [sum(row[name] for row in group) / len(group) for name in channels]
        total = statistics.mean(sum(row[name] for name in channels) for row in group)
        print(f"  {seat}  | " + " | ".join(f"{value:10.1f}" for value in values) + f" | {total:6.1f}")

    # --- builds, stops, affordability ----------------------------------------------------------
    names = []
    if os.path.exists(args.names):
        import json
        names = json.load(open(args.names, encoding="utf-8"))
    affordable_index = names.index("hand:affordable_cards/10") if "hand:affordable_cards/10" in names else None
    built = collections.Counter()
    declined = collections.Counter()
    affordable_when_declined = collections.defaultdict(list)
    games = set()
    for path in chunks(args.raw, "BUILD_CARD"):
        _, rows = ares_data.read_decisions(path)
        for row in rows:
            seat = int(row["seat"])
            games.add(int(row["game"]))
            pick = int(row["ids"][int(row["chosen"])])
            if pick == STOP:
                declined[seat] += 1
                if affordable_index is not None:
                    affordable_when_declined[seat].append(float(row["obs"][affordable_index]) * 10)
            else:
                built[seat] += 1
    if not games:
        raise SystemExit("no BUILD_CARD rows")
    print()
    print("build decisions (per game):")
    for seat in sorted(set(built) | set(declined)):
        line = f"  seat {seat}: {built[seat] / len(games):6.2f} built, {declined[seat] / len(games):5.2f} declined"
        if affordable_when_declined[seat]:
            line += f", affordable cards in hand when declining: {statistics.mean(affordable_when_declined[seat]):.2f}"
        print(line)

    # --- the offered set: drafts, reveals, income draws ---------------------------------------
    drafts = collections.Counter()
    draft_kept = collections.Counter()
    for path in chunks(args.raw, "DRAFT_CARDS"):
        _, rows = ares_data.read_decisions(path)
        for row in rows:
            seat = int(row["seat"])
            drafts[seat] += int(row["count"])
            draft_kept[seat] += 1
    draws = read_csv(os.path.join(args.raw, "card_draws.csv"))
    reveal_dealt = collections.Counter()
    reveal_kept = collections.Counter()
    income_drawn = collections.Counter()
    for row in draws:
        seat = row["seat"]
        if row["source"] == "reveal3":
            reveal_dealt[seat] += 1
            reveal_kept[seat] += int(row["kept"])
        elif row["source"] == "income":
            income_drawn[seat] += 1
    print()
    print("the offered set (per game):")
    for seat in sorted(set(drafts) | set(reveal_dealt) | set(income_drawn)):
        print(f"  seat {seat}: draft offers {drafts[seat] / len(games):5.2f} (kept {draft_kept[seat] / len(games):4.2f}), "
              f"reveal dealt {reveal_dealt[seat] / len(games):5.2f} (kept {reveal_kept[seat] / len(games):4.2f}), "
              f"income draws {income_drawn[seat] / len(games):5.2f}")

    # --- sold to the limit --------------------------------------------------------------------
    print()
    for decision, label in (("SELL_CARDS", "deliberate sales"), ("SELL_CARDS_LAST_ROUND", "forced sales")):
        sold = collections.Counter()
        for path in chunks(args.raw, decision):
            _, rows = ares_data.read_decisions(path)
            for row in rows:
                if int(row["ids"][int(row["chosen"])]) != STOP:
                    sold[int(row["seat"])] += 1
        if sold:
            print(f"  {label}: " + ", ".join(f"seat {seat} {value / len(games):.2f}/game" for seat, value in sorted(sold.items())))

    # --- the card VP per built card ------------------------------------------------------------
    print()
    for seat in sorted(by_seat):
        total_cards = statistics.mean(row["cards"] + row["resourceCards"] for row in by_seat[seat])
        builds = built[int(seat)] / len(games) if int(seat) in built else 0
        if builds:
            print(f"  seat {seat}: card VP (cards + resources) {total_cards:6.2f} over {builds:5.2f} builds "
                  f"= {total_cards / builds:5.2f} VP per built card")


if __name__ == "__main__":
    main()
