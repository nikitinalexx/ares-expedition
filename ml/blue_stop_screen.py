"""Round 29 C.4/C.7 held-out TEST fidelity + non-STOP screen for the retrained blue policy head (torch-free)."""
import argparse
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import blue_stop_common as common  # noqa: E402
import phase_model  # noqa: E402

SCRIPT = "blue_stop_screen"
LOCKED_HYPER = {"seed": 1, "epochs": 10, "lr": 1e-3, "weight_decay": 1e-2, "batch": 64}
OUTCOME_PATH = "C:/ares/tmp/coplan29/blue_stop_outcome.json"


def check_c_out(path):
    return common.check_coplan29_path(path, SCRIPT)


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
    meta, params = phase_model.load_exported(os.path.join(policy_root, common.TYPE))
    want = {
        "kind": "phase_mlp", "decisionType": common.TYPE, "schemaHash": common.BLUE_SCHEMA_HASH,
        "modelHash": common.BLUE_MODEL_HASH, "obsSize": common.OBS_SIZE,
        "candFeatures": common.CAND_FEATURES, "hidden": common.BLUE_HIDDEN,
        "weightsCount": common.BLUE_WEIGHTS_COUNT,
    }
    for key, value in want.items():
        if meta.get(key) != value:
            raise common.ValidationError("blue head metadata %s=%r != %r at %s"
                                         % (key, meta.get(key), value, policy_root))
    if abs(float(meta.get("clip", -1)) - common.BLUE_CLIP) > 1e-9:
        raise common.ValidationError("blue head clip mismatch at %s" % policy_root)
    return meta, params


def non_target_heads_byte_equal(parent, candidate):
    pdirs = sorted(d for d in os.listdir(parent) if os.path.isdir(os.path.join(parent, d)) and d != common.TYPE)
    cdirs = sorted(d for d in os.listdir(candidate) if os.path.isdir(os.path.join(candidate, d)) and d != common.TYPE)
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


def logits_for(meta, params, row):
    logits = np.asarray(phase_model.numpy_forward(params, float(meta.get("clip", common.BLUE_CLIP)),
                                                  np.asarray(row["observation"], dtype=np.float64),
                                                  np.asarray(row["menuFeatures"], dtype=np.float64)),
                        dtype=np.float64)
    if logits.shape[0] != int(row["count"]) or not np.isfinite(logits).all():
        raise common.ValidationError("non-finite/wrong-shape logits")
    return logits


def val_pair_loss(meta, params, rows, indices):
    if len(indices) == 0:
        raise common.ValidationError("empty VAL split")
    total = 0.0
    for i in indices:
        r = rows[int(i)]
        if not (0 <= int(r["stopIndex"]) < int(r["count"]) and 0 <= int(r["bestActIndex"]) < int(r["count"])):
            raise common.ValidationError("target index bounds")
        logits = logits_for(meta, params, r)
        z = float(logits[int(r["stopIndex"])] - logits[int(r["bestActIndex"])])
        y = 1.0 if r["labelStop"] else 0.0
        total += float(np.logaddexp(0.0, z) - y * z)
    return total / len(indices)


def load_probe(args, labels_sha):
    if not os.path.exists(args.probe):
        raise common.ValidationError("probe report not found: %s" % args.probe)
    try:
        with open(args.probe, encoding="utf-8") as handle:
            probe = json.load(handle)
    except (OSError, ValueError) as error:
        raise common.ValidationError("invalid probe JSON: %s" % error)
    if not isinstance(probe, dict) or probe.get("type") != "blue_stop_probe" \
            or probe.get("schema") != "blue_stop_probe_v1":
        raise common.ValidationError("probe schema invalid")
    if probe.get("verdict") != "GO" or probe.get("code") != 0:
        raise common.ValidationError("probe verdict/code not GO/0")
    if probe.get("labels_path") != args.labels:
        raise common.ValidationError("probe labels_path mismatch")
    if probe.get("file_sha256") != labels_sha:
        raise common.ValidationError("probe file_sha256 mismatch")
    if not isinstance(probe.get("liveness_checks"), dict) or not all(probe["liveness_checks"].values()):
        raise common.ValidationError("probe liveness checks not all true")
    if not isinstance(probe.get("contrast_checks"), dict) or not all(probe["contrast_checks"].values()):
        raise common.ValidationError("probe contrast checks not all true")
    return probe


def load_outcome(args, labels_sha):
    if not os.path.exists(args.outcome_report):
        raise common.ValidationError("outcome report not found: %s" % args.outcome_report)
    try:
        with open(args.outcome_report, encoding="utf-8") as handle:
            report = json.load(handle)
    except (OSError, ValueError) as error:
        raise common.ValidationError("invalid outcome report JSON: %s" % error)
    if not isinstance(report, dict) or report.get("type") != "blue_stop_outcome_validate" \
            or report.get("schema") != "blue_stop_outcome_validate_v1":
        raise common.ValidationError("outcome report schema invalid")
    if report.get("verdict") != "TEACHER_GO" or report.get("code") != 0:
        raise common.ValidationError("outcome report verdict/code not TEACHER_GO/0")
    want = {"positions": 240, "worlds": 16, "seed0": 4910000, "minTurn": 1, "maxTurn": 20, "threads": 14}
    if report.get("config") != want:
        raise common.ValidationError("outcome report config mismatch")
    if not os.path.exists(OUTCOME_PATH):
        raise common.ValidationError("locked outcome file missing: %s" % OUTCOME_PATH)
    sha = common.file_sha256(OUTCOME_PATH)
    if report.get("outcome_sha256") != sha:
        raise common.ValidationError("outcome report outcome_sha256 mismatch")
    if not isinstance(report.get("bars"), dict) or not all(report["bars"].values()):
        raise common.ValidationError("outcome report bars not all true")
    return report, sha


def load_preflight(path):
    if not os.path.exists(path):
        raise common.ValidationError("preflight not found: %s" % path)
    try:
        with open(path, encoding="utf-8") as handle:
            doc = json.load(handle)
        common.validate_prevalence(doc)
    except (OSError, ValueError, common.ValidationError) as error:
        raise common.ValidationError("invalid preflight: %s" % error)
    c = doc["counters"]
    if int(c["countGe2Menus"]) <= 0 or int(c["countGe2StopPresentMenus"]) <= 0:
        raise common.ValidationError("preflight count>=2 floor failed")
    if int(c["parentStopArgmaxGe2Menus"]) != 0 or int(c["policyStopGe2Menus"]) != 0:
        raise common.ValidationError("preflight parentStopArgmaxGe2Menus != 0")
    if int(c["deployedStopGe2Menus"]) <= 0:
        raise common.ValidationError("preflight deployedStopGe2Menus <= 0")
    return doc


def verify_metrics(metrics, args, pmeta, pparams, cmeta, cparams, rows, manifest, labels_sha,
                   probe_sha, outcome_report_sha, outcome_sha):
    if not isinstance(metrics, dict) or metrics.get("type") != "blue_stop_policy_metrics" \
            or metrics.get("schema") != 1 or metrics.get("trainer") != "train_blue_stop_policy" \
            or metrics.get("objective") != "binary_blue_stop_vs_best_act_logistic":
        raise common.ValidationError("blue_stop_metrics header mismatch")
    if metrics.get("labels_path") != args.labels or metrics.get("label_sha256") != labels_sha:
        raise common.ValidationError("metrics labels mismatch")
    if metrics.get("probe_path") != args.probe or metrics.get("probe_sha256") != probe_sha \
            or metrics.get("probe_verdict") != "GO" or metrics.get("probe_code") != 0:
        raise common.ValidationError("metrics probe linkage mismatch")
    if metrics.get("outcome_report_path") != args.outcome_report \
            or metrics.get("outcome_report_sha256") != outcome_report_sha \
            or metrics.get("outcome_verdict") != "TEACHER_GO" or metrics.get("outcome_code") != 0:
        raise common.ValidationError("metrics outcome-report linkage mismatch")
    if metrics.get("outcome_path") != OUTCOME_PATH or metrics.get("outcome_sha256") != outcome_sha:
        raise common.ValidationError("metrics outcome hash linkage mismatch")
    if metrics.get("preflight_path") != args.preflight:
        raise common.ValidationError("metrics preflight path mismatch")
    if metrics.get("gap_kind") != "matched_symmetric_stop" \
            or abs(float(metrics.get("gap_threshold", 1)) - 0.0) > 1e-12:
        raise common.ValidationError("metrics gap_kind/threshold mismatch")
    if metrics.get("hyperparams") != LOCKED_HYPER:
        raise common.ValidationError("metrics hyperparams mismatch")
    try:
        common.check_manifest_equal(manifest, metrics.get("split_manifest"))
    except common.ValidationError as error:
        raise common.ValidationError("metrics manifest mismatch: %s" % error)
    model = metrics.get("model")
    if not isinstance(model, dict):
        raise common.ValidationError("metrics model missing")
    for key in ("decisionType", "modelHash", "schemaHash", "obsSize", "candFeatures", "hidden", "clip",
                "weightsCount", "weightsSha256"):
        if model.get(key) != cmeta.get(key):
            raise common.ValidationError("metrics model.%s mismatch" % key)
    if metrics.get("parent_weightsSha256") != pmeta.get("weightsSha256") \
            or metrics.get("candidate_weightsSha256") != cmeta.get("weightsSha256"):
        raise common.ValidationError("metrics weights hash mismatch")
    if pmeta.get("weightsSha256") == cmeta.get("weightsSha256"):
        raise common.ValidationError("candidate weights identical to parent")
    p_tree = heads_tree_hash(args.parent_policy)
    c_tree = heads_tree_hash(args.candidate_policy)
    if metrics.get("parent_heads_tree_sha256") != p_tree \
            or metrics.get("parent_heads_tree_sha256_before") != p_tree \
            or metrics.get("candidate_heads_tree_sha256") != c_tree:
        raise common.ValidationError("metrics heads tree hash mismatch")
    if metrics.get("non_target_heads_byte_equal") is not True \
            or metrics.get("frozen_mean_std_equal") is not True:
        raise common.ValidationError("metrics flags not true")
    if not non_target_heads_byte_equal(args.parent_policy, args.candidate_policy):
        raise common.ValidationError("non-target policy heads not byte-identical")
    for key in ("mean", "std"):
        if not np.array_equal(np.asarray(pparams[key], dtype=np.float32),
                              np.asarray(cparams[key], dtype=np.float32)):
            raise common.ValidationError("candidate %s buffer differs from parent" % key)
    if os.path.exists(os.path.join(args.candidate_policy, "ce_metrics.json")):
        raise common.ValidationError("stale ce_metrics.json in candidate policy")
    info_path = os.path.join(args.candidate_policy, "MODEL_INFO.json")
    if not os.path.exists(info_path):
        raise common.ValidationError("MODEL_INFO.json missing")
    with open(info_path, encoding="utf-8") as handle:
        info = json.load(handle)
    checks_info = {
        "trainer": "train_blue_stop_policy", "objective": "binary_blue_stop_vs_best_act_logistic",
        "type": common.TYPE, "decision_type": common.TYPE,
        "data": args.labels, "base": args.parent_policy,
        "schemaHash": common.BLUE_SCHEMA_HASH, "modelHash": common.BLUE_MODEL_HASH,
        "gap_kind": "matched_symmetric_stop", "gap_threshold": 0.0, "prev": common.PARENT_PREV,
        "probe_path": args.probe, "probe_sha256": probe_sha,
        "outcome_report_path": args.outcome_report,
        "outcome_report_sha256": outcome_report_sha, "outcome_sha256": outcome_sha,
        "preflight_path": args.preflight,
    }
    for key, want in checks_info.items():
        if info.get(key) != want:
            raise common.ValidationError("MODEL_INFO.%s mismatch" % key)
    for key in ("seed", "epochs", "lr", "weight_decay", "batch"):
        if info.get(key) != LOCKED_HYPER[key]:
            raise common.ValidationError("MODEL_INFO.%s mismatch" % key)
    if not os.path.exists(os.path.join(args.candidate_policy, "DONE")):
        raise common.ValidationError("candidate DONE missing")
    metrics_path = os.path.join(args.candidate_policy, "blue_stop_metrics.json")
    if not os.path.exists(metrics_path):
        raise common.ValidationError("blue_stop_metrics.json missing")
    if not isinstance(metrics.get("history"), list) or len(metrics["history"]) != LOCKED_HYPER["epochs"]:
        raise common.ValidationError("metrics history wrong length")
    best_epoch = metrics.get("best_epoch")
    if not isinstance(best_epoch, int) or not (1 <= best_epoch <= LOCKED_HYPER["epochs"]):
        raise common.ValidationError("metrics best_epoch invalid")
    if metrics.get("best_epoch") != info.get("best_epoch"):
        raise common.ValidationError("MODEL_INFO/METRICS best_epoch mismatch")
    try:
        fwd = float(metrics.get("forward_equivalence_max_abs_diff"))
    except (TypeError, ValueError):
        raise common.ValidationError("forward_equivalence_max_abs_diff missing")
    if not math.isfinite(fwd) or fwd > 1e-4:
        raise common.ValidationError("forward equivalence > 1e-4")
    return info


def screen(args):
    if not os.path.exists(args.labels):
        raise common.ValidationError("labels not found: %s" % args.labels)
    with open(args.labels, encoding="utf-8") as handle:
        doc = json.load(handle)
    common.validate_blue_labels(doc)
    labels_sha = common.file_sha256(args.labels)
    probe = load_probe(args, labels_sha)
    probe_sha = common.file_sha256(args.probe)
    outcome_report, outcome_sha = load_outcome(args, labels_sha)
    outcome_report_sha = common.file_sha256(args.outcome_report)
    preflight_doc = load_preflight(args.preflight)
    rows = doc["rows"]
    manifest = common.split_manifest(rows)
    splits = common.split_indices(rows)
    val_idx, test_idx = splits["val"], splits["test"]
    pmeta, pparams = load_head(args.parent_policy)
    cmeta, cparams = load_head(args.candidate_policy)
    metrics_path = os.path.join(args.candidate_policy, "blue_stop_metrics.json")
    if not os.path.exists(metrics_path):
        raise common.ValidationError("blue_stop_metrics.json missing")
    with open(metrics_path, encoding="utf-8") as handle:
        metrics = json.load(handle)
    info = verify_metrics(metrics, args, pmeta, pparams, cmeta, cparams, rows, manifest, labels_sha,
                          probe_sha, outcome_report_sha, outcome_sha)
    if len(test_idx) < 500:
        raise common.ValidationError("TEST rows %d < 500" % len(test_idx))
    y = np.asarray([bool(rows[int(i)]["labelStop"]) for i in test_idx], dtype=bool)
    n_test = len(test_idx)
    n_stop = int(y.sum())
    n_act = int(n_test - n_stop)
    if n_stop < 20 or n_act < 20:
        raise common.ValidationError("TEST class floors violated: n_stop=%d n_act=%d" % (n_stop, n_act))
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
    # Score TEST rows once per policy.
    parent_pred = []
    cand_pred = []
    cand_argmax = []
    parent_argmax = []
    for i in test_idx:
        r = rows[int(i)]
        pl = logits_for(pmeta, pparams, r)
        cl = logits_for(cmeta, cparams, r)
        pai = int(np.argmax(pl))
        cai = int(np.argmax(cl))
        parent_argmax.append(pai)
        cand_argmax.append(cai)
        parent_pred.append(pai == int(r["stopIndex"]))
        cand_pred.append(cai == int(r["stopIndex"]))
    parent_pred = np.asarray(parent_pred, dtype=bool)
    cand_pred = np.asarray(cand_pred, dtype=bool)
    parent_stop_count = int(parent_pred.sum())
    candidate_stop_count = int(cand_pred.sum())
    candidate_stop_rate = candidate_stop_count / float(n_test)
    tp = int(np.sum(cand_pred & y))
    fp = int(np.sum(cand_pred & ~y))
    fn = int(np.sum(~cand_pred & y))
    tn = n_test - tp - fp - fn
    precision = tp / float(tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / float(tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2.0 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    teacher_share_test = float(np.mean(y))
    teacher_share_overall = float(np.mean([bool(r["labelStop"]) for r in rows]))
    flips = int(np.sum(cand_pred != parent_pred))
    precision_floor = max(0.50, teacher_share_test + 0.10)
    # Non-STOP fidelity on teacher-ACT rows (labelStop=false).
    act_pos = [k for k, i in enumerate(test_idx) if not rows[int(i)]["labelStop"]]
    n_act_rows = len(act_pos)
    if n_act_rows != n_act:
        raise common.ValidationError("n_act mismatch")
    parent_top1_agree = sum(1 for k in act_pos if cand_argmax[k] == parent_argmax[k]) / float(n_act_rows)
    cand_best_rate = sum(1 for k in act_pos if cand_argmax[k] == int(rows[int(test_idx[k])]["bestActIndex"])) \
        / float(n_act_rows)
    parent_best_rate = sum(1 for k in act_pos if parent_argmax[k] == int(rows[int(test_idx[k])]["bestActIndex"])) \
        / float(n_act_rows)
    extra_stop_rate = sum(1 for k in act_pos if cand_pred[k]) / float(n_act_rows)
    nonstop = {
        "nonstop_parent_top1_agreement": float(parent_top1_agree),
        "nonstop_best_act_top1_rate_candidate": float(cand_best_rate),
        "nonstop_best_act_top1_rate_parent": float(parent_best_rate),
        "extra_stop_rate_on_teacher_act": float(extra_stop_rate),
    }
    checks = {
        "val_pair_loss_candidate_lt_parent": bool(candidate_val < parent_val),
        "test_rows_ge_500": bool(n_test >= 500),
        "test_n_stop_ge_20": bool(n_stop >= 20),
        "test_n_act_ge_20": bool(n_act >= 20),
        "parent_test_stop_count_eq_0": bool(parent_stop_count == 0),
        "candidate_test_stop_count_ge_20": bool(candidate_stop_count >= 20),
        "candidate_stop_rate_0.02_0.50": bool(0.02 <= candidate_stop_rate <= 0.50),
        "precision_ge_floor": bool(precision >= precision_floor),
        "recall_ge_0.20": bool(recall >= 0.20),
        "f1_ge_0.25": bool(f1 >= 0.25),
        "flips_ge_20_and_consistent": bool(flips >= 20 and flips == candidate_stop_count),
        "nonstop_parent_top1_agreement_ge_0.75": bool(parent_top1_agree >= 0.75),
        "nonstop_best_act_floor": bool(cand_best_rate >= parent_best_rate - 0.05),
        "extra_stop_rate_on_teacher_act_le_0.10": bool(extra_stop_rate <= 0.10),
    }
    verdict, code = ("GO", 0) if all(checks.values()) else ("NO_GO", 3)
    report = {
        "type": "blue_stop_screen",
        "schema": "blue_stop_screen_v1",
        "verdict": verdict,
        "code": code,
        "labels_path": args.labels,
        "label_sha256": labels_sha,
        "probe_path": args.probe,
        "probe_sha256": probe_sha,
        "outcome_report_path": args.outcome_report,
        "outcome_report_sha256": outcome_report_sha,
        "test_rows": n_test,
        "test_stop_count": n_stop,
        "teacher_stop_share_test": teacher_share_test,
        "teacher_stop_share_overall": teacher_share_overall,
        "precision": float(precision),
        "precision_floor": float(precision_floor),
        "recall": float(recall),
        "f1": float(f1),
        "candidate_stop_count": candidate_stop_count,
        "candidate_stop_rate": float(candidate_stop_rate),
        "flips": flips,
        "confusion": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
        "val_pair_loss": {
            "parent": float(parent_val), "candidate": float(candidate_val),
            "recomputed": {"parent": float(parent_val), "candidate": float(candidate_val)},
            "recorded": {"parent": float(metrics.get("parent_val_loss")),
                         "candidate": float(metrics.get("candidate_val_loss"))},
            "mismatch": {"parent": abs(float(metrics.get("parent_val_loss")) - parent_val),
                         "candidate": abs(float(metrics.get("candidate_val_loss")) - candidate_val)},
        },
        "nonstop": nonstop,
        "checks": checks,
        "split_manifest": manifest,
        "hashes": {"label_sha256": labels_sha, "probe_sha256": probe_sha,
                   "outcome_report_sha256": outcome_report_sha, "outcome_sha256": outcome_sha,
                   "metrics_sha256": common.file_sha256(metrics_path),
                   "parent_heads_tree_sha256": heads_tree_hash(args.parent_policy),
                   "candidate_heads_tree_sha256": heads_tree_hash(args.candidate_policy)},
    }
    return report, code


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--labels", required=True)
    parser.add_argument("--probe", required=True)
    parser.add_argument("--outcome-report", required=True)
    parser.add_argument("--parent-policy", required=True)
    parser.add_argument("--candidate-policy", required=True)
    parser.add_argument("--preflight", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    try:
        out = check_c_out(args.out)
    except SystemExit as error:
        print("%s: %s" % (SCRIPT, error), flush=True)
        return 1
    if os.path.exists(out):
        print("%s: refusing overwrite, output exists: %s" % (SCRIPT, out), flush=True)
        return 1
    try:
        report, code = screen(args)
    except (ValueError, KeyError, TypeError, common.ValidationError, OSError) as error:
        print("%s: VOID %s" % (SCRIPT, error), flush=True)
        return 1
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=1)
    print("[BLUE-STOP-SCREEN] verdict=%s code=%d test=%d candStop=%d rate=%.4f precision=%.4f "
          "recall=%.4f f1=%.4f flips=%d nonstop=%s"
          % (report["verdict"], code, report["test_rows"], report["candidate_stop_count"],
             report["candidate_stop_rate"], report["precision"], report["recall"], report["f1"],
             report["flips"], json.dumps(report["nonstop"])), flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
