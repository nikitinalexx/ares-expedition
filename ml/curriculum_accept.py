"""Acceptance for a curriculum phase candidate: BOTH held-out cells, with the champion as the ruler in the same cell.

Iteration 1 (L628) taught the shape of the decision: the candidate beat the held-out self by +6.6 and gave back -3.4 against
the caller clamp. One positive cell is therefore never enough, and a bare "min > 50 %" is not either - the caller number has
to be compared with what the CHAMPION scores in the same cell, because that is the style the candidate would give up.

The caller clamp is a `vs_opponent` declaration, so it is run ONE way in both arms (the reverse leg would put the candidate in
the opponent seat, review 11). Same seed, same opponent seat, same flags; only the candidate seat differs.

    py -3 ml/curriculum_accept.py --candidate D:/ares/bundles/2026-12-10_curr2phase --games 1500 --seed 201

Writes `verdict.json` next to the cells and prints the table. The rule is fixed before the run:
  * the held-out self (`it3`) must clear 50 % by more than 2 SE (coverage),
  * the caller clamp must not be worse than the champion's own reading in the same cell by more than 2 SE,
  * and the printed verdict is only "candidate" when BOTH hold; otherwise the row is a null with its numbers.
"""
import argparse
import json
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import caller_clamp  # noqa: E402
import current_champion  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--games", type=int, default=1500)
    parser.add_argument("--seed", type=int, default=201)
    parser.add_argument("--threads", type=int, default=14)
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    candidate = args.candidate.rstrip("\\/")
    out = args.out or os.path.join("C:/ares/tmp/curriculum_accept", os.path.basename(candidate))
    os.makedirs(out, exist_ok=True)
    champion = os.path.join("D:/ares/bundles", current_champion.read())

    league_out = os.path.join(out, "league")
    os.makedirs(league_out, exist_ok=True)
    command = [sys.executable, "ml/league_eval.py", "--candidate", candidate, "--games", str(args.games),
               "--seed", str(args.seed), "--out", league_out, "--allow-refused", "--skip-caller"]
    print("[ACCEPT] " + " ".join(command[1:4]) + " ...", flush=True)
    run = subprocess.run(command, cwd=os.path.dirname(HERE), capture_output=True, text=True)
    if run.returncode != 0:
        raise SystemExit("league_eval failed:\n" + (run.stdout or "")[-2000:] + "\n" + (run.stderr or "")[-2000:])
    coverage = json.load(open(os.path.join(league_out, "coverage.json"), encoding="utf-8"))

    print("[ACCEPT] the caller clamp, both arms, one way ...", flush=True)
    caller_candidate = caller_clamp.cell(os.path.basename(candidate), candidate, champion,
                                        os.path.join(out, "caller_candidate"), args.games, args.threads,
                                        args.seed + 1)
    baseline = caller_clamp.cell(os.path.basename(champion), champion, champion,
                                 os.path.join(out, "caller_champion"), args.games, args.threads, args.seed + 1)

    candidate_caller = float(caller_candidate["aScore"])
    candidate_caller_half = 0.5 * (caller_candidate["aScoreCi95High"] - caller_candidate["aScoreCi95Low"])
    baseline_half = 0.5 * (baseline["aScoreCi95High"] - baseline["aScoreCi95Low"])
    difference = candidate_caller - float(baseline["aScore"])
    difference_half95 = math.sqrt(candidate_caller_half ** 2 + baseline_half ** 2)

    held_out = coverage["cells"].get("it3", {"score": float("nan"), "ci": [float("nan")] * 2})
    held_out_half = 0.5 * (held_out["ci"][1] - held_out["ci"][0])
    held_out_clears = held_out["score"] - held_out_half > 0.5
    caller_holds = difference > -difference_half95

    print("\nACCEPTANCE, %d games per cell, seed %d" % (args.games, args.seed))
    print("  held-out self it3       : %.2f%% [%.2f, %.2f]  (needs the low end above 50)"
          % (100 * held_out["score"], 100 * held_out["ci"][0], 100 * held_out["ci"][1]))
    print("  caller clamp, candidate : %.2f%% [%.2f, %.2f]"
          % (100 * candidate_caller, 100 * (candidate_caller - candidate_caller_half),
             100 * (candidate_caller + candidate_caller_half)))
    print("  caller clamp, champion  : %.2f%% [%.2f, %.2f]"
          % (100 * baseline["aScore"], 100 * baseline["aScoreCi95Low"], 100 * baseline["aScoreCi95High"]))
    print("  difference              : %+.2f points +- %.2f (the candidate must not give this back)"
          % (100 * difference, 100 * difference_half95))
    verdict = "candidate" if (held_out_clears and caller_holds) else "null"
    print("  VERDICT: %s" % verdict.upper())
    if not held_out_clears:
        print("    - the held-out self does not clear 50 by 2 SE: no coverage")
    if not caller_holds:
        print("    - the caller clamp is worse than the champion by more than 2 SE: L628's failure mode")

    payload = {"candidate": candidate, "games": args.games, "seed": args.seed,
               "held_out_it3": held_out, "refused": coverage.get("refused", {}),
               "caller_candidate": candidate_caller, "caller_champion": float(baseline["aScore"]),
               "caller_difference": difference, "verdict": verdict}
    json.dump(payload, open(os.path.join(out, "verdict.json"), "w", encoding="utf-8"), indent=1)
    print("  written: " + os.path.join(out, "verdict.json"))


if __name__ == "__main__":
    main()
