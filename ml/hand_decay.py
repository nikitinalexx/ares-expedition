"""Offline property (c) of the hand-visible value: does a card in hand decay to its SELL FLOOR?

The owner's rule (L211): an unrealised card in hand is worth its sell floor (3 MC plus tag/blue synergy), not zero, and
its value must decay as the game ends. This toggles a fixed card's `cards:in_my_hand_*` bit (only where it is absent),
reads dV, and compares it with the dV of +3 MC at the same states, by turns remaining. No games, minutes.

    py -3 ml/hand_decay.py --pack C:/ares/pack/cycle3 --model C:/ares/runs/value/hand_u1 \
        --names C:/ares/tmp/obs_names.json --card AntiGravityTechnology
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ares_data  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--names", required=True)
    parser.add_argument("--scales", default="")
    parser.add_argument("--card", default="AntiGravityTechnology")
    parser.add_argument("--rows", type=int, default=30000)
    parser.add_argument("--type", default="PICK_PHASE")
    args = parser.parse_args()

    import torch
    from train_policy_ce import load_value_params, value_of

    names = json.load(open(args.names, encoding="utf-8"))
    column = {name: i for i, name in enumerate(names)}
    hand_name = f"cards:in_my_hand_{args.card}"
    if hand_name not in column:
        raise SystemExit(f"{hand_name} is not in the observation")
    hand = column[hand_name]
    mc = column["mc"]
    mc_divisor = 393.0
    if args.scales and os.path.exists(args.scales):
        blob = json.load(open(args.scales, encoding="utf-8"))
        mc_divisor = float(blob["scales"][mc]) if isinstance(blob, dict) else float(blob[mc])
    mc_delta = 3.0 / mc_divisor   # the sell floor: 3 MC

    manifest = ares_data.open_pack(args.pack)
    data = ares_data.open_packed_type(args.pack, args.type, manifest)
    total = len(data["obs"])
    take = np.linspace(0, total - 1, min(args.rows, total)).astype(np.int64)
    obs = np.asarray(data["obs"][take], dtype=np.float32)
    round_no = np.asarray(data["round"][take], dtype=np.int32)
    game = np.asarray(data["game"][take], dtype=np.int64)

    params = load_value_params(args.model)
    value = {k: torch.as_tensor(v if np.ndim(v) else float(v), dtype=torch.float32) for k, v in params.items()}
    value["clip"] = float(params["clip"])

    def mean_v(matrix):
        return value_of(torch.from_numpy(matrix.astype(np.float32)), value)

    # Only rows where the card is absent: setting the bit is a clean +1 card.
    absent = obs[:, hand] < 0.5
    probe = obs[absent].copy()
    base = mean_v(probe)
    with_card = probe.copy()
    with_card[:, hand] = 1.0
    d_hand = (mean_v(with_card) - base).numpy()
    with_mc = probe.copy()
    with_mc[:, mc] += mc_delta
    d_mc = (mean_v(with_mc) - base).numpy()
    rounds = round_no[absent]

    # turns remaining: the max round of the game minus the row's round, normalised by that max.
    uniq, inverse = np.unique(game, return_inverse=True)
    max_round = np.zeros(len(uniq), dtype=np.int32)
    np.maximum.at(max_round, inverse, round_no)
    remaining = (max_round[inverse] - round_no)[absent]
    total_rounds = np.maximum(1, max_round[inverse][absent])
    fraction = remaining / total_rounds

    print(f"{args.model} on {args.pack}/{args.type}: {len(d_hand)} rows with {args.card} absent, "
          f"mc divisor {mc_divisor:g}, sell floor dV {d_mc.mean():+.5f}")
    print("turns remaining | rows | dV hand | dV 3 MC | hand / floor")
    bins = [(0, 0.1), (0.1, 0.25), (0.25, 0.5), (0.5, 0.75), (0.75, 1.01)]
    for lo, hi in bins:
        sel = (fraction >= lo) & (fraction < hi)
        if sel.sum() < 50:
            continue
        h = d_hand[sel]
        m = d_mc[sel]
        se = h.std(ddof=1) / np.sqrt(len(h)) if len(h) > 1 else 0.0
        ratio = h.mean() / m.mean() if abs(m.mean()) > 1e-9 else float("nan")
        print(f"  {lo:4.2f}-{hi:4.2f}     | {int(sel.sum()):5d} | {h.mean():+.5f} +/- {1.96 * se:.5f} | "
              f"{m.mean():+.5f} | {ratio:5.2f}")


if __name__ == "__main__":
    main()
