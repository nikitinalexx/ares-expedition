"""The plan rotation: a corpus that practises DIFFERENT PLANS, not different cards (L411).

The card rotation (30/11) ran `planRandom=true` with `planNudges` OFF: the plan code sat in the observation as a label
and no arm played a different plan, so it closed "practise different cards" and nothing else. This generator switches the
nudges on, so the code actually selects an exploration profile - prefer income cards, prefer non-green builds, press
every blue action, prefer the build phases - and the corpus contains games played under all sixteen codes.

Design (and why it is cheaper than 16 x 2 000 arms): the code is assigned PER SEAT at game creation, so a single 20 000
game corpus gives every code ~2 500 seat-games of depth - the same depth the arm design would buy, at one corpus. The
nudge rate is partial (default 0.35): a rate of 1 turns the code into a compulsion (an unconditional "call phase 1"
starves the economy, and imitating it damages the base style - PlanCodes.nudgeRate).

    py -3 ml/plan_gen.py --games 5000 --arms 4 --threads 8 --nudge-rate 0.35

Why 0.35 and not 0.5 (the figure pre-declared in L411): a nudged corpus is a DELIBERATE WEAKENING of the teacher
(KNOWLEDGE 3.2: exploration in the corpus measured 43.7, by construction). The plan rotation has two jobs - discover which
plan profile wins (`ml/plan_strength.py`) and train on it - and 0.35 keeps the games close enough to the champion's own
play that the second job is not sabotaged, while the first still gets a clear signal. Recorded before a single game of
the rotation was played.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--games", type=int, default=5000, help="games per arm")
    parser.add_argument("--arms", type=int, default=4, help="arms; the corpus is arms x games")
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--nudge-rate", type=float, default=0.35)
    parser.add_argument("--data-root", default="C:/ares/data")
    parser.add_argument("--pack-root", default="C:/ares/pack")
    parser.add_argument("--tag", default="plan")
    parser.add_argument("--prefer-phase", default="",
                        help="a PHASE PROFILE corpus instead of a plan rotation, e.g. '1,2,5': the generator leans to "
                             "those phases at --prefer-phase-rate and the player has to learn the profile")
    parser.add_argument("--prefer-phase-rate", type=float, default=0.35)
    parser.add_argument("--phase-profile", default="",
                        help="a DISTRIBUTION over legal phases, e.g. '5:0.4,1:0.25,2:0.2,4:0.15' - the form that can "
                             "express a plan (prefer-phase is a priority list that cycles and starves the economy)")
    parser.add_argument("--phase-profile-rate", type=float, default=1.0)
    parser.add_argument("--rows-per-type", type=int, default=8,
                        help="rows recorded per decision type per game. The phase brick needs more than the four "
                             "card menus: the critic measured the deployed phase critic on 18 000 games at a "
                             "deeper cap, while a cap of 8 gives ~6.7 PICK_PHASE rows per game (critic 01/12, B-2)")
    parser.add_argument("--explore", default="",
                        help="generator exploration, e.g. BUILD_CARD:0.1 (a deterministic teacher makes the "
                             "imitation fixed point by construction; the critic 01/12, B-7)")
    parser.add_argument("--bundle", default="",
                        help="the player whose flags write the corpus. Empty = the champion; for lap 2+ pass the previous "
                             "lap's bundle, or the loop never leaves the champion (docs/DESIGN.md section 3)")
    parser.add_argument("--keep-raw", action="store_true",
                        help="keep the raw chunks after the pack (deleted by default: the pack is the dataset)")
    args = parser.parse_args()
    if args.games * max(1, args.arms) > 200:
        from plan_gate import require_launch_gate
        require_launch_gate(" ".join(sys.argv))

    for index in range(args.arms):
        out = os.path.join(args.data_root, f"{args.tag}{index}")
        pack = os.path.join(args.pack_root, f"{args.tag}{index}")
        if os.path.exists(os.path.join(pack, "manifest.json")):
            print(f"[PLAN] {index}: already packed, skip", flush=True)
            continue
        print(f"[PLAN] {index}: {args.games} games, plan nudges {args.nudge_rate} -> {out}", flush=True)
        command = [sys.executable, os.path.join(HERE, "gen_corpus.py"),
                   "--out", out, "--games", str(args.games), "--games-per-chunk", "500",
                   "--matchups", "AGENT:AGENT:1", "--threads", str(args.threads),
                   "--max-rows-per-game-type", str(args.rows_per_type)]
        if args.bundle:
            command += ["--bundle", args.bundle]
        if args.explore:
            command += ["--explore", args.explore]
        if args.phase_profile:
            # A DISTRIBUTION over legal phases: the form that can express a plan (the critic's section 3.1).
            command += ["--phase-profile", args.phase_profile,
                        "--phase-profile-rate", str(args.phase_profile_rate)]
        elif args.prefer_phase:
            # A PHASE PROFILE corpus (e.g. "1,2,5" - the profile NETWORK's play points at): the generator leans to those
            # phases and the player must LEARN the profile, because nothing about it is in the observation.
            command += ["--prefer-phase", args.prefer_phase, "--prefer-phase-rate", str(args.prefer_phase_rate)]
        else:
            command += ["--plan-nudges", str(args.nudge_rate)]
        result = subprocess.run(command, cwd=ROOT)
        if result.returncode != 0:
            print(f"[PLAN] {index}: generation failed", flush=True)
            return 1
        subprocess.run([sys.executable, os.path.join(HERE, "pack_dataset.py"),
                        "--data", out, "--out", pack, "--candidates"], cwd=ROOT, check=True)
        if not args.keep_raw:
            # the pack IS the dataset (AGENTS.md): the raw chunks are 2-3x the pack and no trainer reads them again
            shutil.rmtree(out, ignore_errors=True)
            print(f"[PLAN] {index}: raw deleted after the pack", flush=True)
    print("[PLAN] all arms done", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
