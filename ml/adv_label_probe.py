"""Analysis-only probe for round-22 STANDARD_ACTION paired STOP/ACT labels.

Stages: mini (K=4, PASS_MINI/VOID only), pilot (K=16, quality FILTER_REJECT on two locked bars), full (K=16,
--stats-only PASS_STATS/VOID only). VOID exit 1 = integrity/format/liveness/preflight/refusal. No torch import.
"""
import argparse
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import adv_label_common as common  # noqa: E402

MIN_STATES_PILOT = 200
MIN_STATES_FULL = 640
MIN_STATES_MINI = 24
SIGN_AGREEMENT_BAR = 0.60
POSITIVE_STOP_BAR = 0.20


def check_out_path(path):
    if not isinstance(path, str) or not os.path.isabs(path):
        raise SystemExit("adv_label_probe: --out must be an absolute C: path, got %r" % path)
    norm = os.path.normpath(path).replace("\\", "/")
    if not norm.lower().startswith("c:/") or "/../" in ("/" + norm.lower() + "/"):
        raise SystemExit("adv_label_probe: --out must be a canonical C: path, got %s" % norm)
    return norm


def validate_names(names):
    if not isinstance(names, list) or len(names) != common.OBS_SIZE:
        raise common.ValidationError("names must be a 1282 list")
    for index, expected in common.FEATURE_NAMES.items():
        if names[index] != expected:
            raise common.ValidationError("names[%d]=%r != %r" % (index, names[index], expected))
    return True


def feature_strata(rows):
    out = {}
    for index, name in common.FEATURE_NAMES.items():
        vals = np.asarray([r["observation"][index] for r in rows], dtype=np.float64)
        if not np.isfinite(vals).all():
            raise common.ValidationError("non-finite feature stratum %s" % name)
        out[name] = {"index": int(index), "n": int(len(vals)), "mean": float(np.mean(vals)),
                     "median": float(np.median(vals)), "p90": float(np.percentile(vals, 90, method="linear"))}
    return out


def expected_worlds_for(stage):
    if stage == "mini":
        return common.MINI_WORLDS
    if stage in ("pilot", "full"):
        return common.WORLDS
    raise common.ValidationError("unknown stage %r" % stage)


def liveness_checks(rows, stage):
    k = expected_worlds_for(stage)
    if stage == "mini":
        min_rows, early_floor, late_floor, differ_floor, k_key = MIN_STATES_MINI, 8, 8, 0.05, "selected_worlds_K4"
    elif stage == "full":
        min_rows, early_floor, late_floor, differ_floor, k_key = MIN_STATES_FULL, 50, 50, 0.10, "selected_worlds_K16"
    else:
        min_rows, early_floor, late_floor, differ_floor, k_key = MIN_STATES_PILOT, 50, 50, 0.10, "selected_worlds_K16"
    seat_array = np.asarray([r["seat"] for r in rows], dtype=np.int64)
    seat_counts = {int(s): int(np.sum(seat_array == s)) for s in (0, 1)}
    turn = np.asarray([r["turn"] for r in rows], dtype=np.int64)
    diagnostics = common.noise_diagnostics(rows)
    early = int(np.sum(turn <= 8))
    late = int(np.sum(turn >= 9))
    checks = {
        "rows_floor": bool(len(rows) >= min_rows),
        "both_seats_present": bool(seat_counts[0] >= 1 and seat_counts[1] >= 1),
        "turn_le_8_floor": bool(early >= early_floor),
        "turn_ge_9_floor": bool(late >= late_floor),
        "arrays_differ_floor": bool(diagnostics["arrays_differ_fraction"] >= differ_floor),
        k_key: bool(diagnostics["K"] == k),
    }
    info = {"rows": len(rows), "min_rows": int(min_rows), "seat_counts": {str(k2): v for k2, v in seat_counts.items()},
            "turn_le_8": early, "turn_ge_9": late, "K": int(diagnostics["K"]), "expected_K": int(k),
            "arrays_differ_fraction": diagnostics["arrays_differ_fraction"]}
    return checks, info


def quality_checks(diagnostics):
    return {
        "split_half_sign_agreement_ge_0.60": bool(diagnostics["split_half_sign_agreement"] is not None
                                                  and diagnostics["split_half_sign_agreement"] >= SIGN_AGREEMENT_BAR),
        "positive_stop_share_ge_0.20": bool(diagnostics["positive_stop_share_delta_gt_2_both_halves"] is not None
                                          and diagnostics["positive_stop_share_delta_gt_2_both_halves"]
                                          >= POSITIVE_STOP_BAR),
    }


def verdict_from_checks(liveness, quality, stage, stats_only):
    if not all(liveness.values()):
        return "VOID", 1
    if stage == "mini":
        return "PASS_MINI", 0
    if stats_only or stage == "full":
        return "PASS_STATS", 0
    if not all(quality.values()):
        return "FILTER_REJECT", 3
    return "GO", 0


def analyse(rows, names, preflight_doc, stage, stats_only, bootstrap, seed):
    validate_names(names)
    policy = common.preflight_policy(preflight_doc)
    expected_worlds = expected_worlds_for(stage)
    normalized = common.validate_rows(rows, expected_worlds=expected_worlds, expected_type="STANDARD_ACTION")
    liveness, live_info = liveness_checks(normalized, stage)
    diagnostics = common.noise_diagnostics(normalized)
    quality = quality_checks(diagnostics)
    delta = common.deltas(normalized)
    state_ci = common.state_bootstrap_ci(delta, bootstrap, seed)
    seat = np.asarray([r["seat"] for r in normalized], dtype=np.int64)
    turn = np.asarray([r["turn"] for r in normalized], dtype=np.int64)
    bands = {}
    for label, mask in (("turn_le_8", turn <= 8), ("turn_9_14", (turn >= 9) & (turn <= 14)),
                        ("turn_ge_15", turn >= 15)):
        bands[label] = {"rows": int(mask.sum()),
                        "delta_mean": float(np.mean(delta[mask])) if mask.any() else None,
                        "delta_median": float(np.median(delta[mask])) if mask.any() else None}
    report = {
        "rows": int(len(normalized)), "stage": stage, "stats_only": bool(stats_only),
        "liveness_checks": liveness, "liveness": live_info,
        "quality_checks": quality, "diagnostics": diagnostics,
        "delta": {"mean": float(np.mean(delta)), "median": float(np.median(delta)),
                  "std_state": float(np.std(delta, ddof=1)) if len(delta) > 1 else 0.0,
                  "bootstrap_ci": state_ci,
                  "fraction_gt_2": float(np.mean(delta > common.POSITIVE_STOP_DELTA)),
                  "fraction_lt_minus_2": float(np.mean(delta < -common.POSITIVE_STOP_DELTA)),
                  "saturation_share": float(np.mean(np.abs(delta) > common.SATURATION_ABS_DELTA)),
                  "min": float(np.min(delta)), "max": float(np.max(delta))},
        "seats": {str(s): {"rows": int(np.sum(seat == s)),
                           "delta_mean": float(np.mean(delta[seat == s])) if np.any(seat == s) else None,
                           "delta_median": float(np.median(delta[seat == s])) if np.any(seat == s) else None}
                  for s in (0, 1)},
        "turn_bands": bands,
        "features": feature_strata(normalized),
        "deployed_kind_counts": common.deployed_kind_counts(normalized),
        "policy_stop_counters": {
            "baseline_mode": policy["baseline_mode"], "eligibleMenus": policy["eligibleMenus"],
            "parentStop0Menus": policy["parentStop0Menus"], "deployedStop0Menus": policy["deployedStop0Menus"],
            "parentStopRate": policy["parentStopRate"], "parentStop0Upper95": policy["parentStop0Upper95"],
            "tolerance": policy["tolerance"],
            "byType": preflight_doc["byType"],
        },
        "saturation": {
            "tau": common.TAU, "clip_t": common.CLIP_T, "abs_delta_threshold": common.SATURATION_ABS_DELTA,
            "share": diagnostics["saturation_share_abs_delta_gt_6"],
            "t_mean": diagnostics["t_mean"], "t_sd": diagnostics["t_sd"],
            "p_mean": diagnostics["p_mean"], "p_sd": diagnostics["p_sd"],
        },
    }
    verdict, code = verdict_from_checks(liveness, quality, stage, stats_only)
    report["verdict"] = verdict
    report["code"] = code
    return report, code


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", required=True, choices=("mini", "pilot", "full"))
    parser.add_argument("--rows", required=True)
    parser.add_argument("--names", required=True)
    parser.add_argument("--preflight", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--bootstrap", type=int, default=4000)
    parser.add_argument("--seed", type=int, default=41101)
    parser.add_argument("--stats-only", action="store_true")
    args = parser.parse_args()
    try:
        out = check_out_path(args.out)
    except SystemExit as error:
        print("adv_label_probe: %s" % error, flush=True)
        return 1
    if os.path.exists(out):
        print("adv_label_probe: VOID output exists (refusing overwrite): %s" % out, flush=True)
        return 1
    try:
        for path in (args.rows, args.names, args.preflight):
            if not os.path.exists(path):
                raise common.ValidationError("input file not found: %s" % path)
        with open(args.names, encoding="utf-8") as handle:
            names = json.load(handle)
        with open(args.rows, encoding="utf-8") as handle:
            rows = json.load(handle)
        with open(args.preflight, encoding="utf-8") as handle:
            preflight_doc = json.load(handle)
        report, code = analyse(rows, names, preflight_doc, args.stage, args.stats_only, args.bootstrap, args.seed)
    except (ValueError, KeyError, TypeError, common.ValidationError) as error:
        print("adv_label_probe: VOID %s" % error, flush=True)
        return 1
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=1)
    print("[ADV-LABEL-PROBE] stage=%s verdict=%s code=%d rows=%d liveness=%s quality=%s"
          % (args.stage, report["verdict"], code, report["rows"],
             json.dumps(report["liveness_checks"]), json.dumps(report["quality_checks"])), flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
