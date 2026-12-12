"""The second corpus family of the new lineage: 20 000 games against NETWORK, in chunks the disk allows.

Why (L648): the fresh trio costs ~14.6 points not because of its seeds but because it is THREE SEEDS OF ONE CORPUS - the champion's
trio is three distinct corpora, which is the rule the gate enforces. The new lineage owns one family (league play against four
remapped selves) and needs more; the cheapest is the one the champion's own early bricks were built on: games against NETWORK,
whose margins are wide and whose style is unlike any past self. The generator refuses a single 20 000-game run at 4.4 MB a game on
a 62 GiB disk (L521's own guard), so the corpus is four 5 000-game arms, each packed and its raw deleted before the next.

    py -3 ml/corpus_net.py --arms 4 --games 5000 --tag curr7net
"""
import argparse
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CANDIDATE = "D:/ares/bundles/2026-12-10_j117_remap"


def run(command):
    print("[NET] " + " ".join(command[:5]) + " ...", flush=True)
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    if result.returncode != 0:
        tail = ((result.stdout or "") + "\n" + (result.stderr or "")).strip().splitlines()[-8:]
        raise SystemExit("step failed: " + " ".join(command[:4]) + "\n" + "\n".join(tail))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--arms", type=int, default=4)
    parser.add_argument("--games", type=int, default=5000)
    parser.add_argument("--threads", type=int, default=14)
    parser.add_argument("--cap", type=int, default=16)
    parser.add_argument("--tag", default="curr7net")
    parser.add_argument("--bundle", default=CANDIDATE,
                        help="the GENERATOR: the bundle whose search plays the games (default: the remapped champion, the "
                             "strongest player; the CHAIN uses the lineage's own best bundle instead, which is how the base's "
                             "three corpora came from three different eras)")
    parser.add_argument("--phase-profile", default="", help="a PLAN world: seat A's phase distribution (the generator's)")
    parser.add_argument("--phase-profile-when", default="",
                        help="the CONDITIONAL profile: played while --phase-profile-condition holds (planmix's real shape, "
                             "L492: the base `1:0.11,2:0.30,3:0.33,4:0.10,5:0.16` with `1:0.22,2:0.33,5:0.25,4:0.10,3:0.10` while "
                             "opponentBlueAtLeast:2)")
    parser.add_argument("--phase-profile-condition", default="opponentBlueAtLeast:2")
    parser.add_argument("--explore", default="",
                        help="generator exploration, e.g. 'BUILD_CARD:0.2,PICK_PHASE:0.2': a uniformly random choice at that rate, "
                             "which is what gives the corpus STATES the deployment policy would never reach (METHOD 17, L218)")
    parser.add_argument("--matchups", default="AGENT:NETWORK:1",
                        help="the opponent family: NETWORK (wide margins) or AGENT:AGENT (self-play at full strength, whose "
                             "margins are informative like the champion's own planmix corpus)")
    args = parser.parse_args()
    packs = []
    for arm in range(args.arms):
        data = "C:/ares/data/%s_%d" % (args.tag, arm)
        pack = "C:/ares/pack/%s_%d" % (args.tag, arm)
        if not os.path.exists(os.path.join(pack, "manifest.json")):
            if os.path.isdir(data):
                shutil.rmtree(data, ignore_errors=True)
            run([sys.executable, "ml/gen_corpus.py", "--out", data, "--games", str(args.games),
                 "--games-per-chunk", str(args.games), "--threads", str(args.threads),
                 "--bundle", args.bundle, "--matchups", args.matchups,
                 "--max-rows-per-game-type", str(args.cap), "--megabytes-per-game", "4.4"]
                + (["--explore", args.explore] if args.explore else [])
                + (["--phase-profile", args.phase_profile] if args.phase_profile else [])
                + (["--phase-profile-when", args.phase_profile_when] if args.phase_profile_when else [])
                + (["--phase-profile-condition", args.phase_profile_condition] if args.phase_profile_when else []))
            run([sys.executable, "ml/pack_dataset.py", "--data", data, "--out", pack, "--candidates"])
        shutil.rmtree(data, ignore_errors=True)
        packs.append(pack)
    merged = "C:/ares/pack/" + args.tag
    if not os.path.exists(os.path.join(merged, "manifest.json")):
        run([sys.executable, "ml/pack_merge.py", "--packs", ",".join(packs), "--out", merged])
        for pack in packs:
            shutil.rmtree(pack, ignore_errors=True)
    print("[NET] pack ready: " + merged, flush=True)


if __name__ == "__main__":
    main()
