"""Analysis-only probe for round-21 paired STOP/ACT quality labels (pilot filter / full stats).

Validation/format/liveness failures -> VOID exit 1. Only the two pre-registered pilot quality bars
(split-half sign agreement < 0.60 or positive-stop share < 0.20) -> FILTER_REJECT exit 3.
`--stats-only` (full labels) ignores quality bars: PASS_STATS exit 0 or VOID exit 1, no torch.
"""
import argparse
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stop_label_common as common  # noqa: E402

MIN_STATES_PILOT = 200
MIN_STATES_FULL = 640
MIN_TURN_BAND = 50
MIN_ARRAYS_DIFFER = 0.10
SIGN_AGREEMENT_BAR = 0.60
POSITIVE_STOP_BAR = 0.20


def check_c_path(path):
    if not os.path.isabs(path):
        raise SystemExit("stop_label_probe: --out must be an absolute C: path, got %r" % path)
    norm = os.path.normpath(path).replace("\\", "/")
    if not norm.lower().startswith("c:/") or "/../" in ("/" + norm.lower() + "/"):
        raise SystemExit("stop_label_probe: --out must be a canonical C: path, got %s" % norm)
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


def liveness_checks(rows, stats_only):
    min_states = MIN_STATES_FULL if stats_only else MIN_STATES_PILOT
    seat_counts = {int(s): int(np.sum(np.asarray([r["seat"] for r in rows]) == s)) for s in sorted({int(r["seat"]) for r in rows})}
    turn = np.asarray([r["turn"] for r in rows], dtype=np.int64)
    diagnostics = common.noise_diagnostics(rows)
    early = int(np.sum(turn <= 8))
    late = int(np.sum(turn >= 9))
    checks = {
        "rows_floor": bool(len(rows) >= min_states),
        "both_seats_present": bool(seat_counts.get(0, 0) >= 1 and seat_counts.get(1, 0) >= 1),
        "turn_le_8_ge_50": bool(early >= MIN_TURN_BAND),
        "turn_ge_9_ge_50": bool(late >= MIN_TURN_BAND),
        "arrays_differ_ge_0.10": bool(diagnostics["arrays_differ_fraction"] >= MIN_ARRAYS_DIFFER),
        "selected_worlds_K8": bool(diagnostics["K"] == 8),
    }
    return checks, {"rows": len(rows), "min_rows": int(min_states), "seat_counts": {str(k): v for k, v in seat_counts.items()},
                    "turn_le_8": early, "turn_ge_9": late, "K": int(diagnostics["K"]),
                    "arrays_differ_fraction": diagnostics["arrays_differ_fraction"]}


def quality_checks(diagnostics):
    return {
        "split_half_sign_agreement_ge_0.60": bool(diagnostics["split_half_sign_agreement"] >= SIGN_AGREEMENT_BAR),
        "positive_stop_share_ge_0.20": bool(diagnostics["positive_stop_share_delta_gt_2_both_halves"] >= POSITIVE_STOP_BAR),
    }


def verdict_from_checks(liveness, quality, stats_only):
    if not all(liveness.values()):
        return "VOID", 1
    if stats_only:
        return "PASS_STATS", 0
    if not all(quality.values()):
        return "FILTER_REJECT", 3
    return "GO", 0


def analyse(rows, names, args):
    validate_names(names)
    normalized = common.validate_rows(rows, expected_worlds=8, expected_type="BUILD_CARD")
    liveness, live_info = liveness_checks(normalized, args.stats_only)
    diagnostics = common.noise_diagnostics(normalized)
    quality = quality_checks(diagnostics)
    delta = common.deltas(normalized)
    state_ci = common.state_bootstrap_ci(delta, args.bootstrap, args.seed)
    seat = np.asarray([r["seat"] for r in normalized], dtype=np.int64)
    turn = np.asarray([r["turn"] for r in normalized], dtype=np.int64)
    bands = {}
    for label, mask in (("turn_le_8", turn <= 8), ("turn_9_14", (turn >= 9) & (turn <= 14)),
                        ("turn_ge_15", turn >= 15)):
        bands[label] = {"rows": int(mask.sum()),
                        "delta_mean": float(np.mean(delta[mask])) if mask.any() else None,
                        "delta_median": float(np.median(delta[mask])) if mask.any() else None}
    report = {
        "rows": int(len(normalized)), "stats_only": bool(args.stats_only),
        "liveness_checks": liveness, "liveness": live_info,
        "quality_checks": quality, "diagnostics": diagnostics,
        "delta": {"mean": float(np.mean(delta)), "median": float(np.median(delta)),
                  "std_state": float(np.std(delta, ddof=1)) if len(delta) > 1 else 0.0,
                  "bootstrap_ci": state_ci,
                  "fraction_gt_2": float(np.mean(delta > 2.0)),
                  "fraction_lt_minus_2": float(np.mean(delta < -2.0)),
                  "min": float(np.min(delta)), "max": float(np.max(delta))},
        "seats": {str(s): {"rows": int(np.sum(seat == s)),
                           "delta_mean": float(np.mean(delta[seat == s])) if np.any(seat == s) else None,
                           "delta_median": float(np.median(delta[seat == s])) if np.any(seat == s) else None}
                  for s in (0, 1)},
        "turn_bands": bands,
        "features": feature_strata(normalized),
    }
    verdict, code = verdict_from_checks(liveness, quality, args.stats_only)
    report["verdict"] = verdict
    report["code"] = code
    return report, code


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rows", required=True)
    parser.add_argument("--names", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--bootstrap", type=int, default=4000)
    parser.add_argument("--seed", type=int, default=39101)
    parser.add_argument("--stats-only", action="store_true")
    args = parser.parse_args()
    out = check_c_path(args.out)
    if os.path.exists(out):
        raise SystemExit("stop_label_probe: output exists (refusing overwrite): %s" % out)
    if not os.path.exists(args.rows) or not os.path.exists(args.names):
        raise SystemExit("stop_label_probe: rows or names file not found")
    try:
        with open(args.names, encoding="utf-8") as handle:
            names = json.load(handle)
        with open(args.rows, encoding="utf-8") as handle:
            rows = json.load(handle)
        report, code = analyse(rows, names, args)
    except (ValueError, KeyError, TypeError, common.ValidationError) as error:
        print("stop_label_probe: VOID %s" % error, flush=True)
        return 1
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=1)
    print("[STOP-LABEL-PROBE] verdict=%s code=%d rows=%d liveness=%s quality=%s"
          % (report["verdict"], code, report["rows"], json.dumps(report["liveness_checks"]),
             json.dumps(report["quality_checks"])), flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
