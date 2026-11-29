#!/usr/bin/env python3
"""Convert the RelabelQ JSON into a packed value corpus of AFTERSTATES.

Each row is one candidate of one captured state: its afterstate observation and the margin of the deployed player's
greedy continuation from that afterstate, averaged over K determinised worlds (METHOD 26). The search reads
V(afterstate) for every candidate, so this is the quantity it consumes - Q(s, a) for a deterministic engine.
"""
import argparse
import json
import os

import numpy as np


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", required=True, help="one path or a comma-separated list")
    parser.add_argument("--out", required=True)
    parser.add_argument("--base", default="C:/ares/pack/cycle3",
                        help="pack whose observation layout/hash is copied")
    parser.add_argument("--type", default="BUILD_CARD")
    args = parser.parse_args()

    rows = []
    for path in [part for part in args.json.split(",") if part.strip()]:
        rows.extend(json.load(open(path.strip(), encoding="utf-8")))
    if not rows:
        raise SystemExit(f"{args.json}: no rows")
    base = json.load(open(os.path.join(args.base, "manifest.json"), encoding="utf-8"))
    obs = np.asarray([row["observation"] for row in rows], dtype=np.float16)
    margin = np.asarray([row["margin"] for row in rows], dtype=np.float32)
    outcome = np.where(margin > 0, 1.0, np.where(margin < 0, 0.0, 0.5)).astype(np.float32)
    count = len(rows)

    os.makedirs(args.out, exist_ok=True)
    obs.tofile(os.path.join(args.out, f"{args.type}.obs.f16"))
    np.savez(
        os.path.join(args.out, f"{args.type}.lab.npz"),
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
        "out": args.out,
        "source": args.json,
        "obsSize": int(obs.shape[1]),
        "observationLayout": base["observationLayout"],
        "observationHash": base["observationHash"],
        "chunkLimit": 0,
        "writtenAt": "relabelq",
        "breakdown": base.get("breakdown", []),
        "rows": count,
        "duplicateRows": 0,
        "types": {args.type: {"rows": count}},
    }
    with open(os.path.join(args.out, "manifest.json"), "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=1)
    print(f"[Q-PACK] {count} candidate rows, margin mean {float(margin.mean()):+.2f} -> {args.out}")


if __name__ == "__main__":
    main()
