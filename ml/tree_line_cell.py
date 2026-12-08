"""S1's cell: does the repaired line tree, on BUILD_CARD, beat the champion that has no tree at all?

The champion's flags contain no `ares.agent.search.tree`, so this is a FLAG cell: the same bundle on both seats, the second
arm carrying `tree=BUILD_CARD` + `tree.turn=true`. Swapped, seeded, per-game outcomes. The pre-screen (cost, liveness on 8
menus, divergence 7/8) is recorded in L588; this cell is the guard, not the primary readout.
"""
import json
import os
import sys

sys.path.insert(0, "ml")
import bundle_accept  # noqa: E402
import league_run  # noqa: E402

CHAMPION = "D:/ares/bundles/2026-12-08_policyit6"
OUT = "C:/ares/tmp/treeline_cell"
EXTRA = [
    "ares.agent.search.tree=BUILD_CARD",
    "ares.agent.search.tree.turn=true",
    "ares.agent.search.tree.depth=2",
    "ares.agent.search.tree.breadth=3",
    "ares.agent.search.tree.iterations=12",
]


def main():
    games = int(sys.argv[1]) if len(sys.argv) > 1 else 2500
    threads = int(sys.argv[2]) if len(sys.argv) > 2 else 12
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else 78
    os.makedirs(OUT, exist_ok=True)
    design = {
        "question": "does the repaired line tree (depth 2 over the build menu, V(after) seeds, leaf at the next decision) "
                    "pay at the current champion, which has no tree at all?",
        "kind": "flag",
        "candidate": "2026-12-08_policyit6",
        "opponent": "2026-12-08_policyit6",
        "opponent_behaviour": "none",
        "rule": "the lever revives only above 50 + 2 SE (51.4 at 5 000 games); below that the line is a null at this menu",
    }
    league_run.BUNDLE_MEMBERS["a"] = os.path.join(CHAMPION, "models")
    league_run.BUNDLE_MEMBERS["b"] = os.path.join(CHAMPION, "models")
    league_run.run_cell("bundle", "a", "b", OUT, games, threads, swap=True, force=True,
                        extra=EXTRA, design=design, seed=seed)
    forward = json.load(open(os.path.join(OUT, "a-vs-b.json"), encoding="utf-8"))
    reverse = json.load(open(os.path.join(OUT, "b-vs-a.json"), encoding="utf-8"))
    result = bundle_accept.swapped(forward, reverse)
    payload = {"as_a": result["as_a"], "as_b": result["as_b"], "score": result["score"],
               "ci": list(result["ci"]), "verdict": result["verdict"], "lever": "tree.turn=BUILD_CARD",
               "games_per_direction": games, "seed": seed, "date": "2026-12-08"}
    json.dump(payload, open(os.path.join(OUT, "verdict.json"), "w", encoding="utf-8"), indent=1)
    print("TREE LINE: as A %.3f, as B %.3f -> %.3f [%.3f, %.3f] %s" % (
        result["as_a"], result["as_b"], result["score"], result["ci"][0], result["ci"][1], result["verdict"]))


if __name__ == "__main__":
    main()
