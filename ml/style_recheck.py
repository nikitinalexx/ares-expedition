"""The style closure, re-measured with the recipe HELD FIXED: the deployed trio masks the hand, the rotation's trio did not.

The confound: `value_1..3` of the deployed champion dropped 268 `cards:in_my_hand_` columns (`dropped_columns: 268` in
its train_metrics) while `rot20k_s1..3` dropped none. Masking is worth about +1.6 points honestly (L195), so L408's
"48.0 % [46.2, 49.8] against the deployed trio" compared a masked trio with an unmasked one - part of the 2-point gap is
the recipe, not the corpus.

This script retrains the rotation's trio with the deployed recipe (same masking) and plays the pair BOTH ways, so the
corpus is the only thing that differs. It writes `style_recheck.json` with the swapped verdict.

    py -3 ml/style_recheck.py --games 2500
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import bundle_accept  # noqa: E402
import league_run  # noqa: E402

NAMES = "D:/ares/tmp/names_now.json"
ROT_PACKS = ",".join(f"C:/ares/pack/rot{index}" for index in range(10))


def train_trio(out_root, seeds):
    paths = []
    for seed in range(1, seeds + 1):
        out = os.path.join(out_root, f"rot20k_masked_s{seed}")
        paths.append(out)
        if os.path.exists(os.path.join(out, "weights.bin")):
            print(f"[RECHECK] trio member {seed} exists, skip", flush=True)
            continue
        command = [sys.executable, os.path.join(HERE, "train_value.py"), "--packed", ROT_PACKS, "--out", out,
                   "--target", "margin", "--epochs", "4", "--hidden", "512,256", "--batch", "4096",
                   "--lr", "1e-3", "--weight-decay", "1e-3", "--seed", str(seed),
                   "--names", NAMES, "--drop-prefix", "cards:in_my_hand_"]
        print(f"[RECHECK] training member {seed} with the deployed recipe (hand masked)", flush=True)
        code = subprocess.run(command, cwd=ROOT).returncode
        if code != 0:
            raise SystemExit(f"training failed ({code})")
    return ",".join(paths)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--games", type=int, default=2500, help="per direction")
    parser.add_argument("--concurrency", type=int, default=14)
    parser.add_argument("--out", default="C:/ares/tmp/style_recheck")
    parser.add_argument("--value-root", default="C:/ares/runs/value")
    parser.add_argument("--seeds", type=int, default=3)
    args = parser.parse_args()

    os.makedirs(args.out, exist_ok=True)
    league_run.VALUE_MEMBERS["rot20k_masked"] = train_trio(args.value_root, args.seeds)
    league_run.VALUE_MEMBERS["oldtrio"] = ",".join(os.path.join(league_run.CHAMPION, f"value_{index}")
                                                   for index in (1, 2, 3))
    league_run.run_cell("value", "rot20k_masked", "oldtrio", args.out, args.games, args.concurrency, swap=True,
                        force=True)  # a retrained trio makes the old cell useless (critic 01/12, item 3)
    forward = json.load(open(os.path.join(args.out, "rot20k_masked-vs-oldtrio.json"), encoding="utf-8"))
    backward = json.load(open(os.path.join(args.out, "oldtrio-vs-rot20k_masked.json"), encoding="utf-8"))
    reading = bundle_accept.swapped(forward, backward)
    report = {"forward": forward, "backward": backward, "value": league_run.VALUE_MEMBERS["rot20k_masked"], **reading,
              "note": "recipe held fixed (hand masked, target margin, 4 epochs, 512,256); only the corpus differs"}
    json.dump(report, open(os.path.join(args.out, "style_recheck.json"), "w", encoding="utf-8"), indent=1)
    low, high = reading["ci"]
    print(f"\nrotation as A {reading['as_a'] * 100:.1f}%, as B {reading['as_b'] * 100:.1f}% -> swapped "
          f"{reading['score'] * 100:.1f}% [{low * 100:.1f}, {high * 100:.1f}] -> {reading['verdict']}")


if __name__ == "__main__":
    main()
