"""Round-23 held-out TEST fidelity screen for matched V-STOP labels (screen GO licenses only the cell)."""
import argparse
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import vstop_common as common  # noqa: E402
import phase_model  # noqa: E402

CLIP = 5.0
LOCKED_HYPER = {"seed": 1, "epochs": 10, "lr": 1e-3, "weight_decay": 1e-2, "batch": 64}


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
    meta, params = phase_model.load_exported(os.path.join(policy_root, "STANDARD_ACTION"))
    if (meta.get("decisionType") != "STANDARD_ACTION" or int(meta.get("obsSize", -1)) != common.OBS_SIZE
            or int(meta.get("candFeatures", -1)) != common.CAND_FEATURES
            or list(meta.get("hidden", [])) != [256, 128]
            or abs(float(meta.get("clip", -1)) - CLIP) > 1e-9
            or int(meta.get("weightsCount", -1)) != common.EXPECTED_WEIGHTS_COUNT
            or meta.get("modelHash") != common.MODEL_HASH or meta.get("schemaHash") != common.SCHEMA_HASH):
        raise common.ValidationError("STANDARD_ACTION head metadata mismatch at %s" % policy_root)
    return meta, params


def non_target_heads_byte_equal(parent, candidate):
    pdirs = sorted(d for d in os.listdir(parent) if os.path.isdir(os.path.join(parent, d)) and d != "STANDARD_ACTION")
    cdirs = sorted(d for d in os.listdir(candidate) if os.path.isdir(os.path.join(candidate, d)) and d != "STANDARD_ACTION")
    if pdirs != cdirs or len(pdirs) != 13:
        return False
    for name in pdirs:
        for base, dirs, files in os.walk(os.path.join(parent, name)):
            dirs.sort()
            for fn in sorted(files):
                src = os.path.join(base, fn)
                rel = os.path.relpath(src, parent)
                dst = os.path.join(candidate, rel)
                if not os.path.exists(dst):
                    return False
                with open(src, "rb") as f1, open(dst, "rb") as f2:
                    if f1.read() != f2.read():
                        return False
    return True


def predict_and_logits(meta, params, rows, indices):
    preds = []
    logits_list = []
    for i in indices:
        r = rows[int(i)]
        logits = np.asarray(phase_model.numpy_forward(params, float(meta.get("clip", CLIP)),
                                                      np.asarray(r["observation"], dtype=np.float64),
                                                      np.asarray(r["menuFeatures"], dtype=np.float64)),
                            dtype=np.float64)
        if logits.shape[0] != int(r["count"]) or not np.isfinite(logits).all():
            raise common.ValidationError("non-finite/wrong-shape logits")
        logits_list.append(logits)
        preds.append(bool(int(np.argmax(logits)) == int(r["stopIndex"])))
    return np.asarray(preds, dtype=bool), logits_list


def val_pair_loss(meta, params, rows, indices):
    if len(indices) == 0:
        raise common.ValidationError("empty VAL split")
    total = 0.0
    for i in indices:
        r = rows[int(i)]
        if not (0 <= int(r["stopIndex"]) < int(r["count"]) and 0 <= int(r["bestActIndex"]) < int(r["count"])):
            raise common.ValidationError("target index bounds")
        logits = np.asarray(phase_model.numpy_forward(params, float(meta.get("clip", CLIP)),
                                                      np.asarray(r["observation"], dtype=np.float64),
                                                      np.asarray(r["menuFeatures"], dtype=np.float64)),
                            dtype=np.float64)
        z = float(logits[int(r["stopIndex"])] - logits[int(r["bestActIndex"])])
        y = 1.0 if r["labelStop"] else 0.0
        total += float(np.logaddexp(0.0, z) - y * z)
    return total / len(indices)


def verify_metrics(metrics, args, pmeta, pparams, cmeta, cparams, rows, manifest):
    if not isinstance(metrics, dict) or metrics.get("type") != "vstop_policy_metrics" \
            or metrics.get("schema") != 1 or metrics.get("trainer") != "train_vstop_policy" \
            or metrics.get("objective") != "binary_vstop_vs_best_act_logistic":
        raise common.ValidationError("vstop_metrics header mismatch")
    if metrics.get("labels_path") != args.labels:
        raise common.ValidationError("vstop_metrics labels_path mismatch")
    if metrics.get("label_sha256") != common.file_sha256(args.labels):
        raise common.ValidationError("vstop_metrics label_sha256 mismatch")
    if metrics.get("gap_kind") != "matched_symmetric_stop" or abs(float(metrics.get("gap_threshold", 1)) - 0.0) > 1e-12:
        raise common.ValidationError("vstop_metrics gap_kind/threshold mismatch")
    if metrics.get("hyperparams") != LOCKED_HYPER:
        raise common.ValidationError("vstop_metrics hyperparams mismatch")
    try:
        common.check_manifest_equal(manifest, metrics.get("split_manifest"))
    except common.ValidationError as error:
        raise common.ValidationError("vstop_metrics manifest mismatch: %s" % error)
    model = metrics.get("model")
    if not isinstance(model, dict):
        raise common.ValidationError("vstop_metrics model missing")
    for key in ("decisionType", "modelHash", "schemaHash", "obsSize", "candFeatures", "hidden", "clip", "weightsCount"):
        if model.get(key) != cmeta.get(key):
            raise common.ValidationError("vstop_metrics model.%s mismatch" % key)
    if metrics.get("parent_weightsSha256") != pmeta.get("weightsSha256") \
            or metrics.get("candidate_weightsSha256") != cmeta.get("weightsSha256"):
        raise common.ValidationError("vstop_metrics weights hash mismatch")
    if metrics.get("parent_heads_tree_sha256") != heads_tree_hash(args.parent_policy) \
            or metrics.get("candidate_heads_tree_sha256") != heads_tree_hash(args.candidate_policy) \
            or metrics.get("parent_heads_tree_sha256_before") != metrics.get("parent_heads_tree_sha256"):
        raise common.ValidationError("vstop_metrics tree hash mismatch")
    if metrics.get("non_target_heads_byte_equal") is not True or metrics.get("frozen_mean_std_equal") is not True:
        raise common.ValidationError("vstop_metrics flags not true")
    if not non_target_heads_byte_equal(args.parent_policy, args.candidate_policy):
        raise common.ValidationError("non-target heads not byte-identical")
    for key in ("mean", "std"):
        if not np.array_equal(np.asarray(pparams[key], dtype=np.float32), np.asarray(cparams[key], dtype=np.float32)):
            raise common.ValidationError("candidate %s buffer differs from parent" % key)
    if "ce_metrics.json" in os.listdir(args.candidate_policy) or os.path.exists(os.path.join(args.candidate_policy, "ce_metrics.json")):
        raise common.ValidationError("stale ce_metrics.json in candidate policy")
    info_path = os.path.join(args.candidate_policy, "MODEL_INFO.json")
    if not os.path.exists(info_path):
        raise common.ValidationError("MODEL_INFO.json missing")
    with open(info_path, encoding="utf-8") as handle:
        info = json.load(handle)
    checks_info = {
        "trainer": "train_vstop_policy", "objective": "binary_vstop_vs_best_act_logistic",
        "type": "STANDARD_ACTION", "decision_type": "STANDARD_ACTION",
        "gap_kind": "matched_symmetric_stop", "gap_threshold": 0.0,
        "schemaHash": common.SCHEMA_HASH, "modelHash": common.MODEL_HASH,
        "data": args.labels, "base": args.parent_policy,
    }
    for key, want in checks_info.items():
        if info.get(key) != want:
            raise common.ValidationError("MODEL_INFO.%s mismatch" % key)
    for key in ("seed", "epochs", "lr", "weight_decay", "batch"):
        if info.get(key) != LOCKED_HYPER[key]:
            raise common.ValidationError("MODEL_INFO.%s mismatch" % key)
    if info.get("prev") != "C:/ares/runs/zero_cycle8/policy":
        raise common.ValidationError("MODEL_INFO.prev must be C:/ares/runs/zero_cycle8/policy")
    if not os.path.exists(os.path.join(args.candidate_policy, "DONE")):
        raise common.ValidationError("candidate DONE missing")
    if not os.path.exists(os.path.join(args.candidate_policy, "vstop_metrics.json")):
        raise common.ValidationError("vstop_metrics.json missing")
    try:
        fwd = float(metrics.get("forward_equivalence_max_abs_diff"))
    except (TypeError, ValueError):
        raise common.ValidationError("forward_equivalence_max_abs_diff missing")
    if not math.isfinite(fwd) or fwd > 1e-4:
        raise common.ValidationError("forward equivalence > 1e-4")
    if not isinstance(metrics.get("history"), list) or len(metrics["history"]) != LOCKED_HYPER["epochs"]:
        raise common.ValidationError("metrics history wrong length")
    best_epoch = metrics.get("best_epoch")
    if not isinstance(best_epoch, int) or not (1 <= best_epoch <= LOCKED_HYPER["epochs"]):
        raise common.ValidationError("metrics best_epoch invalid")
    if metrics.get("best_epoch") != info.get("best_epoch"):
        raise common.ValidationError("MODEL_INFO/METRICS best_epoch mismatch")


def screen(args):
    if not os.path.exists(args.labels):
        raise common.ValidationError("labels not found: %s" % args.labels)
    with open(args.labels, encoding="utf-8") as handle:
        doc = json.load(handle)
    common.validate_labels(doc)
    with open(args.preflight, encoding="utf-8") as handle:
        preflight_doc = json.load(handle)
    policy = common.validate_preflight(preflight_doc)
    rows = doc["rows"]
    manifest = common.split_manifest(rows)
    splits = common.split_indices(rows)
    val_idx, test_idx = splits["val"], splits["test"]
    pmeta, pparams = load_head(args.parent_policy)
    cmeta, cparams = load_head(args.candidate_policy)
    metrics_path = os.path.join(args.candidate_policy, "vstop_metrics.json")
    if not os.path.exists(metrics_path):
        raise common.ValidationError("vstop_metrics.json missing")
    with open(metrics_path, encoding="utf-8") as handle:
        metrics = json.load(handle)
    verify_metrics(metrics, args, pmeta, pparams, cmeta, cparams, rows, manifest)
    if len(test_idx) < 500:
        raise common.ValidationError("TEST rows %d < 500" % len(test_idx))
    test_stops = sum(1 for i in test_idx if rows[int(i)]["labelStop"])
    test_acts = len(test_idx) - test_stops
    if test_stops < 20 or test_acts < 20:
        raise common.ValidationError("TEST class floors violated: n_stop=%d n_act=%d" % (test_stops, test_acts))
    parent_val = val_pair_loss(pmeta, pparams, rows, val_idx)
    candidate_val = val_pair_loss(cmeta, cparams, rows, val_idx)
    for name, recorded, recomputed in (
            ("parent_val_loss", metrics.get("parent_val_loss"), parent_val),
            ("candidate_val_loss", metrics.get("candidate_val_loss"), candidate_val)):
        if not isinstance(recorded, (int, float)) or not math.isfinite(float(recorded)):
            raise common.ValidationError("metrics %s non-finite" % name)
        if abs(float(recorded) - float(recomputed)) > 1e-3:
            raise common.ValidationError("metrics %s stale/mismatch: %.6f vs %.6f"
                                         % (name, float(recorded), float(recomputed)))
    parent_pred, _ = predict_and_logits(pmeta, pparams, rows, test_idx)
    cand_pred, _ = predict_and_logits(cmeta, cparams, rows, test_idx)
    parent_stop_count = int(parent_pred.sum())
    parent_stop_rate = parent_stop_count / float(len(test_idx))
    if parent_stop_rate > policy["tolerance"]:
        raise common.ValidationError("parent TEST STOP rate %.6f > tol %.6f"
                                     % (parent_stop_rate, policy["tolerance"]))
    y = np.asarray([bool(rows[int(i)]["labelStop"]) for i in test_idx], dtype=bool)
    n_pred = int(cand_pred.sum())
    n_test = len(test_idx)
    tp = int(np.sum(cand_pred & y))
    fp = int(np.sum(cand_pred & ~y))
    fn = int(np.sum(~cand_pred & y))
    tn = n_test - tp - fp - fn
    precision = tp / float(tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / float(tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2.0 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    stop_rate = n_pred / float(n_test)
    teacher_share = float(np.mean(y))
    flips = int(np.sum(cand_pred != parent_pred))
    precision_floor = max(0.50, teacher_share + 0.10)
    checks = {
        "candidate_val_loss_lt_parent": bool(candidate_val < parent_val),
        "candidate_stop_rate_0.02_0.50": bool(0.02 <= stop_rate <= 0.50),
        "n_predicted_stop_ge_20": bool(n_pred >= 20),
        "precision_ge_floor": bool(precision >= precision_floor),
        "recall_ge_0.20": bool(recall >= 0.20),
        "f1_ge_0.25": bool(f1 >= 0.25),
        "flip_count_ge_20": bool(flips >= 20),
    }
    verdict, code = ("GO", 0) if all(checks.values()) else ("NO_GO", 3)
    return {
        "verdict": verdict, "code": code, "checks": checks,
        "test_rows": n_test, "teacher_stop_share": teacher_share, "teacher_stop_count": int(y.sum()),
        "parent_stop_count": parent_stop_count, "parent_stop_rate": parent_stop_rate,
        "parent_stop_rate_tolerance": policy["tolerance"],
        "candidate_stop_count": n_pred, "candidate_stop_rate": stop_rate,
        "precision": precision, "recall": recall, "f1": f1, "precision_floor": precision_floor,
        "tp": tp, "fp": fp, "fn": fn, "tn": tn, "flip_count_vs_parent": flips,
        "val_loss_parent_recomputed": parent_val, "val_loss_candidate_recomputed": candidate_val,
        "baseline_mode": policy["baseline_mode"], "tolerance": policy["tolerance"],
        "labels": args.labels, "label_sha256": common.file_sha256(args.labels),
        "parent_policy": args.parent_policy, "candidate_policy": args.candidate_policy,
        "split_manifest": manifest, "label_counters": doc["counters"],
    }, code


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--labels", required=True)
    parser.add_argument("--parent-policy", required=True)
    parser.add_argument("--candidate-policy", required=True)
    parser.add_argument("--preflight", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    try:
        out = common.check_c_out(args.out)
    except SystemExit as error:
        print("vstop_screen: %s" % error, flush=True)
        return 1
    if os.path.exists(out):
        print("vstop_screen: refusing overwrite, output exists: %s" % out, flush=True)
        return 1
    try:
        report, code = screen(args)
    except (ValueError, KeyError, TypeError, common.ValidationError, OSError) as error:
        print("vstop_screen: VOID %s" % error, flush=True)
        return 1
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=1)
    print("[VSTOP-SCREEN] verdict=%s code=%d test=%d teacherShare=%.4f candidateStop=%d rate=%.4f "
          "precision=%.4f recall=%.4f f1=%.4f flips=%d valLoss=%.6f<%.6f"
          % (report["verdict"], code, report["test_rows"], report["teacher_stop_share"],
             report["candidate_stop_count"], report["candidate_stop_rate"], report["precision"],
             report["recall"], report["f1"], report["flip_count_vs_parent"],
             report["val_loss_candidate_recomputed"], report["val_loss_parent_recomputed"]), flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
