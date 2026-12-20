"""Plug 2: the stop-baseline fix changed the meaning of `junkMargin`, so measure what it did to the mulligan.

`bestOfStop` was in V units against candidates in `round(V*1000)`; correcting it moves the stop baseline by `1000*V(stop)`, which the
critic measured at **-67 milli on MULLIGAN** - so the junk gate (which fires when `bestCardScore - bestOfStop > junkMargin`) became
LOOSER by 67 milli = 1.3 junk-margins on the only menu the champion gates. To restore the behaviour the champion was measured with,
`junkMargin` must be 50 + 67 = 117. This runs two short corpora (200 games each) and counts the mulligan removals per game, which is
the quantity the gate decides.

    py -3 ml/junk_margin_check.py --games 200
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
    return json.load(open(os.path.join(CHAMPION, "RUN.json"), encoding="utf-8-sig"))["flags"]


def run_arm(margin, games, out):
    command = ["java", "-Xmx12g"]
    for key, value in flags().items():
        command.append(f"-D{key}={value}")
    command.append(f"-Dares.agent.search.junkMargin={margin}")
    command += ["-cp", gen_corpus.classpath(), "com.terraforming.ares.selfplay.SelfPlayMain", "--mode", "play",
                "--out", out, "--games", str(games), "--games-per-chunk", str(games), "--threads", "8",
                "--max-rows-per-game-type", "99"]
    if subprocess.run(command, cwd=ROOT).returncode != 0:
        raise SystemExit(f"arm junkMargin={margin} failed")


def removals(pack):
    manifest = ares_data.open_pack(pack)
    block = ares_data.open_packed_type(pack, "MULLIGAN", manifest)
    chosen = [int(value) for value in block["chosen"]]
    ids = block["ids"]
    picked = [int(ids[index][choice]) for index, choice in enumerate(chosen)]
    games = len(set(int(value) for value in block["game"]))
    removed = sum(1 for card in picked if card != STOP)
    return {"games": games, "mulligan_rows": len(chosen), "removed": removed,
            "removed_per_game": round(removed / games, 2) if games else None}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--games", type=int, default=200)
    parser.add_argument("--out", default="C:/ares/tmp/junk_margin_check.json")
    args = parser.parse_args()
    if args.games > 200:
        from plan_gate import require_launch_gate
        require_launch_gate(" ".join(sys.argv))
    results = {}
    for margin in (50, 117):
        data = f"C:/ares/data/junkmargin_{margin}"
        pack = f"C:/ares/pack/junkmargin_{margin}"
        if not os.path.exists(os.path.join(pack, "manifest.json")):
            import shutil
            if os.path.isdir(data):
                shutil.rmtree(data, ignore_errors=True)
            run_arm(margin, args.games, data)
            subprocess.run([sys.executable, "ml/pack_dataset.py", "--data", data, "--out", pack, "--candidates"],
                           cwd=ROOT, check=True, capture_output=True)
        results[margin] = removals(pack)
        print("[JUNK] junkMargin=%d -> %s" % (margin, results[margin]))
    json.dump(results, open(args.out, "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
