"""The second half of L370's acceptance: the league mirror of a candidate against the served champion.

An anchor against NETWORK says the candidate is stronger than the fixed benchmark; the mirror says it is stronger than the player
it replaces (the ruler is the league, DESIGN 2). Both are required before a pointer moves.

    py -3 ml/policy_it7_mirror.py --candidate 2026-12-09_policyit7 --games 2500
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bundle_accept  # noqa: E402
import current_champion  # noqa: E402
import league_run  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", required=True, help="bundle name under D:/ares/bundles")
    parser.add_argument("--games", type=int, default=2500, help="per direction")
    parser.add_argument("--concurrency", type=int, default=14)
    parser.add_argument("--seed", type=int, default=121)
    parser.add_argument("--out", default="")
    args = parser.parse_args()
    champion = current_champion.read()
    out = args.out or os.path.join("C:/ares/tmp", "mirror_" + os.path.basename(args.candidate))
    os.makedirs(out, exist_ok=True)
    design = {
        "question": f"is {args.candidate} stronger than the served champion {champion} in the league mirror?",
        "kind": "mirror",
        "candidate": os.path.basename(args.candidate),
        "opponent": champion,
        "opponent_behaviour": "none",
        "rule": "L370: the mirror mean must be above 50 for the candidate to be frozen; a swap cancels the seat effect",
    }
    league_run.BUNDLE_MEMBERS["cand"] = os.path.join("D:/ares/bundles", args.candidate, "models")
    league_run.BUNDLE_MEMBERS["champ"] = os.path.join("D:/ares/bundles", champion, "models")
    league_run.run_cell("bundle", "cand", "champ", out, args.games, args.concurrency, swap=True, force=True,
                        design=design, seed=args.seed)
    forward = json.load(open(os.path.join(out, "cand-vs-champ.json"), encoding="utf-8"))
    reverse = json.load(open(os.path.join(out, "champ-vs-cand.json"), encoding="utf-8"))
    result = bundle_accept.swapped(forward, reverse)
    payload = {"candidate": args.candidate, "champion": champion, "as_a": result["as_a"], "as_b": result["as_b"],
               "score": result["score"], "ci": list(result["ci"]), "verdict": result["verdict"],
               "games_per_direction": args.games, "seed": args.seed}
    json.dump(payload, open(os.path.join(out, "verdict.json"), "w", encoding="utf-8"), indent=1)
    print(json.dumps(payload, indent=1))


if __name__ == "__main__":
    main()
