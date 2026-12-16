"""Held-out TEST screen for the round-22 STANDARD_ACTION policy head (continuous paired STOP/ACT labels)."""
import argparse
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import adv_label_common as common  # noqa: E402
import phase_model  # noqa: E402

CLIP = 5.0
EXPECTED_WEIGHTS_COUNT = 369157
MODEL_HASH = "cb4435f2c565373b"
SCHEMA_HASH = "0d05f00f83333ee9"


def check_c_out(path):
    if not isinstance(path, str) or not os.path.isabs(path):
        raise SystemExit("adv_label_screen: --out must be an absolute C: path, got %r" % path)
    norm = os.path.normpath(path).replace("\\", "/")
    if not norm.lower().startswith("c:/") or "/../" in ("/" + norm.lower() + "/"):
        raise SystemExit("adv_label_screen: --out must be a canonical C: path, got %s" % norm)
    return norm


def heads_tree_hash(policy_root):
    import hashlib
    h = hashlib.sha256()
    names = sorted(d for d in os.listdir(policy_root) if os.path.isdir(os.path.join(policy_root, d)))
    for name in names:
        root = os.path.join(policy_root, name)
        for base, dirs, files in os.walk(root):
            dirs.sort()
            for fn in sorted(files):
                fp = os.path.join(base, fn)
                rel = os.path.relpath(fp, policy_root).replace("\\", "/")
                h.update(rel.encode("utf-8"))
                with open(fp, "rb") as fh:
                    h.update(fh.read())
    return h.hexdigest()


def load_head(policy_root):
    head = os.path.join(policy_root, "STANDARD_ACTION")
    meta, params = phase_model.load_exported(head)
    if (meta.get("decisionType") != "STANDARD_ACTION" or int(meta.get("obsSize", -1)) != common.OBS_SIZE
            or int(meta.get("candFeatures", -1)) != common.CAND_FEATURES
            or list(meta.get("hidden", [])) != [256, 128] or int(round(float(meta.get("clip", -1)) * 1000)) != 5000
            or int(meta.get("weightsCount", -1)) != EXPECTED_WEIGHTS_COUNT):
        raise common.ValidationError("STANDARD_ACTION head metadata mismatch at %s" % head)
    if meta.get("modelHash") != MODEL_HASH or meta.get("schemaHash") != SCHEMA_HASH:
        raise common.ValidationError("modelHash/schemaHash mismatch at %s" % head)
    return meta, params


def predict_rows(meta, params, rows, indices):
    logits_list = []
    preds = []
    for i in indices:
        r = rows[int(i)]
        cands = np.asarray(r["menuFeatures"], dtype=np.float64)
        if cands.shape != (int(r["count"]), common.CAND_FEATURES):
            raise common.ValidationError("menu features shape mismatch")
        logits = np.asarray(phase_model.numpy_forward(params, float(meta.get("clip", CLIP)),
                                                      np.asarray(r["observation"], dtype=np.float64), cands),
                            dtype=np.float64)
        if logits.shape[0] != int(r["count"]) or not np.isfinite(logits).all():
            raise common.ValidationError("non-finite or wrong-shape logits")
        logits_list.append(logits)
        pick = int(np.argmax(logits))  # first-max strict >, matching NeuralPolicy.pick
        preds.append(bool(pick == int(r["stopIndex"])))
    return np.asarray(preds, dtype=bool), logits_list


def continuous_val_loss(meta, params, rows, indices, tau=common.TAU, clip_t=common.CLIP_T):
    indices = np.asarray(indices, dtype=np.int64)
    if len(indices) == 0:
        raise common.ValidationError("empty VAL split")
    deltas = common.deltas([rows[int(i)] for i in indices])
    ts = np.clip(deltas / tau, -clip_t, clip_t)
    ps = 1.0 / (1.0 + np.exp(-ts))
    total = 0.0
    for k, i in enumerate(indices):
        r = rows[int(i)]
        cands = np.asarray(r["menuFeatures"], dtype=np.float64)
        logits = np.asarray(phase_model.numpy_forward(params, float(meta.get("clip", CLIP)),
                                                       np.asarray(r["observation"], dtype=np.float64), cands),
                            dtype=np.float64)
        stop = int(r["stopIndex"])
        dep = int(r["deployedChosenIndex"])
        if not (0 <= stop < int(r["count"]) and 0 <= dep < int(r["count"])):
            raise common.ValidationError("target index outside real candidate count")
        z = float(logits[stop] - logits[dep])
        p = float(ps[k])
        total += float(np.logaddexp(0.0, z) - p * z)
    return total / len(indices)


def screen(args):
    if not os.path.exists(args.labels):
        raise common.ValidationError("labels file not found: %s" % args.labels)
    with open(args.labels, encoding="utf-8") as handle:
        raw = json.load(handle)
    rows = common.validate_rows(raw, expected_worlds=common.WORLDS, expected_type="STANDARD_ACTION")
    with open(args.preflight, encoding="utf-8") as handle:
        preflight_doc = json.load(handle)
    policy = common.preflight_policy(preflight_doc)
    recomputed_manifest = common.split_manifest(rows)
    metrics_path = os.path.join(args.candidate_policy, "adv_metrics.json")
    if not os.path.exists(metrics_path):
        raise common.ValidationError("candidate adv_metrics.json missing: %s" % metrics_path)
    with open(metrics_path, encoding="utf-8") as handle:
        metrics = json.load(handle)
    if abs(float(metrics.get("tau", -999)) - common.TAU) > 1e-12 \
            or abs(float(metrics.get("clip_t", -999)) - common.CLIP_T) > 1e-12:
        raise common.ValidationError("adv_metrics tau/clip_t mismatch")
    common.check_manifest_equal(recomputed_manifest, metrics.get("split_manifest"))
    pmeta, pparams = load_head(args.parent_policy)
    cmeta, cparams = load_head(args.candidate_policy)
    if metrics.get("parent_weightsSha256") != pmeta.get("weightsSha256") \
            or metrics.get("candidate_weightsSha256") != cmeta.get("weightsSha256"):
        raise common.ValidationError("adv_metrics weightsSha256 mismatch")
    if metrics.get("modelHash") != MODEL_HASH or metrics.get("schemaHash") != SCHEMA_HASH:
        raise common.ValidationError("adv_metrics modelHash/schemaHash mismatch")
    if int(metrics.get("weightsCount", -1)) != EXPECTED_WEIGHTS_COUNT:
        raise common.ValidationError("adv_metrics weightsCount mismatch")
    parent_heads = heads_tree_hash(args.parent_policy)
    candidate_heads = heads_tree_hash(args.candidate_policy)
    if metrics.get("parent_heads_tree_sha256") != parent_heads \
            or metrics.get("candidate_heads_tree_sha256") != candidate_heads:
        raise common.ValidationError("adv_metrics policy heads tree hash mismatch (stale metrics)")
    splits = common.split_indices(rows)
    val_idx, test_idx = splits["val"], splits["test"]
    if len(test_idx) < 120:
        raise common.ValidationError("TEST states %d < 120" % len(test_idx))
    # Verify/recompute VAL losses with the same continuous loss and compare to recorded metrics.
    parent_val_recomputed = continuous_val_loss(pmeta, pparams, rows, val_idx)
    candidate_val_recomputed = continuous_val_loss(cmeta, cparams, rows, val_idx)
    for name, recorded, recomputed in (
            ("parent_val_loss", metrics.get("parent_val_loss"), parent_val_recomputed),
            ("candidate_val_loss", metrics.get("candidate_val_loss"), candidate_val_recomputed)):
        if not isinstance(recorded, (int, float)) or not math.isfinite(float(recorded)):
            raise common.ValidationError("adv_metrics %s missing/non-finite" % name)
        if abs(float(recorded) - recomputed) > 1e-3:
            raise common.ValidationError("adv_metrics %s stale/mismatch: recorded %.6f recomputed %.6f"
                                         % (name, float(recorded), recomputed))
    parent_stop, _parent_logits = predict_rows(pmeta, pparams, rows, test_idx)
    candidate_stop, _cand_logits = predict_rows(cmeta, cparams, rows, test_idx)
    parent_stop_count = int(parent_stop.sum())
    if parent_stop_count != 0:
        raise common.ValidationError("parent predicts STOP on %d TEST states (must be 0)" % parent_stop_count)
    n_pred = int(candidate_stop.sum())
    n_test = len(test_idx)
    bootstrap = common.two_level_bootstrap(rows, test_idx, candidate_stop, args.bootstrap, args.seed)
    test_rows = [rows[int(i)] for i in test_idx]
    tdiag = common.noise_diagnostics(test_rows)
    delta_test = common.deltas(test_rows)
    mde_test = (2.8 * float(np.std(delta_test, ddof=1)) / math.sqrt(n_test)) if n_test > 1 else float("inf")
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
        "candidate_val_loss_lt_parent": bool(candidate_val_recomputed < parent_val_recomputed),
    }
    verdict, code = ("GO", 0) if all(checks.values()) else ("NO_GO", 3)
    report = {
        "verdict": verdict, "code": code, "checks": checks,
        "test_states": int(n_test), "parent_stop_count": int(parent_stop_count),
        "candidate_stop_count": int(n_pred), "stop_rate": float(n_pred / float(n_test)),
        "parent_first_max_stop_rate": float(np.mean(parent_stop)),
        "candidate_first_max_stop_rate": float(np.mean(candidate_stop)),
        "bootstrap": bootstrap, "test_noise": tdiag, "mde_at_test_states": float(mde_test),
        "parent_val_loss": float(parent_val_recomputed),
        "candidate_val_loss": float(candidate_val_recomputed),
        "recorded_parent_val_loss": float(metrics.get("parent_val_loss")),
        "recorded_candidate_val_loss": float(metrics.get("candidate_val_loss")),
        "baseline_mode": policy["baseline_mode"],
        "policy_stop_counters": policy,
        "labels": args.labels, "parent_policy": args.parent_policy,
        "candidate_policy": args.candidate_policy, "preflight": args.preflight,
        "split_manifest": recomputed_manifest,
    }
    return report, code


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--labels", required=True)
    parser.add_argument("--parent-policy", required=True)
    parser.add_argument("--candidate-policy", required=True)
    parser.add_argument("--preflight", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--bootstrap", type=int, default=4000)
    parser.add_argument("--seed", type=int, default=41102)
    args = parser.parse_args()
    out = check_c_out(args.out)
    if os.path.exists(out):
        print("adv_label_screen: refusing overwrite, output exists: %s" % out, flush=True)
        return 1
    try:
        report, code = screen(args)
    except (ValueError, KeyError, TypeError, common.ValidationError, OSError) as error:
        print("adv_label_screen: VOID %s" % error, flush=True)
        return 1
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=1)
    print("[ADV-SCREEN] verdict=%s code=%d test=%d parentStop=%d candidateStop=%d rate=%.4f precision=%.4f "
          "ci=[%.4f,%.4f] gain=%.4f ci=[%.4f,%.4f] valid=%d valLoss=%.6f<%.6f baseline_mode=%s"
          % (report["verdict"], code, report["test_states"], report["parent_stop_count"],
             report["candidate_stop_count"], report["stop_rate"], report["bootstrap"]["precision_point"],
             report["bootstrap"]["precision_ci95_low"] if report["bootstrap"]["precision_ci95_low"] is not None else float("nan"),
             report["bootstrap"]["precision_ci95_high"] if report["bootstrap"]["precision_ci95_high"] is not None else float("nan"),
             report["bootstrap"]["expected_gain_point"], report["bootstrap"]["expected_gain_ci95_low"],
             report["bootstrap"]["expected_gain_ci95_high"], report["bootstrap"]["valid_precision_resamples"],
             report["candidate_val_loss"], report["parent_val_loss"], report["baseline_mode"]), flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
