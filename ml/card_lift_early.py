"""The owner's cleanest measurement (29/11): at the start, the table is empty, so adding ONE card is not confounded.

From real rows of a pack, keep the states where nothing is built yet (every `cards:my_blue_*` bit is 0), then for every blue
card set its table bit to 1 and read V again. With an empty table the change is that card and nothing else - no other built
cards, no accumulated tags/income to disentangle. The money comparison is the same operation on the `mc` column (+3), the
sell floor the value already knows.

What it cannot say: setting the bit alone leaves the COUNT and the TAG aggregates of a real build out (a built card also
touches `blue_cards_count`, the tag counts and the incomes). The script therefore reports both - the pure identity bit and
the bit plus the card count - and the difference between them is what the aggregate does.

    py -3 ml/card_lift_early.py --pack C:/ares/pack/gate_off --model C:/ares/runs/value/gate_off_s1 --names C:/ares/tmp/obs_names.json
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402
import value_oracle  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--names", required=True)
    parser.add_argument("--type", default="BUILD_CARD")
    parser.add_argument("--turns", type=int, default=8, help="keep states up to this turn")
    parser.add_argument("--rows", type=int, default=200000)
    parser.add_argument("--top", type=int, default=10)
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    names = json.load(open(args.names, encoding="utf-8"))
    column = {str(name): i for i, name in enumerate(names)}
    table = [(i, str(n)) for i, n in enumerate(names) if str(n).startswith("cards:my_blue_")]
    hand = [(i, str(n)) for i, n in enumerate(names) if str(n).startswith("cards:in_my_hand_")]
    mc = column.get("mc")
    count = column.get("blue_cards_count")
    if mc is None:
        raise SystemExit("no `mc` column: cannot build the money baseline")

    manifest = ares_data.open_pack(args.pack)
    data = ares_data.open_packed_type(args.pack, args.type, manifest)
    total = len(data["obs"])
    take = np.linspace(0, total - 1, min(args.rows, total)).astype(np.int64)
    obs = np.asarray(data["obs"][take], dtype=np.float64)
    game = np.asarray(data["game"][take], dtype=np.int64)
    turns = np.asarray(data["turns"][take], dtype=np.int64) if "turns" in data else None

    table_idx = np.asarray([i for i, _ in table])
    empty = (obs[:, table_idx] == 0).all(axis=1)
    if turns is not None:
        empty &= turns <= args.turns
    base_obs = obs[empty]
    if len(base_obs) == 0:
        raise SystemExit(f"no state with an empty table in {args.pack}: nothing to measure")
    model = value_oracle.load(args.model)
    base = model(base_obs)
    print(f"{args.pack} {args.type}: {len(base_obs)} rows with an EMPTY table "
          f"(of {len(obs)} sampled; model self-check {model.check()}); games {len(np.unique(game[empty]))}")

    def lift(columns, extra=None):
        probe = base_obs.copy()
        probe[:, columns] = 1.0
        if extra is not None and count is not None:
            probe[:, count] += 1.0
        return model(probe) - base

    money = np.zeros(len(base_obs))
    money_obs = base_obs.copy()
    money_obs[:, mc] += 3.0
    money = model(money_obs) - base
    print(f"+3 MC lifts V by {money.mean():+.5f} (SD {money.std():.5f}) - the sell floor")

    rows = []
    for i, name in table:
        card = name.replace("cards:my_blue_", "")
        pure = lift([i])
        with_count = lift([i], extra=True)
        rows.append({"card": card, "pure": float(pure.mean()), "with_count": float(with_count.mean()),
                     "pure_sd": float(pure.std()), "ratio": float(pure.mean() / money.mean()) if money.mean() else None,
                     "ratio_count": float(with_count.mean() / money.mean()) if money.mean() else None})
    rows.sort(key=lambda r: -r["pure"])
    print(f"careful: a hand card is the same kind of bit; {len(hand)} hand bits exist and are masked in training")
    print(f"{'card':32s} {'dV pure':>9s} {'x floor':>8s} {'dV +count':>9s} {'x floor':>8s}")
    for r in rows[:args.top] + rows[-min(args.top, 3):]:
        print(f"{r['card']:32s} {r['pure']:+9.5f} {r['ratio']:+8.2f} {r['with_count']:+9.5f} {r['ratio_count']:+8.2f}")
    pures = np.asarray([r["pure"] for r in rows])
    counts = np.asarray([r["with_count"] for r in rows])
    share_up = float((pures > 0).mean())
    print(f"{len(rows)} cards: mean dV {pures.mean():+.5f}, SD {pures.std():.5f}, share raising V {share_up * 100:.0f}%; "
          f"median {np.median(pures):+.5f}")
    print(f"  with the card count moved too: mean {counts.mean():+.5f}, SD {counts.std():.5f}, "
          f"share raising V {float((counts > 0).mean()) * 100:.0f}%")
    if args.out:
        json.dump({"rows": len(base_obs), "money": float(money.mean()), "cards": rows},
                  open(args.out, "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
