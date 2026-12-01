"""Acceptance for a candidate BUNDLE (policy + value), mirror-corrected.

The value axis has `ml/league_accept.py`; the policy axis needs its own cell because the two seats differ in the POLICY now:
AGENT plays the candidate policy, AGENT_V2 the incumbent one, both with the same value unless the bundles differ there too.

The rule is the same one the value axis uses (and the day's lesson): run the pair's OWN mirror first, subtract its bias, and
accept only if the corrected lower bound is above 50 %. A borrowed bias flipped three verdicts on 30/11.

    py -3 ml/bundle_accept.py --candidate C:/ares/runs/policy/today1 --incumbent D:/ares/bundles/2026-11-27_five_it1/models/policy --games 1500
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def classpath():
    with open(os.path.join(ROOT, "target", "cp.txt"), encoding="utf-8") as f:
        extra = f.read().strip()
    return "target/classes" + os.pathsep + extra


FLAGS = [
    "-Dares.agent.search=oneply", "-Dares.agent.search.symmetric=true", "-Dares.agent.search.pairs=true",
    "-Dares.agent.search.phasePlayout=true", "-Dares.agent.search.playout=MULLIGAN",
    "-Dares.agent.search.junkGate=MULLIGAN", "-Dares.agent.search.junkMargin=50",
    "-Dares.agent.search.determinize=true", "-Dares.agent.search.determinizeSamples=1",
    "-Dares.agent.search.types=BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,"
    "DISCARD_CARDS,SELL_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,MULLIGAN",
]


def cell(policy_a, policy_b, value_a, value_b, out, games, concurrency, phase, mulligan):
    command = ["java", "-Xmx12g"] + FLAGS + [
        f"-Dares.agent.models={policy_a}", f"-Dares.agent.valueModel={value_a}",
        f"-Dares.agent.models2={policy_b}", f"-Dares.agent.valueModel2={value_b}",
        f"-Dares.agent.valueModel.phase={phase}", f"-Dares.agent.valueModel.mulligan={mulligan}",
        "-cp", classpath(), "com.terraforming.ares.selfplay.SelfPlayMain",
        "--mode", "compare", "--a", "AGENT", "--b", "AGENT_V2",
        "--games", str(games), "--concurrency", str(concurrency), "--out", out,
    ]
    print(f"[BUNDLE] {os.path.basename(policy_a)} vs {os.path.basename(policy_b)}, {games} games", flush=True)
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    for line in result.stdout.splitlines():
        if "RESULT" in line or "CRASH" in line:
            print("  " + line[:260])
    if not os.path.exists(out):
        raise SystemExit(f"the cell produced no result: {result.stderr[-500:]}")
    return json.load(open(out, encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", required=True, help="candidate policy dir")
    parser.add_argument("--incumbent", required=True, help="incumbent policy dir")
    parser.add_argument("--value", required=True, help="the value used by BOTH seats (comma-separated trio allowed)")
    parser.add_argument("--games", type=int, default=1500)
    parser.add_argument("--mirror-games", type=int, default=500)
    parser.add_argument("--concurrency", type=int, default=10)
    parser.add_argument("--out", default="C:/ares/tmp/bundle_accept")
    parser.add_argument("--phase", default="D:/ares/bundles/2026-11-27_five_it1/models/phase")
    parser.add_argument("--mulligan", default="D:/ares/bundles/2026-11-27_five_it1/models/mulligan")
    args = parser.parse_args()

    for name, path in (("candidate", args.candidate), ("incumbent", args.incumbent)):
        if not os.path.isdir(path):
            raise SystemExit(f"{name} {path} is not a directory: an acceptance run with a missing bundle measures "
                             f"nothing (the JVM dies inside NeuralPolicy.loadInto and the cell returns no result)")
    os.makedirs(args.out, exist_ok=True)
    print("[BUNDLE] mirror (the candidate against itself) ...", flush=True)
    mirror = cell(args.candidate, args.candidate, args.value, args.value,
                  os.path.join(args.out, "mirror.json"), args.mirror_games, args.concurrency,
                  args.phase, args.mulligan)
    bias = mirror["aScore"] - 0.5
    print("[BUNDLE] duel ...", flush=True)
    duel = cell(args.candidate, args.incumbent, args.value, args.value,
                os.path.join(args.out, "duel.json"), args.games, args.concurrency, args.phase, args.mulligan)
    raw, low, high = duel["aScore"], duel["aScoreCi95Low"], duel["aScoreCi95High"]
    corrected, clow, chigh = raw - bias, low - bias, high - bias
    verdict = "ACCEPT" if clow > 0.5 else "REJECT (or more games)"
    print(f"\nmirror: candidate {mirror['aScore'] * 100:.1f}% -> seat bias {bias * 100:+.1f}")
    print(f"duel:   candidate {raw * 100:.1f}% [{low * 100:.1f}, {high * 100:.1f}] over {duel['games']} games")
    print(f"corrected: {corrected * 100:.1f}% [{clow * 100:.1f}, {chigh * 100:.1f}]")
    print(f"verdict: {verdict}")
    json.dump({"mirror": mirror, "duel": duel, "bias": bias, "corrected": corrected,
               "correctedCi": [clow, chigh], "verdict": verdict},
              open(os.path.join(args.out, "acceptance.json"), "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
