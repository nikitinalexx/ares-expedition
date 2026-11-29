"""Does the per-card teacher signal survive the "rich player" control? (L327)

The +0.96 card-in-hand -> margin correlation can be "the winner had money to draft". This recomputes the per-card
point-biserial as a PARTIAL correlation, controlling for the player's MC, the hand size and the current score at the same
row. If the partial signal collapses, the corpus teaches "rich players hold cards", not the card's value.

    py -3 ml/teacher_signal_control.py --pack C:/ares/pack/gate_off --names C:/ares/tmp/obs_names.json --type PICK_PHASE
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ares_data  # noqa: E402


def residualize(y, controls):
    # y - controls @ beta, with an intercept; a small ridge for stability.
    design = np.column_stack([np.ones(len(y)), controls])
    beta, *_ = np.linalg.lstsq(design, y, rcond=None)
    return y - design @ beta


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--names", required=True)
    parser.add_argument("--type", default="PICK_PHASE")
    parser.add_argument("--rows", type=int, default=60000)
    parser.add_argument("--min-uses", type=int, default=100)
    args = parser.parse_args()

    names = json.load(open(args.names, encoding="utf-8"))
    column = {name: i for i, name in enumerate(names)}
    hand = [i for i, n in enumerate(names) if str(n).startswith("cards:in_my_hand_")]
    control_names = ["mc", "hand:cards/10", "score:my_winning_points", "played_cards_count"]
    controls_idx = [column[n] for n in control_names if n in column]

    manifest = ares_data.open_pack(args.pack)
    data = ares_data.open_packed_type(args.pack, args.type, manifest)
    total = len(data["obs"])
    take = np.linspace(0, total - 1, min(args.rows, total)).astype(np.int64)
    obs = np.asarray(data["obs"][take], dtype=np.float32)
    margin = np.asarray(data["margin"][take], dtype=np.float32)
    game = np.asarray(data["game"][take], dtype=np.int64)

    controls = obs[:, controls_idx]
    y_tilde = residualize(margin, controls)
    raw = []
    partial = []
    names_out = []
    for idx in hand:
        bit = obs[:, idx]
        if bit.sum() < args.min_uses:
            continue
        x_tilde = residualize(bit, controls)
        denom = np.sqrt((x_tilde * x_tilde).sum() * (y_tilde * y_tilde).sum())
        r_partial = float((x_tilde * y_tilde).sum() / denom) if denom > 1e-9 else 0.0
        x0 = bit - bit.mean()
        y0 = margin - margin.mean()
        r_raw = float((x0 * y0).sum() / (np.sqrt((x0 * x0).sum() * (y0 * y0).sum()) + 1e-9))
        raw.append(r_raw)
        partial.append(r_partial)
        names_out.append(names[idx])

    raw = np.asarray(raw)
    partial = np.asarray(partial)
    print(f"{args.pack}: {len(raw)} cards, controls {control_names}")
    print(f"  raw point-biserial: mean |r| {np.abs(raw).mean():.4f}, max {np.abs(raw).max():.4f}")
    print(f"  partial (MC + hand size + score + builds): mean |r| {np.abs(partial).mean():.4f}, "
          f"max {np.abs(partial).max():.4f}, share of |r| retained {np.abs(partial).sum() / max(1e-9, np.abs(raw).sum()):.2f}")
    order = np.argsort(-np.abs(raw))[:10]
    print("  top raw cards -> partial:")
    for i in order:
        print(f"    {names_out[i]:<48} raw {raw[i]:+.4f}  partial {partial[i]:+.4f}")


if __name__ == "__main__":
    main()
