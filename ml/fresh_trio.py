"""Train the fresh corpus as three seeds and run the two acceptance cells (the night's last question).

The night's finding (L369/L370): at 2 000 games the current player's own games beat the old replay corpus (59.3 %), while the
amount of data dominates (2 000 games of the champion's own corpus score 8.7 %). This script settles the equal-volume
question: train the fresh 20 000-game corpus (`fresh20k`) as three seeds, then

  1. `fresh20k_s1` vs value_1 - 300 games, the source question at the champion's scale;
  2. the fresh trio vs the old trio - 400 games, the ensemble question.

It does NOT decide anything: the cells print their scores, and the acceptance is `ml/league_accept.py`'s rule (mirror-corrected
lower bound above 50 %).

    py -3 ml/fresh_trio.py --pack C:/ares/pack/fresh20k --out C:/ares/runs/value --tag fresh20k
"""
import argparse
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import league_run  # noqa: E402

CHAMPION = "D:/ares/bundles/2026-11-27_five_it1/models"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--out", default="C:/ares/runs/value")
    parser.add_argument("--tag", default="fresh20k")
    parser.add_argument("--seeds", default="1,2,3")
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--pool-ram-gb", type=float, default=22)
    parser.add_argument("--games", type=int, default=300)
    args = parser.parse_args()

    dirs = []
    for seed in args.seeds.split(","):
        out = os.path.join(args.out, f"{args.tag}_s{seed}")
        if not os.path.exists(os.path.join(out, "model.json")):
            print(f"[TRIO] training {out}", flush=True)
            subprocess.run([sys.executable, os.path.join(HERE, "train_value.py"),
                            "--packed", args.pack, "--pool-ram-gb", str(args.pool_ram_gb),
                            "--out", out, "--target", "margin", "--epochs", str(args.epochs),
                            "--hidden", "512,256", "--batch", "4096", "--lr", "1e-3",
                            "--weight-decay", "1e-3", "--seed", seed], check=True)
        dirs.append(out)

    single = dirs[0]
    trio = ",".join(dirs)
    league_run.VALUE_MEMBERS["fresh"] = single
    league_run.VALUE_MEMBERS["fresh_trio"] = trio
    league_run.VALUE_MEMBERS["old_trio"] = ",".join(
        [CHAMPION + "/value_1", CHAMPION + "/value_2", CHAMPION + "/value_3"])

    print("[TRIO] cell 1: fresh single vs value_1", flush=True)
    league_run.run_cell("value", "fresh", "old_trio", "C:/ares/tmp/league_fresh_single", args.games, 8)
    print("[TRIO] cell 2: fresh trio vs old trio", flush=True)
    league_run.run_cell("value", "fresh_trio", "old_trio", "C:/ares/tmp/league_fresh_trio", 400, 8)


if __name__ == "__main__":
    main()
