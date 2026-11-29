"""Stage 0 of the hand-visible value line: is the hand block in the pack honest?

The value is blind to `cards:in_my_hand_*` because the recipe zeroes those columns, not because the pack lacks them.
Before unmasking, verify that the pack's hand block agrees with the hand aggregate: the 268 one-hot bits sum to the
number of cards in hand, and `hand:cards/10` carries the same number at its declared scale. A pack where they disagree
cannot train a hand-visible value.

    py -3 ml/hand_block_check.py --pack C:/ares/pack/cycle3 --type PICK_PHASE \
        --names C:/ares/tmp/obs_names.json --scales C:/ares/tmp/obs_scales.json --rows 20000
"""
import argparse
import json
import os

import numpy as np


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--type", default="PICK_PHASE")
    parser.add_argument("--names", required=True, help="JSON list from SelfPlayMain --mode names")
    parser.add_argument("--scales", required=True, help="JSON from SelfPlayMain --mode scales")
    parser.add_argument("--rows", type=int, default=20000)
    args = parser.parse_args()

    names = json.load(open(args.names, encoding="utf-8"))
    scales_blob = json.load(open(args.scales, encoding="utf-8"))
    scales = scales_blob["scales"] if isinstance(scales_blob, dict) else scales_blob
    hand = [i for i, n in enumerate(names) if str(n).startswith("cards:in_my_hand_")]
    if not hand:
        raise SystemExit("no cards:in_my_hand_* block in the names")
    cards = names.index("hand:cards/10")
    scale = 10.0 if str(names[cards]).endswith('/10') else 1.0

    manifest = json.load(open(os.path.join(args.pack, "manifest.json"), encoding="utf-8"))
    rows = int(manifest["types"][args.type]["rows"])
    obs_size = int(manifest["obsSize"])
    obs = np.memmap(os.path.join(args.pack, f"{args.type}.obs.f16"), dtype="<f2", mode="r",
                    shape=(rows, obs_size))
    labels = np.load(os.path.join(args.pack, f"{args.type}.lab.npz"))
    round_no = np.asarray(labels["round"], dtype=np.int32)

    take = min(args.rows, rows)
    sample = np.linspace(0, rows - 1, take).astype(np.int64)
    bits = np.asarray(obs[np.ix_(sample, hand)], dtype=np.float32)
    hand_sum = bits.sum(axis=1)
    aggregate = np.asarray(obs[sample, cards], dtype=np.float32) * scale

    diff = hand_sum - aggregate
    print(f"{args.pack}/{args.type}: {take} rows sampled of {rows}, {len(hand)} hand bits, "
          f"hand:cards scale {scale:g}, hash {manifest.get('observationHash')}")
    print(f"  |sum(bits) - hand:cards| > 0.5: {int((np.abs(diff) > 0.5).sum())} rows; max {np.abs(diff).max():.2f}")
    print(f"  hand bits per row: mean {hand_sum.mean():.2f}, min {hand_sum.min():.0f}, max {hand_sum.max():.0f}")

    print("  by turn bin (round = game.getTurns()):")
    for lo, hi in [(1, 3), (4, 6), (7, 9), (10, 12), (13, 99)]:
        sel = (round_no[sample] >= lo) & (round_no[sample] <= hi)
        if not sel.any():
            continue
        print(f"    {lo:>2}-{hi:<2}: {int(sel.sum()):>6} rows, hand {hand_sum[sel].mean():.2f}, "
              f"non-empty {100 * (hand_sum[sel] > 0).mean():.1f} %")

    if (np.abs(diff) > 0.5).any():
        raise SystemExit("the hand block and hand:cards disagree: the pack cannot train a hand-visible value")


if __name__ == "__main__":
    main()
