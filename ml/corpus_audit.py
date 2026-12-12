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

The defaults are calibrated on the known-good corpora, not on one target: `league1` (20k, the 46.5 % champion corpus)
and `league3` (10k) have a close share of 0.08-0.10 and a per-type spread of ~0.03, while the rejected style mirror has
0.001 and a spread of 0.32-0.54. `cycle3` is an outlier at 0.26, so the old 0.20 threshold was wrong and rejected the
champion's own corpora.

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
        if meta["rows"] == 0 or name in ("AFTERSTATE", "COLLECT_INCOME"):
            # AFTERSTATE is not a decision; COLLECT_INCOME is a forced engine turn, not a choice (its outcome mean
            # is a property of when the engine fires, and it rejected the known-good champion corpora on its own).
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
    parser.add_argument("--max-type-delta", type=float, default=0.15)
    parser.add_argument("--min-close", type=float, default=0.03)
    parser.add_argument("--min-type-rows", type=int, default=1000,
                        help="do not judge a rare type: its outcome mean is noise (the known-good champion corpora "
                             "were rejected by COLLECT_INCOME alone, a few hundred rows)")
    parser.add_argument("--min-close-ratio", type=float, default=0.5,
                        help="with --base, reject when the close-game share is below this fraction of the base's; "
                             "the base must be the SAME player/config, because the champion and the loop have "
                             "different natural dispersions")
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
        if value["rows"] < args.min_type_rows:
            continue
        delta = value["outcome"] - outcome
        if abs(delta) > args.max_type_delta:
            flags.append(f"{name}: outcome {value['outcome']:.3f} vs corpus {outcome:.3f} (delta {delta:+.3f})")
    if close < args.min_close:
        flags.append(f"close-game share {close:.3f} < {args.min_close} (lopsided corpus)")

    comparison = {}
    if args.base:
        base_manifest, base = stats(args.base)
        base_rows = sum(v["rows"] for v in base.values())
        base_close = (sum(v["closeShare"] * v["rows"] for v in base.values()) / base_rows) if base_rows else 0.0
        # Relative dispersion, not an absolute threshold: a corpus is judged against a base of the SAME player and
        # config. The champion corpora (league1/3) have a close share of 0.08-0.10 and work in their config; the loop's
        # working corpus cycle3 has 0.26. loop4 (0.048) is much closer to the rejected mirror (0.001) than to cycle3,
        # and an absolute threshold passed it because it was calibrated across two different configs.
        if base_close > 0 and close < args.min_close_ratio * base_close:
            flags.append(f"close-game share {close:.3f} < {args.min_close_ratio:.2f} x base {base_close:.3f} "
                         f"(the corpus is lopsided relative to its own base)")
        for name, value in sorted(per.items()):
            if value["rows"] < args.min_type_rows:
                continue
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
