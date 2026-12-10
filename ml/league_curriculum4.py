"""The first corpus of the NEW lineage: the layout that carries BUILDER (1256 -> 1260).

The layout switch (L641) makes every frozen bundle unreadable at the new width, so the four past selves are remapped with
`ml/remap_bundle.py` (same function, new width, three hash fields set) and the candidate is the remapped champion, whose anchor
against NETWORK read **67.1 % [65.6, 68.6] at 4 000 games** - the lineage is valid before a single game of the corpus is spent.

    py -3 ml/league_curriculum4.py --games 2500 --threads 14

Ten thousand games at cap 16 (~160 000 phase rows, L639/L642), on C: (the SSD), each raw deleted the moment its pack exists.
"""
import argparse
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CANDIDATE = "D:/ares/bundles/2026-12-10_j117_remap"
OPPONENTS = {
    "policyit6": "D:/ares/bundles/2026-12-08_policyit6_L1260",
    "phaseworld4": "D:/ares/bundles/2026-12-07_phaseworld4_L1260",
    "phase2": "D:/ares/bundles/2026-12-06_phase2_L1260",
    "diverse": "D:/ares/bundles/2026-12-02_diverse_L1260",
}
CAP = 16
MEGABYTES_PER_GAME = 4.4


def run(command):
    print("[CURR4] " + " ".join(command[:4]) + " ...", flush=True)
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    if result.returncode != 0:
        tail = ((result.stdout or "") + "\n" + (result.stderr or "")).strip().splitlines()[-8:]
        raise SystemExit("step failed: " + " ".join(command[:4]) + "\n" + "\n".join(tail))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--games", type=int, default=2500)
    parser.add_argument("--threads", type=int, default=14)
    parser.add_argument("--cap", type=int, default=CAP)
    parser.add_argument("--tag", default="curr4")
    parser.add_argument("--phase-profile", default="",
                        help="a PLAN world: seat A plays this phase distribution (`ares.agent.phaseProfile`), which is the kind "
                             "of corpus the champion's own value_1 (3.1M rows of planmix) was trained on")
    args = parser.parse_args()
    data = "C:/ares/data/" + args.tag
    pack_root = "C:/ares/pack"
    merged = os.path.join(pack_root, args.tag)
    os.makedirs(data, exist_ok=True)
    sub_packs = []
    for name, path in OPPONENTS.items():
        out = os.path.join(data, name)
        sub = os.path.join(pack_root, args.tag + "_" + name)
        if not (os.path.isdir(out) and os.listdir(out)):
            if not os.path.exists(os.path.join(path, "RUN.json")):
                raise SystemExit("the opponent is not a bundle: " + path)
            command = [sys.executable, "ml/gen_corpus.py", "--out", out, "--games", str(args.games), "--threads",
                       str(args.threads), "--bundle", CANDIDATE, "--opponent-bundle", path,
                       "--max-rows-per-game-type", str(args.cap), "--megabytes-per-game", str(MEGABYTES_PER_GAME)]
            if args.phase_profile:
                command += ["--phase-profile", args.phase_profile]
            run(command)
            print("[CURR4] " + name + " done", flush=True)
        if not os.path.exists(os.path.join(sub, "manifest.json")):
            run([sys.executable, "ml/pack_dataset.py", "--data", out, "--out", sub, "--candidates"])
        shutil.rmtree(out, ignore_errors=True)
        sub_packs.append(sub)
    if not os.path.exists(os.path.join(merged, "manifest.json")):
        run([sys.executable, "ml/pack_merge.py", "--packs", ",".join(sub_packs), "--out", merged])
        for sub in sub_packs:
            shutil.rmtree(sub, ignore_errors=True)
    print("[CURR4] pack ready: " + merged, flush=True)


if __name__ == "__main__":
    main()
