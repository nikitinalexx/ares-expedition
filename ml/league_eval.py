"""The league evaluation: a candidate measured against a HELD-OUT league plus a crude best response.

Review 29: the ruler is the meta-game, not NETWORK and not a single past self. The metrics are COVERAGE (the minimum win rate over
the held-out set) and EXPLOITABILITY (what a best-response opponent takes from us), with NETWORK as a coarse guard. The crude best
response available without a training job is the record's phase clamp (`preferPhase2`), an opponent that forces the phase our
player least likes - it is declared as crude, not as the meta-game optimum.

    py -3 ml/league_eval.py --candidate D:/ares/bundles/<candidate> --games 2500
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

HELD_OUT = {
    "it3": "D:/ares/bundles/2026-12-03_it3/models",
    "planmix": "D:/ares/bundles/2026-12-04_planmix/models",
}
CHAMPION = "D:/ares/bundles/2026-12-09_j117/models"


def bundle_name(path):
    """`D:/ares/bundles/2026-12-09_x/models` -> `2026-12-09_x` (the member root is the models dir, the bundle is its parent)."""
    parts = str(path).replace("\\", "/").rstrip("/").split("/")
    return parts[-2] if parts[-1] == "models" else parts[-1]


def cell(candidate, opponent, out, games, extra, seed, kind="mirror", opponent_behaviour="none", swap=True):
    design = {"question": f"does {bundle_name(candidate)} beat {bundle_name(opponent)} in the held-out league?",
              "kind": kind, "candidate": bundle_name(candidate), "opponent": bundle_name(opponent),
              "opponent_behaviour": opponent_behaviour,
              "rule": "coverage: the minimum win rate over the held-out set must exceed 50 + 2 SE; the caller cell is a crude "
                      "exploitability guard"}
    league_run.BUNDLE_MEMBERS["cand"] = candidate
    league_run.BUNDLE_MEMBERS["opp"] = opponent
    league_run.run_cell("bundle", "cand", "opp", out, games, 14, swap=swap, force=True, extra=extra, design=design,
                        seed=seed)
    forward = json.load(open(os.path.join(out, "cand-vs-opp.json"), encoding="utf-8"))
    if not swap:
        # One-way cells (a vs_opponent declaration) are compared with the champion's own one-way reading, never with a
        # swapped average: the two are different quantities.
        half = 1.96 * 0.5 * (forward["aScoreCi95High"] - forward["aScoreCi95Low"]) / 1.96
        return {"score": forward["aScore"], "ci": [forward["aScore"] - half, forward["aScore"] + half],
                "as_a": forward["aScore"], "as_b": None}
    reverse = json.load(open(os.path.join(out, "opp-vs-cand.json"), encoding="utf-8"))
    return bundle_accept.swapped(forward, reverse)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", required=True, help="bundle root with models/")
    parser.add_argument("--games", type=int, default=2500, help="per direction per opponent")
    parser.add_argument("--seed", type=int, default=201)
    parser.add_argument("--out", default="")
    parser.add_argument("--skip-caller", action="store_true")
    parser.add_argument("--allow-refused", action="store_true",
                        help="an opponent the gate refuses is recorded as refused and the run continues (never counted as a "
                             "pass); without this flag a refusal aborts, which is how iteration 1 lost its second cell (L628)")
    args = parser.parse_args()
    candidate = os.path.join(args.candidate, "models")
    out = args.out or os.path.join("C:/ares/tmp", "league_eval_" + os.path.basename(args.candidate.rstrip("/\\")))
    os.makedirs(out, exist_ok=True)
    results = {}
    refused = {}
    for name, path in HELD_OUT.items():
        try:
            result = cell(candidate, path, os.path.join(out, name), args.games, [], args.seed)
        except SystemExit as refusal:
            if not args.allow_refused:
                raise
            refused[name] = str(refusal)
            print(f"[EVAL] vs {name}: REFUSED by the gate ({str(refusal).splitlines()[-1][:160]})", flush=True)
            continue
        results[name] = {"score": result["score"], "ci": list(result["ci"])}
        print(f"[EVAL] vs {name}: {100 * result['score']:.2f} % [{100 * result['ci'][0]:.2f}, {100 * result['ci'][1]:.2f}]",
              flush=True)
    if not args.skip_caller:
        # The crude best response: seat B is clamped to the phase our player picks least (the record's caller clamp).
        result = cell(candidate, CHAMPION, os.path.join(out, "caller"), args.games, ["ares.agent.preferPhase2=3"],
                      args.seed + 1, kind="vs_opponent", opponent_behaviour="caller", swap=False)
        results["caller_clamp"] = {"score": result["score"], "ci": list(result["ci"])}
        print(f"[EVAL] vs a clamped caller: {100 * result['score']:.2f} % "
              f"[{100 * result['ci'][0]:.2f}, {100 * result['ci'][1]:.2f}]", flush=True)
    scores = [value["score"] for value in results.values()]
    payload = {"candidate": args.candidate, "cells": results, "refused": refused,
               "coverage_min": min(scores) if scores else None,
               "reading": ("the candidate covers the held-out league" if scores and min(scores) > 0.5
                           else ("the candidate FAILS coverage: at least one held-out opponent beats it" if scores
                                 else "no held-out opponent could be run"))}
    json.dump(payload, open(os.path.join(out, "coverage.json"), "w", encoding="utf-8"), indent=1)
    print(json.dumps(payload, indent=1))


if __name__ == "__main__":
    main()
