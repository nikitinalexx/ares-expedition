"""The plan sweep: which plan code, played by OUR player, beats the champion - measured per seat.

The engine's plan code is a four-bit private variable (prefer income cards, prefer non-green builds, press blue actions,
prefer the build phases). It can be fixed at game creation, but `planCode` applies to EVERY computer seat, so a cell
"our code 5 against the champion" would force the champion to play our plan too. `ares.agent.planCode2` exists for
exactly this (GameService, 01/12): the second model set carries its own code.

    py -3 ml/plan_accept.py --candidate-policy DIR --candidate-value DIR1,DIR2,DIR3 \
        --codes 0,1,2,3,4,8,12,15 --games 400 --out C:/ares/tmp/plan_sweep

The screen is a screen: 8 codes x 400 games cannot resolve 2 points, and the best of eight is biased upward. The final
reading is the best code at --final-games with the pair's OWN mirror (both seats at that code), corrected - the same rule
as every other acceptance in this project.
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CHAMPION = "D:/ares/bundles/2026-11-27_five_it1/models"

FLAGS = [
    "-Dares.agent.search=oneply", "-Dares.agent.search.symmetric=true", "-Dares.agent.search.pairs=true",
    "-Dares.agent.search.phasePlayout=true", "-Dares.agent.search.playout=MULLIGAN",
    "-Dares.agent.search.junkGate=MULLIGAN", "-Dares.agent.search.junkMargin=50",
    "-Dares.agent.search.determinize=true", "-Dares.agent.search.determinizeSamples=1",
    "-Dares.agent.search.types=BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,"
    "DISCARD_CARDS,SELL_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,MULLIGAN",
]


def classpath():
    with open(os.path.join(ROOT, "target", "cp.txt"), encoding="utf-8") as handle:
        extra = handle.read().strip()
    return "target/classes" + os.pathsep + extra


def cell(policy_a, value_a, code_a, policy_b, value_b, code_b, games, concurrency, out, champion=CHAMPION):
    command = ["java", "-Xmx12g"] + FLAGS + [
        f"-Dares.agent.models={policy_a}", f"-Dares.agent.valueModel={value_a}",
        f"-Dares.agent.models2={policy_b}", f"-Dares.agent.valueModel2={value_b}",
        f"-Dares.agent.valueModel.phase={os.path.join(champion, 'phase')}",
        f"-Dares.agent.valueModel.mulligan={os.path.join(champion, 'mulligan')}",
        f"-Dares.agent.planCode={code_a}", f"-Dares.agent.planCode2={code_b}",
        "-cp", classpath(), "com.terraforming.ares.selfplay.SelfPlayMain",
        "--mode", "compare", "--a", "AGENT", "--b", "AGENT_V2",
        "--games", str(games), "--concurrency", str(concurrency), "--out", out,
    ]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    for line in result.stdout.splitlines():
        if "RESULT" in line or "CRASH" in line:
            print("  " + line[:200], flush=True)
    if not os.path.exists(out):
        raise SystemExit(f"the cell produced no result: {result.stderr[-400:]}")
    return json.load(open(out, encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate-policy", required=True)
    parser.add_argument("--candidate-value", required=True)
    parser.add_argument("--codes", default="0,1,2,3,4,5,8,12,15")
    parser.add_argument("--games", type=int, default=400, help="per code in the screen")
    parser.add_argument("--final-games", type=int, default=1500, help="the best code, the duel")
    parser.add_argument("--mirror-games", type=int, default=400)
    parser.add_argument("--concurrency", type=int, default=14)
    parser.add_argument("--champion", default=CHAMPION)
    parser.add_argument("--out", default="C:/ares/tmp/plan_sweep")
    args = parser.parse_args()

    for name, path in (("candidate policy", args.candidate_policy), ("candidate value", args.candidate_value.split(",")[0])):
        if not os.path.isdir(path):
            raise SystemExit(f"{name} {path} is not a directory")
    os.makedirs(args.out, exist_ok=True)
    champion_policy = os.path.join(args.champion, "policy")
    champion_values = ",".join(os.path.join(args.champion, f"value_{index}") for index in (1, 2, 3))

    screen = {}
    for code in [int(part) for part in args.codes.split(",") if part.strip()]:
        path = os.path.join(args.out, f"screen_code{code}.json")
        print(f"[PLAN] screen: our code {code} against the champion's code 0, {args.games} games", flush=True)
        blob = cell(args.candidate_policy, args.candidate_value, code, champion_policy, champion_values, 0,
                    args.games, args.concurrency, path, args.champion)
        screen[code] = {"score": blob["aScore"], "low": blob["aScoreCi95Low"], "high": blob["aScoreCi95High"],
                        "games": blob["games"]}
        print(f"  code {code}: {blob['aScore'] * 100:.1f}% [{blob['aScoreCi95Low'] * 100:.1f}, "
              f"{blob['aScoreCi95High'] * 100:.1f}]", flush=True)
    best = max(screen, key=lambda code: screen[code]["score"])
    print(f"[PLAN] screen best: code {best} at {screen[best]['score'] * 100:.1f}% - a screen of "
          f"{len(screen)} codes cannot resolve 2 points, so this is only the candidate for the final cell", flush=True)

    mirror = cell(args.candidate_policy, args.candidate_value, best, args.candidate_policy, args.candidate_value, best,
                  args.mirror_games, args.concurrency, os.path.join(args.out, "mirror.json"), args.champion)
    duel = cell(args.candidate_policy, args.candidate_value, best, champion_policy, champion_values, 0,
                args.final_games, args.concurrency, os.path.join(args.out, "duel.json"), args.champion)
    bias = mirror["aScore"] - 0.5
    corrected, low, high = duel["aScore"] - bias, duel["aScoreCi95Low"] - bias, duel["aScoreCi95High"] - bias
    verdict = "ACCEPT" if low > 0.5 else "REJECT (or more games)"
    report = {"champion": args.champion, "candidate_policy": args.candidate_policy,
              "candidate_value": args.candidate_value, "screen": screen, "best_code": best,
              "mirror": mirror, "duel": duel, "bias": bias, "corrected": corrected,
              "correctedCi": [low, high], "verdict": verdict}
    json.dump(report, open(os.path.join(args.out, "plan_acceptance.json"), "w", encoding="utf-8"), indent=1)
    print(f"\nbest code {best}: mirror {mirror['aScore'] * 100:.1f}% -> seat bias {bias * 100:+.1f}; "
          f"duel {duel['aScore'] * 100:.1f}% over {duel['games']} games; corrected {corrected * 100:.1f}% "
          f"[{low * 100:.1f}, {high * 100:.1f}] -> {verdict}")


if __name__ == "__main__":
    main()
