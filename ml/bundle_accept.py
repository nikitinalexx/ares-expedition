"""Acceptance for a candidate BUNDLE (policy + value): the A/B SWAP, not a borrowed bias.

Two lessons are baked in here.

1. A borrowed seat bias flipped three verdicts on 30/11, so the bias must come from the exact pair being compared.
2. Subtracting a *measured* bias has a cost that a 500-game mirror hides: the correction inherits the mirror's own
   uncertainty. On 01/12 the first CE fine-tune read "49.7 % raw, mirror -3.1, corrected 52.8 % [50.6, 55.0] -> ACCEPT" -
   but the mirror's standard error is 2.2 points on 500 games, and propagating it gives [47.9, 57.7], i.e. no evidence.
   A verdict that hinges on a noisy correction is not a verdict.

So the candidate now plays BOTH seats: forward (candidate as A, incumbent as B) and backward (incumbent as A, candidate
as B). The seat effect cancels in the average without being estimated, and the interval is half as wide as the mirror
method's for the same games.

    py -3 ml/bundle_accept.py --candidate DIR --incumbent DIR --value DIR1,DIR2,DIR3 --games 2500
"""
import argparse
import json
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

MODEL_KEYS = ("ares.agent.models", "ares.agent.models2", "ares.agent.valueModel", "ares.agent.valueModel2",
              "ares.agent.valueModel.phase", "ares.agent.valueModel.phase2",
              "ares.agent.valueModel.mulligan", "ares.agent.valueModel.mulligan2")


def nearest_run_json(path):
    """The nearest bundle RUN.json above a model directory (or the file itself if it is a recipe)."""
    current = os.path.abspath(path)
    if os.path.isfile(current):
        current = os.path.dirname(current)
    for _ in range(4):
        recipe = os.path.join(current, "RUN.json")
        if os.path.isfile(recipe):
            return recipe
        parent = os.path.dirname(current)
        if parent == current:
            break
        current = parent
    return ""


def deployment_flags(policy_a, policy_b):
    """Search config inherited from the bundles' RUN.json, never a hardcoded module default (audit L903)."""
    recipe_a, recipe_b = nearest_run_json(policy_a), nearest_run_json(policy_b)
    if not recipe_a or not recipe_b:
        raise SystemExit("[ACCEPT] cannot find RUN.json for candidate/incumbent; refusing to run hardcoded search "
                         "flags (pass real bundle model paths)")
    with open(recipe_a, encoding="utf-8-sig") as handle:
        flags_a = json.load(handle).get("flags") or {}
    with open(recipe_b, encoding="utf-8-sig") as handle:
        flags_b = json.load(handle).get("flags") or {}
    filtered_a = {k: v for k, v in flags_a.items() if k not in MODEL_KEYS}
    filtered_b = {k: v for k, v in flags_b.items() if k not in MODEL_KEYS}
    if filtered_a != filtered_b:
        differing = sorted(k for k in set(filtered_a) | set(filtered_b) if filtered_a.get(k) != filtered_b.get(k))
        raise SystemExit("[ACCEPT] candidate and incumbent disagree about search config %s; align RUN.json first"
                         % ", ".join(differing))
    return ["-D%s=%s" % (key, value) for key, value in sorted(filtered_a.items())]


def default_critic(policy_dir, flag_key, leaf):
    """A missing --phase/--mulligan resolves from the bundle, not from a stale D: path."""
    recipe = nearest_run_json(policy_dir)
    if recipe:
        with open(recipe, encoding="utf-8-sig") as handle:
            recorded = (json.load(handle).get("flags") or {}).get(flag_key, "")
        if recorded and os.path.isdir(recorded):
            return recorded
    guess = os.path.join(os.path.dirname(os.path.abspath(policy_dir)), leaf)
    if os.path.isdir(guess):
        return guess
    raise SystemExit("[ACCEPT] cannot resolve --%s for %s; pass it explicitly (no stale D: default)" % (leaf, policy_dir))


def classpath():
    with open(os.path.join(ROOT, "target", "cp.txt"), encoding="utf-8") as handle:
        extra = handle.read().strip()
    return "target/classes" + os.pathsep + extra


def standard_error(blob):
    """Half-width / 1.96 from the cell's own interval: the only variance estimate we have without re-deriving it."""
    return (blob["aScoreCi95High"] - blob["aScoreCi95Low"]) / (2 * 1.96)


def swapped(forward, backward):
    """The candidate's score averaged over both seats; the seat effect cancels instead of being estimated.

    `backward` is the cell with the INCUMBENT in seat A, so the candidate's score there is 1 - aScore.
    """
    as_a = float(forward["aScore"])
    as_b = 1.0 - float(backward["aScore"])
    score = (as_a + as_b) / 2
    error = math.hypot(standard_error(forward), standard_error(backward)) / 2
    low, high = score - 1.96 * error, score + 1.96 * error
    return {"score": score, "ci": [low, high], "se": error, "as_a": as_a, "as_b": as_b,
            "verdict": "ACCEPT" if low > 0.5 else "REJECT (or more games)"}


def pooled(pairs):
    """Pool SEVERAL swapped cells (each a `(forward, backward)` pair) into one verdict over all their games.

    Why a separate function and not `(first + second) / 2` (04/12): a first version of the pooled plan-world read averaged
    the two cells' scores but counted only the FORWARD wins, so its game count was half its win+loss+draw count and it
    printed 26 % - a silent arithmetic error that would have closed a real +1.2 as a null. The check is the point of this
    function: the counts must add up to the games, and a cell with failed games is refused.

    Equal games per direction makes this exactly `swapped` on the pooled counts; unlike averaging the two `swapped` scores
    it also weights unequal samples by their games.
    """
    games = wins = losses = draws = 0
    as_a, as_b = [], []
    for forward, backward in pairs:
        for cell_blob in (forward, backward):
            if cell_blob["failedGames"]:
                raise SystemExit(f"a pooled cell had {cell_blob['failedGames']} failed games - not a measurement")
        games += forward["games"] + backward["games"]
        # The candidate is seat A in `forward` and seat B in `backward`.
        wins += forward["aWins"] + backward["bWins"]
        losses += forward["bWins"] + backward["aWins"]
        draws += forward["draws"] + backward["draws"]
        as_a.append(float(forward["aScore"]))
        as_b.append(1.0 - float(backward["aScore"]))
    if wins + losses + draws != games:
        raise SystemExit(f"pooled counts do not add up: {wins} won + {losses} lost + {draws} drawn != {games} games "
                         f"- the pool is counting the wrong seats (04/12: forward-only wins printed 26 %)")
    score = (wins + 0.5 * draws) / games
    error = 1.96 * math.sqrt(score * (1 - score) / games)
    low, high = score - error, score + error
    return {"score": score, "ci": [low, high], "verdict": "ACCEPT" if low > 0.5 else "REJECT (or more games)",
            "as_a": sum(as_a) / len(as_a), "as_b": sum(as_b) / len(as_b), "cells": [pair[0]["aScore"] for pair in pairs],
            "games": games, "wins": wins, "losses": losses, "draws": draws}


def cell(policy_a, policy_b, value, out, games, concurrency, phase, mulligan, deployment=None):
    if games > 200:
        from plan_gate import require_launch_gate
        require_launch_gate(" ".join(sys.argv))
    if not deployment:
        raise SystemExit("[ACCEPT] cell needs deployment flags read from the bundles' RUN.json (audit L903)")
    command = ["java", "-Xmx12g"] + list(deployment) + [
        f"-Dares.agent.models={policy_a}", f"-Dares.agent.valueModel={value}",
        f"-Dares.agent.models2={policy_b}", f"-Dares.agent.valueModel2={value}",
        f"-Dares.agent.valueModel.phase={phase}", f"-Dares.agent.valueModel.mulligan={mulligan}",
        "-cp", classpath(), "com.terraforming.ares.selfplay.SelfPlayMain",
        "--mode", "compare", "--a", "AGENT", "--b", "AGENT_V2",
        "--games", str(games), "--concurrency", str(concurrency), "--out", out,
    ]
    print(f"[BUNDLE] {os.path.basename(policy_a)} (A) vs {os.path.basename(policy_b)} (B), {games} games", flush=True)
    if os.path.exists(out):
        # A crashed re-run must not report the PREVIOUS run's number (critic 01/12, section 5 item 2).
        os.remove(out)
    # A number without its command is a memory (METHOD 20).
    with open(out + ".command.txt", "w", encoding="utf-8") as sidecar:
        sidecar.write(" ".join(command) + "\n")
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    for line in result.stdout.splitlines():
        if "RESULT" in line or "CRASH" in line:
            print("  " + line[:220], flush=True)
    if result.returncode != 0:
        raise SystemExit(f"the cell exited {result.returncode}: {result.stderr[-500:]}")
    if not os.path.exists(out):
        raise SystemExit(f"the cell produced no result: {result.stderr[-500:]}")
    return json.load(open(out, encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", required=True, help="candidate policy dir")
    parser.add_argument("--incumbent", required=True, help="incumbent policy dir")
    parser.add_argument("--value", required=True, help="the value used by BOTH seats (comma-separated trio allowed)")
    parser.add_argument("--games", type=int, default=2500, help="per direction; the swap averages the two")
    parser.add_argument("--mirror-games", type=int, default=0,
                        help="optional diagnostic: candidate against itself, to report the seat bias. Not used in the "
                             "verdict - that is what the swap is for")
    parser.add_argument("--concurrency", type=int, default=14)
    parser.add_argument("--out", default="C:/ares/tmp/bundle_accept")
    parser.add_argument("--phase", default="", help="phase critic; default from the candidate bundle's RUN.json/models")
    parser.add_argument("--mulligan", default="", help="mulligan critic; default from the candidate bundle's RUN.json/models")
    args = parser.parse_args()

    if args.games > 200 or args.mirror_games > 200:
        from plan_gate import require_launch_gate
        require_launch_gate(" ".join(sys.argv))

    # Phase and mulligan are GLOBAL properties in the JVM (one -D each), so this runner CANNOT give each seat its own: it
    # plays one phase critic and one mulligan critic for both seats, and one VALUE trio for both (`--value ... used by BOTH
    # seats`). A cell that needs each side's own critics must use `ml/league_run.py --axis bundle`, which assigns the value
    # trio per seat and refuses a pair whose phase/mulligan weights differ (L454).
    print("[ACCEPT] note: ONE value/model set for both seats here; use league_run --axis bundle for per-side critics",
          flush=True)
    for name, path in (("candidate", args.candidate), ("incumbent", args.incumbent)):
        if not os.path.isdir(path):
            raise SystemExit(f"{name} {path} is not a directory: an acceptance run with a missing bundle measures "
                             f"nothing (the JVM dies inside NeuralPolicy.loadInto and the cell returns no result)")
    deployment = deployment_flags(args.candidate, args.incumbent)
    phase = args.phase or default_critic(args.candidate, "ares.agent.valueModel.phase", "phase")
    mulligan = args.mulligan or default_critic(args.candidate, "ares.agent.valueModel.mulligan", "mulligan")
    for name, path in (("phase", phase), ("mulligan", mulligan)):
        if not os.path.isdir(path):
            raise SystemExit(f"--{name} {path} is not a directory")
    os.makedirs(args.out, exist_ok=True)

    forward = cell(args.candidate, args.incumbent, args.value, os.path.join(args.out, "forward.json"),
                   args.games, args.concurrency, phase, mulligan, deployment=deployment)
    backward = cell(args.incumbent, args.candidate, args.value, os.path.join(args.out, "backward.json"),
                    args.games, args.concurrency, phase, mulligan, deployment=deployment)
    reading = swapped(forward, backward)
    mirror = None
    if args.mirror_games:
        mirror = cell(args.candidate, args.candidate, args.value, os.path.join(args.out, "mirror.json"),
                      args.mirror_games, args.concurrency, phase, mulligan, deployment=deployment)
        print(f"mirror (diagnostic): candidate {mirror['aScore'] * 100:.1f}% -> seat bias "
              f"{(mirror['aScore'] - 0.5) * 100:+.1f}", flush=True)

    low, high = reading["ci"]
    print(f"\ncandidate as A: {reading['as_a'] * 100:.1f}% | as B: {reading['as_b'] * 100:.1f}%")
    print(f"swapped: {reading['score'] * 100:.1f}% [{low * 100:.1f}, {high * 100:.1f}] over "
          f"{2 * args.games} games -> {reading['verdict']}")
    json.dump({"candidate": args.candidate, "incumbent": args.incumbent, "value": args.value,
               "forward": forward, "backward": backward, "mirror": mirror, **reading},
              open(os.path.join(args.out, "acceptance.json"), "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
