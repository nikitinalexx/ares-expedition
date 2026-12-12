"""The league evaluation: a candidate measured against a HELD-OUT league, with the CHAMPION in the same cell.

Review 29: the ruler is the meta-game, not NETWORK and not a single past self. The metrics are COVERAGE (the minimum win rate
over the held-out set) and EXPLOITABILITY (what a best-response opponent takes from us), with NETWORK as a coarse guard.

Why every cell carries its own champion baseline (10/12, L628 and the critic's ruling): a held-out PAST SELF is by definition
below the candidate's bricks, and the gate refuses an opponent whose phase critic is more than a tolerance below the judged
bundle's - so a two-way mirror against a past self cannot be gated at all (it3's phase reads 0.8815 against this candidate's
0.9086, and the reverse leg is refused). The fair design is the one METHOD 29 prefers: ONE way, the SAME opponent, the SAME
seed, and the champion measured in the identical cell - the opponent's weakness then cancels instead of being estimated.

    py -3 ml/league_eval.py --candidate D:/ares/bundles/<candidate> --games 1500

Writes `coverage.json`: per cell the candidate's score, the champion's score and the difference; the verdict needs the minimum
candidate score above 50 AND every difference not clear of zero on the champion's side.
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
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


def declaration(judged, opponent, kind, behaviour, shape=False, port_of="", declared_brick="value"):
    payload = {"question": f"does {judged} beat {opponent} in the held-out league?",
               "kind": kind, "candidate": judged, "opponent": opponent,
               "opponent_behaviour": behaviour,
               "rule": "coverage: the minimum candidate score over the held-out set must exceed 50, and the candidate must not "
                       "be worse than the champion in the same cell (same opponent, same seed, one way)"}
    if declared_brick:
        # THE ONE RULE, DECLARED (L674): the cell may change exactly one brick; everything else must be the same by CONTENT.
        # `treatment_check` reads the bytes and the recipes before the JVM starts.
        payload["declared_brick"] = declared_brick
    if port_of:
        # this bundle is the named bundle's player PORTED to another layout: its phase/mulligan are that bundle's (compared by
        # content), only the value member is this candidate's (L670/L674)
        payload["port_of"] = port_of
    if shape:
        # The caller DELIBERATELY compares ensembles of different sizes (the member ablation does); cell_design's guard needs it
        # said out loud (METHOD 32).
        payload["member_count_differs"] = True
    return payload


def one_way(seat_a_root, seat_b_root, out, games, extra, seed, behaviour="none", reuse=False, shape=False,
            port_of="", control=False):
    """One direction: `seat_a` is the judged bundle. The opponent is gated as a bundle (its bricks are its own), not by its
    level against the judged one - a past self is expected to be weaker, and the champion baseline is what prices that."""
    forward_path = os.path.join(out, "cand-vs-opp.json")
    if reuse and os.path.exists(forward_path):
        print(f"[EVAL] reusing {out}", flush=True)
    else:
        league_run.BUNDLE_MEMBERS["cand"] = seat_a_root
        league_run.BUNDLE_MEMBERS["opp"] = seat_b_root
        # A `vs_opponent` declaration is required as soon as the opponent seat is CLAMPED (`behaviour` != none): a caller
        # question launched as a mirror is the defect review 11 / L547 caught, and `cell_design` refuses it. The BASELINE cell
        # (the champion against its own clamped self) is the one legitimate self-pair, and `cell_design` calls that kind
        # `flag`: the arm is the seat-B clamp, not the bundle.
        same_bundle = bundle_name(seat_a_root) == bundle_name(seat_b_root)
        kind = "flag" if same_bundle else ("vs_opponent" if behaviour != "none" else "mirror")
        # A CONTROL CELL has no declaration: a self-mirror (the same bundle on both seats) is the harness's null, and the design
        # check refuses a symmetric flag cell by design - which is right for a treatment and wrong for a control.
        text = None if control else declaration(bundle_name(seat_a_root), bundle_name(seat_b_root), kind, behaviour, shape,
                                                port_of)
        if same_bundle and text is not None:
            text["question"] = (f"what does the seat-B clamp cost {bundle_name(seat_a_root)} itself? (the baseline of the "
                                f"opponent-strength cell - the arm is the clamp, not the bundle)")
        # ONE CELL AT A TIME (owner, 11/12): concurrency 14 on a 16-CPU box means a single cell already owns the machine, and
        # two of them (or a cell plus a corpus) starve each other. The default is 8; a caller can raise it when nothing else runs.
        concurrency = int(os.environ.get("ARES_CELL_CONCURRENCY", "8"))
        league_run.run_cell("bundle", "cand", "opp", out, games, concurrency, swap=False, force=True, extra=extra,
                            design=text, seed=seed)
    result = json.load(open(forward_path, encoding="utf-8"))
    half = 0.5 * (result["aScoreCi95High"] - result["aScoreCi95Low"])
    return {"score": float(result["aScore"]), "half": half,
            "ci": [float(result["aScore"]) - half, float(result["aScore"]) + half]}


def mirror(candidate_root, opponent_root, out, games, seed, extra=None, shape=False, port_of="", control=False):
    """A/B of two bundles in the SAME layout: both directions, each with its own declaration, averaged (METHOD 29).

    Used instead of `run_cell(swap=True)` because that reuses the forward's declaration for the reverse leg, where its `candidate`
    would sit in the opponent seat and `cell_design` refuses it (the reason the held-out league is one-way with a baseline).
    """
    forward = one_way(candidate_root, opponent_root, os.path.join(out, "candidate"), games, extra or [], seed, shape=shape,
                      port_of=port_of, control=control)
    backward = one_way(opponent_root, candidate_root, os.path.join(out, "opponent"), games, extra or [], seed, shape=shape,
                       port_of=port_of, control=control)
    # `one_way` returns the candidate's score from seat A; in the reverse leg that is the OPPONENT's score, so the candidate's is
    # one minus it
    score = 0.5 * (forward["score"] + (1.0 - backward["score"]))
    half = 0.5 * ((forward["half"] ** 2 + backward["half"] ** 2) ** 0.5)
    return {"score": score, "ci": [score - half, score + half], "as_a": forward["score"],
            "as_b": 1.0 - backward["score"], "half": half}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", required=True, help="bundle root with models/")
    parser.add_argument("--games", type=int, default=1500, help="per cell (each cell is one way)")
    parser.add_argument("--seed", type=int, default=201)
    parser.add_argument("--out", default="")
    parser.add_argument("--skip-caller", action="store_true")
    parser.add_argument("--allow-refused", action="store_true",
                        help="an opponent the gate refuses is recorded as refused and the run continues (never a pass)")
    parser.add_argument("--reuse", action="store_true", help="read finished cells instead of re-running them")
    parser.add_argument("--layout", default="",
                        help="the observation layout every cell's JVM must use (`ares.obs.layout`); empty = the default. A "
                             "bundle of the 2026-12 lineage is unreadable without it: the models are 1260 wide and the "
                             "default encoder produces 1256")
    args = parser.parse_args()

    candidate = os.path.join(args.candidate, "models")
    champion_bundle = os.path.join("D:/ares/bundles", current_champion.read())
    champion = os.path.join(champion_bundle, "models")
    out = args.out or os.path.join("C:/ares/tmp", "league_eval_" + os.path.basename(args.candidate.rstrip("/\\")))
    os.makedirs(out, exist_ok=True)

    layout_extra = [f"ares.obs.layout={args.layout}"] if args.layout else []
    cells, refused = {}, {}
    for name, path in HELD_OUT.items():
        try:
            cand = one_way(candidate, path, os.path.join(out, name, "candidate"), args.games, layout_extra, args.seed,
                           reuse=args.reuse)
            base = one_way(champion, path, os.path.join(out, name, "champion"), args.games, layout_extra, args.seed,
                           reuse=args.reuse)
        except SystemExit as refusal:
            if not args.allow_refused:
                raise
            refused[name] = str(refusal)
            print(f"[EVAL] vs {name}: REFUSED by the gate ({str(refusal).splitlines()[-1][:160]})", flush=True)
            continue
        cells[name] = {"candidate": cand, "champion": base,
                       "difference": cand["score"] - base["score"],
                       "difference_half95": (cand["half"] ** 2 + base["half"] ** 2) ** 0.5}
        print(f"[EVAL] vs {name}: candidate {100 * cand['score']:.2f} % [{100 * cand['ci'][0]:.2f}, "
              f"{100 * cand['ci'][1]:.2f}] | champion {100 * base['score']:.2f} % | difference "
              f"{100 * (cand['score'] - base['score']):+.2f}", flush=True)

    if not args.skip_caller:
        try:
            cand = one_way(candidate, champion, os.path.join(out, "caller", "candidate"), args.games,
                           ["ares.agent.preferPhase2=3"], args.seed + 1, behaviour="caller", reuse=args.reuse)
            base = one_way(champion, champion, os.path.join(out, "caller", "champion"), args.games,
                           ["ares.agent.preferPhase2=3"], args.seed + 1, behaviour="caller", reuse=args.reuse)
        except SystemExit as refusal:
            if not args.allow_refused:
                raise
            refused["caller"] = str(refusal)
            print(f"[EVAL] the caller cell: REFUSED by the gate ({str(refusal).splitlines()[-1][:160]})", flush=True)
        else:
            cells["caller_clamp"] = {"candidate": cand, "champion": base,
                                     "difference": cand["score"] - base["score"],
                                     "difference_half95": (cand["half"] ** 2 + base["half"] ** 2) ** 0.5}
            print(f"[EVAL] vs a clamped caller: candidate {100 * cand['score']:.2f} % [{100 * cand['ci'][0]:.2f}, "
                  f"{100 * cand['ci'][1]:.2f}] | champion {100 * base['score']:.2f} % | difference "
                  f"{100 * (cand['score'] - base['score']):+.2f}", flush=True)

    scores = [cell["candidate"]["score"] for cell in cells.values()]
    deltas = [cell["difference"] for cell in cells.values()]
    holds = bool(cells) and min(scores) > 0.5 and all(
        cell["difference"] > -cell["difference_half95"] for cell in cells.values())
    payload = {"candidate": args.candidate, "cells": cells, "refused": refused,
               "coverage_min": min(scores) if scores else None,
               "min_difference": min(deltas) if deltas else None,
               "verdict": "candidate" if holds else "null",
               "reading": ("the candidate covers the held-out league and does not give back against the same opponents"
                           if holds else
                           "the candidate does not hold: the minimum score is not above 50, or at least one cell is worse "
                           "than the champion's reading in the same cell")}
    json.dump(payload, open(os.path.join(out, "coverage.json"), "w", encoding="utf-8"), indent=1)
    print(json.dumps(payload, indent=1))


if __name__ == "__main__":
    main()
