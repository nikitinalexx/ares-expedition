"""The first trio of three DISTINCT corpora (L648's prescription), assembled without a single new game.

The fresh trio lost ~14.6 points to the champion's not because of its seeds but because it was three seeds of ONE corpus; the
champion's trio is three distinct corpora and its members disagree usefully. This builds the same shape for the new layout:

    py -3 ml/replay_trio.py --packs D:/ares/pack/curr5,C:/ares/pack/curr7net --member D:/ares/bundles/2026-12-10_j117_remap/models/value_1 \
        --phase D:/ares/bundles/2026-12-10_j117_remap/models/phase --tag 2026-12-11_trio1

`--member` is repeated: a pre-trained member (the champion's own, remapped, which counts as its corpus) is used as it is, and every
`--packs` entry contributes one freshly trained member (seed 1). The bundle keeps the remapped champion's policy and mulligan.
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
NAMES_ON = "D:/ares/tmp/names_2026-12.json"
HAND = "cards:in_my_hand_"
LAYOUT_HASH = "3a7c235af05cbbf9"
REMAPPED = "D:/ares/bundles/2026-12-10_j117_remap"


def run(command):
    print("[TRIO] " + " ".join(command[:6]) + " ...", flush=True)
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    if result.returncode != 0:
        tail = ((result.stdout or "") + "\n" + (result.stderr or "")).strip().splitlines()[-10:]
        raise SystemExit("step failed: " + " ".join(command[:4]) + "\n" + "\n".join(tail))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--packs", default="", help="comma-separated packs, one member each (seed 1)")
    parser.add_argument("--member", action="append", default=[], help="a pre-trained member (repeatable)")
    parser.add_argument("--phase", default=os.path.join(REMAPPED, "models", "phase"))
    parser.add_argument("--tag", required=True)
    parser.add_argument("--epochs", type=int, default=4)
    args = parser.parse_args()
    members = []
    runs = "C:/ares/runs/value/" + args.tag
    for index, pack in enumerate([p.strip() for p in args.packs.split(",") if p.strip()]):
        if not os.path.exists(os.path.join(pack, "manifest.json")):
            raise SystemExit("no manifest in " + pack)
        manifest = json.load(open(os.path.join(pack, "manifest.json"), encoding="utf-8"))
        if manifest["observationHash"] != LAYOUT_HASH:
            raise SystemExit(pack + " was built with " + manifest["observationHash"] + ", not the new layout")
        out = os.path.join(runs, "from_pack_%d" % index)
        if not os.path.exists(os.path.join(out, "train_metrics.json")):
            run([sys.executable, "ml/train_value.py", "--packed", pack, "--out", out, "--target", "margin",
                 "--names", NAMES_ON, "--drop-prefix", HAND, "--epochs", str(args.epochs), "--seed", "1"])
        members.append(out)
        metrics = json.load(open(os.path.join(out, "train_metrics.json"), encoding="utf-8"))
        print("[TRIO] %s: AUC %.4f R2 %.4f (%d rows)" % (os.path.basename(pack), metrics["auc"], metrics["val_r2"],
                                                         metrics["rows_train"]), flush=True)
    members.extend(args.member)
    if len(members) != 3:
        raise SystemExit("a trio needs exactly three members, got %d" % len(members))

    bundle = "D:/ares/bundles/" + args.tag
    if os.path.exists(os.path.join(bundle, "RUN.json")):
        raise SystemExit(bundle + " exists")
    run([sys.executable, "ml/make_bundle.py", "--out", bundle,
         "--policy", os.path.join(REMAPPED, "models", "policy"),
         "--value", ",".join(members), "--phase", args.phase,
         "--mulligan", os.path.join(REMAPPED, "models", "mulligan"),
         "--flags-from", os.path.join(REMAPPED, "RUN.json")])
    recipe_path = os.path.join(bundle, "RUN.json")
    recipe = json.load(open(recipe_path, encoding="utf-8-sig"))
    recipe["flags"]["ares.obs.layout"] = "2026-12"
    recipe["lineage"] = "layout 2026-12, trio of three distinct corpora"
    recipe["built_from"] = {"policy": os.path.join(REMAPPED, "models", "policy"), "value": members,
                            "phase": args.phase, "mulligan": os.path.join(REMAPPED, "models", "mulligan")}
    json.dump(recipe, open(recipe_path, "w", encoding="utf-8"), indent=1)
    print("[TRIO] frozen: " + bundle)


if __name__ == "__main__":
    main()
