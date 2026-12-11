"""Acceptance for a league phase candidate: every held-out opponent AND the caller clamp, each with the champion in the same
cell, then one verdict.

What iteration 1 (L628) and the critic's ruling (10/12) fixed: a cell against a PAST SELF cannot be swapped (the gate refuses the
reverse leg, where the past self would have to be at the candidate's level) and a min-over-scores without a baseline flatters or
punishes by the opponent's strength. So every cell is ONE way with the same seed, and the CHAMPION is measured in the identical
cell; the candidate must not be worse anywhere, and its minimum score must be above 50.

    py -3 ml/curriculum_accept.py --candidate D:/ares/bundles/2026-12-10_curr2phase --games 1500 --seed 201
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--games", type=int, default=1500)
    parser.add_argument("--seed", type=int, default=201)
    parser.add_argument("--out", default="")
    parser.add_argument("--no-reuse", action="store_true", help="re-run every cell, even a finished one")
    parser.add_argument("--anchor-games", type=int, default=0,
                        help="the LEVEL cell against NETWORK (0 = skip). A candidate is not DEPLOYABLE without it: a mirror at "
                             "parity is transductive (L658: 50.00 %% against the base and 62.65 %% against NETWORK), so the verdict "
                             "has two tiers - candidate (mirror) and deployable (mirror + level)")
    args = parser.parse_args()

    candidate = args.candidate.rstrip("\\/")
    out = args.out or os.path.join("C:/ares/tmp/curriculum_accept", os.path.basename(candidate))
    os.makedirs(out, exist_ok=True)
    command = [sys.executable, "ml/league_eval.py", "--candidate", candidate, "--games", str(args.games),
               "--seed", str(args.seed), "--out", out, "--allow-refused"]
    if not args.no_reuse:
        command.append("--reuse")
    print("[ACCEPT] " + " ".join(command[1:5]) + " ...", flush=True)
    run = subprocess.run(command, cwd=os.path.dirname(HERE), capture_output=True, text=True)
    if run.returncode != 0:
        raise SystemExit("league_eval failed:\n" + (run.stdout or "")[-2000:] + "\n" + (run.stderr or "")[-2000:])
    payload = json.load(open(os.path.join(out, "coverage.json"), encoding="utf-8"))

    print("\nACCEPTANCE, %d games per cell, seed %d" % (args.games, args.seed))
    print("  %-16s %10s %10s %10s" % ("cell", "candidate", "champion", "difference"))
    for name, cell in payload["cells"].items():
        print("  %-16s %9.2f%% %9.2f%% %+9.2f +- %.2f"
              % (name, 100 * cell["candidate"]["score"], 100 * cell["champion"]["score"],
                 100 * cell["difference"], 100 * cell["difference_half95"]))
    for name, reason in payload.get("refused", {}).items():
        print("  %-16s REFUSED: %s" % (name, reason.splitlines()[-1][:110]))
    print("  minimum candidate score: %s" % ("%.2f%%" % (100 * payload["coverage_min"])
                                             if payload["coverage_min"] is not None else "no cell ran"))
    print("  VERDICT: %s" % payload["verdict"].upper())
    print("  " + payload["reading"])
    # THE TWO-TIER VERDICT (11/12): the mirror says "no worse than the ruler", the level says whether the player still beats the
    # anchor. L658 is the case: a bundle at 50.00 %% against the base and 62.65 %% against NETWORK is not deployable, and only the
    # anchor shows it.
    level = None
    if args.anchor_games > 0:
        anchor_out = os.path.join(out, "anchor")
        os.makedirs(anchor_out, exist_ok=True)
        command = [sys.executable, "ml/bundle_vs_network.py", "--bundle", candidate, "--games", str(args.anchor_games),
                   "--seed", "700", "--heap", "12g"]
        print("[ACCEPT] the LEVEL cell: %d games against NETWORK ..." % args.anchor_games, flush=True)
        run_anchor = subprocess.run(command, cwd=os.path.dirname(HERE), capture_output=True, text=True)
        if run_anchor.returncode != 0:
            raise SystemExit("the level cell failed:\n" + (run_anchor.stdout or "")[-1500:])
        payload["level"] = [line.strip() for line in (run_anchor.stdout or "").splitlines() if line.startswith("[NET]")]
        level = payload["level"]
    champion_level = 0.6658
    if level is None:
        print("  DEPLOYABLE: UNKNOWN - no level cell was run. A mirror at parity is not a level; pass --anchor-games 8000")
    else:
        print("  the level cell: " + " | ".join(level[-1:]))
        print("  the champion's level: %.2f %% (L627) - DEPLOYABLE only if the level's interval overlaps it" % (100 * champion_level))
    json.dump(payload, open(os.path.join(out, "verdict.json"), "w", encoding="utf-8"), indent=1)
    print("  written: " + os.path.join(out, "verdict.json"))


if __name__ == "__main__":
    main()
