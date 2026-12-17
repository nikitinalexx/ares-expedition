"""Round 29 blue STOP label probe (torch-free, exact liveness/contrast/verdict precedence)."""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import blue_stop_common as common  # noqa: E402
import vstop_probe as vp  # noqa: E402

SCRIPT = "blue_stop_probe"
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
    try:
        return vp.validate_names(names)
    except Exception as error:
        raise common.ValidationError("names invalid: %s" % error)


def liveness_checks(doc):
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
    c = doc["counters"]
    integrity = (int(c["missingScores"]) == 0 and int(c["invalidRows"]) == 0
                 and int(c["policyArgmaxMismatch"]) == 0 and int(c["deployedLabelMismatch"]) == 0
                 and int(c["malformedStopMenus"]) == 0 and int(c["freeBlueActionRows"]) == 0
                 and int(c["policyStopMenus"]) == 0
                 and int(c["eligibleMenus"]) == int(c["rowsWritten"]) + int(c["unscoredActMenus"])
                 and int(c["stopLabels"]) == int(c["deployedStopMenus"]))
    checks = {
        "rows_ge_6000": bool(len(rows) >= MIN_ROWS),
        "both_seats_ge_500": bool(seats[0] >= MIN_SEAT and seats[1] >= MIN_SEAT),
        "turn_le_8_ge_500": bool(early >= MIN_TURN),
        "turn_ge_9_ge_500": bool(late >= MIN_TURN),
        "split_rows_ge_500": bool(all(split_rows[k] >= MIN_SPLIT_ROWS for k in ("train", "val", "test"))),
        "split_disjoint": bool(disjoint),
        "counters_integrity": bool(integrity),
        "deployed_stop_gt_0": bool(int(c["deployedStopMenus"]) > 0),
        "deployed_equals_label": bool(int(c["stopLabels"]) == int(c["deployedStopMenus"])),
    }
    info = {"rows": len(rows), "seats": seats, "turn_le_8": early, "turn_ge_9": late,
            "split_rows": split_rows, "manifest": manifest}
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
    info = {"stop_share": share, "n_stop": overall_stop, "n_act": overall_act, "per_split": per_split}
    return checks, info


def analyse(doc, names, labels_path=None, label_sha=None, names_path=None, names_sha=None):
    validate_names(names)
    common.validate_blue_labels(doc)
    liveness, live_info = liveness_checks(doc)
    contrast, contrast_info = contrast_checks(doc)
    rows = doc["rows"]
    splits = common.split_indices(rows)
    metrics = {name: common.label_metrics(rows, splits[name]) for name in ("train", "val", "test")}
    metrics["all"] = common.label_metrics(rows)
    if not all(liveness.values()):
        return None, 1, live_info
    verdict = "GO" if all(contrast.values()) else "FILTER_REJECT"
    code = 0 if verdict == "GO" else 3
    report = {
        "type": "blue_stop_probe",
        "schema": "blue_stop_probe_v1",
        "verdict": verdict,
        "code": code,
        "labels_path": labels_path,
        "file_sha256": label_sha,
        "rows": len(rows),
        "liveness_checks": liveness,
        "contrast_checks": contrast,
        "counters": doc["counters"],
        "metrics": metrics,
        "split_manifest": live_info["manifest"],
        "hashes": {"label_sha256": label_sha, "names_sha256": names_sha},
    }
    return report, code, None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--labels", required=True)
    parser.add_argument("--names", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    try:
        out = common.check_coplan29_path(args.out, SCRIPT)
    except SystemExit as error:
        print("%s: %s" % (SCRIPT, error), flush=True)
        return 1
    if os.path.exists(out):
        print("%s: VOID output exists (refusing overwrite): %s" % (SCRIPT, out), flush=True)
        return 1
    try:
        for path in (args.labels, args.names):
            if not os.path.exists(path):
                raise common.ValidationError("missing input: %s" % path)
        with open(args.labels, encoding="utf-8") as handle:
            doc = json.load(handle)
        with open(args.names, encoding="utf-8-sig") as handle:
            names = json.load(handle)
        label_sha = common.file_sha256(args.labels)
        names_sha = common.file_sha256(args.names)
        report, code, early = analyse(doc, names, args.labels, label_sha, args.names, names_sha)
        if early is not None:
            raise common.ValidationError("liveness floor failed: %s" % early)
    except (ValueError, KeyError, TypeError, common.ValidationError, OSError) as error:
        print("%s: VOID %s" % (SCRIPT, error), flush=True)
        return 1
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=1)
    print("[BLUE-STOP-PROBE] verdict=%s code=%d rows=%d liveness=%s contrast=%s stop_share=%.4f"
          % (report["verdict"], code, report["rows"], json.dumps(report["liveness_checks"]),
             json.dumps(report["contrast_checks"]), report["metrics"]["all"]["stop_share"]), flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
