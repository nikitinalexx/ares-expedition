"""Play the new champion against the old one, recording both seats, then read the phase mix and the score per seat.

The owner's question (02/12): in games between the new bundle and the old champion, WHICH phases does each pick, and who
wins how many. `--mode compare` records nothing, so this plays `--mode play` with the two model sets as the two seats:
seat A = the diverse bundle, seat B = the old champion, each with its own value/phase/mulligan critics.

    py -3 ml/head_to_head.py --games 200 --out C:/ares/data/h2h
    py -3 ml/seat_phases.py --pack C:/ares/pack/h2h
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
NEW = "D:/ares/bundles/2026-12-02_diverse"
OLD = "D:/ares/bundles/2026-11-27_five_it1"


def main():
    games = int(sys.argv[sys.argv.index("--games") + 1]) if "--games" in sys.argv else 200
    out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else "C:/ares/data/h2h"
    flags = json.load(open(os.path.join(NEW, "RUN.json"), encoding="utf-8-sig"))["flags"]
    with open(os.path.join(ROOT, "target", "cp.txt"), encoding="utf-8") as handle:
        classpath = "target/classes" + os.pathsep + handle.read().strip()
    command = ["java", "-Xmx12g"]
    for key, value in flags.items():
        command.append(f"-D{key}={value}")
    command += [
        # seat B = the old champion, its own critics
        f"-Dares.agent.models2={os.path.join(OLD, 'models', 'policy')}",
        f"-Dares.agent.valueModel2={os.path.join(OLD, 'models', 'value_1')},"
        f"{os.path.join(OLD, 'models', 'value_2')},{os.path.join(OLD, 'models', 'value_3')}",
        f"-Dares.agent.valueModel.phase2={os.path.join(OLD, 'models', 'phase')}",
        f"-Dares.agent.valueModel.mulligan2={os.path.join(OLD, 'models', 'mulligan')}",
        "-cp", classpath, "com.terraforming.ares.selfplay.SelfPlayMain",
        "--mode", "play", "--out", out, "--games", str(games), "--games-per-chunk", "100",
        "--matchups", "AGENT:AGENT_V2:1", "--threads", "8", "--max-rows-per-game-type", "0",
    ]
    print("[H2H] " + " ".join(command[-14:]), flush=True)
    result = subprocess.run(command, cwd=ROOT, text=True, encoding="utf-8", errors="replace")
    return 0 if result.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
