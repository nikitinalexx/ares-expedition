"""L2's cost gate: the ROUND-spanning line on PICK_PHASE against the champion without it.

The plan's gate (v6.3, review 23): budget 6, depth from the uncapped profile (~16 our decisions per round), and the run must be
affordable - the S1 lesson (L602) is that a lever which cannot finish a game is not a lever.

    py -3 ml/round_line_cost.py --games 6 --threads 8
"""
import argparse
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, "ml")
import current_champion  # noqa: E402
import gen_corpus  # noqa: E402

CHAMPION = os.path.join("D:/ares/bundles", current_champion.read() or "2026-12-09_j117")


def run(tag, extra, games, threads):
    out = f"C:/ares/data/roundcost_{tag}"
    flags = json.load(open(os.path.join(CHAMPION, "RUN.json"), encoding="utf-8-sig"))["flags"]
    command = ["java", "-Xmx10g"]
    for key, value in flags.items():
        command.append(f"-D{key}={value}")
    command += [f"-D{key}={value}" for key, value in extra.items()]
    command += ["-cp", gen_corpus.classpath(), "com.terraforming.ares.selfplay.SelfPlayMain", "--mode", "play",
                "--out", out, "--games", str(games), "--games-per-chunk", str(games), "--threads", str(threads),
                "--max-rows-per-game-type", "1"]
    started = time.time()
    result = subprocess.run(command, cwd=".", capture_output=True, text=True)
    elapsed = time.time() - started
    open(f"C:/ares/tmp/roundcost_{tag}.log", "w", encoding="utf-8").write(result.stdout + "\n" + result.stderr)
    failed = 0
    for line in result.stdout.splitlines():
        if "gamesFailed" in line:
            try:
                blob = json.loads(line[line.index("{"):])
                failed = blob.get("gamesFailed", 0)
            except ValueError:
                pass
    return {"tag": tag, "games": games, "exit": result.returncode, "seconds": round(elapsed, 1),
            "seconds_per_game": round(elapsed / games, 2), "failed": failed}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--games", type=int, default=6)
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--iterations", type=int, default=6)
    parser.add_argument("--depth", type=int, default=16)
    parser.add_argument("--breadth", type=int, default=3)
    args = parser.parse_args()
    if 2 * args.games > 200:
        from plan_gate import require_launch_gate
        require_launch_gate(" ".join(sys.argv))
    off = run("off", {}, args.games, args.threads)
    on = run("on", {"ares.agent.search.tree": "PICK_PHASE", "ares.agent.search.tree.turn": "true",
                    "ares.agent.search.tree.round": "true",
                    "ares.agent.search.tree.depth": str(args.depth),
                    "ares.agent.search.tree.breadth": str(args.breadth),
                    "ares.agent.search.tree.iterations": str(args.iterations),
                    "ares.agent.search.pairs": "false"}, args.games, args.threads)
    payload = {"off": off, "on": on,
               "ratio": round(on["seconds_per_game"] / off["seconds_per_game"], 2) if off["seconds_per_game"] else None}
    print(json.dumps(payload, indent=1))


if __name__ == "__main__":
    main()
