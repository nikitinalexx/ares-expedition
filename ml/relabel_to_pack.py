#!/usr/bin/env python3
"""Convert the RelabelGreedy JSON into two packs that differ only in the label.

The Java tool (`--mode relabel`) records, for each captured state, the exploratory game's margin and the margin of a
greedy playout from the SAME snapshot. This script writes two packs with identical observations:
`<out>/original` (the exploratory label) and `<out>/greedy` (the deployed player's continuation). Training the same
recipe on both is the one-variable test of the counterfactual-relabeling fix.
"""
import argparse
import json
import os

import numpy as np


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--base", default="C:/ares/pack/cycle3",
                        help="pack whose observation layout/hash is copied (must match the current encoder)")
    parser.add_argument("--type", default="BUILD_CARD")
    args = parser.parse_args()

    rows = []
    for path in [part for part in args.json.split(",") if part.strip()]:
        rows.extend(json.load(open(path.strip(), encoding="utf-8")))
    if not rows:
        raise SystemExit(f"{args.json}: no rows")
    base = json.load(open(os.path.join(args.base, "manifest.json"), encoding="utf-8"))
    obs = np.asarray([row["observation"] for row in rows], dtype=np.float16)
    count = len(rows)
    os.makedirs(args.out, exist_ok=True)

    for label in ("original", "greedy"):
        margin = np.asarray([row[label + "Margin"] for row in rows], dtype=np.float32)
        outcome = np.where(margin > 0, 1.0, np.where(margin < 0, 0.0, 0.5)).astype(np.float32)
        directory = os.path.join(args.out, label)
        os.makedirs(directory, exist_ok=True)
        obs.tofile(os.path.join(directory, f"{args.type}.obs.f16"))
        np.savez(
            os.path.join(directory, f"{args.type}.lab.npz"),
            outcome=outcome,
            margin=margin,
            seat=np.zeros(count, dtype=np.uint8),
            context=np.zeros(count, dtype=np.uint8),
            round=np.zeros(count, dtype=np.uint16),
            game=np.arange(count, dtype=np.uint64),
            step=np.zeros(count, dtype=np.uint16),
            keep=np.ones(count, dtype=bool),
        )
        manifest = {
            "out": directory,
            "source": args.json,
            "obsSize": int(obs.shape[1]),
            "observationLayout": base["observationLayout"],
            "observationHash": base["observationHash"],
            "chunkLimit": 0,
            "writtenAt": "relabel",
            "breakdown": base.get("breakdown", []),
            "rows": count,
            "duplicateRows": 0,
            "types": {args.type: {"rows": count}},
        }
        with open(os.path.join(directory, "manifest.json"), "w", encoding="utf-8") as handle:
            json.dump(manifest, handle, indent=1)
        print(f"  {directory}: {count} rows, margin mean {float(margin.mean()):+.2f}")
    print(f"[RELABEL-PACK] {count} rows written to {args.out}")


if __name__ == "__main__":
    main()
