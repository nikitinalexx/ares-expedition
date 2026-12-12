"""Train the phase critic on a curriculum pack and freeze the candidate bundle, with the checks in front.

Iteration 1 changed exactly ONE brick - `models/phase` - so the reading is attributable (L628). This does the same for any
pack and refuses to freeze a model that did not train, or one whose masked columns still move the exported network.

    py -3 ml/curriculum_phase.py --pack D:/ares/pack/curr2 --tag 2026-12-10_curr2phase

Then the two cells that decide it (both, because iteration 1 won one and lost the other):
    py -3 ml/league_eval.py --candidate ... --games 1500 --seed 201
    py -3 ml/league_run.py  ... the caller clamp, extra -Dares.agent.preferPhase2=3
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CHAMPION = "D:/ares/bundles/2026-12-09_j117"
NAMES = "D:/ares/tmp/names_now.json"
HAND = "cards:in_my_hand_"


def run(command):
    print("[PHASE] " + " ".join(command[:8]) + (" ..." if len(command) > 8 else ""), flush=True)
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    if result.returncode != 0:
        tail = ((result.stdout or "") + "\n" + (result.stderr or "")).strip().splitlines()[-12:]
        raise SystemExit("step failed: " + " ".join(command[:4]) + "\n" + "\n".join(tail))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--run", default="")
    parser.add_argument("--bundle", default="")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--epochs", type=int, default=6)
    args = parser.parse_args()

    if not os.path.exists(os.path.join(args.pack, "manifest.json")):
        raise SystemExit("the pack has no manifest: " + args.pack)
    run_dir = args.run or "C:/ares/runs/value/" + args.tag.replace("-", "_")
    bundle = args.bundle or ("D:/ares/bundles/" + args.tag)
    if os.path.isdir(run_dir) and os.listdir(run_dir):
        raise SystemExit("the run directory is not empty, refusing to overwrite a model: " + run_dir)

    run([sys.executable, "ml/train_value.py", "--packed", args.pack, "--out", run_dir,
         "--types", "PICK_PHASE", "--target", "margin", "--names", NAMES, "--drop-prefix", HAND,
         "--epochs", str(args.epochs), "--seed", str(args.seed)])

    metrics = json.load(open(os.path.join(run_dir, "train_metrics.json"), encoding="utf-8"))
    if metrics.get("masked_gain", 0.0) > 1e-6:
        raise SystemExit("the masked columns still move the exported network by %g" % metrics["masked_gain"])
    for member in ("model.json", "weights.bin"):
        if not os.path.exists(os.path.join(run_dir, member)):
            raise SystemExit("the run did not export " + member)
    print("[PHASE] phase critic: AUC %.4f, R2 %.4f, dropped %d, %s"
          % (metrics["auc"], metrics["val_r2"], metrics["dropped_columns"], run_dir))

    run([sys.executable, "ml/make_bundle.py", "--out", bundle,
         "--policy", os.path.join(CHAMPION, "models", "policy"),
         "--value", ",".join(os.path.join(CHAMPION, "models", "value_%d" % i) for i in (1, 2, 3)),
         "--phase", run_dir,
         "--mulligan", os.path.join(CHAMPION, "models", "mulligan"),
         "--flags-from", os.path.join(CHAMPION, "RUN.json")])

    notes = os.path.join(bundle, "NOTES.md")
    with open(notes, "w", encoding="utf-8") as handle:
        handle.write("# %s\n\n" % args.tag)
        handle.write("The champion `%s` with ONLY `models/phase` replaced by a critic trained on `%s`\n"
                     "(PICK_PHASE, margin, hand block masked; AUC %.4f, R2 %.4f).\n#"
                     % (os.path.basename(CHAMPION), args.pack, metrics["auc"], metrics["val_r2"]))
        handle.write("\nA candidate only if BOTH held-out cells hold: the held-out self (`it3`) AND the caller clamp,\n")
        handle.write("because iteration 1 won the first by +6.6 and gave back -3.4 against the second (L628).\n")
    print("[PHASE] frozen: " + bundle)


if __name__ == "__main__":
    main()
