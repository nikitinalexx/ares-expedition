"""One command for the plan rotation's second half: merge, read the codes, train the trio and the policy.

The rotation itself (`ml/plan_gen.py`) writes four packs of champion play generated with plan nudges. This driver then:
1. merges the packs into one (the policy trainer cannot concatenate packs: lazy candidate views, ml/pack_merge.py);
2. reads which code wins inside the corpus (`ml/plan_strength.py`) - the SCREEN, +-2 points at 20 000 games;
3. trains the value trio on all four packs (the champion's recipe: margin target, 512,256, 4 epochs, three seeds);
4. trains the policy with `--prev <champion>/policy` (one more distillation iteration on the incumbent, the recipe that
   made the champion - NOT from scratch, L415).

The acceptance against the champion is deliberately NOT here: it is `ml/plan_accept.py`, run by hand with the code the
screen names, because a sweep of 16 codes is a decision about which plan to test, not a step in a pipeline.

    py -3 ml/plan_run.py --packs plan0,plan1,plan2,plan3
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CHAMPION = "D:/ares/bundles/2026-11-27_five_it1/models"
NAMES = "D:/ares/tmp/names_now.json"


def run(command, log_path):
    print("[PLAN-RUN] " + " ".join(str(part) for part in command[:6]) + " ...", flush=True)
    with open(log_path, "w", encoding="utf-8") as sink:
        code = subprocess.run(command, cwd=ROOT, stdout=sink, stderr=subprocess.STDOUT).returncode
    if code != 0:
        raise SystemExit(f"failed ({code}): {log_path}")
    return code


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack-root", default="C:/ares/pack")
    parser.add_argument("--packs", default="",
                        help="comma-separated pack names; default = the tag's arms (e.g. --tag w0 --arms 2 -> w00,w01), "
                             "which is how plan_gen names them - writing the names by hand is how a chain ends in "
                             "'missing pack'")
    parser.add_argument("--arms", type=int, default=2, help="arms to expect when --packs is empty")
    parser.add_argument("--out-root", default="C:/ares/tmp/plan_exp")
    parser.add_argument("--value-root", default="C:/ares/runs/value")
    parser.add_argument("--policy-root", default="C:/ares/runs/policy")
    parser.add_argument("--seeds", type=int, default=3)
    parser.add_argument("--champion", default=CHAMPION)
    parser.add_argument("--skip-train", action="store_true", help="only merge and read the codes")
    parser.add_argument("--tag", default="plan",
                        help="name prefix for the merged pack, the trio and the policy, so the same driver serves the "
                             "phase-profile corpus too (--tag phase)")
    args = parser.parse_args()

    packs = [os.path.join(args.pack_root, name) for name in args.packs.split(",") if name.strip()] if args.packs \
        else [os.path.join(args.pack_root, f"{args.tag}{index}") for index in range(args.arms)]
    for pack in packs:
        if not os.path.isdir(pack):
            raise SystemExit(f"missing pack {pack}")
    os.makedirs(args.out_root, exist_ok=True)
    merged = os.path.join(args.pack_root, args.tag + "_merged")
    if not os.path.exists(os.path.join(merged, "manifest.json")):
        run([sys.executable, os.path.join(HERE, "pack_merge.py"), "--packs", ",".join(packs), "--out", merged],
            os.path.join(args.out_root, args.tag + "_merge.log"))

    strength = os.path.join(args.out_root, args.tag + "_strength.json")
    run([sys.executable, os.path.join(HERE, "plan_strength.py"), "--pack", merged, "--out", strength],
        os.path.join(args.out_root, args.tag + "_strength.log"))
    table = json.load(open(strength, encoding="utf-8"))
    best = max(table["codes"].items(), key=lambda item: item[1]["rate"])
    print(f"[PLAN-RUN] strongest code {best[0]}: {best[1]['rate'] * 100:.1f}% "
          f"[{best[1]['ci'][0] * 100:.1f}, {best[1]['ci'][1] * 100:.1f}] over {best[1]['games']} seat-games", flush=True)
    if args.skip_train:
        return 0

    joined = ",".join(packs)
    for seed in range(1, args.seeds + 1):
        out = os.path.join(args.value_root, f"{args.tag}_s{seed}")
        if os.path.exists(os.path.join(out, "weights.bin")):
            print(f"[PLAN-RUN] trio member {seed} exists, skip", flush=True)
            continue
        run([sys.executable, os.path.join(HERE, "train_value.py"), "--packed", joined, "--out", out,
             "--target", "margin", "--epochs", "4", "--hidden", "512,256", "--batch", "4096",
             "--lr", "1e-3", "--weight-decay", "1e-3", "--seed", str(seed),
             # The DEPLOYED trio masks the hand identity (268 `cards:in_my_hand_` columns dropped, masked_gain measured
             # at +1.6 honestly). A candidate trained without it is a different recipe and loses ~1.6 points for a reason
             # that has nothing to do with the corpus - the confound found in the style closure (L416).
             "--names", NAMES, "--drop-prefix", "cards:in_my_hand_"],
            os.path.join(args.out_root, f"value_s{seed}.log"))

    policy_out = os.path.join(args.policy_root, args.tag + "_ce")
    if not os.path.isdir(policy_out):
        run([sys.executable, os.path.join(HERE, "train_policy_ce.py"), "--packed", merged, "--out", policy_out,
             "--prev", os.path.join(args.champion, "policy"), "--epochs", "2", "--rows-per-game", "8"],
            os.path.join(args.out_root, args.tag + "_policy.log"))
    # The PHASE critic of the world: a plan is a phase policy, so the phase must be priced by a critic that saw this
    # world. It must also be the SAME INSTRUMENT as the deployed one: `margin` target with the hand masked (the deployed
    # phase critic records target=margin, dropped_columns=268). train_phase_value.py is BCE-on-win and unmasked, which is
    # exactly the L416 confound in the component the plan lives in (critic 01/12, section 5 item 5).
    phase_out = os.path.join(args.value_root, args.tag + "_phase")
    if not os.path.isdir(phase_out):
        run([sys.executable, os.path.join(HERE, "train_value.py"), "--packed", merged, "--out", phase_out,
             "--types", "PICK_PHASE", "--target", "margin", "--epochs", "4", "--hidden", "512,256",
             "--batch", "4096", "--lr", "1e-3", "--weight-decay", "1e-3", "--seed", "1",
             "--names", NAMES, "--drop-prefix", "cards:in_my_hand_"],
            os.path.join(args.out_root, args.tag + "_phase.log"))
    # The mulligan is a brick the champion must not lend: it decides which cards the plan has to build with, and the
    # deployed mulligan is unmasked (dropped_columns 0), so the candidate's is trained the same way (critic 01/12, B-10).
    mulligan_out = os.path.join(args.value_root, args.tag + "_mulligan")
    if not os.path.isdir(mulligan_out):
        run([sys.executable, os.path.join(HERE, "train_value.py"), "--packed", merged, "--out", mulligan_out,
             "--types", "MULLIGAN", "--target", "margin", "--epochs", "4", "--hidden", "512,256",
             "--batch", "4096", "--lr", "1e-3", "--weight-decay", "1e-3", "--seed", "1"],
            os.path.join(args.out_root, args.tag + "_mulligan.log"))
    print("[PLAN-RUN] done: trio at", os.path.join(args.value_root, args.tag + "_s1..s3"),
          "policy at", policy_out, flush=True)
    print("[PLAN-RUN] next: ml/plan_accept.py --candidate-policy", policy_out,
          f"--candidate-value {args.value_root}/{args.tag}_s1,{args.value_root}/{args.tag}_s2,"
          f"{args.value_root}/{args.tag}_s3 --candidate-phase {phase_out} "
          f"--candidate-mulligan {mulligan_out}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
