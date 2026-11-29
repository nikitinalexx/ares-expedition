"""E1 of the phase-style line: the paired fork, forced phase vs the policy.

The Java tool (`--mode relabel --forcePhase X`) captures a PICK_PHASE state, then plays the rest of the game twice in
the SAME world: once after forcing phase X, once letting the deployed policy choose. This script reads its rows and
reports the paired difference `forced - policy` (positive = forcing the phase earns more), with a bootstrap over
positions (each position is one game; the K worlds are already averaged inside the row).

    py -3 ml/phase_fork.py --json C:/ares/tmp/phase1_fork.json
"""
import argparse
import json

import numpy as np


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", required=True)
    parser.add_argument("--boot", type=int, default=20000)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()

    rows = json.load(open(args.json, encoding="utf-8"))
    if not rows:
        raise SystemExit(f"{args.json}: no rows")
    forced = np.asarray([r["originalMargin"] for r in rows], dtype=np.float64)
    policy = np.asarray([r["greedyMargin"] for r in rows], dtype=np.float64)
    diff = forced - policy
    n = len(diff)
    mean = float(diff.mean())
    sd = float(diff.std(ddof=1)) if n > 1 else 0.0
    se = sd / np.sqrt(n) if n else 0.0
    rng = np.random.default_rng(args.seed)
    boots = rng.choice(diff, size=(args.boot, n), replace=True).mean(axis=1)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    positive = int((diff > 0).sum())
    negative = int((diff < 0).sum())

    print(f"{args.json}: {n} positions (games), forced {forced.mean():+.2f}, policy {policy.mean():+.2f}")
    print(f"paired difference (forced - policy): {mean:+.3f}, sd {sd:.3f}, se {se:.3f}")
    print(f"bootstrap 95 % CI: [{lo:+.3f}, {hi:+.3f}]")
    print(f"sign: {positive} positive / {negative} negative / {n - positive - negative} zero")
    print("reading: positive means forcing the phase earns more; a CI including 0 is not a result.")


if __name__ == "__main__":
    main()
