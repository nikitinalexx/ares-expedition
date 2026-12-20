"""The build-count pre-screen (review 16's D.1): sweep `stopMargins=BUILD_CARD:N` and measure the ECONOMY, not the anchor.

The search re-ranks cards; whether a card is built at all is the policy's stop, and `stopMargins` is the dial that lets the critic
override it. Before a 12 000-game teacher corpus, this measures - on uncapped games, from the same code the teacher would use -
whether the dial moves builds per player and printed points per game at all:

    for N in (0, -400, -800): 600 games, no row cap, count BUILD_CARD rows per player and their printed points

    py -3 ml/build_prescreen.py --games 600 --threads 8
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402
import gen_corpus  # noqa: E402

ROOT = os.path.dirname(HERE)
CHAMPION = "D:/ares/bundles/2026-12-08_policyit6"
STOP = 0xFFFF


def flags():
    data = json.load(open(os.path.join(CHAMPION, "RUN.json"), encoding="utf-8-sig"))
    return data["flags"]


def run_arm(n, games, threads, out):
    command = ["java", "-Xmx12g"]
    for key, value in flags().items():
        command.append(f"-D{key}={value}")
    if n is not None:
        command.append(f"-Dares.agent.search.stopMargins=BUILD_CARD:{n}")
    command += ["-cp", gen_corpus.classpath(), "com.terraforming.ares.selfplay.SelfPlayMain",
                "--mode", "play", "--out", out, "--games", str(games), "--games-per-chunk", str(games),
                "--threads", str(threads), "--max-rows-per-game-type", "999"]
    if subprocess.run(command, cwd=ROOT).returncode != 0:
        raise SystemExit(f"arm N={n} failed")


def economy(pack):
    """Builds per game from the uncapped BUILD_CARD rows (the row cap is off in this screen, so the count is real)."""
    manifest = ares_data.open_pack(pack)
    block = ares_data.open_packed_type(pack, "BUILD_CARD", manifest)
    chosen = [int(value) for value in block["chosen"]]
    ids = block["ids"]
    picked = [int(ids[index][choice]) for index, choice in enumerate(chosen)]
    builds = sum(1 for card in picked if card != STOP)
    games = len(set(int(value) for value in block["game"]))
    rows = len(chosen)
    return {"games": games, "build_rows": rows, "builds": builds,
            "builds_per_game": round(builds / games, 2) if games else None}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--games", type=int, default=600)
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--arms", default="0,-400,-800")
    parser.add_argument("--out", default="C:/ares/tmp/build_prescreen.json")
    args = parser.parse_args()
    if args.games > 200:
        from plan_gate import require_launch_gate
        require_launch_gate(" ".join(sys.argv))
    results = {}
    for arm in [int(part) for part in args.arms.split(",")]:
        data_dir = f"C:/ares/data/buildscreen_{arm}"
        pack = f"C:/ares/pack/buildscreen_{arm}"
        if not os.path.exists(os.path.join(pack, "manifest.json")):
            # ALWAYS start from an empty directory: a stale chunk from an earlier run makes the writer's rename fail with
            # NoSuchFileException (two writers on one chunk name), which is how this screen died once (08/12).
            if os.path.isdir(data_dir):
                import shutil
                shutil.rmtree(data_dir, ignore_errors=True)
            run_arm(arm, args.games, args.threads, data_dir)
            subprocess.run([sys.executable, "ml/pack_dataset.py", "--data", data_dir, "--out", pack,
                            "--candidates"], cwd=ROOT, check=True, capture_output=True)
        results[arm] = economy(pack)
        print("[SCREEN] stopMargins BUILD_CARD:%d -> %s" % (arm, results[arm]))
    json.dump(results, open(args.out, "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
