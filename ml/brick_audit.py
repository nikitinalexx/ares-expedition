"""Which brick is the best available for each slot? A quality audit over every model on disk (the 'power, not point-hunting' move).

Owner, 06/12: stop chasing small levers, fix the errors, and work globally on a strong player. The most global thing the data
supports: several bricks on disk are demonstrably BETTER on the common pack than the ones the champion deploys (rot_nocode_s1
0.6468 is the strongest member and was the one every world candidate replaced; a fresh bits member on `fresh20k` reads 0.6671).
A trio is three slots - a quality-first trio may be stronger than any world swap, with no new games at all.

This prints the same-rows R2 of every value model under C:/ares/runs/value and of the champion's own members, on the common pack,
so the next bundle is chosen by a number instead of by a story.

    py -3 ml/brick_audit.py --pack C:/ares/pack/fresh20k --rows 10000
"""
import argparse
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import value_rows  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", default="C:/ares/pack/fresh20k")
    parser.add_argument("--rows", type=int, default=10000)
    parser.add_argument("--root", default="C:/ares/runs/value")
    parser.add_argument("--limit", type=int, default=200)
    parser.add_argument("--only", default="",
                        help="comma-separated model directory names to score (a big pack is slow: score only the candidates)")
    parser.add_argument("--select-slot", default="",
                        help="score the value slots of this bundle's models dir on --pack and print the weakest slot: the slot a "
                             "candidate should replace must be chosen on the SAME pack the gate compares on (L537 - choosing it on "
                             "another pack picked the member the gate considers strongest and designed the cell to fail)")
    args = parser.parse_args()

    if args.select_slot:
        scores = {}
        for index in (1, 2, 3, 4):
            directory = os.path.join(args.select_slot, f"value_{index}")
            if os.path.isdir(directory):
                scores[index] = value_rows.score(args.pack, directory, max_rows=args.rows)["mean_r2"]
        if not scores:
            raise SystemExit(f"--select-slot: no value_* under {args.select_slot}")
        for index in sorted(scores):
            print(f"value_{index}: {scores[index]:.4f}")
        weakest = min(scores, key=scores.get)
        print(f"weakest on {args.pack}: value_{weakest} ({scores[weakest]:.4f})")
        return

    if args.only:
        wanted = [part.strip() for part in args.only.split(",") if part.strip()]
        directories = [os.path.join(args.root, name) for name in wanted]
        for directory in directories:
            if not os.path.exists(os.path.join(directory, "model.json")):
                raise SystemExit(f"--only: {directory} has no model.json")
    else:
        directories = sorted(glob.glob(os.path.join(args.root, "*")))
        directories = [d for d in directories if os.path.exists(os.path.join(d, "model.json"))][:args.limit]
    results = []
    for directory in directories:
        try:
            report = value_rows.score(args.pack, directory, max_rows=args.rows)
        except Exception as error:  # noqa: BLE001 - an unreadable model is reported, not silently skipped
            print(f"{os.path.basename(directory):34s} FAILED: {error}")
            continue
        metrics = {}
        path = os.path.join(directory, "train_metrics.json")
        if os.path.exists(path):
            with open(path, encoding="utf-8-sig") as handle:
                metrics = json.load(handle)
        results.append((report["mean_r2"], os.path.basename(directory), metrics.get("data", ""),
                        metrics.get("dropped_columns"), len(metrics.get("data", "").split(","))))
    results.sort(reverse=True)
    print(f"\n{'same-rows R2':>12}  {'model':34s} {'corpora':>7} {'masked':>6}  data")
    for r2, name, data, dropped, corpora in results:
        print(f"{r2:12.4f}  {name:34s} {corpora:7d} {str(dropped):>6}  {str(data)[:60]}")


if __name__ == "__main__":
    main()
