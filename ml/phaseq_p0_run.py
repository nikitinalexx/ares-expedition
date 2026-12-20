"""P0's judged dump (plan v2, signed 13/12): 500 self-play games of the served bundle with the PICK_PHASE judge
audit, one JSON line per audited decision.

Why this shape: the licence is the LEARNER's game-disjoint gain over the playout's pick, so the dump must carry the
full per-world terminal-margin matrix, the observation, the candidate features, all three picks (playout, policy,
argmax v), the top-two gap and the game key. `judgeSample` spreads the audits across games and rounds instead of
filling `judgeMax` with the first games' early rounds.

    py -3 ml/phaseq_p0_run.py --games 500 --threads 8
    py -3 ml/phaseq_p0.py           # the ceiling (P0-A) and the learner (P0-B)
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, "ml")
import gen_corpus  # noqa: E402

BUNDLE = "C:/ares/bundles/2026-12-12_ach1282"
OUT_DIR = "C:/ares/data/phaseq_p0"
DUMP = "C:/ares/tmp/phaseq_p0.jsonl"
LOG = "C:/ares/tmp/phaseq_p0.log"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--games", type=int, default=500)
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--worlds", type=int, default=4)
    parser.add_argument("--sample", type=float, default=0.02)
    parser.add_argument("--judge-max", type=int, default=500)
    parser.add_argument("--seed", type=int, default=95)
    parser.add_argument("--bundle", default=BUNDLE)
    parser.add_argument("--rounds", type=int, default=1, help="N1: the audit-only 2-round playout diagnostic")
    parser.add_argument("--dump", default=DUMP)
    parser.add_argument("--log", default=LOG)
    parser.add_argument("--out", default=OUT_DIR)
    args = parser.parse_args()
    if args.games > 200:
        from plan_gate import require_launch_gate
        require_launch_gate(" ".join(sys.argv))

    run = json.load(open(os.path.join(args.bundle, "RUN.json"), encoding="utf-8-sig"))
    flags = run.get("flags") or {}
    if flags.get("ares.agent.search.phasePlayout") != "true":
        raise SystemExit("the served bundle does not set phasePlayout=true: the playout's pick would be the "
                         "phase-start v, the exact wrong baseline the plan exists to remove")
    command = ["java", "-Xmx10g"]
    for key, value in flags.items():
        command.append(f"-D{key}={value}")
    command += [
        "-Dares.agent.search.judgeAudit=true",
        "-Dares.agent.search.judgeTypes=PICK_PHASE",
        f"-Dares.agent.search.judgeWorlds={args.worlds}",
        f"-Dares.agent.search.judgeMax={args.judge_max}",
        f"-Dares.agent.search.judgeSample={args.sample}",
        f"-Dares.agent.search.judgeDump={args.dump}",
        f"-Dares.agent.search.playoutRounds={args.rounds}",
        "-cp", gen_corpus.classpath(), "com.terraforming.ares.selfplay.SelfPlayMain",
        "--mode", "play", "--out", args.out, "--games", str(args.games),
        "--games-per-chunk", str(args.games), "--threads", str(args.threads),
        "--seed", str(args.seed), "--max-rows-per-game-type", "1",
    ]
    if os.path.isdir(args.out):
        shutil.rmtree(args.out, ignore_errors=True)
    if os.path.exists(args.dump):
        os.remove(args.dump)
    print("[P0] " + " ".join(command[-16:]), flush=True)
    with open(args.log, "w", encoding="utf-8") as handle:
        result = subprocess.run(command, cwd=".", stdout=handle, stderr=subprocess.STDOUT, text=True)
    rows = sum(1 for _ in open(args.dump, encoding="utf-8", errors="replace")) if os.path.exists(args.dump) else 0
    print("exit", result.returncode, "dump rows", rows)
    if result.returncode != 0 or rows == 0:
        tail = open(args.log, encoding="utf-8", errors="replace").read().strip().splitlines()[-8:]
        raise SystemExit("the P0 run produced no dump: " + " | ".join(tail))
    # the corpus output is an experiment, not a brick: delete it after the dump exists
    shutil.rmtree(args.out, ignore_errors=True)


if __name__ == "__main__":
    main()
