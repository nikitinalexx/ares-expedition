"""P1's denominator and threshold run: the sale menu's gap distribution at `junkMargins=SELL_CARDS_LAST_ROUND:0`.

Review 23's first command. The gate's threshold is an OUTPUT: the gap `bestCardScore - bestOfStop` on the sale menu, printed
per type. 200 games, the champion's flags, the extra gate on the sale menu, the per-type counters on.

    py -3 ml/junk_sale_gaps.py --games 200 --threads 8
"""
import argparse
import json
import os
import sys

sys.path.insert(0, "ml")
import current_champion  # noqa: E402
import gen_corpus  # noqa: E402

CHAMPION = os.path.join("D:/ares/bundles", current_champion.read() or "2026-12-09_j117")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--games", type=int, default=200)
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--margin", default="0", help="the sale menu's threshold for this run (0 = the raw distribution)")
    parser.add_argument("--out", default="C:/ares/tmp/junk_sale_gaps.log")
    args = parser.parse_args()
    flags = json.load(open(os.path.join(CHAMPION, "RUN.json"), encoding="utf-8-sig"))["flags"]
    command = ["java", "-Xmx10g"]
    for key, value in flags.items():
        command.append(f"-D{key}={value}")
    command += [
        "-Dares.agent.search.junkGateExtra=SELL_CARDS_LAST_ROUND",
        f"-Dares.agent.search.junkMargins=SELL_CARDS_LAST_ROUND:{args.margin}",
        "-Dares.agent.search.debugJunk=true",
        "-cp", gen_corpus.classpath(), "com.terraforming.ares.selfplay.SelfPlayMain", "--mode", "play",
        "--out", "C:/ares/data/junksale", "--games", str(args.games), "--games-per-chunk", str(args.games),
        "--threads", str(args.threads), "--max-rows-per-game-type", "1",
    ]
    import subprocess
    result = subprocess.run(command, cwd=".", capture_output=True, text=True)
    text = result.stdout + "\n" + result.stderr
    open(args.out, "w", encoding="utf-8").write(text)
    lines = [line for line in text.splitlines() if line.startswith("[JUNK")]
    print("exit", result.returncode, "games", args.games)
    for line in lines:
        print(line[:240])


if __name__ == "__main__":
    main()
