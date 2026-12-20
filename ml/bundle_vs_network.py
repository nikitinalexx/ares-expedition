"""Measure a bundle against NETWORK with the bundle's OWN flags, the way L201 measured the champion.

Why: the league cell (L432) says the diverse bundle beats the CHAMPION by 3.3 points; it says nothing about the absolute
level, and the champion itself is 48.8 % [47.3, 50.4] against NETWORK at 4 000 games (L201). This runs the same design
(agent as seat A, NETWORK as B, 4 000 games) so the two intervals are comparable.

    py -3 ml/bundle_vs_network.py --bundle D:/ares/bundles/2026-12-02_diverse --games 4000
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", required=True, help="bundle root (RUN.json + models/)")
    parser.add_argument("--games", type=int, default=4000)
    parser.add_argument("--concurrency", type=int, default=14)
    parser.add_argument("--heap", default="12g",
                        help="JVM heap: a 32 GiB box with a small pagefile cannot always commit 12 GiB "
                             "(DOS error 1455, 09/12) - lower it rather than losing the anchor")
    parser.add_argument("--opponent", default="NETWORK")
    parser.add_argument("--out", default="")
    parser.add_argument("--expect-current", action="store_true",
                        help="fail unless this bundle IS the recorded current champion - for every cell that claims to "
                             "measure today's player")
    parser.add_argument("--record", default="",
                        help="also write the anchor games as a CORPUS in the deployment distribution (the compare path already "
                             "records decisions: `-Dares.compare.record`). The cheapest data the project has - a 16 000-game "
                             "anchor becomes training data at no generation cost (review 13). Pack it, filter the seats "
                             "(`train_value --seats 0,1`) and retire the pack with rule 7 like any other.")
    parser.add_argument("--seed", type=int, default=0,
                        help="pin every game's draws (game i = Random(seed*1_000_003+i)); required for a PAIRED comparison and "
                             "for a reproducible recorded corpus")
    parser.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                        help="override or add one -D property for THIS cell (e.g. "
                             "ares.agent.search.phaseBias=4:0.5); the bundle's own flags stay the baseline")
    args = parser.parse_args()
    if args.games > 200:
        from plan_gate import require_launch_gate
        require_launch_gate(" ".join(sys.argv))

    import current_champion  # noqa: E402 - local: only the runners need it
    current = current_champion.read()
    if current:
        name = os.path.basename(args.bundle.rstrip("/\\"))
        print(f"[NET] bundle {name}; recorded current champion {current}", flush=True)
        if args.expect_current and name != current:
            raise SystemExit(f"[NET] {name} is not the current champion ({current}); this cell would measure the wrong "
                             f"player - pass --expect-current only for the champion, or update CURRENT_CHAMPION.txt")
    run_json = os.path.join(args.bundle, "RUN.json")
    if not os.path.exists(run_json):
        raise SystemExit(f"{run_json} is missing: a bundle carries its flags")
    flags = dict(json.load(open(run_json, encoding="utf-8-sig"))["flags"])
    for override in args.set:
        if "=" not in override:
            raise SystemExit(f"--set needs KEY=VALUE, got {override!r}")
        key, value = override.split("=", 1)
        flags[key.strip()] = value.strip()
    out = args.out or os.path.join("C:/ares/tmp", "bundle_vs_network_" + os.path.basename(args.bundle.rstrip("/\\")) + ".json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(os.path.join(ROOT, "target", "cp.txt"), encoding="utf-8") as handle:
        classpath = "target/classes" + os.pathsep + handle.read().strip()
    command = ["java", "-Xmx" + args.heap]
    if getattr(args, "record", ""):
        command.append(f"-Dares.compare.record={args.record}")
    if getattr(args, "seed", 0):
        command.append(f"-Dares.compare.seed={args.seed}")
    for key, value in flags.items():
        command.append(f"-D{key}={value}")
    command += ["-cp", classpath, "com.terraforming.ares.selfplay.SelfPlayMain",
                "--mode", "compare", "--a", "AGENT", "--b", args.opponent,
                "--games", str(args.games), "--concurrency", str(args.concurrency), "--out", out]
    print("[NET] " + os.path.basename(args.bundle.rstrip("/\\")) + f" vs {args.opponent}, {args.games} games", flush=True)
    if args.set:
        print("[NET] overrides: " + " ".join(args.set), flush=True)
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    for line in result.stdout.splitlines():
        if "RESULT" in line or "CRASH" in line:
            print("  " + line[:240], flush=True)
    if result.returncode != 0 or not os.path.exists(out):
        raise SystemExit(f"the cell failed ({result.returncode}): {result.stderr[-400:]}")
    import cell_log  # noqa: E402 - local: only cells need it
    # Every critic that prints a `(N net(s)` line is expected: the play trio, plus the separate single-net display and
    # leaf critics when they are configured. A count that is NOT in this list is the failure the guard exists for.
    expected = []
    for key in ("ares.agent.valueModel", "ares.agent.valueModel.display", "ares.agent.valueModel.leaf"):
        spec = flags.get(key, "")
        count = len([part for part in spec.split(",") if part.strip()])
        if count:
            expected.append(count)
    sizes, log_failures = cell_log.check(result.stdout, expected)
    if log_failures:
        raise SystemExit("[NET] " + "; ".join(log_failures))
    print(f"  [NET] net counts {sizes}", flush=True)
    blob = json.load(open(out, encoding="utf-8"))
    print(f"[NET] {blob['aScore'] * 100:.1f} % [{blob['aScoreCi95Low'] * 100:.1f}, "
          f"{blob['aScoreCi95High'] * 100:.1f}] over {blob['games']} games", flush=True)
    print("[NET] comparable cells on this engine: 2026-12-02_diverse 50.1 % [48.6, 51.6] (L435), "
          "2026-11-27_five_it1 41.8 % [40.2, 43.3] (L435); the 48.8 % of L201 is retired - different engine")


if __name__ == "__main__":
    sys.exit(main())
