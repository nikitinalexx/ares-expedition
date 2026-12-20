"""The world experiment's two steps: does the player KEEP the plan, and is it stronger?

The plan-world corpus is generated with a coordinated phase profile (draft in 5 -> build in 1 with the upgrade -> 2 for
blues -> 4 income). The candidate is then played WITHOUT the flag: the plan must live in the learned behaviour, not in a
switch. So before any cell, the guard asks whether the trained player reproduces the world it was trained in.

The guard is a distance test, not a vibe: the candidate's phase mix must be closer (L1) to the CORPUS's mix than to the
champion's. If it is not, the player is still the phase-3 player and a cell would measure nothing (the swimmer, L418).

    py -3 ml/world_run.py --policy C:/ares/runs/policy/world_ce \
        --value C:/ares/runs/value/world_s1,C:/ares/runs/value/world_s2,C:/ares/runs/value/world_s3 \
        --pack C:/ares/pack/world_merged
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import bundle_accept  # noqa: E402
import comparable  # noqa: E402
import plan_accept  # noqa: E402

CHAMPION = "D:/ares/bundles/2026-11-27_five_it1/models"
CHAMPION_PHASES = {"1": 0.135, "2": 0.270, "3": 0.223, "4": 0.119, "5": 0.254}  # row 373, deployed flags
NAMES = "D:/ares/tmp/names_now.json"


def corpus_mix(pack):
    """The phase distribution of the corpus itself: what the world looks like from the inside."""
    import numpy as np
    import ares_data
    manifest = ares_data.open_pack(pack)
    data = ares_data.open_packed_type(pack, "PICK_PHASE", manifest)
    chosen = np.asarray(data["chosen"], dtype=np.int64)
    ids = np.asarray(data["ids"][np.arange(len(chosen))])
    picked = ids[np.arange(len(chosen)), chosen]
    values, counts = np.unique(picked, return_counts=True)
    total = counts.sum()
    return {str(int(value)): float(count) / total for value, count in zip(values, counts)}


def distance(a, b):
    keys = set(a) | set(b)
    return sum(abs(a.get(key, 0.0) - b.get(key, 0.0)) for key in keys)


def keeps_plan(player_mix, world_mix, champion_mix):
    """The guard: a player that reproduces the world it was trained in is closer to it than to the champion's mix."""
    return distance(player_mix, world_mix) < distance(player_mix, champion_mix)


def guard(policy, value, champion_phase, out, games, label="guard"):
    path = os.path.join(out, f"{label}.json")
    command = [sys.executable, os.path.join(HERE, "check_player.py"), "--model", policy,
               "--games", str(games), "--opponent", "SMART", "--no-references", "--search",
               "--phase-search", "--value-model", value, "--phase-value-model", champion_phase,
               "--out", path]
    print(f"[WORLD] {label}: playing {games} games without any flag", flush=True)
    with open(path + ".command.txt", "w", encoding="utf-8") as sidecar:
        sidecar.write(" ".join(command) + "\n")  # a number without its command is a memory (METHOD 20)
    subprocess.run(command, cwd=ROOT)
    if not os.path.exists(path):
        return None
    return json.load(open(path, encoding="utf-8"))


def phases_of(report):
    if not report:
        return {}
    phases = {str(key).split()[0]: value for key, value in (report.get("phases") or {}).items()}
    return {key: float(value) for key, value in phases.items() if key.isdigit()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--policy", required=True)
    parser.add_argument("--value", required=True)
    parser.add_argument("--pack", required=True, help="the merged world pack, to read what the world looks like")
    parser.add_argument("--games", type=int, default=2500, help="per direction of the swap")
    parser.add_argument("--guard-games", type=int, default=100)
    parser.add_argument("--mulligan", default="", help="the candidate mulligan critic; the champion has its own")
    parser.add_argument("--laps", type=int, default=1, help="how many --prev links the candidate policy has")
    parser.add_argument("--ignore-bricks", action="store_true",
                        help="plumbing only: run the cells even when the brick gate fails, and do not read the number "
                             "as a claim about the plan")
    parser.add_argument("--no-champion-guard", action="store_true",
                        help="skip measuring the champion on the same protocol and fall back to row 373; a borrowed null "
                             "is the defect the critic named, so this is for a plumbing-only run")
    parser.add_argument("--phase", default="",
                        help="the candidate's phase critic (trained on the world corpus). REQUIRED: an empty value would "
                             "judge the candidate's plan with the champion's phase critic")
    parser.add_argument("--allow-champion-phase", action="store_true",
                        help="explicitly accept the champion's phase critic for both seats (only for a plumbing check)")
    parser.add_argument("--concurrency", type=int, default=14)
    parser.add_argument("--champion", default=CHAMPION)
    parser.add_argument("--out", default="C:/ares/tmp/world")
    args = parser.parse_args()
    if args.games > 200:
        from plan_gate import require_launch_gate
        require_launch_gate(" ".join(sys.argv))

    os.makedirs(args.out, exist_ok=True)
    if not args.phase and not args.allow_champion_phase:
        raise SystemExit("--phase is required: without the candidate's own phase critic the guard and the cell judge its "
                         "plan with the CHAMPION's critic, which is the incoherence this experiment exists to remove "
                         "(critic 01/12, section 5 item 4). Pass --allow-champion-phase for a plumbing-only run.")
    world = corpus_mix(args.pack)
    # THE BRICK GATE (owner, 01/12): prose did not stop a cell on a half-built player, so the gate is a non-zero exit.
    rows, failures = comparable.check(args.policy, args.value, args.phase, args.mulligan, args.laps, None,
                                      args.champion)
    for name, value, bar, ok in rows:
        print(f"[BRICKS] {name:12s} {value:>22s} {bar:>10s}  {'yes' if ok else 'NO'}", flush=True)
    if failures and not args.ignore_bricks:
        raise SystemExit("NOT COMPARABLE - no cell may be run (ml/comparable.py):\n  - " + "\n  - ".join(failures))

    report = guard(args.policy, args.value, args.phase or os.path.join(args.champion, "phase"), args.out, args.guard_games)
    if report is None:
        raise SystemExit("the guard produced no report")
    phases = phases_of(report)

    # The null must be MEASURED on the same protocol, not borrowed from a row (critic 01/12, section 3.2): the champion
    # plays the same 100 games against the same opponent with its own critics, and its mix is the reference.
    champion_policy = os.path.join(args.champion, "policy")
    champion_values = ",".join(os.path.join(args.champion, f"value_{index}") for index in (1, 2, 3))
    champion_report = guard(champion_policy, champion_values, os.path.join(args.champion, "phase"), args.out,
                            args.guard_games, label="champion_guard") if not args.no_champion_guard else None
    champion_mix = phases_of(champion_report) or CHAMPION_PHASES
    print(f"[WORLD] champion mix (measured) {champion_mix}", flush=True)

    to_world, to_champion = distance(phases, world), distance(phases, champion_mix)
    keeps = keeps_plan(phases, world, champion_mix)
    print(f"[WORLD] corpus mix {world}", flush=True)
    print(f"[WORLD] player mix {phases}", flush=True)
    print(f"[WORLD] distance to the world {to_world:.3f} vs to the champion {to_champion:.3f} -> "
          f"{'KEEPS the plan' if keeps else 'STILL THE PHASE-3 PLAYER'}", flush=True)
    print(f"[WORLD] builds/game {report.get('builds_per_game')}, cards built {report.get('cards')}", flush=True)

    # The guard's own bar: the player must be CLOSE to its world (L1 <= 0.30), not merely closer than to the champion.
    if to_world > comparable.MAX_GUARD_L1 and not args.ignore_bricks:
        raise SystemExit(f"NOT COMPARABLE - the player is a hybrid: L1 {to_world:.3f} to its own world, the bar is "
                         f"{comparable.MAX_GUARD_L1}. The plan is only partly learned, so a cell would measure the hybrid "
                         f"(L421). Iterate the world instead (docs/archive/WORLD_PIPELINE.md).")

    forward = plan_accept.cell(args.policy, args.value, 0, champion_policy, champion_values, 0,
                               args.games, args.concurrency, os.path.join(args.out, "forward.json"), args.champion,
                               phase_a=args.phase or "", phase_b=os.path.join(args.champion, "phase"))
    backward = plan_accept.cell(champion_policy, champion_values, 0, args.policy, args.value, 0,
                                args.games, args.concurrency, os.path.join(args.out, "backward.json"), args.champion,
                                phase_a=os.path.join(args.champion, "phase"), phase_b=args.phase or "")
    reading = bundle_accept.swapped(forward, backward)
    low, high = reading["ci"]
    verdict = {"world_mix": world, "player_mix": phases, "keeps_plan": keeps,
               "distance_to_world": to_world, "distance_to_champion": to_champion,
               "builds_per_game": report.get("builds_per_game"), "cards": report.get("cards"),
               "forward": forward, "backward": backward, **reading}
    json.dump(verdict, open(os.path.join(args.out, "world_verdict.json"), "w", encoding="utf-8"), indent=1)
    print(f"\n[WORLD] swapped {reading['score'] * 100:.1f}% [{low * 100:.1f}, {high * 100:.1f}] over "
          f"{2 * args.games} games -> {reading['verdict']}", flush=True)
    if not keeps:
        print("[WORLD] the plan did not survive training: the cell above measures the phase-3 player again, so treat it "
              "as a learnability result, not a verdict on the plan (L418)", flush=True)


if __name__ == "__main__":
    main()
