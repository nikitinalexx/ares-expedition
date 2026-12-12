"""S1's measurement: the repaired line tree on BUILD_CARD, against NETWORK, compared with the champion's anchor.

Why not a mirror cell: `run_cell` inserts `extra` as a JVM-wide `-D`, so a global search flag reaches BOTH seats; with the same
bundle on both sides that is a symmetric mirror that must read 50 % (L588, which voided the blue-playout probe). Against a fixed
opponent the flag shapes only our seat, which is the treatment we mean to test.

    py -3 ml/tree_line_cell.py --games 4000 --seed 93

The comparison is the post-fix anchor of the same champion (8 000 games, seeds 91/92): the line pays only if it is above that
level by more than the combined interval.
"""
import argparse
import json
import subprocess
import sys

ANCHOR = {"score": None, "games": 0, "samples": ["C:/ares/tmp/net_postfix_s1.json", "C:/ares/tmp/net_postfix_s2.json"]}
LINE_FLAGS = [
    "ares.agent.search.pairs=false",          # the line returns before the pairs block: the guard refuses both at once
    "ares.agent.search.tree=BUILD_CARD",
    "ares.agent.search.tree.turn=true",
    "ares.agent.search.tree.depth=2",
    "ares.agent.search.tree.breadth=3",
    "ares.agent.search.tree.iterations=12",
]


def anchor():
    total = wins = 0
    for path in ANCHOR["samples"]:
        try:
            data = json.load(open(path, encoding="utf-8"))
        except FileNotFoundError:
            continue
        total += data["games"]
        wins += data["aScore"] * data["games"]
    if not total:
        return None
    return {"score": wins / total, "games": total}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--games", type=int, default=4000)
    parser.add_argument("--concurrency", type=int, default=12)
    parser.add_argument("--seed", type=int, default=93)
    parser.add_argument("--out", default="C:/ares/tmp/tree_line_vs_network.json")
    args = parser.parse_args()
    command = [sys.executable, "ml/bundle_vs_network.py", "--bundle", "D:/ares/bundles/2026-12-08_policyit6",
               "--games", str(args.games), "--concurrency", str(args.concurrency), "--seed", str(args.seed),
               "--out", args.out]
    for flag in LINE_FLAGS:
        command += ["--set", flag]
    print(" ".join(command), flush=True)
    if subprocess.run(command, check=False).returncode != 0:
        raise SystemExit("the line cell failed (non-zero exit): a cell runner must fail loudly")
    line = json.load(open(args.out, encoding="utf-8"))
    base = anchor()
    payload = {"line": {"score": line["aScore"], "ci": [line["aScoreCi95Low"], line["aScoreCi95High"]],
                        "games": line["games"]},
               "anchor": base,
               "delta_points": round(100 * (line["aScore"] - base["score"]), 2) if base else None}
    print(json.dumps(payload, indent=1))


if __name__ == "__main__":
    main()
