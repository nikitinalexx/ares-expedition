"""Round 29 C.6 blue paired-world STOP/vs-bestAct outcome validator (torch-free, locked bars, exact RNG)."""
import argparse
import hashlib
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import blue_stop_common as common  # noqa: E402

SCRIPT = "blue_stop_outcome_validate"
PREFIX = common.PREFIX
ValidationError = common.ValidationError
LOCKED_CONFIG = {"positions": 240, "worlds": 16, "seed0": 4910000, "minTurn": 1, "maxTurn": 20, "threads": 14}
BAR_MEAN_STOP = 0.5
BAR_DIFF = 1.0
BAR_AUC = 0.55
BOOTSTRAP_N = 4000
BOOTSTRAP_DIFF_SEED = 49120
BOOTSTRAP_STOP_SEED = 49121


def check_c_out(path):
    return common.check_coplan29_path(path, SCRIPT)


def _ranks(x):
    x = np.asarray(x, dtype=np.float64)
    order = np.argsort(x, kind="mergesort")
    ranks = np.empty(len(x), dtype=np.float64)
    i = 0
    while i < len(x):
        j = i
        while j + 1 < len(x) and x[order[j + 1]] == x[order[i]]:
            j += 1
        avg = 0.5 * (i + j) + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


def _auc(scores, positive):
    scores = np.asarray(scores, dtype=np.float64)
    positive = np.asarray(positive, dtype=bool)
    n_pos = int(positive.sum())
    n_neg = int(len(positive) - n_pos)
    if n_pos == 0 or n_neg == 0:
        return None
    ranks = _ranks(scores)
    return float((np.sum(ranks[positive]) - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg))


def _spearman(x, y):
    rx, ry = _ranks(x), _ranks(y)
    if np.std(rx) == 0 or np.std(ry) == 0:
        return None
    return float(np.corrcoef(rx, ry)[0, 1])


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


def _norm_cdf(x):
    return 0.5 * (1.0 + math.erf(float(x) / math.sqrt(2.0)))


def analyse(doc, outcome_path=None, outcome_sha=None):
    common.validate_outcome(doc, positions=LOCKED_CONFIG["positions"], worlds=LOCKED_CONFIG["worlds"],
                            seed0=LOCKED_CONFIG["seed0"])
    if int(doc["minTurn"]) != LOCKED_CONFIG["minTurn"] or int(doc["maxTurn"]) != LOCKED_CONFIG["maxTurn"] \
            or int(doc["threads"]) != LOCKED_CONFIG["threads"]:
        raise ValidationError("outcome config mismatch with locked config")
    rows = doc["rows"]
    worlds = int(doc["worlds"])
    deltas = np.asarray([float(np.mean(np.asarray(r["stopWorlds"], dtype=np.float64) -
                                       np.asarray(r["actWorlds"], dtype=np.float64))) for r in rows],
                        dtype=np.float64)
    labels = np.asarray([bool(r["labelStop"]) for r in rows], dtype=bool)
    deployed_stop = np.asarray([bool(r["deployedIsStop"]) for r in rows], dtype=bool)
    gaps = np.asarray([float(r["gap"]) for r in rows], dtype=np.float64)
    raw_gaps = np.asarray([float(r["gapRaw"]) for r in rows], dtype=np.float64)
    turns = np.asarray([int(r["turn"]) for r in rows], dtype=np.int64)
    seats = np.asarray([int(r["seat"]) for r in rows], dtype=np.int64)
    liveness = {
        "rows": len(rows),
        "seats": {str(s): int(np.sum(seats == s)) for s in (0, 1)},
        "turn_le_8": int(np.sum(turns <= 8)),
        "turn_ge_9": int(np.sum(turns >= 9)),
    }
    liveness_checks = {
        "seat0_ge_20": bool(int(np.sum(seats == 0)) >= 20),
        "seat1_ge_20": bool(int(np.sum(seats == 1)) >= 20),
        "turn_le_8_ge_20": bool(int(np.sum(turns <= 8)) >= 20),
        "turn_ge_9_ge_20": bool(int(np.sum(turns >= 9)) >= 20),
    }
    if not all(liveness_checks.values()):
        return None, 1, {"liveness_checks": liveness_checks}
    n_stop = int(labels.sum())
    n_act = int(len(labels) - n_stop)
    n_deployed_stop = int(deployed_stop.sum())
    n_pos_delta = int(np.sum(deltas > 0.0))
    n_nonpos_delta = int(np.sum(deltas <= 0.0))
    contrast_checks = {
        "n_stop_ge_20": bool(n_stop >= 20),
        "n_act_ge_20": bool(n_act >= 20),
        "n_deployed_stop_ge_20": bool(n_deployed_stop >= 20),
        "n_pos_delta_ge_20": bool(n_pos_delta >= 20),
        "n_nonpos_delta_ge_20": bool(n_nonpos_delta >= 20),
    }
    if n_deployed_stop != n_stop or not np.array_equal(deployed_stop, labels):
        raise ValidationError("deployed STOP subset differs from labelStop subset")
    if not all(contrast_checks.values()):
        return None, 1, {"liveness_checks": liveness_checks, "contrast_checks": contrast_checks}
    ds = deltas[labels]
    da = deltas[~labels]
    mu_stop = float(np.mean(ds))
    mu_act = float(np.mean(da))
    diff = float(mu_stop - mu_act)
    boot_diff = _bootstrap_diff(ds, da)
    boot_stop = _bootstrap_stop(ds)
    auc = _auc(-gaps, deltas > 0.0)
    bars = {
        "mean_delta_stop_ge_0.5": bool(mu_stop >= BAR_MEAN_STOP),
        "diff_ge_1.0": bool(diff >= BAR_DIFF),
        "diff_bootstrap_ci_low_gt_0": bool(boot_diff["ci_low"] > 0.0),
        "auc_neg_gap_ge_0.55": bool(auc is not None and auc >= BAR_AUC),
        "deployed_stop_bootstrap_ci_low_gt_0": bool(boot_stop["ci_low"] > 0.0),
    }
    verdict = "TEACHER_GO" if all(bars.values()) else "FILTER_REJECT"
    code = 0 if verdict == "TEACHER_GO" else 3
    se_diff = math.sqrt(float(np.var(ds, ddof=1)) / len(ds) + float(np.var(da, ddof=1)) / len(da)) \
        if len(ds) > 1 and len(da) > 1 else None
    welch_ci = [float(diff - 1.959963984540054 * se_diff), float(diff + 1.959963984540054 * se_diff)] \
        if se_diff is not None else None
    se_stop = float(np.std(ds, ddof=1) / math.sqrt(len(ds))) if len(ds) > 1 else None
    z975 = 1.959963984540054
    z80 = 0.8416212335729143
    power = {}
    if se_diff is not None:
        power["mde80_diff"] = float((z975 + z80) * se_diff)
        power["power_diff_at_plus_1.0"] = (float(_norm_cdf(1.0 / se_diff - z975) - _norm_cdf(-1.0 / se_diff - z975))
                                           if se_diff > 0 else 1.0)
    if se_stop is not None:
        power["mde80_stop_subset"] = float((z975 + z80) * se_stop)
        power["power_stop_subset_ci_low_gt_0_at_true_mean_0.5"] = (
            float(_norm_cdf(0.5 / se_stop - z975)) if se_stop > 0 else 1.0)
    power.update({
        "note": "N=240 K=16 paired worlds is a low-power teacher filter; FILTER_REJECT is failure to confirm at "
                "these locked bars, not proof of zero. Bootstrap diff and stop-subset CI use separate seeds "
                "49120/49121, B=4000, percentile linear.",
        "observed_se_diff": se_diff,
        "welch_normal_ci95": welch_ci,
    })
    nonzero = deltas != 0.0
    sensitivity = None
    if int(nonzero.sum()) > 0:
        nz_labels = labels[nonzero]
        sensitivity = {
            "rows": int(nonzero.sum()),
            "mu_stop": float(np.mean(deltas[nonzero][nz_labels])) if nz_labels.any() else None,
            "mu_act": float(np.mean(deltas[nonzero][~nz_labels])) if (~nz_labels).any() else None,
        }
    config = dict(LOCKED_CONFIG)
    config_sha = hashlib.sha256(json.dumps(config, separators=(",", ":"), sort_keys=True).encode()).hexdigest()
    report = {
        "type": "blue_stop_outcome_validate",
        "schema": "blue_stop_outcome_validate_v1",
        "verdict": verdict,
        "code": code,
        "outcome_path": outcome_path,
        "outcome_sha256": outcome_sha,
        "config": config,
        "liveness": liveness,
        "liveness_checks": liveness_checks,
        "contrast": {"checks": contrast_checks, "n_stop": n_stop, "n_act": n_act,
                     "n_deployed_stop": n_deployed_stop, "n_pos_delta": n_pos_delta,
                     "n_nonpos_delta": n_nonpos_delta},
        "bars": bars,
        "outcome": {
            "n_stop": n_stop, "n_act": n_act, "n_deployed_stop": n_deployed_stop,
            "mean_delta_stop": mu_stop, "mean_delta_act": mu_act, "diff": diff,
            "median_delta_stop": float(np.median(ds)), "median_delta_act": float(np.median(da)),
            "overall_mean_delta": float(np.mean(deltas)),
            "se_diff": se_diff, "welch_normal_ci95": welch_ci,
            "bootstrap_diff": boot_diff,
            "delta_definition": "delta_i=mean_w(stopWorlds[w]-actWorlds[w]); positive STOP better",
        },
        "deployed_stop": {
            "same_subset_as_label_stop": True,
            "n_deployed_stop": n_deployed_stop,
            "mean_delta_stop": mu_stop,
            "bootstrap": boot_stop,
            "note": "deployed STOP accepted; with policyStopMenus=0 deployedIsStop==labelStop per row, so this "
                    "is the same subset; the separate CI bar is the only non-redundant stop-subset check.",
        },
        "gap_diagnostics": {
            "matched_gap_mean_stop": float(np.mean(gaps[labels])),
            "matched_gap_mean_act": float(np.mean(gaps[~labels])),
            "raw_gap_mean_stop": float(np.mean(raw_gaps[labels])),
            "raw_gap_mean_act": float(np.mean(raw_gaps[~labels])),
            "raw_gap_equals_matched_by_construction": bool(np.array_equal(gaps, raw_gaps)),
            "spearman_neg_gap_vs_delta": _spearman(-gaps, deltas),
            "auc_neg_gap_for_delta_gt_0": auc,
            "sign_agreement": float(np.mean(labels == (deltas > 0.0))),
            "sensitivity_excluding_zero_delta": sensitivity,
        },
        "power_disclosure": power,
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
    if os.path.exists(out):
        print("%s: refusing overwrite, output exists: %s" % (SCRIPT, out), flush=True)
        return 1
    try:
        if not os.path.exists(args.outcome):
            raise ValidationError("missing outcome: %s" % args.outcome)
        with open(args.outcome, encoding="utf-8") as handle:
            doc = json.load(handle)
        sha = common.file_sha256(args.outcome)
        report, code, early = analyse(doc, args.outcome, sha)
        if early is not None:
            raise ValidationError("VOID liveness/contrast: %s" % json.dumps(early))
    except (ValueError, KeyError, TypeError, ValidationError, OSError) as error:
        print("%s: VOID %s" % (SCRIPT, error), flush=True)
        return 1
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=1)
    print("[BLUE-OUTCOME-VALIDATE] verdict=%s code=%d n_stop=%d n_act=%d mu_stop=%.4f diff=%.4f "
          "ci=%s auc=%s bars=%s"
          % (report["verdict"], code, report["outcome"]["n_stop"], report["outcome"]["n_act"],
             report["outcome"]["mean_delta_stop"], report["outcome"]["diff"],
             json.dumps(report["outcome"]["bootstrap_diff"]),
             json.dumps(report["gap_diagnostics"]["auc_neg_gap_for_delta_gt_0"]),
             json.dumps(report["bars"])), flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
