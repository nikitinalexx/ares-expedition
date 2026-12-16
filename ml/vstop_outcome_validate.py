"""Round 24 Stage 1: validate the matched V-gap STOP teacher against the round-22 240 paired-world outcomes."""
import argparse
import hashlib
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
PREFIX = "c:/ares/tmp/coplan24/"
EXPECTED_KEYS = list(range(4110001, 4110241))
EXPECTED_COUNTERS = {
    "positionsRequested": 240, "rowsWritten": 240, "noCaptureRetries": 7,
    "rejectedDeployedStopPositions": 0, "rejectedDeployedStopEvents": 0,
    "missingAfterChoiceErrors": 0, "invalidChoiceErrors": 0, "policyArgmaxMismatch": 0,
    "invalidRows": 0, "unscoredActMenus": 0,
}
REPLAY_ROW_FIELDS = ("positionKey", "type", "turn", "seat", "count", "menuIds", "menuFeatures", "observation",
                     "stopIndex", "bestActIndex", "bestActId", "rawStopScore", "matchedStopScore", "bestActScore",
                     "gapRaw", "gap", "labelStop", "policyIndex", "policyId", "deployedIndex", "deployedId")
PILOT_REQUIRED = ("positionKey", "type", "turn", "seat", "count", "menuIds", "menuFeatures", "observation",
                  "stopIndex", "deployedChosenIndex", "deployedChosenId", "stopWorlds", "actWorlds", "worldSeeds")
BAR_MEAN_STOP = 0.5
BAR_DIFF = 1.0
BOOTSTRAP_SEED = 43120
BOOTSTRAP_N = 4000


class ValidationError(Exception):
    pass


def check_c_out(path):
    if not isinstance(path, str) or not os.path.isabs(path):
        raise SystemExit("vstop_outcome_validate: --out must be absolute C: path under %s" % PREFIX)
    raw = path.replace("\\", "/")
    if any(part == ".." for part in raw.split("/")):
        raise SystemExit("vstop_outcome_validate: --out escapes via '..'")
    norm = os.path.normpath(path).replace("\\", "/")
    if not norm.lower().startswith(PREFIX):
        raise SystemExit("vstop_outcome_validate: --out must be under %s, got %s" % (PREFIX, norm))
    return norm


def _is_int(v):
    return isinstance(v, (int, np.integer)) and not isinstance(v, bool)


def _is_num(v):
    return isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, bool) and math.isfinite(float(v))


def validate_replay_doc(doc, positions=240, threads=14, seed0=4110000, min_turn=1, max_turn=20):
    if not isinstance(doc, dict):
        raise ValidationError("replay doc must be object")
    expected_top = {"type": "relabelvgap", "positions": int(positions), "threads": int(threads),
                    "seed0": int(seed0), "minTurn": int(min_turn), "maxTurn": int(max_turn),
                    "typeName": "STANDARD_ACTION", "forceId": 0, "rate": 1.0, "require": "any"}
    for key, want in expected_top.items():
        if key not in doc:
            raise ValidationError("replay lacks %s" % key)
        if doc[key] != want:
            raise ValidationError("replay %s=%r != %r" % (key, doc[key], want))
    counters = doc.get("counters")
    if not isinstance(counters, dict):
        raise ValidationError("replay counters missing")
    for key, want in EXPECTED_COUNTERS.items():
        if key not in counters or not _is_int(counters[key]):
            raise ValidationError("replay counter %s missing/invalid" % key)
        if int(counters[key]) != int(want):
            raise ValidationError("replay counter %s=%r != %r" % (key, counters[key], want))
    rows = doc.get("rows")
    if not isinstance(rows, list) or len(rows) != int(positions):
        raise ValidationError("replay rows length != %d" % positions)
    if int(counters["rowsWritten"]) != len(rows):
        raise ValidationError("replay rowsWritten != len(rows)")
    seen = set()
    for idx, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValidationError("replay row %d not object" % idx)
        for key in REPLAY_ROW_FIELDS:
            if key not in row:
                raise ValidationError("replay row %d lacks %s" % (idx, key))
        if row["type"] != "STANDARD_ACTION":
            raise ValidationError("replay row %d type != STANDARD_ACTION" % idx)
        pos = row["positionKey"]
        if not _is_int(pos) or int(pos) <= 0 or int(pos) in seen:
            raise ValidationError("replay row %d invalid/duplicate positionKey" % idx)
        seen.add(int(pos))
        for key in ("turn", "seat", "count"):
            if not _is_int(row[key]):
                raise ValidationError("replay row %d %s must be int" % (idx, key))
        turn, seat, count = int(row["turn"]), int(row["seat"]), int(row["count"])
        if turn < 0 or seat not in (0, 1) or count < 2:
            raise ValidationError("replay row %d invalid turn/seat/count" % idx)
        ids = row["menuIds"]
        if not isinstance(ids, list) or len(ids) != count or not all(_is_int(x) for x in ids):
            raise ValidationError("replay row %d menuIds invalid" % idx)
        ids = [int(x) for x in ids]
        if ids.count(0) != 1:
            raise ValidationError("replay row %d menuIds must contain STOP0 once" % idx)
        stop_idx = row["stopIndex"]
        if not _is_int(stop_idx) or not (0 <= int(stop_idx) < count) or ids[int(stop_idx)] != 0:
            raise ValidationError("replay row %d stopIndex invalid" % idx)
        best_idx = row["bestActIndex"]
        if not _is_int(best_idx) or not (0 <= int(best_idx) < count) or ids[int(best_idx)] == 0:
            raise ValidationError("replay row %d bestActIndex invalid" % idx)
        if not _is_int(row["bestActId"]) or int(row["bestActId"]) != ids[int(best_idx)]:
            raise ValidationError("replay row %d bestActId mismatch" % idx)
        feats = row["menuFeatures"]
        if not isinstance(feats, list) or len(feats) != count:
            raise ValidationError("replay row %d menuFeatures count mismatch" % idx)
        for j, feat in enumerate(feats):
            if not isinstance(feat, list) or len(feat) != 20 or not all(_is_num(x) for x in feat):
                raise ValidationError("replay row %d menuFeatures[%d] invalid" % (idx, j))
        obs = row["observation"]
        if not isinstance(obs, list) or len(obs) != 1282 or not all(_is_num(x) for x in obs):
            raise ValidationError("replay row %d observation invalid" % idx)
        for key in ("rawStopScore", "matchedStopScore", "bestActScore", "gapRaw", "gap"):
            if not _is_num(row[key]):
                raise ValidationError("replay row %d %s invalid" % (idx, key))
        if abs(float(row["gapRaw"]) - (float(row["bestActScore"]) - float(row["rawStopScore"]))) > 1e-6:
            raise ValidationError("replay row %d gapRaw arithmetic mismatch" % idx)
        if abs(float(row["gap"]) - (float(row["bestActScore"]) - float(row["matchedStopScore"]))) > 1e-6:
            raise ValidationError("replay row %d gap arithmetic mismatch" % idx)
        if not isinstance(row["labelStop"], bool) or row["labelStop"] != (float(row["gap"]) < 0.0):
            raise ValidationError("replay row %d labelStop mismatch" % idx)
        for key in ("policyIndex", "deployedIndex"):
            if not _is_int(row[key]) or not (0 <= int(row[key]) < count):
                raise ValidationError("replay row %d %s out of range" % (idx, key))
        if not _is_int(row["policyId"]) or int(row["policyId"]) != ids[int(row["policyIndex"])] or int(row["policyId"]) == 0:
            raise ValidationError("replay row %d policyId invalid/STOP" % idx)
        if int(row["deployedIndex"]) != int(best_idx) or not _is_int(row["deployedId"]) \
                or int(row["deployedId"]) != ids[int(row["deployedIndex"])] or int(row["deployedId"]) == 0:
            raise ValidationError("replay row %d deployedIndex/deployedId invalid for a written row" % idx)
    if set(seen) != set(EXPECTED_KEYS):
        raise ValidationError("replay positionKey set != 4110001..4110240")
    return doc


def validate_pilot(rows, meta, stats):
    if not isinstance(rows, list) or len(rows) != 240:
        raise ValidationError("pilot JSON must be a bare 240-row list")
    if not isinstance(meta, dict):
        raise ValidationError("pilot meta must be object")
    exact_meta = {"positions": 240, "worlds": 16, "minTurn": 1, "maxTurn": 20, "seed0": 4110000,
                  "seed": 41101, "type": "STANDARD_ACTION", "forceId": 0, "rows": 240}
    for key, want in exact_meta.items():
        if key not in meta or meta[key] != want:
            raise ValidationError("pilot meta %s=%r != %r" % (key, meta.get(key), want))
    rej = meta.get("rejected")
    if not isinstance(rej, dict) or rej.get("noCaptureRetries") != 7 \
            or rej.get("rejectedDeployedStopPositions") != 0 or rej.get("rejectedDeployedStopEvents") != 0 \
            or rej.get("missingAfterChoiceErrors") != 0 or rej.get("invalidChoiceErrors") != 0:
        raise ValidationError("pilot meta rejected counters mismatch")
    seen = set()
    for idx, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValidationError("pilot row %d not object" % idx)
        for key in PILOT_REQUIRED:
            if key not in row:
                raise ValidationError("pilot row %d lacks %s" % (idx, key))
        pos = row["positionKey"]
        if not _is_int(pos) or int(pos) <= 0 or int(pos) in seen:
            raise ValidationError("pilot row %d invalid/duplicate positionKey" % idx)
        seen.add(int(pos))
        if row["type"] != "STANDARD_ACTION":
            raise ValidationError("pilot row %d type mismatch" % idx)
        for key in ("turn", "seat", "count", "stopIndex", "deployedChosenIndex"):
            if not _is_int(row[key]):
                raise ValidationError("pilot row %d %s must be int" % (idx, key))
        if int(row["seat"]) not in (0, 1) or int(row["count"]) < 2 or int(row["turn"]) < 0:
            raise ValidationError("pilot row %d invalid turn/seat/count" % idx)
        ids = row["menuIds"]
        if not isinstance(ids, list) or len(ids) != int(row["count"]) or not all(_is_int(x) for x in ids):
            raise ValidationError("pilot row %d menuIds invalid" % idx)
        ids = [int(x) for x in ids]
        if ids.count(0) != 1 or not (0 <= int(row["stopIndex"]) < len(ids)) \
                or ids[int(row["stopIndex"])] != 0:
            raise ValidationError("pilot row %d STOP0/stopIndex invalid" % idx)
        dep = int(row["deployedChosenIndex"])
        if not (0 <= dep < len(ids)) or not _is_int(row["deployedChosenId"]) \
                or int(row["deployedChosenId"]) != ids[dep] or int(row["deployedChosenId"]) == 0:
            raise ValidationError("pilot row %d deployed choice invalid" % idx)
        feats = row["menuFeatures"]
        if not isinstance(feats, list) or len(feats) != len(ids):
            raise ValidationError("pilot row %d menuFeatures count mismatch" % idx)
        for j, feat in enumerate(feats):
            if not isinstance(feat, list) or len(feat) != 20 or not all(_is_num(x) for x in feat):
                raise ValidationError("pilot row %d menuFeatures[%d] invalid" % (idx, j))
        obs = row["observation"]
        if not isinstance(obs, list) or len(obs) != 1282 or not all(_is_num(x) for x in obs):
            raise ValidationError("pilot row %d observation invalid" % idx)
        for key in ("stopWorlds", "actWorlds", "worldSeeds"):
            arr = row[key]
            if not isinstance(arr, list) or len(arr) != 16:
                raise ValidationError("pilot row %d %s length != 16" % (idx, key))
        for key in ("stopWorlds", "actWorlds"):
            if not all(_is_num(x) for x in row[key]):
                raise ValidationError("pilot row %d %s non-finite" % (idx, key))
        if not all(_is_int(x) for x in row["worldSeeds"]):
            raise ValidationError("pilot row %d worldSeeds non-int" % idx)
    if set(seen) != set(EXPECTED_KEYS):
        raise ValidationError("pilot positionKey set != 4110001..4110240")
    if not isinstance(stats, dict) or stats.get("rows") != 240:
        raise ValidationError("pilot stats rows != 240")
    diag = stats.get("diagnostics")
    if not isinstance(diag, dict):
        raise ValidationError("pilot stats diagnostics missing")
    for key in ("delta_mean", "delta_std_state", "delta_sd_state"):
        if key not in diag or not _is_num(diag[key]):
            raise ValidationError("pilot stats diagnostics.%s missing" % key)
    deltas = np.asarray([float(np.mean(np.asarray(r["stopWorlds"], dtype=np.float64) -
                                       np.asarray(r["actWorlds"], dtype=np.float64))) for r in rows], dtype=np.float64)
    mean = float(np.mean(deltas))
    sd = float(np.std(deltas, ddof=1))
    if abs(float(diag["delta_mean"]) - mean) > 1e-6:
        raise ValidationError("pilot stats delta_mean mismatch: %r vs %r" % (diag["delta_mean"], mean))
    for key in ("delta_std_state", "delta_sd_state"):
        if abs(float(diag[key]) - sd) > 1e-6:
            raise ValidationError("pilot stats %s mismatch with ddof=1 sample sd: %r vs %r"
                                  % (key, diag[key], sd))
    return True


def drift_check(replay_rows, pilot_by_key):
    for r in replay_rows:
        p = pilot_by_key[int(r["positionKey"])]
        for key in ("count", "turn", "seat", "stopIndex"):
            if int(r[key]) != int(p[key]):
                raise ValidationError("replay drift on %s at key %s" % (key, r["positionKey"]))
        if [int(x) for x in r["menuIds"]] != [int(x) for x in p["menuIds"]]:
            raise ValidationError("replay drift on menuIds at key %s" % r["positionKey"])
        if int(r["deployedIndex"]) != int(p["deployedChosenIndex"]) or int(r["deployedId"]) != int(p["deployedChosenId"]):
            raise ValidationError("replay drift on deployed choice at key %s" % r["positionKey"])
        rf = np.asarray(r["menuFeatures"], dtype=np.float64)
        pf = np.asarray(p["menuFeatures"], dtype=np.float64)
        if rf.shape != pf.shape or np.max(np.abs(rf - pf)) > 1e-5:
            raise ValidationError("replay drift on menuFeatures at key %s" % r["positionKey"])
        ro = np.asarray(r["observation"], dtype=np.float64)
        po = np.asarray(p["observation"], dtype=np.float64)
        if ro.shape != po.shape or np.max(np.abs(ro - po)) > 1e-5:
            raise ValidationError("replay drift on observation at key %s" % r["positionKey"])
    return True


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


def _spearman(x, y):
    rx, ry = _ranks(x), _ranks(y)
    if np.std(rx) == 0 or np.std(ry) == 0:
        return None
    return float(np.corrcoef(rx, ry)[0, 1])


def _auc(scores, positive):
    scores = np.asarray(scores, dtype=np.float64)
    positive = np.asarray(positive, dtype=bool)
    n_pos = int(positive.sum())
    n_neg = int(len(positive) - n_pos)
    if n_pos == 0 or n_neg == 0:
        return None
    ranks = _ranks(scores)
    return float((np.sum(ranks[positive]) - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg))


def _bootstrap_diff(delta_stop, delta_act, n_boot=BOOTSTRAP_N, seed=BOOTSTRAP_SEED):
    if len(delta_stop) == 0 or len(delta_act) == 0:
        return None
    rng = np.random.default_rng(int(seed))
    out = np.empty(n_boot, dtype=np.float64)
    for b in range(n_boot):
        s = delta_stop[rng.integers(0, len(delta_stop), size=len(delta_stop))]
        a = delta_act[rng.integers(0, len(delta_act), size=len(delta_act))]
        out[b] = float(np.mean(s) - np.mean(a))
    return {"mean": float(np.mean(out)), "ci_low": float(np.percentile(out, 2.5, method="linear")),
            "ci_high": float(np.percentile(out, 97.5, method="linear")), "n_boot": int(n_boot), "seed": int(seed)}


def analyse(replay, pilot_rows, pilot_meta, pilot_stats):
    validate_replay_doc(replay)
    validate_pilot(pilot_rows, pilot_meta, pilot_stats)
    pilot_by_key = {int(r["positionKey"]): r for r in pilot_rows}
    drift_check(replay["rows"], pilot_by_key)
    rows = replay["rows"]
    turn = np.asarray([int(r["turn"]) for r in rows], dtype=np.int64)
    seat = np.asarray([int(r["seat"]) for r in rows], dtype=np.int64)
    liveness = {
        "seat0_ge_20": bool(int(np.sum(seat == 0)) >= 20),
        "seat1_ge_20": bool(int(np.sum(seat == 1)) >= 20),
        "turn_le_8_ge_20": bool(int(np.sum(turn <= 8)) >= 20),
        "turn_ge_9_ge_20": bool(int(np.sum(turn >= 9)) >= 20),
    }
    if not all(liveness.values()):
        return None, 1, {"verdict": "VOID", "code": 1, "liveness_checks": liveness}
    deltas = []
    labels = []
    matched_gap = []
    raw_gap = []
    for r in rows:
        p = pilot_by_key[int(r["positionKey"])]
        diff = np.asarray(p["stopWorlds"], dtype=np.float64) - np.asarray(p["actWorlds"], dtype=np.float64)
        deltas.append(float(np.mean(diff)))
        labels.append(bool(r["labelStop"]))
        matched_gap.append(float(r["gap"]))
        raw_gap.append(float(r["rawGap"]) if "rawGap" in r else float(r["gapRaw"]))
    deltas = np.asarray(deltas, dtype=np.float64)
    labels = np.asarray(labels, dtype=bool)
    matched_gap = np.asarray(matched_gap, dtype=np.float64)
    raw_gap = np.asarray(raw_gap, dtype=np.float64)
    n_stop = int(labels.sum())
    n_act = int(len(labels) - n_stop)
    contrast = {"n_stop_ge_20": bool(n_stop >= 20), "n_act_ge_20": bool(n_act >= 20)}
    ds = deltas[labels]
    da = deltas[~labels]
    mu_stop = float(np.mean(ds)) if len(ds) else None
    mu_act = float(np.mean(da)) if len(da) else None
    diff = (mu_stop - mu_act) if (mu_stop is not None and mu_act is not None) else None
    boot = _bootstrap_diff(ds, da) if all(contrast.values()) else None
    if all(contrast.values()):
        bars = {
            "mean_delta_stop_ge_0.5": bool(mu_stop >= BAR_MEAN_STOP),
            "diff_ge_1.0": bool(diff >= BAR_DIFF),
            "bootstrap_ci_low_gt_0": bool(boot is not None and boot["ci_low"] > 0.0),
        }
    else:
        bars = {"mean_delta_stop_ge_0.5": False, "diff_ge_1.0": False, "bootstrap_ci_low_gt_0": False}
    verdict, code = ("GO", 0) if (all(contrast.values()) and all(bars.values())) else ("FILTER_REJECT", 3)
    se_diff = None
    welch_ci = None
    if len(ds) > 1 and len(da) > 1:
        se_diff = math.sqrt(float(np.var(ds, ddof=1)) / len(ds) + float(np.var(da, ddof=1)) / len(da))
        welch_ci = [float(diff - 1.959963984540054 * se_diff), float(diff + 1.959963984540054 * se_diff)]
    nonzero = deltas != 0.0
    sensitivity = None
    if int(nonzero.sum()) > 0:
        nz_labels = labels[nonzero]
        sensitivity = {
            "rows": int(nonzero.sum()),
            "mu_stop": float(np.mean(deltas[nonzero][nz_labels])) if nz_labels.any() else None,
            "mu_act": float(np.mean(deltas[nonzero][~nz_labels])) if (~nz_labels).any() else None,
        }
    raw_stop_gap = -raw_gap
    matched_stop_gap = -matched_gap
    report = {
        "verdict": verdict, "code": code,
        "liveness_checks": liveness, "contrast_checks": contrast, "bars": bars,
        "counts": {"rows": len(rows), "n_stop": n_stop, "n_act": n_act,
                   "seats": {str(s): int(np.sum(seat == s)) for s in (0, 1)},
                   "turn_le_8": int(np.sum(turn <= 8)), "turn_ge_9": int(np.sum(turn >= 9))},
        "outcome": {
            "overall_mean_delta": float(np.mean(deltas)),
            "mean_delta_stop": mu_stop, "mean_delta_act": mu_act, "diff": diff,
            "median_delta_stop": float(np.median(ds)) if len(ds) else None,
            "median_delta_act": float(np.median(da)) if len(da) else None,
            "se_diff": se_diff, "welch_normal_ci95": welch_ci, "bootstrap_diff": boot,
        },
        "gap_diagnostics": {
            "matched_gap_mean_stop": float(np.mean(matched_gap[labels])) if n_stop else None,
            "matched_gap_mean_act": float(np.mean(matched_gap[~labels])) if n_act else None,
            "raw_gap_mean_stop": float(np.mean(raw_gap[labels])) if n_stop else None,
            "raw_gap_mean_act": float(np.mean(raw_gap[~labels])) if n_act else None,
            "raw_gap_diff": (float(np.mean(raw_gap[labels]) - np.mean(raw_gap[~labels]))
                             if n_stop and n_act else None),
            "spearman_neg_gap_vs_delta": _spearman(matched_stop_gap, deltas),
            "auc_neg_gap_for_delta_gt_0": _auc(matched_stop_gap, deltas > 0.0),
            "sign_agreement": float(np.mean(labels == (deltas > 0.0))),
            "raw_auc_neg_gap_for_delta_gt_0": _auc(raw_stop_gap, deltas > 0.0),
        },
        "sensitivity_excluding_zero_delta": sensitivity,
        "power_disclosure": {
            "note": "Stage 1 N=240 is a low-power filter; bars were chosen knowing pilot overall mean delta "
                    "+0.2747; expected ~86 stop / ~154 act, SE diff ~0.60, MDE80 ~1.67, power at true diff +1.0 "
                    "~39-43% two-sided 5%, joint with mean_delta_stop>=+0.5 lower; FILTER_REJECT is failure to "
                    "confirm at these bars, not proof of zero predictive value.",
            "sampling_weight_note": "one state per capture game at a random target turn (round22 replay) vs all "
                                    "eligible menus/game in the round23 seed43100 label set",
        },
        "hashes": {
            "replay_doc_sha256": None,
            "pilot_rows_sha256": None,
        },
    }
    return report, code, None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--replay", required=True)
    parser.add_argument("--pilot", required=True)
    parser.add_argument("--pilot-stats", required=True)
    parser.add_argument("--pilot-meta", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    try:
        out = check_c_out(args.out)
    except SystemExit as error:
        print("vstop_outcome_validate: %s" % error, flush=True)
        return 1
    if os.path.exists(out):
        print("vstop_outcome_validate: refusing overwrite, output exists: %s" % out, flush=True)
        return 1
    try:
        for path in (args.replay, args.pilot, args.pilot_stats, args.pilot_meta):
            if not os.path.exists(path):
                raise ValidationError("missing input: %s" % path)
        with open(args.replay, encoding="utf-8") as handle:
            replay = json.load(handle)
        with open(args.pilot, encoding="utf-8") as handle:
            pilot = json.load(handle)
        with open(args.pilot_stats, encoding="utf-8") as handle:
            stats = json.load(handle)
        with open(args.pilot_meta, encoding="utf-8") as handle:
            meta = json.load(handle)
        report, code, early = analyse(replay, pilot, meta, stats)
        if early is not None:
            raise ValidationError("liveness floor failed: %s" % early["liveness_checks"])
        report["hashes"]["replay_doc_sha256"] = hashlib.sha256(open(args.replay, "rb").read()).hexdigest()
        report["hashes"]["pilot_rows_sha256"] = hashlib.sha256(open(args.pilot, "rb").read()).hexdigest()
    except (ValueError, KeyError, TypeError, ValidationError, OSError) as error:
        print("vstop_outcome_validate: VOID %s" % error, flush=True)
        return 1
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=1)
    print("[VSTOP-OUTCOME] verdict=%s code=%d n_stop=%d n_act=%d mu_stop=%s mu_act=%s diff=%s ci=%s bars=%s"
          % (report["verdict"], code, report["counts"]["n_stop"], report["counts"]["n_act"],
             report["outcome"]["mean_delta_stop"], report["outcome"]["mean_delta_act"],
             report["outcome"]["diff"], json.dumps(report["outcome"]["bootstrap_diff"]),
             json.dumps(report["bars"])), flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
