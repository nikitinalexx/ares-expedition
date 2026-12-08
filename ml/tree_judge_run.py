"""S1's judge pre-screen: does the line pick a candidate the end-of-game judge prefers, on the states where it diverges?

This is review 19's falsifier, run before any cell: `judgeAudit` plays every candidate of an audited BUILD_CARD menu to the end
in K paired worlds and prints each world's margin; the line prints its own pick on the same menu. 20 audited decisions x ~7
candidates x 4 worlds is cheap (about a quarter of an hour) and it answers the only question a 5 000-game mirror cannot.
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, "ml")
import gen_corpus  # noqa: E402

import current_champion  # noqa: E402

CHAMPION = os.path.join("D:/ares/bundles", current_champion.read() or "2026-12-09_j117")


def main():
    games = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    threads = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    data = json.load(open(os.path.join(CHAMPION, "RUN.json"), encoding="utf-8-sig"))
    command = ["java", "-Xmx12g"]   # two 12g JVMs on a 32 GiB box OOM (08/12): a lone JVM
    for key, value in data["flags"].items():
        command.append(f"-D{key}={value}")
    command += ["-Dares.agent.search.pairs=false",          # the line returns before the pairs block (the guard refuses both)
                "-Dares.agent.search.tree=BUILD_CARD",
                "-Dares.agent.search.tree.turn=true",
                "-Dares.agent.search.tree.depth=2",
                "-Dares.agent.search.tree.breadth=3",
                "-Dares.agent.search.tree.iterations=4",    # 12 iterations measured 12.8x the champion per game (L592)
                "-Dares.agent.search.judgeAudit=true",
                "-Dares.agent.search.judgeTypes=BUILD_CARD",
                "-Dares.agent.search.judgeWorlds=4",
                "-Dares.agent.search.judgeMax=60"]
    command += ["-cp", gen_corpus.classpath(), "com.terraforming.ares.selfplay.SelfPlayMain", "--mode", "play",
                "--out", "C:/ares/data/treejudge", "--games", str(games), "--games-per-chunk", str(games),
                "--threads", str(threads), "--seed", "95", "--max-rows-per-game-type", "1"]
    log = "C:/ares/tmp/tree_judge.log"
    with open(log, "w", encoding="utf-8") as handle:
        result = subprocess.run(command, cwd=".", stdout=handle, stderr=subprocess.STDOUT, text=True)
    judges = sum(1 for line in open(log, encoding="utf-8", errors="replace") if line.startswith("[JUDGE]"))
    picks = sum(1 for line in open(log, encoding="utf-8", errors="replace") if line.startswith("[TREE-PICK]"))
    print("exit", result.returncode, "judge lines", judges, "tree picks", picks)
    if result.returncode != 0 or judges == 0 or picks == 0:
        tail = open(log, encoding="utf-8", errors="replace").read().strip().splitlines()[-6:]
        raise SystemExit("the pre-screen produced no usable log: " + " | ".join(tail))
    subprocess.run([sys.executable, "ml/tree_judge.py", "--log", log, "--worlds", "4",
                    "--out", "C:/ares/tmp/tree_judge.json"], check=True)


if __name__ == "__main__":
    main()
