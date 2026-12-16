"""Held-out TEST screen for round-21 quality STOP/ACT policy head (Review 52).

VOID exit 1 for integrity/format/manifest/parent-STOP/test-floor failures; NO_GO exit 3 only for pre-registered
quality bars; GO exit 0. Uses the shared split/exact manifest and two-level bootstrap.
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import phase_model  # noqa: E402
import stop_label_common as common  # noqa: E402

STOP_ID = 65535
MODEL_HASH = "2773f40e76a04475"
SCHEMA_HASH = "6c7f954ec4d05e94"


def check_c_out(path):
    if not os.path.isabs(path):
        raise SystemExit("stop_label_screen: --out must be an absolute C: path, got %r" % path)
    norm = os.path.normpath(path).replace("\\", "/")
    if not norm.lower().startswith("c:/") or "/../" in ("/" + norm.lower() + "/"):
        raise SystemExit("stop_label_screen: --out must be a canonical C: path, got %s" % norm)
    return norm


def load_head(policy_root):
    head = os.path.join(policy_root, "BUILD_CARD")
    meta, params = phase_model.load_exported(head)
    if meta.get("decisionType") != "BUILD_CARD" or int(meta.get("obsSize", -1)) != common.OBS_SIZE \
            or int(meta.get("candFeatures", -1)) != common.CAND_FEATURES or list(meta.get("hidden", [])) != [256, 128]:
        raise common.ValidationError("policy head contract mismatch at %s" % head)
    if meta.get("modelHash") != MODEL_HASH or meta.get("schemaHash") != SCHEMA_HASH:
        raise common.ValidationError("policy modelHash/schemaHash mismatch at %s" % head)
    return meta, params


def predict_stop(meta, params, rows, indices):
    preds = []
    for i in indices:
        r = rows[int(i)]
        logits = phase_model.numpy_forward(params, float(meta.get("clip", 5.0)),
                                           np.asarray(r["observation"], dtype=np.float64),
                                           np.asarray(r["menuFeatures"], dtype=np.float64))
        logits = np.asarray(logits, dtype=np.float64)
        if not np.isfinite(logits).all():
            raise common.ValidationError("non-finite policy logits")
        pick = int(np.argmax(logits))
        preds.append(bool(pick == int(r["stopIndex"])))
    return np.asarray(preds, dtype=bool)


def screen(args):
    if not os.path.exists(args.labels):
        raise common.ValidationError("labels file not found: %s" % args.labels)
    with open(args.labels, encoding="utf-8") as handle:
        raw = json.load(handle)
    rows = common.validate_rows(raw, expected_worlds=8, expected_type="BUILD_CARD")
    recomputed = common.split_manifest(rows)
    metrics_path = os.path.join(args.candidate_policy, "stopq_metrics.json")
    if not os.path.exists(metrics_path):
        raise common.ValidationError("candidate stopq_metrics.json missing: %s" % metrics_path)
    with open(metrics_path, encoding="utf-8") as handle:
        metrics = json.load(handle)
    if float(metrics.get("drop_threshold", -999)) != common.DROP_THRESHOLD:
        raise common.ValidationError("stopq_metrics drop_threshold != 1.0")
    common.check_manifest_equal(recomputed, metrics.get("split_manifest"))
    test_idx = common.split_indices(rows)["test"]
    if len(test_idx) < 120:
        raise common.ValidationError("TEST states %d < 120" % len(test_idx))
    pmeta, pparams = load_head(args.parent_policy)
    cmeta, cparams = load_head(args.candidate_policy)
    parent_stop = predict_stop(pmeta, pparams, rows, test_idx)
    cand_stop = predict_stop(cmeta, cparams, rows, test_idx)
    parent_stop_count = int(parent_stop.sum())
    if parent_stop_count != 0:
        raise common.ValidationError("parent predicts STOP on %d TEST states (must be 0)" % parent_stop_count)
    n_pred = int(cand_stop.sum())
    n_test = len(test_idx)
    bootstrap = common.two_level_bootstrap(rows, test_idx, cand_stop, args.bootstrap, args.seed)
    test_rows = [rows[int(i)] for i in test_idx]
    tdiag = common.noise_diagnostics(test_rows)
    delta_test = common.deltas(test_rows)
    mde_test = (2.8 * float(np.std(delta_test, ddof=1)) / np.sqrt(n_test)) if n_test > 1 else float("inf")
    parent_val_ce = float(metrics.get("parent_val_ce", float("nan")))
    candidate_val_ce = float(metrics.get("candidate_val_ce", float("nan")))
    checks = {
        "test_states_ge_120": bool(n_test >= 120),
        "parent_stop_count_zero": bool(parent_stop_count == 0),
        "candidate_stop_rate_0.02_0.50": bool(0.02 <= (n_pred / float(n_test)) <= 0.50),
        "n_predicted_stop_ge_10": bool(n_pred >= 10),
        "valid_precision_resamples_ge_3800": bool(bootstrap["valid_precision_resamples"] >= 3800),
        "precision_point_ge_3.0": bool(np.isfinite(bootstrap["precision_point"])
                                       and bootstrap["precision_point"] >= 3.0),
        "precision_ci_low_gt_0": bool(bootstrap["precision_ci95_low"] is not None
                                      and bootstrap["precision_ci95_low"] > 0.0),
        "expected_gain_point_ge_0.5": bool(bootstrap["expected_gain_point"] >= 0.5),
        "expected_gain_ci_low_gt_0": bool(bootstrap["expected_gain_ci95_low"] > 0.0),
        "candidate_val_ce_lt_parent": bool(np.isfinite(parent_val_ce) and np.isfinite(candidate_val_ce)
                                           and candidate_val_ce < parent_val_ce),
    }
    verdict, code = ("GO", 0) if all(checks.values()) else ("NO_GO", 3)
    report = {
        "verdict": verdict, "code": code, "checks": checks,
        "test_states": int(n_test), "parent_stop_count": int(parent_stop_count),
        "candidate_stop_count": int(n_pred), "stop_rate": float(n_pred / float(n_test)),
        "flip_rate_vs_parent": float(n_pred / float(n_test)),
        "bootstrap": bootstrap, "test_noise": tdiag,
        "mde_at_test_states": float(mde_test),
        "parent_val_ce": parent_val_ce, "candidate_val_ce": candidate_val_ce,
        "labels": args.labels, "parent_policy": args.parent_policy,
        "candidate_policy": args.candidate_policy,
        "split_manifest": recomputed,
    }
    return report, code


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--labels", required=True)
    parser.add_argument("--parent-policy", required=True)
    parser.add_argument("--candidate-policy", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--bootstrap", type=int, default=4000)
    parser.add_argument("--seed", type=int, default=39102)
    args = parser.parse_args()
    out = check_c_out(args.out)
    if os.path.exists(out):
        raise SystemExit("stop_label_screen: output exists (refusing overwrite): %s" % out)
    try:
        report, code = screen(args)
    except (ValueError, KeyError, TypeError, common.ValidationError) as error:
        print("stop_label_screen: VOID %s" % error, flush=True)
        return 1
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=1)
    print("[STOPQ-SCREEN] verdict=%s code=%d test=%d stop=%d rate=%.4f precision=%.4f ci=[%.4f,%.4f] "
          "gain=%.4f ci=[%.4f,%.4f] valid=%d valCE=%.6f<%.6f"
          % (report["verdict"], code, report["test_states"], report["candidate_stop_count"],
             report["stop_rate"], report["bootstrap"]["precision_point"],
             report["bootstrap"]["precision_ci95_low"] if report["bootstrap"]["precision_ci95_low"] is not None else float("nan"),
             report["bootstrap"]["precision_ci95_high"] if report["bootstrap"]["precision_ci95_high"] is not None else float("nan"),
             report["bootstrap"]["expected_gain_point"], report["bootstrap"]["expected_gain_ci95_low"],
             report["bootstrap"]["expected_gain_ci95_high"], report["bootstrap"]["valid_precision_resamples"],
             report["candidate_val_ce"], report["parent_val_ce"]), flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
