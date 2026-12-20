"""S1 cost gate: does the repaired line tree stay inside a usable budget?

The record's tree was 30x slower than the flat PUCT when it ran (20/11) because the depth cap never fired and each line was a
full game. The repair makes the line answer, so the cost must be re-measured: 60 games with `tree.turn` on against 60 with it
off, the champion's own flags otherwise.
"""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, "ml")
import gen_corpus  # noqa: E402

import current_champion  # noqa: E402

# The pointer, not a hardcoded bundle (review 20): a cost gate that measures an old player is the class of error the record
# keeps paying for.
CHAMPION = os.path.join("D:/ares/bundles", current_champion.read() or "2026-12-09_j117")


def flags():
    return json.load(open(os.path.join(CHAMPION, "RUN.json"), encoding="utf-8-sig"))["flags"]


def run(tag, extra, games):
    out = f"C:/ares/data/treecost_{tag}"
    command = ["java", "-Xmx10g"]
    for key, value in flags().items():
        command.append(f"-D{key}={value}")
    command += [f"-D{key}={value}" for key, value in extra.items()]
    command += ["-cp", gen_corpus.classpath(), "com.terraforming.ares.selfplay.SelfPlayMain", "--mode", "play",
                "--out", out, "--games", str(games), "--games-per-chunk", str(games), "--threads", "6",
                "--max-rows-per-game-type", "1"]
    started = time.time()
    result = subprocess.run(command, cwd=".", capture_output=True, text=True)
    elapsed = time.time() - started
    lines = [line for line in result.stdout.splitlines() if "[SEARCH]" in line or "TREE-LINE" in line
             or "SELFPLAY" in line or "TREE" in line]
    log = f"C:/ares/tmp/treecost_{tag}.log"
    open(log, "w", encoding="utf-8").write(result.stdout + "\n" + result.stderr)
    return {"tag": tag, "games": games, "exit": result.returncode, "seconds": round(elapsed, 1),
            "seconds_per_game": round(elapsed / games, 2),
            "lines": [line[:400] for line in lines if "SELFPLAY] done" in line or "TREE-LINE" in line
                      or "SEARCH] " in line][-6:]}


def main():
    games = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    if 2 * games > 200:
        from plan_gate import require_launch_gate
        require_launch_gate(" ".join(sys.argv))
    # `pairs` and the tree are mutually exclusive on BUILD_CARD (the guard refuses the combination: the tree returns before
    # the pairs block). Both arms therefore drop pairs, so the cost delta is the line's own.
    off = run("off", {"ares.agent.search.pairs": "false"}, games)
    on = run("on", {"ares.agent.search.pairs": "false",
                    "ares.agent.search.tree": "BUILD_CARD", "ares.agent.search.tree.turn": "true",
                    "ares.agent.search.tree.depth": "2", "ares.agent.search.tree.breadth": "3",
                    "ares.agent.search.tree.iterations": "12"}, games)
    print(json.dumps({"off": off, "on": on}, indent=1))


if __name__ == "__main__":
    main()
