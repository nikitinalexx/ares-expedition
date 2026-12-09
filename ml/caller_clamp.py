"""The caller clamp: the crude best response that decides whether a phase candidate keeps its level.

Iteration 1 of the league curriculum (L628) won the held-out self by +6.6 and GAVE BACK -3.4 against this opponent - the
SECOND seat clamped to prefer phase 3 (`-Dares.agent.preferPhase2=3`, the per-seat phase priority list). Review 29 asked
for a best-response guard; this is its crude version, declared crude and used only as a floor.

The ruler is fixed: the opponent seat is always the CHAMPION's own bundle, and the two cells differ only in who sits in the
candidate seat. Same opponent, same seed, same flags - so the difference is the player, not the cell.

    py -3 ml/caller_clamp.py --candidate D:/ares/bundles/2026-12-10_curr2phase --games 1500 --seed 202
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import current_champion  # noqa: E402
import league_run  # noqa: E402

CALLER_FLAG = "ares.agent.preferPhase2=3"


def cell(seat_a_name, seat_a_bundle, seat_b_bundle, out, games, threads, seed):
    design = {
        "question": "does the phase critic keep its level against a clamped caller (crude best response)?",
        "kind": "vs_opponent",
        "candidate": seat_a_name,
        "opponent": os.path.basename(seat_b_bundle.rstrip("\\/")),
        "opponent_behaviour": "second seat clamped to phase 3 (crude best response, Review 29)",
        "rule": "exploitability guard: the candidate must not fall below the champion in the same cell",
    }
    league_run.BUNDLE_MEMBERS["cand"] = os.path.join(seat_a_bundle, "models")
    league_run.BUNDLE_MEMBERS["opp"] = os.path.join(seat_b_bundle, "models")
    # swap=True: both directions, exactly as `league_eval`'s caller cell, so a candidate's reading and the champion's reading
    # in this tool are the same quantity (a single direction would compare two different protocols).
    league_run.run_cell("bundle", "cand", "opp", out, games, threads, swap=True, force=True,
                        extra=[CALLER_FLAG], design=design, seed=seed)
    forward = json.load(open(os.path.join(out, "cand-vs-opp.json"), encoding="utf-8"))
    reverse = json.load(open(os.path.join(out, "opp-vs-cand.json"), encoding="utf-8"))
    import bundle_accept
    return bundle_accept.swapped(forward, reverse)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", required=True, help="bundle directory of the candidate")
    parser.add_argument("--games", type=int, default=1500)
    parser.add_argument("--threads", type=int, default=14)
    parser.add_argument("--seed", type=int, default=202)
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    champion = os.path.join("D:/ares/bundles", current_champion.read())
    out = args.out or os.path.join("C:/ares/tmp/caller_clamp", os.path.basename(args.candidate.rstrip("\\/")))
    os.makedirs(out, exist_ok=True)

    candidate = cell(os.path.basename(args.candidate.rstrip("\\/")), args.candidate, champion,
                     os.path.join(out, "cand"), args.games, args.threads, args.seed)
    baseline = cell(os.path.basename(champion), champion, champion,
                    os.path.join(out, "champ"), args.games, args.threads, args.seed)
    print("CALLER CLAMP, %d games per direction, seed %d (opponent seat = the champion clamped to phase 3)"
          % (args.games, args.seed))
    print("  candidate %s: %.2f%% [%.2f, %.2f]"
          % (os.path.basename(args.candidate.rstrip("\\/")), 100 * candidate["score"],
             100 * candidate["ci"][0], 100 * candidate["ci"][1]))
    print("  champion  %s: %.2f%% [%.2f, %.2f]"
          % (os.path.basename(champion), 100 * baseline["score"],
             100 * baseline["ci"][0], 100 * baseline["ci"][1]))
    print("  difference: %+.2f points" % (100 * (candidate["score"] - baseline["score"])))
    print("  verdict rule: the min over the held-out set decides, and a candidate must not give back what it gains")
    print("  elsewhere - a negative difference here is the L628 failure mode even with a positive it3 cell.")


if __name__ == "__main__":
    main()
