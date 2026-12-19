"""The plan sweep: which plan code, played by OUR player, beats the champion - measured per seat.

The engine's plan code is a four-bit private variable (prefer income cards, prefer non-green builds, press blue actions,
prefer the build phases). It can be fixed at game creation, but `planCode` applies to EVERY computer seat, so a cell
"our code 5 against the champion" would force the champion to play our plan too. `ares.agent.planCode2` exists for
exactly this (GameService, 01/12): the second model set carries its own code.

    py -3 ml/plan_accept.py --candidate-policy DIR --candidate-value DIR1,DIR2,DIR3 \
        --codes 0,1,2,3,4,8,12,15 --games 400 --out C:/ares/tmp/plan_sweep

The screen is a screen: 8 codes x 400 games cannot resolve 2 points, and the best of eight is biased upward. The final
reading is the best code played from BOTH seats at --final-games per direction (METHOD 29: the A/B swap, not a measured
mirror), with the champion always on its own code 0.
"""
import argparse
import io
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bundle_accept  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def _default_champion():
    """The recorded champion under C:/ares/bundles (no stale D: path; audit L903)."""
    name = ""
    try:
        import current_champion  # noqa: E402
        name = (current_champion.read() or "").strip()
    except Exception:
        pass
    return os.path.join("C:/ares/bundles", name, "models") if name else ""


CHAMPION = _default_champion()


def classpath():
    with open(os.path.join(ROOT, "target", "cp.txt"), encoding="utf-8") as handle:
        extra = handle.read().strip()
    return "target/classes" + os.pathsep + extra


def cell(policy_a, value_a, code_a, policy_b, value_b, code_b, games, concurrency, out, champion=CHAMPION,
         phase_a="", phase_b="", mulligan_a="", mulligan_b=""):
    """One compare. `phase_a`/`phase_b` are the seats' own PHASE critics (METHOD: a plan is a phase policy, so the
    candidate must not be judged by the champion's phase critic - owner, 01/12)."""
    if games > 200:
        from plan_gate import require_launch_gate
        require_launch_gate(" ".join(sys.argv))
    deployment = bundle_accept.deployment_flags(policy_a, policy_b)
    command = ["java", "-Xmx12g"] + deployment + [
        f"-Dares.agent.models={policy_a}", f"-Dares.agent.valueModel={value_a}",
        f"-Dares.agent.models2={policy_b}", f"-Dares.agent.valueModel2={value_b}",
        f"-Dares.agent.valueModel.phase={phase_a or os.path.join(champion, 'phase')}",
        f"-Dares.agent.valueModel.phase2={phase_b or os.path.join(champion, 'phase')}",
        f"-Dares.agent.valueModel.mulligan={mulligan_a or os.path.join(champion, 'mulligan')}",
        f"-Dares.agent.valueModel.mulligan2={mulligan_b or os.path.join(champion, 'mulligan')}",
        f"-Dares.agent.planCode={code_a}", f"-Dares.agent.planCode2={code_b}",
        "-cp", classpath(), "com.terraforming.ares.selfplay.SelfPlayMain",
        "--mode", "compare", "--a", "AGENT", "--b", "AGENT_V2",
        "--games", str(games), "--concurrency", str(concurrency), "--out", out,
    ]
    if os.path.exists(out):
        os.remove(out)  # a crashed re-run must not report the previous number (critic 01/12, section 5 item 2)
    # A number without its command is a memory (METHOD 20). The sidecar also records WHOSE critics judged it,
    # which is the question a bundle cell must be able to answer afterwards (critic 01/12, B-9).
    io_h = open(out + ".command.txt", "w", encoding="utf-8")
    io_h.write(" ".join(command) + "\n")
    io_h.close()
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    for line in result.stdout.splitlines():
        if "RESULT" in line or "CRASH" in line:
            print("  " + line[:200], flush=True)
    if result.returncode != 0:
        raise SystemExit(f"the cell exited {result.returncode}: {result.stderr[-400:]}")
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
    parser.add_argument("--concurrency", type=int, default=14)
    parser.add_argument("--champion", default=CHAMPION)
    parser.add_argument("--candidate-phase", default="",
                        help="the candidate's OWN phase critic. Without it every cell judges the plan with "
                             "the champion's phase critic - the incoherence the per-seat phase2 property exists "
                             "to remove (critic 01/12, B-11)")
    parser.add_argument("--candidate-mulligan", default="",
                        help="the candidate's own mulligan critic (valueModel.mulligan2)")
    parser.add_argument("--out", default="C:/ares/tmp/plan_sweep")
    args = parser.parse_args()

    if args.games > 200 or args.final_games > 200:
        from plan_gate import require_launch_gate
        require_launch_gate(" ".join(sys.argv))
    if not args.champion:
        raise SystemExit("no --champion and no recorded current champion under C:/ares/bundles")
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
                    args.games, args.concurrency, path, args.champion,
                    phase_a=args.candidate_phase, phase_b=os.path.join(args.champion, 'phase'),
                    mulligan_a=args.candidate_mulligan, mulligan_b='')
        screen[code] = {"score": blob["aScore"], "low": blob["aScoreCi95Low"], "high": blob["aScoreCi95High"],
                        "games": blob["games"]}
        print(f"  code {code}: {blob['aScore'] * 100:.1f}% [{blob['aScoreCi95Low'] * 100:.1f}, "
              f"{blob['aScoreCi95High'] * 100:.1f}]", flush=True)
    best = max(screen, key=lambda code: screen[code]["score"])
    print(f"[PLAN] screen best: code {best} at {screen[best]['score'] * 100:.1f}% - a screen of "
          f"{len(screen)} codes cannot resolve 2 points, so this is only the candidate for the final cell", flush=True)

    # METHOD 29: the final reading is the A/B swap, not a measured mirror. The candidate plays the best code from BOTH
    # seats and the champion always plays its own code 0, so the seat effect cancels in the average.
    forward = cell(args.candidate_policy, args.candidate_value, best, champion_policy, champion_values, 0,
                   args.final_games, args.concurrency, os.path.join(args.out, "duel_forward.json"), args.champion,
                   phase_a=args.candidate_phase, phase_b=os.path.join(args.champion, 'phase'),
                   mulligan_a=args.candidate_mulligan, mulligan_b='')
    backward = cell(champion_policy, champion_values, 0, args.candidate_policy, args.candidate_value, best,
                    args.final_games, args.concurrency, os.path.join(args.out, "duel_backward.json"), args.champion,
                    phase_a=os.path.join(args.champion, 'phase'), phase_b=args.candidate_phase,
                    mulligan_a='', mulligan_b=args.candidate_mulligan)
    reading = bundle_accept.swapped(forward, backward)
    verdict = reading["verdict"]
    low, high = reading["ci"]
    report = {"champion": args.champion, "candidate_policy": args.candidate_policy,
              "candidate_value": args.candidate_value, "screen": screen, "best_code": best,
              "forward": forward, "backward": backward, **reading}
    json.dump(report, open(os.path.join(args.out, "plan_acceptance.json"), "w", encoding="utf-8"), indent=1)
    print(f"\nbest code {best}: as A {reading['as_a'] * 100:.1f}%, as B {reading['as_b'] * 100:.1f}% -> swapped "
          f"{reading['score'] * 100:.1f}% [{low * 100:.1f}, {high * 100:.1f}] over {2 * args.final_games} games "
          f"-> {verdict}")


if __name__ == "__main__":
    main()
