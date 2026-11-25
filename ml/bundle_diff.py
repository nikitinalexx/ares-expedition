"""Per-head diff between a parent bundle and a new one, before any gameplay evaluation.

Catches the class of breakage that cost a whole loop on 25/11: the distillation was supposed to change seven heads and
leave the rest untouched, but the new bundle played 27 points weaker and nobody looked until the owner did. Two checks:
  1. every head NOT in --types must be byte-identical to the parent (otherwise the trainer reinitialised something);
  2. for every trained head, the relative L2 change ||w_new - w_parent|| / ||w_parent|| is printed - a huge change in a
     head whose labels are noisy (a low top1) is the usual suspect.

    py -3 ml/bundle_diff.py --a D:/ares/tmp/junk1_bundle --b D:/ares/tmp/jk_new_bundle --types BUILD_CARD,...
"""
import argparse
import os

import numpy as np


def load(path):
    return np.fromfile(path, dtype="<f4")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True)
    ap.add_argument("--b", required=True)
    ap.add_argument("--types", default="")
    ap.add_argument("--alert-delta", type=float, default=0.35,
                    help="a trained head whose relative L2 change exceeds this is flagged")
    args = ap.parse_args()
    trained = {t.strip().upper() for t in args.types.split(",") if t.strip()}

    heads = sorted(d for d in os.listdir(args.a) if os.path.isdir(os.path.join(args.a, d)))
    alerts = []
    print(f"{'head':<24} {'trained':<8} {'relL2':>8}  status")
    for head in heads:
        fa = os.path.join(args.a, head, "weights.bin")
        fb = os.path.join(args.b, head, "weights.bin")
        if not (os.path.exists(fa) and os.path.exists(fb)):
            alerts.append(f"{head}: missing weights in one of the bundles")
            print(f"{head:<24} {'?':<8} {'':>8}  MISSING")
            continue
        wa, wb = load(fa), load(fb)
        if wa.shape != wb.shape:
            alerts.append(f"{head}: shape {wa.shape} -> {wb.shape}")
            print(f"{head:<24} {'?':<8} {'':>8}  SHAPE CHANGED")
            continue
        delta = float(np.linalg.norm(wb - wa) / (np.linalg.norm(wa) + 1e-9))
        is_trained = head.upper() in trained
        if not is_trained and delta > 0:
            alerts.append(f"{head}: UNTRAINED head changed (relL2 {delta:.3f})")
            status = "ALERT: untrained head changed"
        elif is_trained and delta > args.alert_delta:
            alerts.append(f"{head}: trained head moved a lot (relL2 {delta:.3f})")
            status = "warn: large change"
        else:
            status = "ok"
        print(f"{head:<24} {str(is_trained):<8} {delta:8.3f}  {status}")

    print("\n=== ALERTS ===")
    if alerts:
        for a in alerts:
            print("  -", a)
        raise SystemExit(1)
    print("  none")


if __name__ == "__main__":
    main()
