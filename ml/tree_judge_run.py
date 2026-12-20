"""S1's judge pre-screen, parametrised by decision type: does the LINE pick a candidate the end-of-game judge prefers?

The original hard-coded BUILD_CARD (and `tree.turn=true`, `iterations=4`), which is the menu the record priced at 12.8x. The
PICK_PHASE line is a different object - the menu itself, 23.4 picks per seat per game, no round boundary - and costs 1.56x
(measured 12/12: 9.7 -> 15.1 s/game at budget 12). This script keeps the BUILD_CARD defaults byte-for-byte and lets the
caller ask the same question about another menu.

    py -3 ml/tree_judge_run.py --type PICK_PHASE --no-turn --budget 12 --games 60
    py -3 ml/tree_judge_run.py                      # the historical BUILD_CARD shape
"""
import argparse
import json
import os
import subprocess
import sys

sys.path.insert(0, "ml")
import gen_corpus  # noqa: E402

import current_champion  # noqa: E402

CHAMPION = os.path.join("D:/ares/bundles", current_champion.read() or "2026-12-09_j117")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--games", type=int, default=60)
    parser.add_argument("--threads", type=int, default=10)
    parser.add_argument("--type", default="BUILD_CARD", help="the menu the line and the judge audit")
    parser.add_argument("--turn", dest="turn", action="store_true", default=True,
                        help="the round-spanning line (the historical BUILD_CARD shape)")
    parser.add_argument("--no-turn", dest="turn", action="store_false")
    parser.add_argument("--budget", type=int, default=0, help="the per-decision line's budget; 0 keeps the type's default")
    parser.add_argument("--iterations", type=int, default=4, help="tree.turn iterations (only with --turn)")
    parser.add_argument("--judge-max", type=int, default=60, help="audited decisions")
    parser.add_argument("--worlds", type=int, default=4)
    args = parser.parse_args()
    if args.games > 200:
        from plan_gate import require_launch_gate
        require_launch_gate(" ".join(sys.argv))

    data = json.load(open(os.path.join(CHAMPION, "RUN.json"), encoding="utf-8-sig"))
    command = ["java", "-Xmx12g"]
    for key, value in data["flags"].items():
        command.append(f"-D{key}={value}")
    if args.type == "BUILD_CARD":
        # the historical shape: the line returns before the pairs block, so pairs must be off (the guard refuses both)
        command.append("-Dares.agent.search.pairs=false")
    command += [f"-Dares.agent.search.tree={args.type}",
                f"-Dares.agent.search.tree.turn={'true' if args.turn else 'false'}",
                "-Dares.agent.search.tree.depth=2",
                "-Dares.agent.search.tree.breadth=3"]
    if args.budget:
        command.append(f"-Dares.agent.search.tree.budget={args.budget}")
    if args.turn:
        command.append(f"-Dares.agent.search.tree.iterations={args.iterations}")
    command += ["-Dares.agent.search.judgeAudit=true",
                f"-Dares.agent.search.judgeTypes={args.type}",
                f"-Dares.agent.search.judgeWorlds={args.worlds}",
                f"-Dares.agent.search.judgeMax={args.judge_max}"]
    command += ["-cp", gen_corpus.classpath(), "com.terraforming.ares.selfplay.SelfPlayMain", "--mode", "play",
                "--out", "C:/ares/data/treejudge", "--games", str(args.games), "--games-per-chunk", str(args.games),
                "--threads", str(args.threads), "--seed", "95", "--max-rows-per-game-type", "1"]
    log = "C:/ares/tmp/tree_judge.log"
    with open(log, "w", encoding="utf-8") as handle:
        result = subprocess.run(command, cwd=".", stdout=handle, stderr=subprocess.STDOUT, text=True)
    judges = sum(1 for line in open(log, encoding="utf-8", errors="replace") if line.startswith("[JUDGE]"))
    picks = sum(1 for line in open(log, encoding="utf-8", errors="replace") if line.startswith("[TREE-PICK]"))
    print("exit", result.returncode, "judge lines", judges, "tree picks", picks)
    if result.returncode != 0 or judges == 0 or picks == 0:
        tail = open(log, encoding="utf-8", errors="replace").read().strip().splitlines()[-6:]
        raise SystemExit("the pre-screen produced no usable log: " + " | ".join(tail))
    subprocess.run([sys.executable, "ml/tree_judge.py", "--log", log, "--worlds", str(args.worlds),
                    "--out", "C:/ares/tmp/tree_judge.json"], check=True)


if __name__ == "__main__":
    main()
