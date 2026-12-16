"""Shared contracts for round 21 paired STOP/ACT quality labels (Review 52 single source).

Used by `stop_label_probe.py`, `train_stop_policy.py`, `stop_label_screen.py` and tests: exact row validation,
per-state/per-world deltas, label rule, positionKey split/manifest, state-level and two-level bootstrap, noise/reliability
and MDE helpers.
"""
import hashlib
import json
import math

import numpy as np

STOP_ID = 65535
OBS_SIZE = 1282
CAND_FEATURES = 269
DROP_THRESHOLD = 1.0
FEATURE_NAMES = {87: "mc", 1236: "hand:cards/10", 1255: "hand:affordable_cards/10", 997: "extra:round/40"}


class ValidationError(Exception):
    pass


def _is_int(v):
    return isinstance(v, (int, np.integer)) and not isinstance(v, bool)


def _is_num(v):
    return isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, bool) and math.isfinite(float(v))


def validate_rows(rows, expected_worlds=8, expected_type="BUILD_CARD"):
    """Validate exact row contract; returns list of normalized rows with numpy arrays. Raises ValidationError."""
    if not isinstance(rows, list) or len(rows) == 0:
        raise ValidationError("rows must be a non-empty JSON list")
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
            raise ValidationError("row %d menuIds must contain STOP 65535 exactly once (got %d)"
                                  % (idx, menu_ids.count(STOP_ID)))
        stop_idx = row["stopIndex"]
        if not _is_int(stop_idx) or not (0 <= int(stop_idx) < count) or menu_ids[int(stop_idx)] != STOP_ID:
            raise ValidationError("row %d stopIndex does not point at STOP 65535" % idx)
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


def check_threshold(threshold):
    value = float(threshold)
    if not math.isfinite(value) or abs(value - DROP_THRESHOLD) > 1e-12:
        raise ValueError("drop-threshold is locked to 1.0, got %r" % threshold)
    return value


def quality_stop(rows, threshold=DROP_THRESHOLD):
    check_threshold(threshold)
    return deltas(rows) > float(threshold)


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
    """Canonical sorted positionKey lists per split plus SHA256 over {"train":[...],"val":[...],"test":[...]}."""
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


def state_bootstrap_ci(values, n_boot=4000, seed=39101):
    vals = np.asarray(values, dtype=np.float64)
    rng = np.random.RandomState(seed)
    n = len(vals)
    means = np.empty(n_boot, dtype=np.float64)
    for b in range(n_boot):
        means[b] = float(np.mean(vals[rng.randint(0, n, size=n)]))
    return {"mean": float(np.mean(vals)), "ci_low": float(np.percentile(means, 2.5, method="linear")),
            "ci_high": float(np.percentile(means, 97.5, method="linear")), "n_boot": int(n_boot),
            "seed": int(seed)}


def two_level_bootstrap(rows, test_indices, predicted_stop, n_boot=4000, seed=39102):
    """Resample TEST states, then within each sampled state resample its K paired world differences.

    predicted_stop is a bool array aligned with `test_indices` (len n_test). Precision resamples with zero predicted
    STOP states are excluded/counted; expected gain uses all B resamples. Returns point estimates, CIs, counts.
    """
    test_indices = np.asarray(test_indices, dtype=np.int64)
    predicted_stop = np.asarray(predicted_stop, dtype=bool)
    if len(test_indices) != len(predicted_stop):
        raise ValidationError("predicted_stop length does not match test states")
    n_test = len(test_indices)
    if n_test == 0:
        raise ValidationError("no TEST states")
    diffs = np.asarray([np.asarray(rows[i]["stopWorlds"], dtype=np.float64) -
                        np.asarray(rows[i]["actWorlds"], dtype=np.float64) for i in test_indices],
                       dtype=np.float64)
    K = diffs.shape[1]
    delta_i = np.mean(diffs, axis=1)
    n_pred = int(predicted_stop.sum())
    point_precision = float(np.mean(delta_i[predicted_stop])) if n_pred > 0 else float("nan")
    point_expected_gain = float(np.mean(np.where(predicted_stop, delta_i, 0.0)))
    rng = np.random.RandomState(seed)
    precisions = []
    expected_gains = np.empty(n_boot, dtype=np.float64)
    zero_precision_resamples = 0
    for b in range(n_boot):
        sampled = rng.randint(0, n_test, size=n_test)
        world_draw = rng.randint(0, K, size=(n_test, K))
        chosen_diffs = np.take_along_axis(diffs[sampled], world_draw, axis=1)
        delta_star = np.mean(chosen_diffs, axis=1)
        flags = predicted_stop[sampled]
        count_stop = int(flags.sum())
        if count_stop > 0:
            precisions.append(float(np.mean(delta_star[flags])))
        else:
            zero_precision_resamples += 1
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
        "zero_predicted_stop_resamples": int(zero_precision_resamples),
        "expected_gain_point": point_expected_gain,
        "expected_gain_ci95_low": gain_ci[0], "expected_gain_ci95_high": gain_ci[1],
        "n_boot": int(n_boot), "seed": int(seed),
        "precision_numerator": float(np.sum(delta_i[predicted_stop])) if n_pred > 0 else 0.0,
        "precision_denominator": n_pred,
        "expected_gain_numerator": float(np.sum(np.where(predicted_stop, delta_i, 0.0))),
        "expected_gain_denominator": n_test,
    }


def noise_diagnostics(rows):
    """Paired-diff world sd, SE(delta_i), split-half sign agreement/reliability, positive-stop share, MDE."""
    diffs = per_world_diffs(rows)
    n, K = diffs.shape
    delta = np.mean(diffs, axis=1)
    world_sd = np.std(diffs, axis=1, ddof=0)
    se_delta = world_sd / math.sqrt(K)
    half = K // 2
    h1 = np.mean(diffs[:, :half], axis=1)
    h2 = np.mean(diffs[:, half:], axis=1)
    both_pos = (h1 > 0) & (h2 > 0)
    both_neg = (h1 < 0) & (h2 < 0)
    sign_agreement = float(np.mean(both_pos | both_neg))
    positive_stop_share = float(np.mean((delta > 2.0) & both_pos))
    arrays_differ_fraction = float(np.mean(np.any(diffs != 0.0, axis=1)))
    std1, std2 = float(np.std(h1)), float(np.std(h2))
    if std1 > 0 and std2 > 0:
        r = float(np.corrcoef(h1, h2)[0, 1])
        cov = float(np.mean((h1 - np.mean(h1)) * (h2 - np.mean(h2))))
        sb = float(2 * r / (1 + r)) if r > -1 else None
    else:
        r, cov, sb = None, None, None
    sd_state = float(np.std(delta, ddof=1)) if n > 1 else 0.0
    mde_160 = 2.8 * sd_state / math.sqrt(max(1, 160))
    return {
        "states": int(n), "K": int(K),
        "delta_mean": float(np.mean(delta)), "delta_median": float(np.median(delta)),
        "delta_std_state": sd_state,
        "world_sd_median": float(np.median(world_sd)),
        "world_sd_iqr": [float(np.percentile(world_sd, 25, method="linear")),
                         float(np.percentile(world_sd, 75, method="linear"))],
        "se_delta_median": float(np.median(se_delta)),
        "se_delta_iqr": [float(np.percentile(se_delta, 25, method="linear")),
                         float(np.percentile(se_delta, 75, method="linear"))],
        "half1_mean": float(np.mean(h1)), "half2_mean": float(np.mean(h2)),
        "split_half_sign_agreement": sign_agreement,
        "split_half_covariance": cov, "split_half_r": r, "spearman_brown": sb,
        "positive_stop_share_delta_gt_2_both_halves": positive_stop_share,
        "fraction_delta_gt_2": float(np.mean(delta > 2.0)),
        "fraction_delta_lt_minus_2": float(np.mean(delta < -2.0)),
        "arrays_differ_fraction": arrays_differ_fraction,
        "mde_at_160_test_states": float(mde_160),
    }
