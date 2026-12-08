"""The league curriculum, iteration 1: a corpus the champion plays against a set of PAST SELVES.

Review 29's signed experiment (A, one brick): the phase critic is refitted on games against a mixture of past selves, then the
mixture is re-weighted by where the learner LOSES (iteration 2), with a static-mixture control that spends the same games on a
fixed mixture. The ruler is a HELD-OUT league plus a best-response opponent, and the metric is exploitability; NETWORK is only a
coarse guard.

This script is step 1 only - the iteration-1 corpus and its pack. The opponents are named, their anchors are in NOTES, and
`it3`-era bundles are held OUT (they are never opponents in training; they are the evaluation).

    py -3 ml/league_curriculum.py --games 3000 --threads 14
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CHAMPION = "D:/ares/bundles/2026-12-09_j117"
# Training opponents: champions with a measured anchor, distinct in era AND style.
LEAGUE = {
    "policyit6": ("D:/ares/bundles/2026-12-08_policyit6", 64.96),
    "phaseworld4": ("D:/ares/bundles/2026-12-07_phaseworld4", 62.65),
    "phase2": ("D:/ares/bundles/2026-12-06_phase2", 64.0),
    "diverse": ("D:/ares/bundles/2026-12-02_diverse", 53.9),
}
# Held out from training on purpose: the evaluation is a league the learner has never seen.
HELD_OUT = {
    "it3": ("D:/ares/bundles/2026-12-03_it3", 61.0),
    "planmix": ("D:/ares/bundles/2026-12-04_planmix", 53.9),
}
DATA = "D:/ares/data/curr1"
PACK = "D:/ares/pack/curr1"


def run(command, **kwargs):
    print("[CURR] " + " ".join(command[:5]) + (" ..." if len(command) > 5 else ""), flush=True)
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, **kwargs)
    if result.returncode != 0:
        tail = (result.stdout or "").strip().splitlines()[-6:]
        err = (result.stderr or "").strip().splitlines()[-6:]
        raise SystemExit("step failed: " + " ".join(command[:4]) + "\n" + "\n".join(tail + err))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--games", type=int, default=3000, help="per opponent")
    parser.add_argument("--threads", type=int, default=14)
    parser.add_argument("--iteration", default="1")
    args = parser.parse_args()
    data = DATA + "_" + args.iteration
    pack = PACK + "_" + args.iteration
    os.makedirs(data, exist_ok=True)
    for name, (path, anchor) in LEAGUE.items():
        if not os.path.exists(os.path.join(path, "RUN.json")):
            raise SystemExit(f"opponent {name} has no RUN.json at {path}")
        out = os.path.join(data, name)
        if os.path.isdir(out) and os.listdir(out):
            print(f"[CURR] {name}: corpus exists", flush=True)
            continue
        run([sys.executable, "ml/gen_corpus.py", "--out", out, "--games", str(args.games), "--threads",
             str(args.threads), "--bundle", CHAMPION, "--opponent-bundle", path])
        print(f"[CURR] {name} (anchor {anchor}) done", flush=True)
    if not os.path.exists(os.path.join(pack, "manifest.json")):
        run([sys.executable, "ml/pack_dataset.py", "--data", data, "--out", pack, "--candidates"])
        # rule 7: pack, then the raw goes
        for name in LEAGUE:
            shutil.rmtree(os.path.join(data, name), ignore_errors=True)
    print("[CURR] pack ready: " + pack)


if __name__ == "__main__":
    main()
