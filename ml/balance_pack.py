#!/usr/bin/env python3
"""Balance a packed corpus PER DECISION TYPE and OUTCOME (case-control).

Why this exists (28/11, L262): in a corpus where the engine builder wins, 85 % of the `BLUE_INPUT` rows belong to the
winner. A value trained on that learns "blue action -> win", overvalues the action, and the player collapses into it.
The defect is SELECTION, not the action: the blue rows are a sample of states where the winner happens to have an
engine. Balancing each type to the same number of winning and losing rows gives the value the action in both contexts.

This is the per-type counterpart of the trainer's game-level `--balance-outcome` (the owner's 23/11 rule).
"""
import argparse
import json
import os

import numpy as np

FIELDS = ("outcome", "margin", "seat", "context", "round", "step")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()

    manifest = json.load(open(os.path.join(args.pack, "manifest.json"), encoding="utf-8"))
    os.makedirs(args.out, exist_ok=True)
    rng = np.random.default_rng(args.seed)
    total = 0
    types = {}
    for name, meta in manifest["types"].items():
        rows = int(meta["rows"])
        if rows == 0:
            continue
        with np.load(os.path.join(args.pack, f"{name}.lab.npz")) as labels:
            data = {field: labels[field] for field in labels.files}
        keep = np.asarray(data.get("keep", np.ones(rows, dtype=bool)), dtype=bool)
        outcome = np.asarray(data["outcome"], dtype=np.float32)
        valid = np.flatnonzero(keep)
        winners = valid[outcome[valid] > 0.5]
        losers = valid[outcome[valid] < 0.5]
        if len(winners) == 0 or len(losers) == 0:
            print(f"  {name}: skipped (one outcome class is empty)")
            continue
        count = min(len(winners), len(losers))
        picked = np.concatenate([
            rng.choice(winners, count, replace=False),
            rng.choice(losers, count, replace=False),
        ])
        picked.sort()
        obs = np.memmap(os.path.join(args.pack, f"{name}.obs.f16"), dtype="<f2", mode="r",
                        shape=(rows, manifest["obsSize"]))
        obs[picked].tofile(os.path.join(args.out, f"{name}.obs.f16"))
        size = len(picked)
        np.savez(
            os.path.join(args.out, f"{name}.lab.npz"),
            outcome=outcome[picked],
            margin=np.asarray(data["margin"], dtype=np.float32)[picked],
            seat=np.asarray(data["seat"])[picked],
            context=np.asarray(data["context"])[picked],
            round=np.asarray(data["round"])[picked],
            game=np.arange(size, dtype=np.uint64),
            step=np.zeros(size, dtype=np.uint16),
            keep=np.ones(size, dtype=bool),
        )
        types[name] = dict(meta)
        types[name]["rows"] = size
        total += size
        print(f"  {name}: {rows} -> {size}  (winners {len(winners)}, losers {len(losers)})")
    balanced = dict(manifest)
    balanced["types"] = types
    balanced["rows"] = total
    balanced["duplicateRows"] = 0
    with open(os.path.join(args.out, "manifest.json"), "w", encoding="utf-8") as handle:
        json.dump(balanced, handle, indent=1)
    print(f"[BALANCE] {total} rows -> {args.out}")


if __name__ == "__main__":
    main()
