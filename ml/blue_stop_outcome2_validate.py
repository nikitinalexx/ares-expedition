"""Round 30 C.3/B.3/B.5 locked validator for STOP-stratified blue paired outcome (torch-free)."""
import argparse
import hashlib
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import blue_stop_outcome2_common as common  # noqa: E402

SCRIPT = "blue_stop_outcome2_validate"
ValidationError = common.ValidationError
BOOTSTRAP_N = 4000
BOOTSTRAP_DIFF_SEED = 49220
BOOTSTRAP_STOP_SEED = 49221
BAR_MEAN_STOP = 0.5
BAR_DIFF = 1.0
BAR_AUC_WEIGHTED = 0.55
Z975 = 1.959963984540054
Z80 = 0.8416212335729143


def check_c_out(path):
    return common.check_coplan30_path(path, SCRIPT)


def _bootstrap_diff(delta_stop, delta_act, n_boot=BOOTSTRAP_N, seed=BOOTSTRAP_DIFF_SEED):
    rng = np.random.default_rng(int(seed))
    out = np.empty(n_boot, dtype=np.float64)
    for b in range(n_boot):
        s = delta_stop[rng.integers(0, len(delta_stop), size=len(delta_stop))]
        a = delta_act[rng.integers(0, len(delta_act), size=len(delta_act))]
        out[b] = float(np.mean(s) - np.mean(a))
    return {"mean": float(np.mean(out)), "ci_low": float(np.percentile(out, 2.5, method="linear")),
            "ci_high": float(np.percentile(out, 97.5, method="linear")), "n_boot": int(n_boot),
            "seed": int(seed)}


def _bootstrap_stop(delta_stop, n_boot=BOOTSTRAP_N, seed=BOOTSTRAP_STOP_SEED):
    rng = np.random.default_rng(int(seed))
    out = np.empty(n_boot, dtype=np.float64)
    for b in range(n_boot):
        s = delta_stop[rng.integers(0, len(delta_stop), size=len(delta_stop))]
        out[b] = float(np.mean(s))
    return {"mean": float(np.mean(out)), "ci_low": float(np.percentile(out, 2.5, method="linear")),
            "ci_high": float(np.percentile(out, 97.5, method="linear")), "n_boot": int(n_boot),
            "seed": int(seed)}


def _phi(x):
    return 0.5 * (1.0 + math.erf(float(x) / math.sqrt(2.0)))


def _stratum_liveness(rows):
    def block(subset):
        seats = {str(s): sum(1 for r in subset if int(r["seat"]) == s) for s in (0, 1)}
        return {"rows": len(subset), "seats": seats,
                "turn_le_8": sum(1 for r in subset if int(r["turn"]) <= 8),
                "turn_ge_9": sum(1 for r in subset if int(r["turn"]) >= 9)}
    return {"STOP": block([r for r in rows if r["stratum"] == "STOP"]),
            "ACT": block([r for r in rows if r["stratum"] == "ACT"]),
            "all": block(rows)}


def analyse(doc, outcome_path=None, outcome_sha=None):
    # 1. schema/config/counters/identities/rows -> VOID on any failure.
    common.validate_outcome2(doc, config=common.LOCKED_CONFIG)
    rows = doc["rows"]
    worlds = int(doc["worlds"])
    deltas = np.asarray([common.row_delta(r) for r in rows], dtype=np.float64)
    labels = np.asarray([bool(r["labelStop"]) for r in rows], dtype=bool)
    strata = np.asarray([r["stratum"] for r in rows], dtype=object)
    deployed_stop = np.asarray([bool(r["deployedIsStop"]) for r in rows], dtype=bool)
    gaps = np.asarray([float(r["gap"]) for r in rows], dtype=np.float64)
    raw_gaps = np.asarray([float(r["gapRaw"]) for r in rows], dtype=np.float64)
    liveness = _stratum_liveness(rows)
    sl = liveness

    def ge20_block(prefix, block):
        return {
            prefix + "seat0_ge_20": bool(block["seats"]["0"] >= 20),
            prefix + "seat1_ge_20": bool(block["seats"]["1"] >= 20),
            prefix + "turn_le_8_ge_20": bool(block["turn_le_8"] >= 20),
            prefix + "turn_ge_9_ge_20": bool(block["turn_ge_9"] >= 20),
        }

    liveness_checks = {}
    liveness_checks["rows_eq_1600"] = bool(sl["all"]["rows"] == 1600)
    liveness_checks["stop_rows_eq_1200"] = bool(sl["STOP"]["rows"] == 1200)
    liveness_checks["act_rows_eq_400"] = bool(sl["ACT"]["rows"] == 400)
    liveness_checks.update(ge20_block("stop_", sl["STOP"]))
    liveness_checks.update(ge20_block("act_", sl["ACT"]))
    liveness_checks.update(ge20_block("global_", sl["all"]))
    if not all(liveness_checks.values()):
        return None, 1, {"stage": "liveness", "liveness_checks": liveness_checks}
    n_stop = int(labels.sum())
    n_act = int(len(labels) - n_stop)
    n_deployed_stop = int(deployed_stop.sum())
    ds = deltas[labels]
    da = deltas[~labels]
    n_pos = int(np.sum(deltas > 0.0))
    n_nonpos = int(np.sum(deltas <= 0.0))
    stop_pos = int(np.sum(deltas[labels] > 0.0))
    act_pos = int(np.sum(deltas[~labels] > 0.0))
    stop_nonpos = int(np.sum(deltas[labels] <= 0.0))
    act_nonpos = int(np.sum(deltas[~labels] <= 0.0))
    weighted_auc = common.prevalence_weighted_auc(rows, deltas)
    weights = np.asarray([common.W_STOP if r["labelStop"] else common.W_ACT for r in rows], dtype=np.float64)
    z_pos = deltas > 0.0
    pos_weight_sum = float(np.sum(weights[z_pos]))
    neg_weight_sum = float(np.sum(weights[~z_pos]))
    contrast_checks = {
        "n_stop_ge_20": bool(n_stop >= 20),
        "n_act_ge_20": bool(n_act >= 20),
        "n_deployed_stop_ge_20": bool(n_deployed_stop >= 20),
        "n_pos_delta_ge_20": bool(n_pos >= 20),
        "n_nonpos_delta_ge_20": bool(n_nonpos >= 20),
        "auc_weighted_classes_nonempty": bool(pos_weight_sum > 0.0 and neg_weight_sum > 0.0),
    }
    if not all(contrast_checks.values()) or weighted_auc is None:
        return None, 1, {"stage": "contrast", "liveness_checks": liveness_checks,
                         "contrast_checks": contrast_checks}
    # 5. computations and bars.
    mu_stop = float(np.mean(ds))
    mu_act = float(np.mean(da))
    diff = float(mu_stop - mu_act)
    boot_diff = _bootstrap_diff(ds, da)
    boot_stop = _bootstrap_stop(ds)
    bars = {
        "mean_delta_stop_ge_0.5": bool(mu_stop >= BAR_MEAN_STOP),
        "diff_ge_1.0": bool(diff >= BAR_DIFF),
        "diff_bootstrap_ci_low_gt_0": bool(boot_diff["ci_low"] > 0.0),
        "auc_prevalence_weighted_neg_gap_ge_0.55": bool(weighted_auc is not None
                                                       and weighted_auc >= BAR_AUC_WEIGHTED),
        "deployed_stop_bootstrap_ci_low_gt_0": bool(boot_stop["ci_low"] > 0.0),
    }
    verdict = "TEACHER_GO" if all(bars.values()) else "FILTER_REJECT"
    code = 0 if verdict == "TEACHER_GO" else 3
    se_diff = math.sqrt(float(np.var(ds, ddof=1)) / len(ds) + float(np.var(da, ddof=1)) / len(da))
    welch_ci = [float(diff - Z975 * se_diff), float(diff + Z975 * se_diff)]
    se_stop = float(np.std(ds, ddof=1) / math.sqrt(len(ds)))
    stop_mask = strata == "STOP"
    act_mask = strata == "ACT"
    auc_stop = common.auc_tie_ranked(-gaps[stop_mask], deltas[stop_mask] > 0.0)
    auc_act = common.auc_tie_ranked(-gaps[act_mask], deltas[act_mask] > 0.0)
    counters = doc["counters"]
    rejects = doc["rejectedCaptures"]
    rejected_summary = {
        "by_stratum": {st: sum(1 for r in rejects if r["stratum"] == st) for st in ("STOP", "ACT")},
        "by_turn_band": {"le_8": sum(1 for r in rejects if int(r["turn"]) <= 8),
                         "ge_9": sum(1 for r in rejects if int(r["turn"]) >= 9)},
        "by_seat": {str(s): sum(1 for r in rejects if int(r["seat"]) == s) for s in (0, 1)},
        "by_label": {str(b): sum(1 for r in rejects if bool(r["labelStop"]) == b) for b in (True, False)},
    }
    capture_diagnostics = {
        "counters": json.loads(json.dumps(counters)),
        "no_match_rate_per_attempt": (int(counters["captureAttemptsNoMatch"]) /
                                      float(counters["attemptsTotal"])) if counters["attemptsTotal"] else 0.0,
        "free_blue_unsafe_rate_per_attempt": (int(counters["captureAttemptsFreeBlueUnsafe"]) /
                                              float(counters["attemptsTotal"])) if counters["attemptsTotal"] else 0.0,
        "unscored_rate_of_countGe2": (int(counters["unscoredActMenus"]) /
                                      float(counters["countGe2MenusSeen"])) if counters["countGe2MenusSeen"] else 0.0,
        "rejected_capture_count": len(rejects),
        "rejected_capture_summary": rejected_summary,
    }
    config = {k: int(common.LOCKED_CONFIG[k]) for k in
              ("stopPositions", "actPositions", "positions", "worlds", "seed0", "minTurn", "maxTurn", "threads")}
    config_sha = hashlib.sha256(json.dumps(config, separators=(",", ":"), sort_keys=True).encode()).hexdigest()
    observed_post = {
        "se_stop": se_stop,
        "se_diff": se_diff,
        "welch_normal_ci95": welch_ci,
        "stop_ci_low_mde80": float((Z975 + Z80) * se_stop),
        "stop_conjunctive_mde80": float(0.5 + Z80 * se_stop),
        "diff_ci_low_mde80": float((Z975 + Z80) * se_diff),
        "diff_conjunctive_mde80": float(1.0 + Z80 * se_diff),
        "observed_mean_delta_stop": mu_stop,
        "observed_mean_delta_act": mu_act,
        "observed_diff": diff,
        "observed_auc_prevalence_weighted": float(weighted_auc),
        "label": "post_result_diagnostic_not_used_for_verdict",
    }
    report = {
        "type": "blue_stop_outcome_validate2",
        "schema": "blue_stop_outcome2_validate_v1",
        "verdict": verdict,
        "code": code,
        "outcome_path": outcome_path,
        "outcome_sha256": outcome_sha,
        "estimand": common.ESTIMAND,
        "config": config,
        "capture_diagnostics": capture_diagnostics,
        "stratum_liveness": liveness,
        "liveness": liveness["all"],
        "liveness_checks": liveness_checks,
        "contrast": {
            "counts": {
                "n_stop": n_stop, "n_act": n_act, "n_deployed_stop": n_deployed_stop,
                "n_pos_delta": n_pos, "n_nonpos_delta": n_nonpos,
                "stop_n_pos_delta": stop_pos, "act_n_pos_delta": act_pos,
                "stop_n_nonpos_delta": stop_nonpos, "act_n_nonpos_delta": act_nonpos,
            },
            "checks": contrast_checks,
            "tautology_ids": ["n_stop_ge_20", "n_act_ge_20", "n_deployed_stop_ge_20"],
        },
        "bars": bars,
        "outcome": {
            "n_stop": n_stop, "n_act": n_act, "n_deployed_stop": n_deployed_stop,
            "mean_delta_stop": mu_stop, "mean_delta_act": mu_act, "diff": diff,
            "median_delta_stop": float(np.median(ds)), "median_delta_act": float(np.median(da)),
            "overall_mean_delta_diagnostic": float(np.mean(deltas)),
            "se_diff": se_diff, "welch_normal_ci95": welch_ci,
            "bootstrap_diff": boot_diff,
            "delta_definition": "delta_i=mean_w(stopWorlds[w]-actWorlds[w]); positive STOP better",
            "estimand": common.ESTIMAND,
        },
        "deployed_stop": {
            "same_subset_as_label_stop": True,
            "n_deployed_stop": n_deployed_stop,
            "mean_delta_stop": mu_stop,
            "bootstrap": boot_stop,
            "note": "deployed STOP accepted; policyStopMenus=0 makes deployedIsStop==labelStop per row, so "
                    "same subset; separate CI is a consistency/redundant sub-check of the stop strata",
        },
        "gap_diagnostics": {
            "matched_gap_mean_stop": float(np.mean(gaps[labels])),
            "matched_gap_mean_act": float(np.mean(gaps[~labels])),
            "raw_gap_mean_stop": float(np.mean(raw_gaps[labels])),
            "raw_gap_mean_act": float(np.mean(raw_gaps[~labels])),
            "raw_gap_equals_matched_by_construction": bool(np.array_equal(gaps, raw_gaps)),
            "auc_prevalence_weighted_neg_gap": float(weighted_auc),
            "auc_weights": {
                "target_prevalence_numerator": common.PI_NUM,
                "target_prevalence_denominator": common.PI_DEN,
                "target_prevalence": common.PI_TARGET,
                "sample_stop_fraction": common.SAMPLE_STOP_FRACTION,
                "sample_act_fraction": common.SAMPLE_ACT_FRACTION,
                "stop_row_weight": common.W_STOP,
                "act_row_weight": common.W_ACT,
                "weight_ratio_act_to_stop": common.W_ACT / common.W_STOP,
                "estimator": "sum_{z_i=1,z_j=0} w_i w_j (1[s_i>s_j]+0.5*1[s_i==s_j]) / "
                             "(sum_{z_i=1} w_i * sum_{z_j=0} w_j), s_i=-gap_i, z_i=(delta_i>0), "
                             "w=PI/0.75 if labelStop else (1-PI)/0.25; PI=7594/31720",
            },
            "auc_unweighted_pooled_diagnostic": common.auc_tie_ranked(-gaps, deltas > 0.0),
            "auc_per_stratum_diagnostic": {"STOP": auc_stop, "ACT": auc_act},
            "spearman_neg_gap_vs_delta_unweighted_diagnostic": common.spearman(-gaps, deltas),
            "sign_agreement_unweighted_diagnostic": float(np.mean(labels == (deltas > 0.0))),
            "diagnostics_note": "unweighted pooled AUC, overall mean, Spearman and sign agreement are "
                                "stratified-mixture (75/25) diagnostics only, not population/live-prevalence "
                                "estimates and not the pre-registered AUC bar",
        },
        "power_disclosure": {
            "pre_registered": common.power_table(),
            "observed_post_result": observed_post,
            "note": "pre-registered design table and observed post-result diagnostics are distinct; only the "
                    "five pre-registered bars decide the verdict",
        },
        "hashes": {"outcome_sha256": outcome_sha, "config_sha256": config_sha},
    }
    return report, code, None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--outcome", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    try:
        out = check_c_out(args.out)
    except SystemExit as error:
        print("%s: %s" % (SCRIPT, error), flush=True)
        return 1
    tmp = out + ".tmp"
    if os.path.exists(out) or os.path.exists(tmp):
        print("%s: refusing overwrite, output/tmp exists: %s" % (SCRIPT, out), flush=True)
        return 1
    try:
        if not os.path.exists(args.outcome):
            raise ValidationError("missing outcome: %s" % args.outcome)
        doc = common.load_json_strict(args.outcome)
        sha = common.file_sha256(args.outcome)
        report, code, early = analyse(doc, args.outcome, sha)
        if early is not None:
            raise ValidationError("VOID %s" % json.dumps(early))
    except (ValueError, KeyError, TypeError, ValidationError, OSError) as error:
        print("%s: VOID %s" % (SCRIPT, error), flush=True)
        return 1
    os.makedirs(os.path.dirname(out), exist_ok=True)
    try:
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(report, handle, indent=1)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, out)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    print("[BLUE-OUTCOME2-VALIDATE] verdict=%s code=%d n_stop=%d n_act=%d mu_stop=%.4f diff=%.4f "
          "weighted_auc=%.4f bars=%s"
          % (report["verdict"], code, report["outcome"]["n_stop"], report["outcome"]["n_act"],
             report["outcome"]["mean_delta_stop"], report["outcome"]["diff"],
             report["gap_diagnostics"]["auc_prevalence_weighted_neg_gap"],
             json.dumps(report["bars"])), flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
