"""Freeze a per-column scale vector from a reference corpus (L388).

The deployed values divide each column by the corpus's own p99.9, so the same column is scaled differently in every corpus -
a hidden variable in cross-corpus comparisons. This writes ONE vector (from a large reference corpus) that every later
training run can freeze with `--scale fixed --scale-vector FILE`, so the representation stops depending on the corpus.

    py -3 ml/frozen_scale.py --pack C:/ares/pack/rand20k --out C:/ares/frozen_scale_rand20k.json --percentile 99.9
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--percentile", type=float, default=99.9)
    parser.add_argument("--rows", type=int, default=400000)
    args = parser.parse_args()

    manifest = ares_data.open_pack(args.pack)
    per_column = []
    obs_size = None
    for decision in sorted(manifest["types"]):
        data = ares_data.open_packed_type(args.pack, decision, manifest)
        obs = np.asarray(data["obs"], dtype=np.float32)
        if obs_size is None:
            obs_size = obs.shape[1]
        take = np.linspace(0, len(obs) - 1, min(args.rows, len(obs))).astype(np.int64)
        per_column.append(np.abs(obs[take]))
        print(f"  {decision}: {len(take)} rows", flush=True)
    values = np.concatenate(per_column)
    scale = np.percentile(values, args.percentile, axis=0).astype(np.float64)
    # A column that is always zero in the reference gets scale 1 (the trainer's own rule), never 0.
    scale[scale < 1e-6] = 1.0
    # Floor sparse columns at a tenth of the median non-trivial scale: a single occurrence must not become an outlier.
    nonzero = scale[scale > 1.0]
    floor = max(1e-3, float(np.median(nonzero) * 0.1)) if len(nonzero) else 1e-3
    floored = int((scale < floor).sum())
    scale = np.maximum(scale, floor)
    json.dump(scale.tolist(), open(args.out, "w"), indent=1)
    print(f"{args.pack}: {obs_size} columns, p{args.percentile} scales written to {args.out}; "
          f"{floored} columns raised to the floor {floor:.4g}")


if __name__ == "__main__":
    main()
