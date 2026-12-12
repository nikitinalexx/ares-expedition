"""The league curriculum, iteration 3: the four past selves at DOUBLE the rows per game.

Why (owner, 10/12): the logger keeps 8 rows per decision type per game and most types land exactly on the cap - `curr2` has
93 rows a game - while a seat makes ~23 phase picks a game (L610), so the cap discarded two thirds of the phase decisions. The
simulation cost is unchanged; the corpus simply records more of the walks it already takes. On C: (the SSD) with the raw deleted
the moment each pack exists (METHOD 7).

The composition is deliberately the one L638 exonerated: four past selves, NO caller (its contribution measured ~0 in both
directions). So against `2026-12-10_curr2nc` (same composition, cap 8) this changes ONE variable - the row cap.

    py -3 ml/league_curriculum3.py --games 2500 --threads 14
"""
import argparse
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CHAMPION = "D:/ares/bundles/2026-12-09_j117"
LEAGUE = {
    "policyit6": "D:/ares/bundles/2026-12-08_policyit6",
    "phaseworld4": "D:/ares/bundles/2026-12-07_phaseworld4",
    "phase2": "D:/ares/bundles/2026-12-06_phase2",
    "diverse": "D:/ares/bundles/2026-12-02_diverse",
}
CAP = 16
MEGABYTES_PER_GAME = 4.4  # the cap-16 size; the default 2.2 is the cap-8 measurement and would under-count the disk need


def run(command):
    print("[CURR3] " + " ".join(command[:4]) + " ...", flush=True)
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    if result.returncode != 0:
        tail = ((result.stdout or "") + "\n" + (result.stderr or "")).strip().splitlines()[-8:]
        raise SystemExit("step failed: " + " ".join(command[:4]) + "\n" + "\n".join(tail))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--games", type=int, default=2500)
    parser.add_argument("--threads", type=int, default=14)
    args = parser.parse_args()
    data = "C:/ares/data/curr3"
    pack_root = "C:/ares/pack"
    merged = os.path.join(pack_root, "curr3")
    os.makedirs(data, exist_ok=True)
    sub_packs = []
    for name, path in LEAGUE.items():
        out = os.path.join(data, name)
        sub = os.path.join(pack_root, "curr3_" + name)
        if not (os.path.isdir(out) and os.listdir(out)):
            run([sys.executable, "ml/gen_corpus.py", "--out", out, "--games", str(args.games), "--threads",
                 str(args.threads), "--bundle", CHAMPION, "--opponent-bundle", path,
                 "--max-rows-per-game-type", str(CAP), "--megabytes-per-game", str(MEGABYTES_PER_GAME)])
            print("[CURR3] " + name + " done", flush=True)
        if not os.path.exists(os.path.join(sub, "manifest.json")):
            run([sys.executable, "ml/pack_dataset.py", "--data", out, "--out", sub, "--candidates"])
        # pack once, delete the raw the moment the pack exists (METHOD 7)
        shutil.rmtree(out, ignore_errors=True)
        sub_packs.append(sub)
    if not os.path.exists(os.path.join(merged, "manifest.json")):
        run([sys.executable, "ml/pack_merge.py", "--packs", ",".join(sub_packs), "--out", merged])
        for sub in sub_packs:
            shutil.rmtree(sub, ignore_errors=True)
    print("[CURR3] pack ready: " + merged, flush=True)


if __name__ == "__main__":
    main()
