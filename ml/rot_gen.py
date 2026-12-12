"""Generate a style-rotated corpus at the champion's scale: 10 disjoint card sets, 2 000 games each.

The day's measurements: a style costs nothing (L378/L379), a single style gives ~+2-3 points (L382/L389/L394), and the effect
is comparable to the seat bias of the pair being tested (L395) - so the question is answered by SCALE (a 20 000-game corpus
with ten styles against the deployed 20 000-game trio), not by another 1 500-game cell.

Each arm is `planRandom=true` with the arm's bit and its own disjoint set of the least-practised cards, so over the ten arms
every project card gets deep practice once and the corpus is 20 000 games - the volume the deployed value was trained on.

    py -3 ml/rot_gen.py --games 2000 --threads 6
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SETS = "C:/ares/tmp/rot_sets.json"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--games", type=int, default=2000)
    parser.add_argument("--threads", type=int, default=6)
    parser.add_argument("--data-root", default="C:/ares/data")
    parser.add_argument("--pack-root", default="C:/ares/pack")
    parser.add_argument("--sets", default=SETS)
    args = parser.parse_args()

    sets = json.load(open(args.sets))
    for index, card_ids in enumerate(sets):
        out = os.path.join(args.data_root, f"rot{index}")
        pack = os.path.join(args.pack_root, f"rot{index}")
        if os.path.exists(os.path.join(pack, "manifest.json")):
            print(f"[ROT] {index}: already packed, skip", flush=True)
            continue
        print(f"[ROT] {index}: {len(card_ids)} cards, {args.games} games -> {out}", flush=True)
        command = [sys.executable, os.path.join(HERE, "gen_corpus.py"),
                   "--out", out, "--games", str(args.games), "--games-per-chunk", "500",
                   "--matchups", "AGENT:AGENT:1", "--threads", str(args.threads),
                   "--max-rows-per-game-type", "8", "--prefer-cards", ",".join(str(c) for c in card_ids)]
        result = subprocess.run(command, cwd=ROOT)
        if result.returncode != 0:
            print(f"[ROT] {index}: generation failed", flush=True)
            return 1
        subprocess.run([sys.executable, os.path.join(HERE, "pack_dataset.py"),
                        "--data", out, "--out", pack], cwd=ROOT, check=True)
    print("[ROT] all arms done", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
