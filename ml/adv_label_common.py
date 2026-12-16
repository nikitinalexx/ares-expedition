"""Shared contracts for round 22 STANDARD_ACTION paired STOP/ACT labels (Review 53).

Imported by parent_stop_preflight, adv_label_collect, adv_label_probe, train_adv_policy and adv_label_screen:
exact row validation, delta/continuous target helpers, positionKey split/manifest, two-level bootstrap, noise/saturation
diagnostics, parent-stop preflight validation and counted-retry tolerance.
"""
import hashlib
import json
import math

import numpy as np

TYPE = "STANDARD_ACTION"
STOP_ID = 0
OBS_SIZE = 1282
CAND_FEATURES = 20
WORLDS = 16
MINI_WORLDS = 4
TAU = 2.0
CLIP_T = 3.0
SATURATION_ABS_DELTA = 6.0
POSITIVE_STOP_DELTA = 2.0
FEATURE_NAMES = {87: "mc", 1236: "hand:cards/10", 1255: "hand:affordable_cards/10", 997: "extra:round/40"}
STOP_TYPES = ("STANDARD_ACTION", "BUILD_CARD", "PERFORM_BLUE_ACTION", "SELL_CARDS_LAST_ROUND", "MULLIGAN")


class ValidationError(Exception):
    pass


def _is_int(v):
    return isinstance(v, (int, np.integer)) and not isinstance(v, bool)


def _is_num(v):
    return isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, bool) and math.isfinite(float(v))


def validate_rows(rows, expected_worlds=WORLDS, expected_type=TYPE):
    """Validate the exact STANDARD_ACTION row contract; returns normalized rows with numpy arrays."""
    if not isinstance(rows, list) or len(rows) == 0:
        raise ValidationError("rows must be a non-empty JSON list")
    if not _is_int(expected_worlds) or int(expected_worlds) < 1:
        raise ValidationError("expected_worlds must be positive")
    expected_worlds = int(expected_worlds)
    normalized = []
    seen_keys = set()
    for idx, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValidationError("row %d is not an object" % idx)
        for key in ("positionKey", "turn", "seat", "count", "menuIds", "menuFeatures", "deployedChosenIndex",
                    "deployedChosenId", "stopIndex", "stopWorlds", "actWorlds", "worldSeeds", "observation", "type"):
            if key not in row:
                raise ValidationError("row %d lacks %s" % (idx, key))
        if row["type"] != expected_type:
            raise ValidationError("row %d type %r != %r" % (idx, row["type"], expected_type))
        pos_key = row["positionKey"]
        if not _is_int(pos_key) or int(pos_key) <= 0:
            raise ValidationError("row %d invalid positionKey %r" % (idx, pos_key))
        pos_key = int(pos_key)
        if pos_key in seen_keys:
            raise ValidationError("duplicate positionKey %d" % pos_key)
        seen_keys.add(pos_key)
        turn = row["turn"]
        if not _is_int(turn) or int(turn) < 0:
            raise ValidationError("row %d invalid turn %r" % (idx, turn))
        seat = row["seat"]
        if not _is_int(seat) or int(seat) not in (0, 1):
            raise ValidationError("row %d invalid seat %r (must be 0 or 1)" % (idx, seat))
        count = row["count"]
        if not _is_int(count) or int(count) < 2:
            raise ValidationError("row %d invalid count %r (need >=2)" % (idx, count))
        count = int(count)
        menu_ids = row["menuIds"]
        if not isinstance(menu_ids, list) or len(menu_ids) != count or not all(_is_int(x) for x in menu_ids):
            raise ValidationError("row %d menuIds must be %d integers" % (idx, count))
        menu_ids = [int(x) for x in menu_ids]
        if menu_ids.count(STOP_ID) != 1:
            raise ValidationError("row %d menuIds must contain STOP %d exactly once (got %d)"
                                  % (idx, STOP_ID, menu_ids.count(STOP_ID)))
        stop_idx = row["stopIndex"]
        if not _is_int(stop_idx) or not (0 <= int(stop_idx) < count) or menu_ids[int(stop_idx)] != STOP_ID:
            raise ValidationError("row %d stopIndex does not point at STOP %d" % (idx, STOP_ID))
        stop_idx = int(stop_idx)
        feats = row["menuFeatures"]
        if not isinstance(feats, list) or len(feats) != count:
            raise ValidationError("row %d menuFeatures must have count=%d rows" % (idx, count))
        norm_feats = []
        for j, feat in enumerate(feats):
            if not isinstance(feat, list) or len(feat) != CAND_FEATURES:
                raise ValidationError("row %d menuFeatures[%d] width != %d" % (idx, j, CAND_FEATURES))
            if not all(_is_num(x) for x in feat):
                raise ValidationError("row %d menuFeatures[%d] non-finite/non-numeric" % (idx, j))
            norm_feats.append(np.asarray(feat, dtype=np.float32))
        dep_idx = row["deployedChosenIndex"]
        if not _is_int(dep_idx) or not (0 <= int(dep_idx) < count):
            raise ValidationError("row %d deployedChosenIndex out of range" % idx)
        dep_idx = int(dep_idx)
        dep_id = row["deployedChosenId"]
        if not _is_int(dep_id) or int(dep_id) != menu_ids[dep_idx] or int(dep_id) == STOP_ID:
            raise ValidationError("row %d deployedChosenId invalid/STOP/mismatch with menu" % idx)
        obs = row["observation"]
        if not isinstance(obs, list) or len(obs) != OBS_SIZE or not all(_is_num(x) for x in obs):
            raise ValidationError("row %d observation must be %d finite numbers" % (idx, OBS_SIZE))
        stop_w = row["stopWorlds"]
        act_w = row["actWorlds"]
        seeds = row["worldSeeds"]
        if not isinstance(stop_w, list) or not isinstance(act_w, list) or not isinstance(seeds, list):
            raise ValidationError("row %d worlds arrays must be lists" % idx)
        if len(stop_w) != expected_worlds or len(act_w) != expected_worlds or len(seeds) != expected_worlds:
            raise ValidationError("row %d world arrays length != K=%d" % (idx, expected_worlds))
        if not all(_is_num(x) for x in stop_w) or not all(_is_num(x) for x in act_w):
            raise ValidationError("row %d non-finite world margins" % idx)
        if not all(_is_int(x) for x in seeds):
            raise ValidationError("row %d worldSeeds must be integers" % idx)
        norm = dict(row)
        norm.update({"positionKey": pos_key, "turn": int(turn), "seat": int(seat), "count": count,
                     "menuIds": np.asarray(menu_ids, dtype=np.int64), "menuFeatures": norm_feats,
                     "deployedChosenIndex": dep_idx, "deployedChosenId": int(dep_id), "stopIndex": stop_idx,
                     "observation": np.asarray(obs, dtype=np.float32),
                     "stopWorlds": np.asarray(stop_w, dtype=np.float64),
                     "actWorlds": np.asarray(act_w, dtype=np.float64),
                     "worldSeeds": np.asarray(seeds, dtype=np.int64)})
        normalized.append(norm)
    return normalized


def deltas(rows):
    return np.asarray([float(np.mean(r["stopWorlds"]) - np.mean(r["actWorlds"])) for r in rows], dtype=np.float64)


def per_world_diffs(rows):
    return np.asarray([np.asarray(r["stopWorlds"], dtype=np.float64) - np.asarray(r["actWorlds"], dtype=np.float64)
                       for r in rows], dtype=np.float64)


def world_sd_diff(rows):
    return np.std(per_world_diffs(rows), axis=1, ddof=0)


def check_tau_clip(tau=TAU, clip_t=CLIP_T):
    if not math.isfinite(float(tau)) or abs(float(tau) - TAU) > 1e-12:
        raise ValueError("tau is locked to %.1f, got %r" % (TAU, tau))
    if not math.isfinite(float(clip_t)) or abs(float(clip_t) - CLIP_T) > 1e-12:
        raise ValueError("clip_t is locked to %.1f, got %r" % (CLIP_T, clip_t))
    return float(TAU), float(CLIP_T)


def continuous_target(delta, tau=TAU, clip_t=CLIP_T):
    tau, clip_t = check_tau_clip(tau, clip_t)
    t = float(np.clip(float(delta) / tau, -clip_t, clip_t))
    p = 1.0 / (1.0 + math.exp(-t)) if t >= 0 else math.exp(t) / (1.0 + math.exp(t))
    return t, p


def quality_positive_stop(rows):
    return deltas(rows) > POSITIVE_STOP_DELTA


def saturation_mask(rows):
    return np.abs(deltas(rows)) > SATURATION_ABS_DELTA


def split_key(position_key):
    return (int(position_key) & 0xFFFFFFFFFFFFFFFF) * 2654435761 % 1000


def split_name(position_key):
    bucket = split_key(position_key)
    if bucket < 600:
        return "train"
    if bucket < 800:
        return "val"
    return "test"


def split_indices(rows):
    out = {"train": [], "val": [], "test": []}
    for i, row in enumerate(rows):
        out[split_name(row["positionKey"])].append(i)
    return {k: np.asarray(v, dtype=np.int64) for k, v in out.items()}


def split_manifest(rows):
    splits = {"train": [], "val": [], "test": []}
    for row in rows:
        splits[split_name(row["positionKey"])].append(int(row["positionKey"]))
    splits = {k: sorted(v) for k, v in splits.items()}
    canonical = json.dumps(splits, separators=(",", ":"), sort_keys=False)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return {"splits": splits, "sha256": digest, "counts": {k: len(v) for k, v in splits.items()}}


def check_manifest_equal(a, b):
    if a is None or b is None:
        raise ValidationError("missing split manifest")
    if a.get("splits") != b.get("splits") or a.get("sha256") != b.get("sha256"):
        raise ValidationError("split manifest mismatch: %s != %s" % (a.get("sha256"), b.get("sha256")))
    return True


def state_bootstrap_ci(values, n_boot=4000, seed=41101):
    vals = np.asarray(values, dtype=np.float64)
    rng = np.random.RandomState(seed)
    n = len(vals)
    if n == 0:
        raise ValidationError("empty bootstrap values")
    means = np.empty(n_boot, dtype=np.float64)
    for b in range(n_boot):
        means[b] = float(np.mean(vals[rng.randint(0, n, size=n)]))
    return {"mean": float(np.mean(vals)), "ci_low": float(np.percentile(means, 2.5, method="linear")),
            "ci_high": float(np.percentile(means, 97.5, method="linear")), "n_boot": int(n_boot),
            "seed": int(seed)}


def two_level_bootstrap(rows, test_indices, predicted_stop, n_boot=4000, seed=41102):
    test_indices = np.asarray(test_indices, dtype=np.int64)
    predicted_stop = np.asarray(predicted_stop, dtype=bool)
    if len(test_indices) != len(predicted_stop):
        raise ValidationError("predicted_stop length does not match test states")
    n_test = len(test_indices)
    if n_test == 0:
        raise ValidationError("no TEST states")
    diffs = np.asarray([np.asarray(rows[int(i)]["stopWorlds"], dtype=np.float64) -
                        np.asarray(rows[int(i)]["actWorlds"], dtype=np.float64) for i in test_indices],
                       dtype=np.float64)
    K = diffs.shape[1]
    delta_i = np.mean(diffs, axis=1)
    n_pred = int(predicted_stop.sum())
    point_precision = float(np.mean(delta_i[predicted_stop])) if n_pred > 0 else float("nan")
    point_expected_gain = float(np.mean(np.where(predicted_stop, delta_i, 0.0)))
    rng = np.random.RandomState(seed)
    precisions = []
    expected_gains = np.empty(n_boot, dtype=np.float64)
    zero_resamples = 0
    for b in range(n_boot):
        sampled = rng.randint(0, n_test, size=n_test)
        world_draw = rng.randint(0, K, size=(n_test, K))
        chosen = np.take_along_axis(diffs[sampled], world_draw, axis=1)
        delta_star = np.mean(chosen, axis=1)
        flags = predicted_stop[sampled]
        if int(flags.sum()) > 0:
            precisions.append(float(np.mean(delta_star[flags])))
        else:
            zero_resamples += 1
        expected_gains[b] = float(np.mean(np.where(flags, delta_star, 0.0)))
    precision_ci = ([float(np.percentile(precisions, 2.5, method="linear")),
                     float(np.percentile(precisions, 97.5, method="linear"))] if precisions else [None, None])
    gain_ci = [float(np.percentile(expected_gains, 2.5, method="linear")),
               float(np.percentile(expected_gains, 97.5, method="linear"))]
    return {
        "n_test": int(n_test), "K": int(K), "n_predicted_stop": n_pred,
        "precision_point": point_precision,
        "precision_ci95_low": precision_ci[0], "precision_ci95_high": precision_ci[1],
        "valid_precision_resamples": int(len(precisions)),
        "zero_predicted_stop_resamples": int(zero_resamples),
        "expected_gain_point": point_expected_gain,
        "expected_gain_ci95_low": gain_ci[0], "expected_gain_ci95_high": gain_ci[1],
        "n_boot": int(n_boot), "seed": int(seed),
        "precision_numerator": float(np.sum(delta_i[predicted_stop])) if n_pred > 0 else 0.0,
        "precision_denominator": n_pred,
        "expected_gain_numerator": float(np.sum(np.where(predicted_stop, delta_i, 0.0))),
        "expected_gain_denominator": n_test,
    }


def noise_diagnostics(rows):
    diffs = per_world_diffs(rows)
    n, K = diffs.shape
    delta = np.mean(diffs, axis=1)
    world_sd = np.std(diffs, axis=1, ddof=0)
    se_delta = world_sd / math.sqrt(K)
    half = K // 2
    if half >= 1:
        h1 = np.mean(diffs[:, :half], axis=1)
        h2 = np.mean(diffs[:, half:], axis=1)
        both_pos = (h1 > 0) & (h2 > 0)
        both_neg = (h1 < 0) & (h2 < 0)
        sign_agreement = float(np.mean(both_pos | both_neg))
        positive_share = float(np.mean((delta > POSITIVE_STOP_DELTA) & both_pos))
        std1, std2 = float(np.std(h1)), float(np.std(h2))
        if std1 > 0 and std2 > 0:
            r = float(np.corrcoef(h1, h2)[0, 1])
            cov = float(np.mean((h1 - np.mean(h1)) * (h2 - np.mean(h2))))
            sb = float(2 * r / (1 + r)) if r > -1 else None
        else:
            r, cov, sb = None, None, None
    else:
        sign_agreement = positive_share = None
        r = cov = sb = None
    sd_state = float(np.std(delta, ddof=1)) if n > 1 else 0.0
    mde_160 = 2.8 * sd_state / math.sqrt(max(1, 160))
    t_vals = np.clip(delta / TAU, -CLIP_T, CLIP_T)
    p_vals = 1.0 / (1.0 + np.exp(-t_vals))
    return {
        "states": int(n), "K": int(K),
        "delta_mean": float(np.mean(delta)), "delta_median": float(np.median(delta)),
        "delta_std_state": sd_state,
        "delta_sd_state": sd_state,
        "world_sd_median": float(np.median(world_sd)),
        "world_sd_iqr": [float(np.percentile(world_sd, 25, method="linear")),
                         float(np.percentile(world_sd, 75, method="linear"))],
        "se_delta_median": float(np.median(se_delta)),
        "se_delta_iqr": [float(np.percentile(se_delta, 25, method="linear")),
                         float(np.percentile(se_delta, 75, method="linear"))],
        "half1_mean": float(np.mean(h1)) if half >= 1 else None,
        "half2_mean": float(np.mean(h2)) if half >= 1 else None,
        "split_half_sign_agreement": sign_agreement,
        "split_half_covariance": cov, "split_half_r": r, "spearman_brown": sb,
        "positive_stop_share_delta_gt_2_both_halves": positive_share,
        "positive_stop_share_delta_gt_2": float(np.mean(delta > POSITIVE_STOP_DELTA)),
        "fraction_delta_gt_2": float(np.mean(delta > POSITIVE_STOP_DELTA)),
        "fraction_delta_lt_minus_2": float(np.mean(delta < -POSITIVE_STOP_DELTA)),
        "arrays_differ_fraction": float(np.mean(np.any(diffs != 0.0, axis=1))),
        "saturation_share_abs_delta_gt_6": float(np.mean(np.abs(delta) > SATURATION_ABS_DELTA)),
        "t_mean": float(np.mean(t_vals)), "t_median": float(np.median(t_vals)), "t_sd": float(np.std(t_vals)),
        "p_mean": float(np.mean(p_vals)), "p_median": float(np.median(p_vals)), "p_sd": float(np.std(p_vals)),
        "mde_at_160_test_states": float(mde_160),
    }


def deployed_kind_counts(rows):
    counts = {}
    for row in rows:
        key = str(int(row["deployedChosenId"]))
        counts[key] = int(counts.get(key, 0)) + 1
    return dict(sorted(counts.items(), key=lambda kv: int(kv[0])))


def validate_parentstop(doc):
    if not isinstance(doc, dict):
        raise ValidationError("preflight JSON must be an object")
    required = ("type", "games", "seed", "threads", "eligibleMenus", "count1StopOnlyMenus", "parentStop0Menus",
                "deployedStop0Menus", "parentStopRate", "parentStop0Upper95", "baseline_mode", "byType")
    for key in required:
        if key not in doc:
            raise ValidationError("preflight lacks %s" % key)
    if doc["type"] != "parentstop":
        raise ValidationError("preflight type %r != 'parentstop'" % doc["type"])
    for key in ("games", "threads"):
        if not _is_int(doc[key]) or int(doc[key]) <= 0:
            raise ValidationError("preflight %s must be positive int" % key)
    if not _is_int(doc["seed"]):
        raise ValidationError("preflight seed must be int")
    for key in ("eligibleMenus", "count1StopOnlyMenus", "parentStop0Menus", "deployedStop0Menus"):
        if not _is_int(doc[key]) or int(doc[key]) < 0:
            raise ValidationError("preflight %s must be non-negative int" % key)
    for key in ("parentStopRate", "parentStop0Upper95"):
        if not _is_num(doc[key]) or not (0.0 <= float(doc[key]) <= 1.0):
            raise ValidationError("preflight %s must be finite in [0,1]" % key)
    n = int(doc["eligibleMenus"])
    k = int(doc["parentStop0Menus"])
    if k > n:
        raise ValidationError("preflight parentStop0Menus > eligibleMenus")
    rate = (k / float(n)) if n > 0 else 0.0
    if abs(float(doc["parentStopRate"]) - rate) > 1e-6:
        raise ValidationError("preflight parentStopRate does not match counts")
    expected_mode = "preflight_zero_consistency" if k == 0 else "shared_parity_baseline_change"
    if doc["baseline_mode"] != expected_mode:
        raise ValidationError("preflight baseline_mode %r != %r" % (doc["baseline_mode"], expected_mode))
    if k == 0 and n > 0:
        expected_upper = 1.0 - 0.05 ** (1.0 / n)
        if abs(float(doc["parentStop0Upper95"]) - expected_upper) > 1e-6:
            raise ValidationError("preflight zero-count upper bound mismatch")
    by_type = doc["byType"]
    if not isinstance(by_type, dict):
        raise ValidationError("preflight byType must be an object")
    for type_name in STOP_TYPES:
        entry = by_type.get(type_name)
        if not isinstance(entry, dict):
            raise ValidationError("preflight byType lacks %s" % type_name)
        for field in ("menus", "count1Menus", "countGe2Menus", "parentStopArgmaxMenus", "deployedStopChosenMenus"):
            if field not in entry or not _is_int(entry[field]) or int(entry[field]) < 0:
                raise ValidationError("preflight byType[%s].%s invalid" % (type_name, field))
    sa = by_type["STANDARD_ACTION"]
    if int(sa["countGe2Menus"]) != n:
        raise ValidationError("preflight byType STANDARD_ACTION countGe2Menus != eligibleMenus")
    return doc


def preflight_policy(doc):
    validate_parentstop(doc)
    n = int(doc["eligibleMenus"])
    k = int(doc["parentStop0Menus"])
    p_hat = (k / float(n)) if n > 0 else 0.0
    tolerance = 0.01 if k == 0 else min(0.10, max(0.02, 2.0 * p_hat))
    return {
        "baseline_mode": doc["baseline_mode"],
        "eligibleMenus": n,
        "parentStop0Menus": k,
        "deployedStop0Menus": int(doc["deployedStop0Menus"]),
        "parentStopRate": p_hat,
        "parentStop0Upper95": float(doc["parentStop0Upper95"]),
        "tolerance": float(tolerance),
    }


def rejected_rate(rows_count, rejected_positions):
    return float(rejected_positions) / float(max(1, int(rows_count) + int(rejected_positions)))


def check_tolerance(rows_count, rejected_positions, preflight_doc):
    policy = preflight_policy(preflight_doc)
    r_rej = rejected_rate(rows_count, rejected_positions)
    ok = r_rej <= policy["tolerance"] + 1e-15
    return ok, {"r_rej": r_rej, "tolerance": policy["tolerance"],
                "baseline_mode": policy["baseline_mode"], "rows": int(rows_count),
                "rejectedDeployedStopPositions": int(rejected_positions),
                "rows_plus_rejected": int(rows_count) + int(rejected_positions)}
