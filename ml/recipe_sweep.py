"""Which TRAINING recipe is best? A sweep on one corpus, with the seed spread as the ruler.

Why (owner, 11/12; L665-L671): for two days every difference attributed to a corpus was partly a difference in the estimator's
shape - member count, width, and then the training recipe (batch 64 / weight_decay 1e-5 against the champion's 4096 / 1e-3), which
alone moved a foreign-pack R2 from 0.576 to 0.637. The owner's question: the data already exists, so why not compare recipes on a
small amount of it? Because a recipe comparison without a noise floor is the same error again - so this tool measures the SEED
spread of the reference recipe first and refuses to call a winner whose gain is inside it.

    py -3 ml/recipe_sweep.py --pack C:/ares/pack/curr8sp --pack-foreign C:/ares/pack/curr7net --games 10000

The output is a table of (recipe, seed) sorted by the foreign-pack score, the seed spread of the reference, and a verdict per
variant: GAIN only if it beats the reference by more than the spread.
"""
import argparse
import itertools
import json
import os
import statistics
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import value_rows  # noqa: E402

REFERENCE = {"batch": 4096, "weight_decay": 1e-3, "epochs": 4}


def run(recipe, seed, args, out_root, tag):
    out = os.path.join(out_root, "%s_s%d" % (tag, seed))
    if os.path.exists(os.path.join(out, "model.json")):
        return out
    command = [sys.executable, os.path.join(HERE, "train_value.py"), "--packed", args.pack, "--out", out,
               "--target", "margin", "--hidden", args.hidden, "--seed", str(seed),
               "--batch", str(recipe["batch"]), "--weight-decay", str(recipe["weight_decay"]),
               "--epochs", str(recipe["epochs"])]
    if args.games:
        command += ["--games-limit", str(args.games)]
    if args.names:
        command += ["--names", args.names]
    if args.drop_prefix:
        command += ["--drop-prefix", args.drop_prefix]
    print("[SWEEP] " + " ".join(command[2:4]) + " ... " + tag + " seed " + str(seed), flush=True)
    result = subprocess.run(command, text=True, encoding="utf-8", errors="replace")
    return out if result.returncode == 0 else None


def score(directory, pack, rows):
    report = value_rows.score(pack, directory, max_rows=rows)
    return report["mean_r2"], report["pooled"]["auc"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True, help="the corpus the recipes are trained on")
    parser.add_argument("--pack-foreign", required=True, help="the pack every model is scored on (outside the training corpus)")
    parser.add_argument("--out", default="C:/ares/runs/value/sweep")
    parser.add_argument("--hidden", default="512,256")
    parser.add_argument("--games", type=int, default=10000, help="nested subset of games (0 = the whole pack)")
    parser.add_argument("--rows", type=int, default=8000, help="rows per decision type for the scoring")
    parser.add_argument("--names", default="D:/ares/tmp/names_2026-12.json")
    parser.add_argument("--drop-prefix", default="cards:in_my_hand_")
    parser.add_argument("--seeds", default="1,2,3", help="seeds for the REFERENCE recipe: the noise floor")
    parser.add_argument("--variants", default="batch=1024;batch=2048;weight_decay=1e-4;weight_decay=3e-3;epochs=2;epochs=8",
                        help="semicolon-separated one-knob changes from the reference recipe")
    args = parser.parse_args()

    os.makedirs(args.out, exist_ok=True)
    rows = []

    # 1) THE NOISE FLOOR: the reference recipe at several seeds
    reference_scores = []
    for seed in [int(s) for s in args.seeds.split(",") if s.strip()]:
        directory = run(REFERENCE, seed, args, args.out, "ref")
        if directory is None:
            raise SystemExit("the reference run failed at seed %d - fix it before any comparison" % seed)
        r2, auc = score(directory, args.pack_foreign, args.rows)
        reference_scores.append(r2)
        rows.append((dict(REFERENCE), seed, r2, auc, "reference"))
    spread = statistics.pstdev(reference_scores) if len(reference_scores) > 1 else 0.0
    reference_mean = statistics.mean(reference_scores)
    print("\nthe reference recipe %s: mean %.4f over %d seeds, spread (sd) %.4f" % (REFERENCE, reference_mean,
                                                                                    len(reference_scores), spread))

    # 2) THE VARIANTS, one knob at a time, same seed as the reference's first
    seed = int(args.seeds.split(",")[0])
    variants = []
    for text in [t.strip() for t in args.variants.split(";") if t.strip()]:
        knob, value = text.split("=")
        recipe = dict(REFERENCE)
        recipe[knob] = float(value) if knob == "weight_decay" else int(value)
        variants.append((knob, recipe))
    for knob, recipe in variants:
        tag = "%s_%s" % (knob, recipe[knob])
        directory = run(recipe, seed, args, args.out, tag)
        if directory is None:
            print("[SWEEP] %s: FAILED" % tag)
            continue
        r2, auc = score(directory, args.pack_foreign, args.rows)
        rows.append((recipe, seed, r2, auc, knob))

    print("\n%-16s %5s %8s %8s %10s" % ("change", "seed", "R2", "AUC", "vs ref"))
    for recipe, seed, r2, auc, note in sorted(rows, key=lambda row: -row[2]):
        delta = r2 - reference_mean
        marker = ""
        if note != "reference":
            marker = "GAIN" if delta > spread else ("LOSS" if delta < -spread else "inside the seed spread")
        print("%-16s %5d %8.4f %8.4f %+9.4f %s" % (note + ("=" + str(recipe.get(note)) if note != "reference" else ""),
                                                    seed, r2, auc, delta, marker))
    print("\nreading (fixed before the numbers): a variant is a GAIN only if it beats the reference by MORE than the seed spread")
    print("(%.4f here) - otherwise the difference is a seed, and picking the winner of a seed draw is how a recipe is chosen that"
          % spread)
    print("does not reproduce. One knob at a time: a combination that wins has to be re-run on its own.")


if __name__ == "__main__":
    main()
