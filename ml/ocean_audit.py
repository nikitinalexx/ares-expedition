"""The owner's exact situation: does closing the global deny a real swing when an opponent WITH the on-flip engine and
WITH the money is committed to phase 3?

The first audit (L482) answered for every position where an ocean card was on the menu and read -8 points; the owner's
correction: the claim is only about the situation where the opponent holds the on-flip engine, has the money to buy the
global, and is going to play phase 3. The `[JUDGE]` line now carries that situation (`op3`, `opmc`, `opani`, `oceans`), so
this filters on it.

    py -3 ml/ocean_audit.py --log C:/ares/tmp/ocean_audit3.log --require-engine --require-money 10
"""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import card_census  # noqa: E402
import ocean_race  # noqa: E402

LINE = re.compile(r"\[JUDGE\] type=(\w+).*?mean=([^ ]+) v=([^ ]+) ids=([0-9,]+)(.*)")


def situation(rest):
    out = {}
    for key in ("op3", "opmc", "opani", "oceans"):
        match = re.search(rf"\b{key}=([-0-9.]+)", rest)
        out[key] = float(match.group(1)) if match else None
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", required=True)
    parser.add_argument("--require-engine", action="store_true", help="opponent holds an on-flip engine (opani > 0)")
    parser.add_argument("--require-money", type=float, default=0.0, help="opponent's op_mc at or above this")
    parser.add_argument("--require-phase3", action="store_true", default=True)
    args = parser.parse_args()

    names = card_census.id_to_name()
    ocean_ids = {card_id for card_id, name in names.items() if name in ocean_race.BUILD_OCEAN_CARDS}

    rows = []
    with open(args.log, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            match = LINE.search(line)
            if not match:
                continue
            kind, means, values, ids, rest = match.groups()
            if kind != "BUILD_CARD":
                continue
            ids = [int(part) for part in ids.split(",")]
            if not any(card in ocean_ids for card in ids):
                continue
            mean = [None if part == "na" else float(part) for part in means.split(",")]
            state = situation(rest)
            if args.require_phase3 and state.get("op3") is not None and state["op3"] < 0.5:
                continue
            if args.require_engine and (state.get("opani") or 0.0) <= 0.0:
                continue
            if (state.get("opmc") or 0.0) < args.require_money:
                continue
            rows.append((ids, mean, state))

    print(f"{len(rows)} audited build decisions in the owner's situation")
    if not rows:
        raise SystemExit("nothing matched")

    paired = []
    ocean_won = 0
    for ids, mean, _ in rows:
        ocean = [v for card, v in zip(ids, mean) if card in ocean_ids and v is not None]
        other = [v for card, v in zip(ids, mean) if card not in ocean_ids and v is not None]
        if not ocean or not other:
            continue
        best_ocean, best_other = max(ocean), max(other)
        paired.append(best_ocean - best_other)
        ocean_won += best_ocean >= best_other

    if not paired:
        raise SystemExit("no decision had both arms usable")
    mean_gap = sum(paired) / len(paired)
    variance = sum((value - mean_gap) ** 2 for value in paired) / max(len(paired) - 1, 1)
    error = 1.96 * (variance / len(paired)) ** 0.5
    print(f"  ocean branch best in {ocean_won}/{len(paired)}")
    print(f"  paired margin: ocean - best alternative = {mean_gap:+.1f} points "
          f"[{mean_gap - error:+.1f}, {mean_gap + error:+.1f}] (95 %)")
    print("\n  the owner's prediction is a POSITIVE number here: closing the global denies them the pay-off.")


if __name__ == "__main__":
    main()
