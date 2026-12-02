"""Assemble a runnable BUNDLE from trained pieces, so the next lap's generator plays the trained player.

Why this exists: the plan world is a loop - lap k's corpus is written by lap k-1's player (`docs/DESIGN.md` §3). The
generator (`ml/gen_corpus.py`) reads its `-D` flags from a bundle's `RUN.json`, but training writes loose directories
(`runs/policy/w1_ce`, `runs/value/w1_s1..s3`, ...). Without this step the loop cannot close: the next corpus would again
be written by the champion.

    py -3 ml/make_bundle.py --out D:/ares/bundles/2026-12-01_w1 --policy C:/ares/runs/policy/w1_ce \
        --value C:/ares/runs/value/w1_s1,C:/ares/runs/value/w1_s2,C:/ares/runs/value/w1_s3 \
        --phase C:/ares/runs/value/w1_phase --mulligan C:/ares/runs/value/w1_mulligan

The layout is the deployed one (`models/policy`, `models/value_1..3`, `models/phase`, `models/mulligan`) and the flags are
the champion's, with every model path repointed. The commit is recorded so a later reader knows which engine played it.
"""
import argparse
import json
import os
import shutil
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CHAMPION = "D:/ares/bundles/2026-11-27_five_it1"


def copy_tree(source, destination):
    if os.path.exists(destination):
        shutil.rmtree(destination)
    shutil.copytree(source, destination)


def commit():
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                              timeout=30).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, help="bundle root (models/ and RUN.json are written here)")
    parser.add_argument("--policy", required=True)
    parser.add_argument("--value", required=True, help="comma-separated value critics (three by default)")
    parser.add_argument("--members", type=int, default=3,
                        help="how many value critics this bundle deploys; the default is the trio the recipe uses, and "
                             "any other number has to be asked for out loud so it cannot happen by accident")
    parser.add_argument("--phase", required=True)
    parser.add_argument("--mulligan", required=True)
    parser.add_argument("--flags-from", default=os.path.join(CHAMPION, "RUN.json"),
                        help="whose flags to inherit (the deployment config is not a candidate brick)")
    args = parser.parse_args()

    values = [part.strip() for part in args.value.split(",") if part.strip()]
    if len(values) != args.members:
        raise SystemExit(f"the recipe deploys {args.members} value critics; got {len(values)} value director(ies). "
                         f"Pass --members {len(values)} if this is deliberate.")
    for name, path in (("policy", args.policy), ("phase", args.phase), ("mulligan", args.mulligan)):
        if not os.path.isdir(path):
            raise SystemExit(f"--{name} {path} is not a directory")
    for path in values:
        if not os.path.isdir(path):
            raise SystemExit(f"--value member {path} is not a directory")

    models = os.path.join(args.out, "models")
    os.makedirs(models, exist_ok=True)
    copy_tree(args.policy, os.path.join(models, "policy"))
    for index, path in enumerate(values, start=1):
        copy_tree(path, os.path.join(models, f"value_{index}"))
    copy_tree(args.phase, os.path.join(models, "phase"))
    copy_tree(args.mulligan, os.path.join(models, "mulligan"))

    with open(args.flags_from, encoding="utf-8-sig") as handle:
        source = json.load(handle)
    flags = dict(source["flags"])
    flags["ares.agent.models"] = os.path.join(models, "policy").replace("\\", "/")
    flags["ares.agent.valueModel"] = ",".join(
        os.path.join(models, f"value_{index}") for index in range(1, len(values) + 1)).replace("\\", "/")
    flags["ares.agent.valueModel.phase"] = os.path.join(models, "phase").replace("\\", "/")
    flags["ares.agent.valueModel.mulligan"] = os.path.join(models, "mulligan").replace("\\", "/")
    for key in ("ares.agent.models2", "ares.agent.valueModel2", "ares.agent.valueModel.phase2",
                "ares.agent.valueModel.mulligan2"):
        flags.pop(key, None)   # a bundle is one player; the second model set belongs to the cell, not the player
    bundle = {"flags": flags, "commit": commit(),
              "built_from": {"policy": args.policy, "value": values, "phase": args.phase, "mulligan": args.mulligan},
              "flags_from": args.flags_from}
    with open(os.path.join(args.out, "RUN.json"), "w", encoding="utf-8") as handle:
        json.dump(bundle, handle, indent=1)
    print(f"[BUNDLE] {args.out}: policy + {len(values)} value critics + phase + mulligan, {len(flags)} flags, "
          f"commit {bundle['commit']}")


if __name__ == "__main__":
    main()
