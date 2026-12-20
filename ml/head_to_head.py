"""Play the current champion against a PAST self, recording both seats, then read the phase mix and the score per seat.

The owner's question (02/12): in games between the champion and a past champion, WHICH phases does each pick, and who
wins how many. `--mode compare` records nothing, so this plays `--mode play` with the two model sets as the two seats:
seat A = `--new`, seat B = `--old` (each with its own value/phase/mulligan critics), and the corpus is then readable by
`ml/seat_phases.py`, `ml/card_shape.py --pack ... --seats-old 3` and `ml/card_diversity_win.py`.

    py -3 ml/head_to_head.py --games 200 --out C:/ares/data/h2h
    py -3 ml/head_to_head.py --games 1000 --out C:/ares/data/h2h1k \
        --new D:/ares/bundles/2026-12-02_it1 --old D:/ares/bundles/2026-11-27_five_it1
    py -3 ml/pack_dataset.py --data C:/ares/data/h2h1k --out C:/ares/pack/h2h1k --candidates
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DEFAULT_NEW = "D:/ares/bundles/2026-12-02_diverse"
DEFAULT_OLD = "D:/ares/bundles/2026-11-27_five_it1"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--games", type=int, default=200)
    parser.add_argument("--out", default="C:/ares/data/h2h")
    parser.add_argument("--new", default=DEFAULT_NEW, help="bundle root of seat A (the current champion)")
    parser.add_argument("--old", default=DEFAULT_OLD, help="bundle root of seat B (a past self)")
    parser.add_argument("--threads", type=int, default=8)
    args = parser.parse_args()
    if args.games > 200:
        from plan_gate import require_launch_gate
        require_launch_gate(" ".join(sys.argv))

    new, old = args.new, args.old
    for bundle in (new, old):
        if not os.path.exists(os.path.join(bundle, "RUN.json")):
            raise SystemExit(f"{bundle} has no RUN.json - a seat needs its flags")
    flags = json.load(open(os.path.join(new, "RUN.json"), encoding="utf-8-sig"))["flags"]
    with open(os.path.join(ROOT, "target", "cp.txt"), encoding="utf-8") as handle:
        classpath = "target/classes" + os.pathsep + handle.read().strip()
    command = ["java", "-Xmx12g"]
    for key, value in flags.items():
        command.append(f"-D{key}={value}")
    command += [
        # seat B = the past self, its own critics
        f"-Dares.agent.models2={os.path.join(old, 'models', 'policy')}",
        f"-Dares.agent.valueModel2={os.path.join(old, 'models', 'value_1')},"
        f"{os.path.join(old, 'models', 'value_2')},{os.path.join(old, 'models', 'value_3')}",
        f"-Dares.agent.valueModel.phase2={os.path.join(old, 'models', 'phase')}",
        f"-Dares.agent.valueModel.mulligan2={os.path.join(old, 'models', 'mulligan')}",
        "-cp", classpath, "com.terraforming.ares.selfplay.SelfPlayMain",
        "--mode", "play", "--out", args.out, "--games", str(args.games), "--games-per-chunk", "100",
        "--matchups", "AGENT:AGENT_V2:1", "--threads", str(args.threads), "--max-rows-per-game-type", "0",
    ]
    print(f"[H2H] {os.path.basename(new)} (seat A) vs {os.path.basename(old)} (seat B), {args.games} games", flush=True)
    result = subprocess.run(command, cwd=ROOT, text=True, encoding="utf-8", errors="replace")
    return 0 if result.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
