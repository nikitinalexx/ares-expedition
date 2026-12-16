"""Analysis-only probe/filter for round-23 V-STOP label documents (no torch)."""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import vstop_common as common  # noqa: E402

MIN_ROWS = 6000
MIN_SEAT = 500
MIN_TURN = 500
MIN_SPLIT_ROWS = 500
MIN_TOTAL_STOP = 100
MIN_TOTAL_ACT = 100
MIN_SPLIT_STOP = 20
MIN_SPLIT_ACT = 20
STOP_SHARE_MIN = 0.01
STOP_SHARE_MAX = 0.85


def validate_names(names):
    if not isinstance(names, list) or len(names) != common.OBS_SIZE:
        raise common.ValidationError("names must be 1282 list")
    for idx, expected in common.FEATURE_NAMES.items():
        if names[idx] != expected:
            raise common.ValidationError("names[%d]=%r != %r" % (idx, names[idx], expected))
    return True


def feature_strata(rows):
    out = {}
    for idx, name in common.FEATURE_NAMES.items():
        vals = np.asarray([r["observation"][idx] for r in rows], dtype=np.float64)
        out[name] = {"index": int(idx), "mean": float(np.mean(vals)), "median": float(np.median(vals)),
                     "p90": float(np.percentile(vals, 90, method="linear"))}
    return out


def liveness_checks(doc, policy):
    rows = doc["rows"]
    seats = {s: sum(1 for r in rows if int(r["seat"]) == s) for s in (0, 1)}
    early = sum(1 for r in rows if int(r["turn"]) <= 8)
    late = sum(1 for r in rows if int(r["turn"]) >= 9)
    splits = common.split_indices(rows)
    split_rows = {k: int(len(v)) for k, v in splits.items()}
    manifest = common.split_manifest(rows)
    split_games = {k: set(v) for k, v in manifest["splits"].items()}
    disjoint = not (split_games["train"] & split_games["val"]) \
        and not (split_games["train"] & split_games["test"]) \
        and not (split_games["val"] & split_games["test"])
    counters = doc["counters"]
    rate = int(counters["excludedDeployedStop0Menus"]) / float(max(1, int(counters["eligibleMenus"])))
    checks = {
        "rows_floor_ge_6000": bool(len(rows) >= MIN_ROWS),
        "both_seats_ge_500": bool(seats[0] >= MIN_SEAT and seats[1] >= MIN_SEAT),
        "turn_le_8_ge_500": bool(early >= MIN_TURN),
        "turn_ge_9_ge_500": bool(late >= MIN_TURN),
        "split_rows_ge_500": bool(all(split_rows[k] >= MIN_SPLIT_ROWS for k in ("train", "val", "test"))),
        "deployed_stop_rate_le_tol": bool(rate <= policy["tolerance"]),
        "counters_zero_integrity": bool(int(counters["missingScores"]) == 0 and int(counters["invalidRows"]) == 0
                                        and int(counters["policyArgmaxMismatch"]) == 0),
        "split_games_disjoint": bool(disjoint),
    }
    info = {"rows": len(rows), "seats": seats, "turn_le_8": early, "turn_ge_9": late,
            "split_rows": split_rows, "deployed_stop_rate": rate, "tolerance": policy["tolerance"],
            "manifest": manifest}
    return checks, info


def contrast_checks(doc):
    rows = doc["rows"]
    splits = common.split_indices(rows)
    overall_stop = sum(1 for r in rows if r["labelStop"])
    overall_act = len(rows) - overall_stop
    share = overall_stop / float(len(rows)) if rows else 0.0
    per_split = {}
    for name in ("train", "val", "test"):
        sub = [rows[int(i)] for i in splits[name]]
        n_stop = sum(1 for r in sub if r["labelStop"])
        per_split[name] = {"rows": len(sub), "n_stop": n_stop, "n_act": len(sub) - n_stop}
    checks = {
        "total_n_stop_ge_100": bool(overall_stop >= MIN_TOTAL_STOP),
        "total_n_act_ge_100": bool(overall_act >= MIN_TOTAL_ACT),
        "stop_share_0.01_0.85": bool(STOP_SHARE_MIN <= share <= STOP_SHARE_MAX),
        "per_split_class_floors": bool(all(per_split[s]["n_stop"] >= MIN_SPLIT_STOP
                                           and per_split[s]["n_act"] >= MIN_SPLIT_ACT
                                           for s in ("train", "val", "test"))),
    }
    return checks, {"stop_share": share, "n_stop": overall_stop, "n_act": overall_act, "per_split": per_split}


def verdict_from_checks(liveness, contrast, stats_only=False):
    if not all(liveness.values()):
        return "VOID", 1
    if stats_only:
        return "PASS_STATS", 0
    if not all(contrast.values()):
        return "FILTER_REJECT", 3
    return "GO", 0


def analyse(doc, names, preflight_doc, stats_only=False):
    validate_names(names)
    common.validate_labels(doc)
    policy = common.validate_preflight(preflight_doc)
    liveness, live_info = liveness_checks(doc, policy)
    contrast, contrast_info = contrast_checks(doc)
    rows = doc["rows"]
    splits = common.split_indices(rows)
    metrics = {name: common.label_metrics(rows, splits[name]) for name in ("train", "val", "test")}
    metrics["all"] = common.label_metrics(rows)
    policy_hist = {}
    best_act_hist = {}
    for r in rows:
        k = str(int(r["policyId"]))
        policy_hist[k] = policy_hist.get(k, 0) + 1
        k2 = str(int(r["bestActId"]))
        best_act_hist[k2] = best_act_hist.get(k2, 0) + 1
    report = {
        "verdict": None, "code": None,
        "rows": len(rows), "liveness_checks": liveness, "liveness": live_info,
        "contrast_checks": contrast, "contrast": contrast_info,
        "metrics": metrics, "counters": doc["counters"], "blueGap": doc["blueGap"],
        "policy_id_histogram": dict(sorted(policy_hist.items(), key=lambda kv: int(kv[0]))),
        "best_act_histogram": dict(sorted(best_act_hist.items(), key=lambda kv: int(kv[0]))),
        "features": feature_strata(rows),
        "baseline_mode": policy["baseline_mode"], "tolerance": policy["tolerance"],
        "split_manifest": live_info["manifest"], "file_sha256": None,
    }
    verdict, code = verdict_from_checks(liveness, contrast, stats_only)
    report["verdict"] = verdict
    report["code"] = code
    return report, code


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--labels", required=True)
    parser.add_argument("--names", required=True)
    parser.add_argument("--preflight", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--stats-only", action="store_true")
    args = parser.parse_args()
    try:
        out = common.check_c_out(args.out)
    except SystemExit as error:
        print("vstop_probe: %s" % error, flush=True)
        return 1
    if os.path.exists(out):
        print("vstop_probe: VOID output exists (refusing overwrite): %s" % out, flush=True)
        return 1
    try:
        for path in (args.labels, args.names, args.preflight):
            if not os.path.exists(path):
                raise common.ValidationError("missing input: %s" % path)
        with open(args.names, encoding="utf-8") as handle:
            names = json.load(handle)
        with open(args.labels, encoding="utf-8") as handle:
            doc = json.load(handle)
        with open(args.preflight, encoding="utf-8") as handle:
            preflight_doc = json.load(handle)
        report, code = analyse(doc, names, preflight_doc, args.stats_only)
        report["file_sha256"] = common.file_sha256(args.labels)
        report["labels"] = args.labels
    except (ValueError, KeyError, TypeError, common.ValidationError) as error:
        print("vstop_probe: VOID %s" % error, flush=True)
        return 1
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=1)
    print("[VSTOP-PROBE] verdict=%s code=%d rows=%d liveness=%s contrast=%s stop_share=%.4f"
          % (report["verdict"], code, report["rows"], json.dumps(report["liveness_checks"]),
             json.dumps(report["contrast_checks"]), report["contrast"]["stop_share"]), flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
