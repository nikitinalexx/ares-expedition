"""One lap of the plan world, end to end: generate -> train -> bundle -> guard.

The loop (docs/DESIGN.md section 3): lap k's corpus is written by lap k-1's PLAYER, the bricks are retrained on it, and the
player is assembled into a bundle that the next lap uses. The guard checks that the player still reproduces its world
before any cell is considered - a lap that drifts back to the old player is a result about learnability, not about the plan.

    py -3 ml/world_lap.py --lap 3 --bundle D:/ares/bundles/2026-12-01_w2 --rate 0.3 --tag w3

The profile is the same every lap (the plan does not change, only who plays it); the RATE decays, because as the player
carries the plan by itself the flag has less to do.
"""
import argparse
import json
import os
import subprocess
import sys

HERE0 = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE0)
from world_run import corpus_mix, distance  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PROFILE = "5:0.35,1:0.25,2:0.2,4:0.1,3:0.1"


def run(command, label):
    print(f"[LAP] {label}: " + " ".join(str(part) for part in command[:8]) + " ...", flush=True)
    code = subprocess.run(command, cwd=ROOT).returncode
    if code != 0:
        raise SystemExit(f"[LAP] {label} failed with {code}")
    return code


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lap", type=int, required=True, help="lap number, for the log and the bundle name")
    parser.add_argument("--tag", required=True, help="corpus tag (plan_gen names the arms <tag>0, <tag>1, ...)")
    parser.add_argument("--bundle", required=True, help="the PLAYER that writes this lap's corpus (lap k-1)")
    parser.add_argument("--rate", type=float, default=0.3, help="profile rate for this lap (0.5 -> 0.3 -> 0.1 -> 0)")
    parser.add_argument("--games", type=int, default=5000, help="games per arm")
    parser.add_argument("--arms", type=int, default=4)
    parser.add_argument("--threads", type=int, default=8)
    parser.add_argument("--rows-per-type", type=int, default=16)
    parser.add_argument("--explore", default="BUILD_CARD:0.1")
    parser.add_argument("--guard-games", type=int, default=100)
    parser.add_argument("--min-phase-share", type=float, default=0.05,
                        help="a phase below this share in the CORPUS stops the loop: the next lap could not "
                             "learn it (action-coverage decay, AGENTS.md)")
    parser.add_argument("--max-final-drift", type=float, default=0.30,
                        help="at rate 0 the player must sit within this L1 of its world, or the plan is not carried")
    parser.add_argument("--out-root", default="C:/ares/tmp/plan_exp")
    parser.add_argument("--value-root", default="C:/ares/runs/value")
    parser.add_argument("--policy-root", default="C:/ares/runs/policy")
    parser.add_argument("--bundle-root", default="D:/ares/bundles")
    args = parser.parse_args()

    if not os.path.isdir(args.bundle):
        raise SystemExit(f"--bundle {args.bundle} is not a bundle directory")

    generate = [sys.executable, os.path.join(HERE, "plan_gen.py"), "--games", str(args.games),
                "--arms", str(args.arms), "--threads", str(args.threads), "--tag", args.tag,
                "--bundle", args.bundle, "--phase-profile", PROFILE,
                "--phase-profile-rate", str(args.rate), "--rows-per-type", str(args.rows_per_type)]
    if args.explore:
        generate += ["--explore", args.explore]
    run(generate, f"lap {args.lap} corpus")

    run([sys.executable, os.path.join(HERE, "plan_run.py"), "--tag", args.tag, "--arms", str(args.arms)],
        f"lap {args.lap} training")

    value = ",".join(os.path.join(args.value_root, f"{args.tag}_s{seed}") for seed in (1, 2, 3))
    phase = os.path.join(args.value_root, f"{args.tag}_phase")
    mulligan = os.path.join(args.value_root, f"{args.tag}_mulligan")
    policy = os.path.join(args.policy_root, f"{args.tag}_ce")
    bundle = os.path.join(args.bundle_root, f"2026-12-01_{args.tag}")
    run([sys.executable, os.path.join(HERE, "make_bundle.py"), "--out", bundle, "--policy", policy,
         "--value", value, "--phase", phase, "--mulligan", mulligan], f"lap {args.lap} bundle")

    guard = [sys.executable, os.path.join(HERE, "check_player.py"), "--model", policy, "--games", str(args.guard_games),
             "--opponent", "SMART", "--no-references", "--search", "--phase-search",
             "--value-model", value, "--phase-value-model", phase,
             "--out", os.path.join(args.out_root, f"{args.tag}_guard.json")]
    run(guard, f"lap {args.lap} guard")

    report = os.path.join(args.out_root, f"{args.tag}_guard.json")
    if os.path.exists(report):
        blob = json.load(open(report, encoding="utf-8"))
        phases = {str(key).split()[0]: value for key, value in (blob.get("phases") or {}).items()}
        phases = {key: float(value) for key, value in phases.items() if key.isdigit()}
        print(f"[LAP] lap {args.lap}: phase mix {blob.get('phases')}, builds/game {blob.get('builds_per_game')}",
              flush=True)

        # THE SANITY GATE (owner, 01/12): a degenerated world makes the next lap meaningless, so stop before spending it.
        # Two independent questions are asked, because the generic profile check cannot see either:
        #   (a) does the CORPUS still contain every phase? A narrowed corpus can never teach the phases it dropped
        #       (AGENTS.md: self-training decays silently); (b) does the player still reproduce the world?
        merged = os.path.join("C:/ares/pack", f"{args.tag}_merged")
        if os.path.isdir(merged):
            world = corpus_mix(merged)
            low = {phase: share for phase, share in world.items() if share < args.min_phase_share}
            drift = distance(phases, world)
            print(f"[LAP] corpus mix {world}", flush=True)
            print(f"[LAP] drift L1(player, world) {drift:.3f}", flush=True)
            if low:
                raise SystemExit(f"[LAP] STOP: the corpus has collapsed on {low} (floor {args.min_phase_share}). A next "
                                 f"lap trained on it cannot learn those phases - fix the profile/rate first.")
            if args.rate <= 0.0 and drift > args.max_final_drift:
                raise SystemExit(f"[LAP] STOP: the final lap (rate 0) drifts {drift:.3f} from its world (bar "
                                 f"{args.max_final_drift}): the plan is not carried without the flag.")
    print(f"[LAP] lap {args.lap} done: bundle {bundle}; next lap uses it as --bundle", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
