"""Run league cells (docs/archive/LEAGUE.md) and fit Bradley-Terry.

Two axes, one runner:
  * `--axis value`  - same policy (the champion bundle), two VALUE models (the card line's axis). The seat is AGENT with
    `-Dares.agent.valueModel` against AGENT_V2 with `-Dares.agent.valueModel2`.
  * `--axis bundle` - two full model sets: AGENT plays `-Dares.agent.models` (policy/phase/mulligan of member A) and
    AGENT_V2 plays `-Dares.agent.models2` (member B's), each with its own critic. The phase and mulligan critics are
    GLOBAL properties, so both seats share one phase/mulligan model - the bundles in the roster have to agree on those, or
    the comparison is not a fair mirror (state it; do not silently mix).

Why Python and not the .ps1: the runner needs ~20 -D properties per game and PowerShell mangled the array.

    py -3 ml/league_run.py --axis value --out C:/ares/tmp/league_v0 --games 400
    py -3 ml/league_run.py --axis bundle --out C:/ares/tmp/league_bundles --games 800 --pairs "champion:line"
"""
import argparse
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHAMPION = "D:/ares/bundles/2026-11-27_five_it1/models"

VALUE_MEMBERS = {
    # The deployed champion is an ENSEMBLE of the three critics (RUN.json: valueModel=value_1,value_2,value_3).
    # `champion` is that ensemble; `v1`/`v2`/`v3` are its members alone, which is how the ensemble's own value is measured.
    "champion": CHAMPION + "/value_1," + CHAMPION + "/value_2," + CHAMPION + "/value_3",
    "v1": CHAMPION + "/value_1",
    "v2": CHAMPION + "/value_2",
    "v3": CHAMPION + "/value_3",
    "line": "D:/ares/bundles/2026-11-29_line/models/value_1",
    "gate_off": "C:/ares/runs/value/gate_off_s1",
    "gate_on": "C:/ares/runs/value/gate_on_s1",
    "hand_u1": "C:/ares/runs/value/hand_u1",
    "hand_m1": "C:/ares/runs/value/hand_m1",
}
BUNDLE_MEMBERS = {
    "champion": CHAMPION,
    "line": "D:/ares/bundles/2026-11-29_line/models",
}
VALUE_PAIRS = [("champion", "gate_off"), ("champion", "gate_on"), ("champion", "hand_u1"),
               ("gate_off", "gate_on"), ("hand_u1", "hand_m1"), ("gate_off", "hand_u1")]

PROPERTIES = [
    "-Dares.agent.search=oneply", "-Dares.agent.search.symmetric=true", "-Dares.agent.search.pairs=true",
    "-Dares.agent.search.phasePlayout=true", "-Dares.agent.search.playout=MULLIGAN",
    "-Dares.agent.search.junkGate=MULLIGAN", "-Dares.agent.search.junkMargin=50",
    "-Dares.agent.search.determinize=true", "-Dares.agent.search.determinizeSamples=1",
    "-Dares.agent.search.types=BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,"
    "DISCARD_CARDS,SELL_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,MULLIGAN",
]


def classpath():
    with open(os.path.join(ROOT, "target", "cp.txt"), encoding="utf-8") as f:
        extra = f.read().strip()
    return "target/classes" + os.pathsep + extra


def bundle_value(root):
    """The bundle's critic: the TRIO when it exists (the champion deploys value_1..3 as one ensemble), else value_1.

    Using value_1 alone is not the deployed player - the ensemble is worth 10.28 % against 8.63 % for one member
    (ensemble_check.py), so a league cell that silently used one member would compare a bundle against a weaker champion.
    """
    trio = [os.path.join(root, f"value_{index}") for index in (1, 2, 3)]
    present = [path for path in trio if os.path.isdir(path)]
    if len(present) > 1:
        return ",".join(present)
    return present[0] if present else os.path.join(root, "value_1")


def member_models(axis, name):
    """(models dir for the seat, value dir for its critic)."""
    if axis == "value":
        if name not in VALUE_MEMBERS:
            raise SystemExit(f"unknown value member '{name}'")
        return os.path.join(CHAMPION, "policy"), VALUE_MEMBERS[name]
    if name not in BUNDLE_MEMBERS:
        raise SystemExit(f"unknown bundle member '{name}'")
    root = BUNDLE_MEMBERS[name]
    # the model root is the POLICY folder (its children are the per-decision-type models), not the bundle root
    policy = os.path.join(root, "policy")
    if not os.path.isdir(policy):
        # A missing BUNDLE_MEMBERS path used to reach the JVM, which died inside NeuralPolicy and left no cell behind, so
        # the failure read as "the cell produced nothing" (01/12: a bundle with models/ one level deeper).
        raise SystemExit(f"bundle member '{name}': {policy} is not a directory - register the MODELS root "
                         f"(e.g. .../<bundle>/models), not the bundle root")
    return policy, bundle_value(root)


def run_cell(axis, a, b, out, games, concurrency, swap=False, force=False):
    path = os.path.join(out, f"{a}-vs-{b}.json")
    if os.path.exists(path) and not force:
        print(f"[LEAGUE] skip (done) {a} vs {b}")
        return path
    if os.path.exists(path):
        # force: after retraining a member, the old cell is not evidence about the new one (critic 01/12, item 3).
        os.remove(path)
    models_a, value_a = member_models(axis, a)
    models_b, value_b = member_models(axis, b)
    command = ["java", "-Xmx12g"] + PROPERTIES + [
        f"-Dares.agent.models={models_a}",
        f"-Dares.agent.models2={models_b}",
        f"-Dares.agent.valueModel={value_a}",
        f"-Dares.agent.valueModel2={value_b}",
        # the critics of the phase pick and the mulligan are global: both seats share the champion's, so a bundle
        # comparison below isolates the policy+value pair and says so in the report.
        f"-Dares.agent.valueModel.phase={CHAMPION}/phase",
        f"-Dares.agent.valueModel.mulligan={CHAMPION}/mulligan",
        "-cp", classpath(), "com.terraforming.ares.selfplay.SelfPlayMain",
        "--mode", "compare", "--a", "AGENT", "--b", "AGENT_V2",
        "--games", str(games), "--concurrency", str(concurrency), "--out", path,
    ]
    print(f"[LEAGUE] {a} vs {b}, {games} games", flush=True)
    started = time.time()
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    for line in result.stdout.splitlines():
        if "RESULT" in line or "CRASH" in line:
            print("  " + line[:260])
    for line in result.stderr.splitlines():
        if "Exception" in line or "Error" in line:
            print("  stderr: " + line[:200])
    print(f"[LEAGUE] done in {time.time() - started:.0f} s", flush=True)
    if swap:
        # METHOD 29: the seat effect is cancelled by playing the pair both ways, not estimated from a mirror. The two
        # cells are both written, and league.py fits them together.
        run_cell(axis, b, a, out, games, concurrency, swap=False, force=force)
    return path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--axis", choices=("value", "bundle"), default="value")
    parser.add_argument("--out", default="C:/ares/tmp/league_v0")
    parser.add_argument("--games", type=int, default=400)
    parser.add_argument("--concurrency", type=int, default=10)
    parser.add_argument("--pairs", default="")
    parser.add_argument("--swap", action="store_true",
                        help="play every pair BOTH ways (METHOD 29): the seat effect cancels in the fit instead of being "
                             "estimated from a mirror")
    parser.add_argument("--members", default="", help="comma-separated extra bundle members: name=path")
    args = parser.parse_args()

    for item in (args.members or "").split(","):
        if "=" in item:
            name, path = item.split("=", 1)
            BUNDLE_MEMBERS[name.strip()] = path.strip()
    os.makedirs(args.out, exist_ok=True)
    pairs = VALUE_PAIRS if args.axis == "value" else [("champion", "line")]
    if args.pairs:
        pairs = [(p.split(":")[0], p.split(":")[1]) for p in args.pairs.split(",")]
    for a, b in pairs:
        run_cell(args.axis, a, b, args.out, args.games, args.concurrency, args.swap)
    subprocess.run([sys.executable, os.path.join(ROOT, "ml", "league.py"), "--dir", args.out], cwd=ROOT)


if __name__ == "__main__":
    main()
