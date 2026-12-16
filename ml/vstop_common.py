"""Shared contracts for round 23 read-only matched V-STOP labels."""
import hashlib
import json
import math
import os

import numpy as np

import adv_label_common as adv

ValidationError = adv.ValidationError
OBS_SIZE = adv.OBS_SIZE
CAND_FEATURES = adv.CAND_FEATURES
MODEL_HASH = "cb4435f2c565373b"
SCHEMA_HASH = "0d05f00f83333ee9"
EXPECTED_WEIGHTS_COUNT = 369157
STOP_ID = 0
STOP_TYPES = adv.STOP_TYPES
FEATURE_NAMES = adv.FEATURE_NAMES
COUNTER_FIELDS = (
    "count1StopOnlyMenus", "eligibleMenus", "rowsWritten", "unscoredActMenus", "deployedStop0Menus",
    "excludedDeployedStop0Menus", "stopLabels", "actLabels", "missingScores", "invalidRows",
    "policyArgmaxMismatch", "blueMenus", "blueRankedMenus", "blueStopGapMenus", "blueScoresMissing",
)
ROW_FIELDS = ("positionKey", "gameKey", "type", "turn", "seat", "count", "menuIds", "menuFeatures",
              "observation", "stopIndex", "bestActIndex", "bestActId", "rawStopScore", "matchedStopScore",
              "bestActScore", "gapRaw", "gap", "labelStop", "policyIndex", "policyId", "deployedIndex", "deployedId")


def _is_int(v):
    return isinstance(v, (int, np.integer)) and not isinstance(v, bool)


def _is_num(v):
    return isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, bool) and math.isfinite(float(v))


def check_c_out(path):
    if not isinstance(path, str) or not os.path.isabs(path):
        raise SystemExit("vstop: path must be an absolute C: path, got %r" % path)
    raw = path.replace("\\", "/")
    if any(part == ".." for part in raw.split("/")):
        raise SystemExit("vstop: path escapes via '..': %s" % path)
    norm = os.path.normpath(path).replace("\\", "/")
    if not norm.lower().startswith("c:/") or "/../" in ("/" + norm.lower() + "/"):
        raise SystemExit("vstop: path must be canonical C:-only, got %s" % norm)
    return norm


def validate_preflight(doc):
    try:
        policy = adv.preflight_policy(doc)
    except adv.ValidationError as error:
        raise ValidationError("invalid preflight: %s" % error)
    return policy


def label_from_gap(best_act_score, matched_stop_score):
    return 1 if (float(best_act_score) - float(matched_stop_score)) < 0.0 else 0


def label_from_raw(best_act_score, raw_stop_score):
    return 1 if (float(best_act_score) - float(raw_stop_score)) < 0.0 else 0


def split_key(game_key):
    if not _is_int(game_key) or int(game_key) <= 0:
        raise ValidationError("game_key must be a positive integer")
    u = int(game_key) & 0xFFFFFFFFFFFFFFFF
    product = (u * 2654435761) & 0xFFFFFFFFFFFFFFFF
    return product % 1000


def split_name(game_key):
    key = split_key(game_key)
    if key < 600:
        return "train"
    if key < 800:
        return "val"
    return "test"


def split_indices(rows):
    out = {"train": [], "val": [], "test": []}
    game_splits = {}
    for i, row in enumerate(rows):
        g = int(row["gameKey"])
        s = split_name(g)
        if g in game_splits and game_splits[g] != s:
            raise ValidationError("game %d spans multiple splits" % g)
        game_splits[g] = s
        out[s].append(i)
    return {k: np.asarray(v, dtype=np.int64) for k, v in out.items()}


def split_manifest(rows):
    splits = {"train": set(), "val": set(), "test": set()}
    counts = {"train": 0, "val": 0, "test": 0}
    for row in rows:
        g = int(row["gameKey"])
        s = split_name(g)
        splits[s].add(g)
        counts[s] += 1
    splits_sorted = {k: sorted(v) for k, v in splits.items()}
    manifest = {"splits": splits_sorted, "counts": counts}
    canonical = json.dumps(manifest, separators=(",", ":"), sort_keys=True)
    manifest["sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return manifest


def check_manifest_equal(a, b):
    if a is None or b is None:
        raise ValidationError("missing split manifest")
    if a.get("splits") != b.get("splits") or a.get("counts") != b.get("counts") or a.get("sha256") != b.get("sha256"):
        raise ValidationError("split manifest mismatch")
    return True


def validate_labels(doc):
    if not isinstance(doc, dict):
        raise ValidationError("label document must be an object")
    for key in ("type", "games", "seed", "threads", "counters", "blueGap", "rows"):
        if key not in doc:
            raise ValidationError("label doc lacks %s" % key)
    if doc["type"] != "vstop":
        raise ValidationError("label type %r != 'vstop'" % doc["type"])
    for key in ("games", "threads"):
        if not _is_int(doc[key]) or int(doc[key]) <= 0:
            raise ValidationError("%s must be positive int" % key)
    if not _is_int(doc["seed"]):
        raise ValidationError("seed must be int")
    counters = doc["counters"]
    if not isinstance(counters, dict):
        raise ValidationError("counters must be an object")
    for key in COUNTER_FIELDS:
        if key not in counters or not _is_int(counters[key]) or int(counters[key]) < 0:
            raise ValidationError("counter %s missing/invalid" % key)
    for key in ("missingScores", "invalidRows", "policyArgmaxMismatch"):
        if int(counters[key]) != 0:
            raise ValidationError("counter %s must be 0 on valid labels" % key)
    rows = doc["rows"]
    if not isinstance(rows, list) or len(rows) == 0:
        raise ValidationError("rows must be a non-empty list")
    if int(counters["rowsWritten"]) != len(rows):
        raise ValidationError("rowsWritten != len(rows)")
    if int(counters["stopLabels"]) + int(counters["actLabels"]) != len(rows):
        raise ValidationError("stopLabels+actLabels != rowsWritten")
    if int(counters["eligibleMenus"]) != len(rows) + int(counters["unscoredActMenus"]) + int(counters["excludedDeployedStop0Menus"]):
        raise ValidationError("eligibleMenus identity violated")
    if int(counters["deployedStop0Menus"]) != int(counters["excludedDeployedStop0Menus"]):
        raise ValidationError("deployedStop0Menus != excludedDeployedStop0Menus")
    blue = doc["blueGap"]
    if not isinstance(blue, dict):
        raise ValidationError("blueGap must be object")
    for key in ("available", "rankedMenus", "rawStopGapMenus", "matchedStopGapMenus", "raw", "matched"):
        if key not in blue:
            raise ValidationError("blueGap lacks %s" % key)
    if not isinstance(blue["available"], bool):
        raise ValidationError("blueGap.available must be bool")
    for key in ("rankedMenus", "rawStopGapMenus", "matchedStopGapMenus"):
        if not _is_int(blue[key]) or int(blue[key]) < 0:
            raise ValidationError("blueGap.%s invalid" % key)
    if int(blue["rankedMenus"]) != int(counters["blueRankedMenus"]):
        raise ValidationError("blueGap.rankedMenus != blueRankedMenus")
    if int(blue["matchedStopGapMenus"]) != int(counters["blueStopGapMenus"]):
        raise ValidationError("blueGap.matchedStopGapMenus != blueStopGapMenus")
    if blue["available"] != (int(blue["rankedMenus"]) > 0):
        raise ValidationError("blueGap.available inconsistent")
    if blue["available"]:
        for name in ("raw", "matched"):
            stats = blue[name]
            if not isinstance(stats, dict):
                raise ValidationError("blueGap.%s must be object" % name)
            for key in ("mean", "min", "max"):
                if key not in stats or not _is_num(stats[key]):
                    raise ValidationError("blueGap.%s.%s invalid" % (name, key))
    else:
        if blue["raw"] is not None or blue["matched"] is not None:
            raise ValidationError("blueGap unavailable must have null stats")
    seen_pos = set()
    seen_sig = set()
    stop_count = 0
    act_count = 0
    for idx, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValidationError("row %d not object" % idx)
        for key in ROW_FIELDS:
            if key not in row:
                raise ValidationError("row %d lacks %s" % (idx, key))
        if row["type"] != "STANDARD_ACTION":
            raise ValidationError("row %d type != STANDARD_ACTION" % idx)
        pos = row["positionKey"]
        if not _is_int(pos) or int(pos) <= 0 or int(pos) in seen_pos:
            raise ValidationError("row %d invalid/duplicate positionKey" % idx)
        seen_pos.add(int(pos))
        gk = row["gameKey"]
        if not _is_int(gk) or int(gk) <= 0:
            raise ValidationError("row %d invalid gameKey" % idx)
        gk = int(gk)
        for key in ("turn", "seat", "count"):
            if not _is_int(row[key]):
                raise ValidationError("row %d %s must be int" % (idx, key))
        turn, seat, count = int(row["turn"]), int(row["seat"]), int(row["count"])
        if turn < 0 or seat not in (0, 1) or count < 2:
            raise ValidationError("row %d invalid turn/seat/count" % idx)
        ids = row["menuIds"]
        if not isinstance(ids, list) or len(ids) != count or not all(_is_int(x) for x in ids):
            raise ValidationError("row %d menuIds invalid" % idx)
        ids = [int(x) for x in ids]
        if ids.count(STOP_ID) != 1:
            raise ValidationError("row %d menuIds must contain STOP0 once" % idx)
        stop_idx = row["stopIndex"]
        if not _is_int(stop_idx) or not (0 <= int(stop_idx) < count) or ids[int(stop_idx)] != STOP_ID:
            raise ValidationError("row %d stopIndex invalid" % idx)
        best_idx = row["bestActIndex"]
        if not _is_int(best_idx) or not (0 <= int(best_idx) < count) or ids[int(best_idx)] == STOP_ID:
            raise ValidationError("row %d bestActIndex invalid" % idx)
        if not _is_int(row["bestActId"]) or int(row["bestActId"]) != ids[int(best_idx)]:
            raise ValidationError("row %d bestActId mismatch" % idx)
        feats = row["menuFeatures"]
        if not isinstance(feats, list) or len(feats) != count:
            raise ValidationError("row %d menuFeatures count mismatch" % idx)
        for j, feat in enumerate(feats):
            if not isinstance(feat, list) or len(feat) != CAND_FEATURES or not all(_is_num(x) for x in feat):
                raise ValidationError("row %d menuFeatures[%d] invalid" % (idx, j))
        obs = row["observation"]
        if not isinstance(obs, list) or len(obs) != OBS_SIZE or not all(_is_num(x) for x in obs):
            raise ValidationError("row %d observation invalid" % idx)
        for key in ("rawStopScore", "matchedStopScore", "bestActScore", "gapRaw", "gap"):
            if not _is_num(row[key]):
                raise ValidationError("row %d %s non-finite/invalid" % (idx, key))
        if abs(float(row["gapRaw"]) - (float(row["bestActScore"]) - float(row["rawStopScore"]))) > 1e-6:
            raise ValidationError("row %d gapRaw arithmetic mismatch" % idx)
        if abs(float(row["gap"]) - (float(row["bestActScore"]) - float(row["matchedStopScore"]))) > 1e-6:
            raise ValidationError("row %d gap arithmetic mismatch" % idx)
        if not isinstance(row["labelStop"], bool) or row["labelStop"] != (float(row["gap"]) < 0.0):
            raise ValidationError("row %d labelStop mismatch" % idx)
        for key in ("policyIndex", "deployedIndex"):
            if not _is_int(row[key]) or not (0 <= int(row[key]) < count):
                raise ValidationError("row %d %s out of range" % (idx, key))
        if not _is_int(row["policyId"]) or int(row["policyId"]) != ids[int(row["policyIndex"])] or int(row["policyId"]) == STOP_ID:
            raise ValidationError("row %d policyId invalid/STOP" % idx)
        if not _is_int(row["deployedId"]) or int(row["deployedId"]) != ids[int(row["deployedIndex"])] or int(row["deployedId"]) == STOP_ID:
            raise ValidationError("row %d deployedId invalid/STOP" % idx)
        sig = (gk, turn, seat, tuple(ids), round(float(row["rawStopScore"]), 5), round(float(row["matchedStopScore"]), 5))
        if sig in seen_sig:
            raise ValidationError("row %d duplicate menu signature" % idx)
        seen_sig.add(sig)
        if row["labelStop"]:
            stop_count += 1
        else:
            act_count += 1
    if stop_count != int(counters["stopLabels"]) or act_count != int(counters["actLabels"]):
        raise ValidationError("label counts do not match rows")
    return doc


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def label_metrics(rows, indices=None):
    subset = rows if indices is None else [rows[int(i)] for i in indices]
    if not subset:
        return {"rows": 0}
    matched = np.asarray([float(r["gap"]) for r in subset], dtype=np.float64)
    raw = np.asarray([float(r["gapRaw"]) for r in subset], dtype=np.float64)
    labels = np.asarray([bool(r["labelStop"]) for r in subset], dtype=bool)
    turns = np.asarray([int(r["turn"]) for r in subset], dtype=np.int64)
    seats = np.asarray([int(r["seat"]) for r in subset], dtype=np.int64)
    kinds = {}
    for r in subset:
        k = str(int(r["deployedId"]))
        kinds[k] = kinds.get(k, 0) + 1
    return {
        "rows": int(len(subset)),
        "stop_share": float(np.mean(labels)),
        "stop_labels": int(labels.sum()),
        "act_labels": int(len(labels) - labels.sum()),
        "matched_gap": {"mean": float(np.mean(matched)), "median": float(np.median(matched)),
                        "sd": float(np.std(matched, ddof=1)) if len(matched) > 1 else 0.0,
                        "q10": float(np.percentile(matched, 10, method="linear")),
                        "q90": float(np.percentile(matched, 90, method="linear"))},
        "raw_gap": {"mean": float(np.mean(raw)), "median": float(np.median(raw)),
                    "sd": float(np.std(raw, ddof=1)) if len(raw) > 1 else 0.0,
                    "q10": float(np.percentile(raw, 10, method="linear")),
                    "q90": float(np.percentile(raw, 90, method="linear"))},
        "seats": {str(s): int(np.sum(seats == s)) for s in (0, 1)},
        "turn_bands": {"turn_le_8": int(np.sum(turns <= 8)), "turn_9_14": int(np.sum((turns >= 9) & (turns <= 14))),
                       "turn_ge_15": int(np.sum(turns >= 15))},
        "deployed_kind_counts": dict(sorted(kinds.items(), key=lambda kv: int(kv[0]))),
    }
