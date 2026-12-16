"""Synthetic residual-model/metrics/report fixtures for round 28 tests (no training/cells)."""
import hashlib
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import residual_common as rc  # noqa: E402


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write_model(directory, residual=True, weights_mutator=None, meta_mutator=None, write_reference=True,
                kind=None, residual_meta=None):
    os.makedirs(directory, exist_ok=True)
    obs = rc.OBS_SIZE
    h1, h2 = rc.VALUE_HIDDEN
    arrays = [("mean", np.zeros(obs, dtype="<f4")), ("std", np.ones(obs, dtype="<f4")),
              ("w1", np.zeros((h1, obs), dtype="<f4")), ("b1", np.zeros(h1, dtype="<f4")),
              ("w2", np.zeros((h2, h1), dtype="<f4")), ("b2", np.zeros(h2, dtype="<f4")),
              ("w3", np.zeros(h2, dtype="<f4")), ("b3", np.zeros(1, dtype="<f4"))]
    if weights_mutator is not None:
        weights_mutator(arrays)
    raw = b"".join(np.asarray(a, dtype="<f4").reshape(-1).tobytes() for _, a in arrays)
    with open(os.path.join(directory, "weights.bin"), "wb") as fh:
        fh.write(raw)
    kind = kind if kind is not None else (rc.KIND if residual else rc.LEGACY_KIND)
    meta = {"kind": kind, "version": 1, "observationHash": rc.OBS_HASH, "obsSize": obs,
            "hidden": list(rc.VALUE_HIDDEN), "clip": rc.VALUE_CLIP, "weightsCount": len(raw) // 4,
            "weightsSha256": _sha(raw)}
    if residual:
        meta["residual"] = dict(residual_meta if residual_meta is not None else rc.RESIDUAL_META)
    if meta_mutator is not None:
        meta_mutator(meta)
    with open(os.path.join(directory, "model.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh)
    if write_reference:
        rows = []
        for own, opp in ((4.0, 1.0), (1.0, 1.0)):
            row = [0.0] * obs
            row[rc.OWN_COL] = own
            row[rc.OP_COL] = opp
            rows.append(row)
        logits = [((r[rc.OWN_COL] - r[rc.OP_COL]) / rc.MARGIN_SCALE if residual else 0.0) for r in rows]
        with open(os.path.join(directory, "reference.json"), "w", encoding="utf-8") as fh:
            json.dump({"inputs": rows, "logits": logits}, fh)
    return meta


def cue_twins_disabled(rows_train, rows_val):
    limit = 60.0
    formula = ("own=(clip(m+1,-%g,%g)-clip(m,-%g,%g))/%g; "
               "op=(clip(m-1,-%g,%g)-clip(m,-%g,%g))/%g"
               % (limit, limit, limit, limit, 20.0, limit, limit, limit, limit, 20.0))
    return {
        "enabled": False, "mode": "clip_aware_paired_score_vp_consistency",
        "target_policy": "per_row_clipped_target_derivative", "own_column": 727, "op_column": 728,
        "delta_obs": 1.0, "margin_scale": 20.0, "target_clip": 3.0, "clip_bounds_margin": limit,
        "delta_formula": formula, "delta_scaled_linear_own": 0.05, "delta_scaled_linear_op": -0.05,
        "weight": 0.0, "train_rows": int(rows_train), "val_rows": int(rows_val),
        "saturated_abs_margin_ge": limit, "saturated_train_rows": 0, "saturated_train_fraction": 0.0,
        "nonlinear_target_train_rows": 0, "nonlinear_target_train_fraction": 0.0,
    }


def make_metrics(cfg, weights_sha):
    rt, rv, games = cfg["rows_train"], cfg["rows_val"], cfg["games"]
    batches = (rt + rc.EXPECTED_CONFIG["batch"] - 1) // rc.EXPECTED_CONFIG["batch"]
    history = [
        {"epoch": 1, "train_loss": 0.5, "val_loss": 0.5, "constant_val_loss": 0.2, "auc": 0.6, "brier": 0.2, "batches": batches},
        {"epoch": 2, "train_loss": 0.4, "val_loss": 0.3, "constant_val_loss": 0.2, "auc": 0.65, "brier": 0.2, "batches": batches},
        {"epoch": 3, "train_loss": 0.3, "val_loss": 0.25, "constant_val_loss": 0.2, "auc": 0.7, "brier": 0.2, "batches": batches},
        {"epoch": 4, "train_loss": 0.35, "val_loss": 0.4, "constant_val_loss": 0.2, "auc": 0.68, "brier": 0.2, "batches": batches},
    ]
    rs = {
        "enabled": True, "mode": "exact_additive_score_difference", "own_column": 727,
        "opp_column": 728, "own_name": "score:my_winning_points",
        "opp_name": "score:opponent_winning_points", "score_scale": 1.0, "margin_scale": 20.0,
        "target_clip": 3.0,
        "target_policy": "clip((final_margin - (own_points - opp_points))/20, -3, 3)",
        "inference_policy": "raw_network_logit + (own_points - opp_points) / 20",
        "score_columns_masked_in_network": True, "hand_prefix_dropped": 268,
        "residual_score_columns_dropped": 2, "dropped_columns_total": 270,
        "network_weights_on_score_columns_zero": True,
        "train_rows": rt, "val_rows": rv, "all_rows": rt + rv,
        "train_score_diff_mean": 0.0, "train_score_diff_sd": 1.0,
        "val_score_diff_mean": 0.0, "val_score_diff_sd": 1.0,
        "all_score_diff_mean": 0.0, "all_score_diff_sd": 1.0,
        "train_residual_target_mean": 0.0, "train_residual_target_sd": 1.0,
        "val_residual_target_mean": 0.0, "val_residual_target_sd": 1.0,
        "all_residual_target_mean": 0.0, "all_residual_target_sd": 1.0,
        "train_residual_saturated_rows": 0, "train_residual_saturated_fraction": 0.0,
        "val_residual_saturated_rows": 0, "val_residual_saturated_fraction": 0.0,
        "all_residual_saturated_rows": 0, "all_residual_saturated_fraction": 0.0,
        "all_abs_margin_saturated_rows": 0, "all_abs_margin_saturated_fraction": 0.0,
        "residual_val_r2": 0.35, "absolute_val_r2": 0.4,
    }
    cfg_obj = dict(rc.EXPECTED_CONFIG)
    metrics = {
        "rows_train": rt, "rows_val": rv, "target": "margin", "games": games,
        "label_mean": 0.0, "config": {k: cfg_obj[k] for k in rc.CONFIG_KEYS},
        "constant_val_loss": 0.2, "best_epoch": 3, "best_val_loss": 0.25,
        "val_r2": 0.4, "auc": 0.7, "brier": None, "export_check": 0.0001, "calibration": [],
        "rows_per_game_cap": 0, "batch_probe": [], "data": cfg["data"], "observation_hash": rc.OBS_HASH,
        "dropped_columns": 270, "masked_gain": 0.0, "token_twins": 0,
        "drop_hand_identity": False, "drop_hand_all": False, "weight_by": "off", "weight_stats": None,
        "device": "cpu", "seconds": 1.0, "weightsSha256": weights_sha,
        "cue_twins": cue_twins_disabled(rt, rv), "residual_score": rs,
        "residual_val_r2": 0.35, "absolute_val_r2": 0.4,
    }
    return metrics, history


def write_canonical_residual_member(directory, data_key="C:/ares/pack/world_ps0"):
    cfg = None
    for c in rc.CANONICAL_TRAINING.values():
        if c["data"] == data_key:
            cfg = c
            break
    if cfg is None:
        raise KeyError(data_key)
    meta = write_model(directory, residual=True)
    metrics, history = make_metrics(cfg, meta["weightsSha256"])
    with open(os.path.join(directory, "train_metrics.json"), "w", encoding="utf-8") as fh:
        json.dump(metrics, fh)
    with open(os.path.join(directory, "history.json"), "w", encoding="utf-8") as fh:
        json.dump(history, fh)
    return meta, metrics, history


def make_valid_report(go=True):
    cues = rc.cue_table()
    cue_ids = [c["id"] for c in cues]
    series_names = ("parent_value_1", "parent_value_2", "parent_value_3", "parent_trio",
                    "candidate_value_1", "candidate_value_2", "candidate_value_3", "candidate_trio")
    cue_entries = {}
    for cid in cue_ids:
        e = {}
        for pn in rc.PACK_NAMES:
            e[pn] = {"n_rows": 400, "n_games": 200, "clusters_G": 200, "status": "ok",
                     "series": {s: {"mean": 0.0, "ci_low": -0.1, "ci_high": 0.1} for s in series_names}}
        cue_entries[cid] = e
    expected = {pn: {"own_mean": 0.9, "op_mean": 0.9, "saturated_fraction": 0.1, "rows": 4000}
                for pn in rc.PACK_NAMES}
    cue_audit = {
        "step_table": {c["id"]: dict(c) for c in cues},
        "expected_clipped_target_derivative": expected,
        "saturated_split_definition": "abs_margin: |margin|>=60; residual: |margin-score_diff|>=60",
        "cues": cue_entries,
    }

    def metric(r2, auc):
        return {"r2": r2, "auc": auc, "slope": 1.0, "rmse": 0.5}

    def split_block(sat_rows):
        s = {"rows": sat_rows, "parent_trio_r2": 0.3, "candidate_trio_r2": 0.3,
             "parent_trio_auc": 0.7, "candidate_trio_auc": 0.7}
        u = {"rows": (4000 if sat_rows else 8000) - sat_rows, "parent_trio_r2": 0.4,
             "candidate_trio_r2": 0.4, "parent_trio_auc": 0.75, "candidate_trio_auc": 0.75}
        return {"saturated": s, "unsaturated": u}

    fit = {}
    for pn, rows in (("cycle8", 4000), ("world_ps0", 4000), ("pooled", 8000)):
        sat = 400 if pn != "pooled" else 800
        block = {
            "rows": rows, "games": 1000 if pn != "pooled" else 2000,
            "clusters_G": 1000 if pn != "pooled" else 2000,
            "parent_trio": metric(0.4, 0.75), "candidate_trio": metric(0.401, 0.751),
            "parent_members": {s: metric(0.39, 0.74) for s in ("value_1", "value_2", "value_3")},
            "candidate_members": {s: metric(0.391, 0.741) for s in ("value_1", "value_2", "value_3")},
            "delta_trio": {"r2": 0.001, "auc": 0.001},
            "delta_members": {s: {"r2": 0.001, "auc": 0.001} for s in ("value_1", "value_2", "value_3")},
            "residual": {"target_policy": "clip((final_margin - (own_points - opp_points))/20, -3, 3)",
                         "parent_res_r2": 0.4, "candidate_res_r2": 0.401, "delta_r2": 0.001,
                         "bootstrap_ci": [-0.001, 0.003]},
            "saturated_split": {"abs_margin": split_block(sat), "residual": split_block(sat // 2)},
        }
        if pn == "pooled":
            block["bootstrap_delta_trio_r2_ci"] = [-0.002, 0.004]
            block["bootstrap_delta_residual_r2_ci"] = [-0.002, 0.004]
        fit[pn] = block
    a2_ids = [c["id"] for c in rc.A2_CUES]
    a2 = {
        "parent_member_fires": {s: [] for s in ("value_1", "value_2", "value_3")},
        "candidate_member_fires": {s: [] for s in ("value_1", "value_2", "value_3")},
        "parent_trio_fires": [], "candidate_trio_fires": [],
        "series_means_cis": {pn: {cid: {sn: {"mean": 0.0, "ci_low": -0.1, "ci_high": 0.1}
                                       for sn in series_names} for cid in a2_ids}
                             for pn in rc.PACK_NAMES},
        "member_delta_vs_parent": {},
    }
    for pn in rc.PACK_NAMES:
        per_slot = {}
        for slot in ("value_1", "value_2", "value_3"):
            per_slot[slot] = {cid: {"parent_mean": 0.0, "candidate_mean": 0.0, "delta": 0.0,
                                   "abs_delta": 0.0, "n_rows": 400, "n_games": 200} for cid in a2_ids}
        per_trio = {cid: {"parent_mean": 0.0, "candidate_mean": 0.0, "delta": 0.0,
                          "abs_delta": 0.0, "n_rows": 400, "n_games": 200} for cid in a2_ids}
        a2["member_delta_vs_parent"][pn] = {
            "per_slot": per_slot, "per_trio": per_trio,
            "max_abs_delta_member_by_slot": {s: {"max_abs_delta": 0.0, "argmax": a2_ids[0]}
                                             for s in ("value_1", "value_2", "value_3")},
            "max_abs_delta_trio": {"max_abs_delta": 0.0, "argmax": a2_ids[0]},
        }
    slots = []
    shas = []
    for slot in ("value_1", "value_2", "value_3"):
        cfg = [c for c in rc.CANONICAL_TRAINING.values() if c["slot"] == slot][0]
        sha = hashlib.sha256(("candidate-slot-" + slot).encode()).hexdigest()
        tree = hashlib.sha256(("tree-slot-" + slot).encode()).hexdigest()[:16]
        shas.append(sha)
        slots.append({"slot": slot, "path": cfg["out"], "weightsSha256": sha, "tree_sha256": tree,
                      "data": cfg["data"], "rows_train": cfg["rows_train"], "rows_val": cfg["rows_val"],
                      "games": cfg["games"], "kind": rc.KIND, "residual": dict(rc.RESIDUAL_META),
                      "metrics_valid": True})
    ptype = {pn: {t: 400 for t in rc.CUE_TYPES} for pn in rc.PACK_NAMES}
    for pn in rc.PACK_NAMES:
        rem = rc.EXPECTED_HELDOUT_COUNTS[pn] - sum(ptype[pn].values())
        ptype[pn]["PICK_PHASE"] = rem
    conditions = [{"id": cid, "passed": bool(go), "value": {}, "bar": "bar"} for cid in rc.CONDITION_IDS]
    if not go:
        conditions[0]["passed"] = False
    fires = any(not c["passed"] for c in conditions)
    return {
        "type": "residual_screen", "schema": "residual_screen_v1",
        "verdict": "RESIDUAL_FILTER_REJECT" if fires else "RESIDUAL_GO",
        "code": 3 if fires else 0,
        "heldout_disclosure": rc.HELDOUT_DISCLOSURE,
        "in_sample_disclosure": rc.IN_SAMPLE_DISCLOSURE,
        "offline_mechanism_disclosure": rc.OFFLINE_DISCLOSURE,
        "liveness": {vid: True for vid in rc.LIVENESS_IDS},
        "candidate": {"slots": slots, "weights_distinct_known": True,
                      "excluded_hashes": {
                          "parent_value_1": rc.PARENT_WEIGHTS["value_1"],
                          "parent_value_2": rc.PARENT_WEIGHTS["value_2"],
                          "parent_value_3": rc.PARENT_WEIGHTS["value_3"],
                          "round26_candidate": rc.ROUND26_CANDIDATE_SHA,
                          "round27_candidate": rc.ROUND27_CANDIDATE_SHA,
                          "candidate_slots": shas, "all_distinct": True}},
        "parent_models": {s: {"path": rc.PARENT_MODELS + "/" + s,
                              "weightsSha256": rc.PARENT_WEIGHTS[s], "tree_sha256": rc.PARENT_TREE[s]}
                          for s in ("value_1", "value_2", "value_3")},
        "sampling": {"packs": list(rc.PACKS), "rows_per_type": 400, "seed": 48110,
                     "types": list(rc.CUE_TYPES), "rows_per_pack": {"cycle8": 4000, "world_ps0": 4000},
                     "heldout_fraction": 0.1,
                     "games_per_pack": {"cycle8": 2000, "world_ps0": 1000},
                     "per_type_heldout_counts": ptype},
        "fit_scope": rc.FIT_SCOPE_TEXT,
        "cue_audit": cue_audit,
        "fit": fit,
        "a2_safety": a2,
        "gates": {"conditions": conditions, "condition_order": list(rc.CONDITION_IDS), "fires": fires},
        "bootstrap": {"cue_seed": 48120, "fit_seed": 48121, "n_resamples": 4000, "cluster": "game",
                      "percentile": [2.5, 97.5], "insufficient_consumes_draw": False,
                      "rng_order": "locked pack/cue ok-only; fit pack then pooled"},
        "power_disclosure": dict(rc.POWER_DISCLOSURE),
        "hashes": {
            "candidate_train_metrics_sha256": {s: hashlib.sha256(("metrics-" + s).encode()).hexdigest()
                                               for s in ("value_1", "value_2", "value_3")},
            "candidate_model_json_sha256": {s: hashlib.sha256(("model-" + s).encode()).hexdigest()
                                            for s in ("value_1", "value_2", "value_3")},
            "candidate_weights_sha256": {s: hashlib.sha256(("weights-" + s).encode()).hexdigest()
                                         for s in ("value_1", "value_2", "value_3")},
            "parent_metadata_sha256": hashlib.sha256(b"parent-meta").hexdigest(),
            "packs_manifest_sha256": {pn: hashlib.sha256(("pack-" + pn).encode()).hexdigest()
                                      for pn in rc.PACK_NAMES},
            "names_sha256": hashlib.sha256(b"names").hexdigest(),
        },
    }
