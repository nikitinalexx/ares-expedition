"""Train the bricks of the NEW lineage (layout 2026-12, 1260 columns) and freeze the first bundle.

The layout switch (L641) makes every frozen brick unreadable at the new width, so the first bundle of the lineage is built from the
remapped champion (its policy and mulligan, which carry no trained knowledge of the four new columns yet) plus value/phase critics
trained on the new corpus. Three hash fields follow the encoder, and the bundle's flags carry `ares.obs.layout=2026-12`, which is
what makes every later corpus and cell run the new encoder.

    py -3 ml/newlineage_bricks.py --pack C:/ares/pack/curr4 --tag 2026-12-11_L1260

Then the acceptance is the RECORD's form: the level is REPORTED at 8 000 against NETWORK (`ml/bundle_vs_network.py`) and the
champion measured in the same cell is the ruler for any league cell - the old league is not comparable (L644).
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REMAPPED_CHAMPION = "D:/ares/bundles/2026-12-10_j117_remap"
NAMES_ON = "D:/ares/tmp/names_2026-12.json"
HAND = "cards:in_my_hand_"
LAYOUT_HASH = "3a7c235af05cbbf9"
SCHEMAS = "D:/ares/tmp/schemas_on.json"


def run(command):
    print("[NL] " + " ".join(command[:6]) + (" ..." if len(command) > 6 else ""), flush=True)
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    if result.returncode != 0:
        tail = ((result.stdout or "") + "\n" + (result.stderr or "")).strip().splitlines()[-10:]
        raise SystemExit("step failed: " + " ".join(command[:4]) + "\n" + "\n".join(tail))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--seeds", default="1,2,3")
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--phase-epochs", type=int, default=6)
    parser.add_argument("--skip-trio", action="store_true")
    parser.add_argument("--skip-phase", action="store_true")
    args = parser.parse_args()
    if not os.path.exists(os.path.join(args.pack, "manifest.json")):
        raise SystemExit("no manifest in " + args.pack)
    manifest = json.load(open(os.path.join(args.pack, "manifest.json"), encoding="utf-8"))
    print("[NL] pack %s: %d rows, hash %s" % (args.pack, manifest["rows"], manifest["observationHash"]))
    if manifest["observationHash"] != LAYOUT_HASH:
        raise SystemExit("the pack was built with %s, not the new layout %s - refusing to train a brick of another layout"
                         % (manifest["observationHash"], LAYOUT_HASH))

    runs = os.path.join("C:/ares/runs/value", args.tag)
    values, phases = [], []
    if not args.skip_trio:
        for seed in [s.strip() for s in args.seeds.split(",") if s.strip()]:
            out = os.path.join(runs, "value_s" + seed)
            if not os.path.exists(os.path.join(out, "train_metrics.json")):
                run([sys.executable, "ml/train_value.py", "--packed", args.pack, "--out", out, "--target", "margin",
                     "--names", NAMES_ON, "--drop-prefix", HAND, "--epochs", str(args.epochs), "--seed", seed])
            values.append(out)
    if not args.skip_phase:
        out = os.path.join(runs, "phase")
        if not os.path.exists(os.path.join(out, "train_metrics.json")):
            run([sys.executable, "ml/train_value.py", "--packed", args.pack, "--out", out, "--types", "PICK_PHASE",
                 "--target", "margin", "--names", NAMES_ON, "--drop-prefix", HAND, "--epochs", str(args.phase_epochs),
                 "--seed", "1"])
        phases.append(out)

    bundle = "D:/ares/bundles/" + args.tag
    if os.path.exists(os.path.join(bundle, "RUN.json")):
        print("[NL] bundle already exists: " + bundle)
        return
    if not values:
        raise SystemExit("no value critics were trained - nothing to freeze")
    run([sys.executable, "ml/make_bundle.py", "--out", bundle,
         "--policy", os.path.join(REMAPPED_CHAMPION, "models", "policy"),
         "--value", ",".join(values),
         "--phase", phases[0] if phases else os.path.join(REMAPPED_CHAMPION, "models", "phase"),
         "--mulligan", os.path.join(REMAPPED_CHAMPION, "models", "mulligan"),
         "--flags-from", os.path.join(REMAPPED_CHAMPION, "RUN.json")])
    recipe_path = os.path.join(bundle, "RUN.json")
    recipe = json.load(open(recipe_path, encoding="utf-8-sig"))
    recipe["flags"]["ares.obs.layout"] = "2026-12"
    recipe["lineage"] = "layout 2026-12 (BUILDER), first bundle"
    recipe["built_from"] = {"policy": os.path.join(REMAPPED_CHAMPION, "models", "policy"),
                            "value": values,
                            "phase": phases[0] if phases else os.path.join(REMAPPED_CHAMPION, "models", "phase"),
                            "mulligan": os.path.join(REMAPPED_CHAMPION, "models", "mulligan")}
    json.dump(recipe, open(recipe_path, "w", encoding="utf-8"), indent=1)
    print("[NL] frozen: " + bundle)


if __name__ == "__main__":
    main()
