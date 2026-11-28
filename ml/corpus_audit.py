#!/usr/bin/env python3
"""Audit a packed corpus BEFORE training: is the label informative, or is the corpus lopsided?

Why this exists (measured 28/11): two "diverse" corpora (a lineage match and a style mirror) cost 12 points. The
cause was not the diversity - it was that the generator produced one-sided games. In the style corpus 95.8 % of the
`BLUE_INPUT` rows belonged to the eventual winner, against 53.1 % in the working `cycle3` corpus, and the training AUC
was 0.99 against 0.86. A value trained on that learns "the winner wins", not "this action is good".

The audit is model-free and cheap. It flags:
  1. a decision type whose outcome differs from the corpus mean by more than `--max-type-delta` (the type is
     winner-heavy: the action is taken mostly by the player who is already ahead);
  2. a corpus whose share of close games (|final margin| <= 5 points) is below `--min-close` (lopsided games);
  3. against `--base`, a type whose outcome moved by more than half the threshold (the generator changed the label
     structure, not only the states).

Exit code 0 = PASS, 1 = REJECT. Use it as a gate: never spend a 3-seed training on a REJECT.
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ares_data


def stats(pack):
    manifest = json.load(open(os.path.join(pack, "manifest.json"), encoding="utf-8"))
    per = {}
    for name, meta in manifest["types"].items():
        if meta["rows"] == 0 or name == "AFTERSTATE":
            continue
        data = ares_data.open_packed_type(pack, name)
        outcome = np.asarray(data["outcome"], dtype=np.float32)
        margin = np.asarray(data["margin"], dtype=np.float32)
        per[name] = {
            "rows": int(len(outcome)),
            "outcome": float(outcome.mean()),
            "margin": float(margin.mean()),
            "marginStd": float(margin.std()),
            "closeShare": float((np.abs(margin) <= 5).mean()),
        }
    return manifest, per


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--base", default="", help="a known-good pack to compare the per-type label structure against")
    parser.add_argument("--max-type-delta", type=float, default=0.10)
    parser.add_argument("--min-close", type=float, default=0.20)
    parser.add_argument("--json-out", default="")
    args = parser.parse_args()

    manifest, per = stats(args.pack)
    rows = sum(v["rows"] for v in per.values())
    if rows == 0:
        raise SystemExit(f"{args.pack}: no rows")
    outcome = sum(v["outcome"] * v["rows"] for v in per.values()) / rows
    close = sum(v["closeShare"] * v["rows"] for v in per.values()) / rows
    flags = []
    for name, value in sorted(per.items()):
        delta = value["outcome"] - outcome
        if abs(delta) > args.max_type_delta:
            flags.append(f"{name}: outcome {value['outcome']:.3f} vs corpus {outcome:.3f} (delta {delta:+.3f})")
    if close < args.min_close:
        flags.append(f"close-game share {close:.3f} < {args.min_close} (lopsided corpus)")

    comparison = {}
    if args.base:
        _, base = stats(args.base)
        for name, value in sorted(per.items()):
            if name in base:
                delta = value["outcome"] - base[name]["outcome"]
                comparison[name] = {
                    "outcome": value["outcome"],
                    "baseOutcome": base[name]["outcome"],
                    "delta": delta,
                }
                if abs(delta) > args.max_type_delta / 2:
                    flags.append(f"{name}: outcome {value['outcome']:.3f} vs base {base[name]['outcome']:.3f} "
                                 f"(delta {delta:+.3f})")

    verdict = "PASS" if not flags else "REJECT"
    report = {
        "pack": args.pack,
        "base": args.base or None,
        "rows": rows,
        "outcome": outcome,
        "closeShare": close,
        "types": per,
        "baseComparison": comparison,
        "flags": flags,
        "verdict": verdict,
    }
    text = json.dumps(report, indent=1)
    print(text)
    if args.json_out:
        json.dump(report, open(args.json_out, "w", encoding="utf-8"), indent=1)
    print(f"[AUDIT] {verdict}: {len(flags)} flag(s)")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
