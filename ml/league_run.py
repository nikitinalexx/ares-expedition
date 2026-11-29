"""Run the league cells (docs/LEAGUE.md, v0 = the value axis) and fit Bradley-Terry.

Why Python and not the .ps1: the runner needs ~20 -D properties per game and PowerShell mangled the array; a subprocess
list is exact.

Members are value-model directories. The compare runner seats AGENT with `valueModel` and AGENT_V2 with `valueModel2`, so
each cell is a fair mirror of two value models under the same policy/phase/mulligan (the full bundle roster needs per-seat
model loading, which does not exist yet - see the ledger, L336/L354).

    py -3 ml/league_run.py --out C:/ares/tmp/league_v0 --games 400 --concurrency 10
"""
import argparse
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREV = "D:/ares/bundles/2026-11-27_five_it1/models"
MEMBERS = {
    "champion": "D:/ares/bundles/2026-11-27_five_it1/models/value_1",
    "gate_off": "C:/ares/runs/value/gate_off_s1",
    "gate_on": "C:/ares/runs/value/gate_on_s1",
    "hand_u1": "C:/ares/runs/value/hand_u1",
    "hand_m1": "C:/ares/runs/value/hand_m1",
}
PAIRS = [("champion", "gate_off"), ("champion", "gate_on"), ("champion", "hand_u1"),
         ("gate_off", "gate_on"), ("hand_u1", "hand_m1"), ("gate_off", "hand_u1")]

PROPERTIES = [
    "-Dares.agent.search=oneply", "-Dares.agent.search.symmetric=true", "-Dares.agent.search.pairs=true",
    "-Dares.agent.search.phasePlayout=true", "-Dares.agent.search.playout=MULLIGAN",
    "-Dares.agent.search.junkGate=MULLIGAN", "-Dares.agent.search.junkMargin=50",
    "-Dares.agent.search.determinize=true", "-Dares.agent.search.determinizeSamples=1",
    "-Dares.agent.search.types=BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,"
    "DISCARD_CARDS,SELL_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,MULLIGAN",
]


def classpath():
    with open(os.path.join(ROOT, "target", "cp.txt"), encoding="utf-8") as f:
        extra = f.read().strip()
    return "target/classes" + os.pathsep + extra


def run_cell(a, b, out, games, concurrency):
    path = os.path.join(out, f"{a}-vs-{b}.json")
    if os.path.exists(path):
        print(f"[LEAGUE] skip (done) {a} vs {b}")
        return path
    command = ["java", "-Xmx12g"] + PROPERTIES + [
        f"-Dares.agent.models={PREV}/policy",
        f"-Dares.agent.valueModel={MEMBERS[a]}",
        f"-Dares.agent.valueModel2={MEMBERS[b]}",
        f"-Dares.agent.valueModel.phase={PREV}/phase",
        f"-Dares.agent.valueModel.mulligan={PREV}/mulligan",
        "-cp", classpath(), "com.terraforming.ares.selfplay.SelfPlayMain",
        "--mode", "compare", "--a", "AGENT", "--b", "AGENT_V2",
        "--games", str(games), "--concurrency", str(concurrency), "--out", path,
    ]
    print(f"[LEAGUE] {a} vs {b}, {games} games", flush=True)
    started = time.time()
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    for line in result.stdout.splitlines():
        if "RESULT" in line or "CRASH" in line:
            print("  " + line[:260])
    for line in result.stderr.splitlines():
        if "Exception" in line or "Error" in line:
            print("  stderr: " + line[:200])
    print(f"[LEAGUE] done in {time.time() - started:.0f} s", flush=True)
    return path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="C:/ares/tmp/league_v0")
    parser.add_argument("--games", type=int, default=400)
    parser.add_argument("--concurrency", type=int, default=10)
    parser.add_argument("--pairs", default="")
    args = parser.parse_args()

    os.makedirs(args.out, exist_ok=True)
    pairs = PAIRS
    if args.pairs:
        pairs = [(p.split(":")[0], p.split(":")[1]) for p in args.pairs.split(",")]
    for a, b in pairs:
        run_cell(a, b, args.out, args.games, args.concurrency)
    subprocess.run([sys.executable, os.path.join(ROOT, "ml", "league.py"), "--dir", args.out], cwd=ROOT)


if __name__ == "__main__":
    main()
