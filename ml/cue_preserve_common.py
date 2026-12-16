"""Round 27 shared torch-free constants/validators for the A2-preserving cue-twin pilot.

No import of torch/train_value/train_phase/critic_probe/cue_twin_screen. Uses pure helpers from
decision_audit_common and cue_twin_common only.
"""
import hashlib
import json
import math
import os

import numpy as np

import cue_twin_common as ct
import decision_audit_common as audit

COP27_DIR = "C:/ares/tmp/coplan27"
RUN_DIR = "C:/ares/runs/coplan27/v_cue_preserve"
BUNDLE = "C:/ares/bundles/zero_world_cue_preserve"
PACKS = ct.PACKS
PACK_NAMES = ct.PACK_NAMES
PARENT_MODELS = ct.PARENT_MODELS
NAMES = ct.NAMES
OWN_COL = ct.OWN_COL
OP_COL = ct.OP_COL
DELTA_OBS = ct.DELTA_OBS
MARGIN_SCALE = ct.MARGIN_SCALE
TARGET_CLIP = ct.TARGET_CLIP
CLIP_BOUNDS = ct.CLIP_BOUNDS
TWIN_WEIGHT = ct.WEIGHT
PRESERVE_WEIGHT = 50.0
PRESERVE_ROWS_PER_BATCH = 256
OBS_SIZE = ct.OBS_SIZE
OBS_HASH = ct.OBS_HASH
VALUE_HIDDEN = ct.VALUE_HIDDEN
VALUE_CLIP = ct.VALUE_CLIP
VALUE_WEIGHTS_COUNT = ct.VALUE_WEIGHTS_COUNT
ROWS_PER_TYPE = 400
SEED = 47110
CUE_BOOT_SEED = 47120
FIT_BOOT_SEED = 47121
BOOT_N = ct.BOOT_N
HELDOUT_FRACTION = ct.HELDOUT_FRACTION
CUE_TYPES = ct.CUE_TYPES
PRESENT_TYPES = ct.PRESENT_TYPES
SCALES = ct.SCALES
MILESTONE_NAMES = ct.MILESTONE_NAMES
PARENT_WEIGHTS = ct.PARENT_WEIGHTS
PARENT_TREE = ct.PARENT_TREE
ROUND26_CANDIDATE_SHA = "4ccff5c8f770b5d0487080a09892c65bb8b69a09b101fc15eac75e969324615b"
KNOWN_WEIGHTS_SHA = frozenset(set(ct.KNOWN_WEIGHTS_SHA) | {ROUND26_CANDIDATE_SHA})
KNOWN_TREE_HASHES = ct.KNOWN_TREE_HASHES
PARENT_VALUE_3_PATH = ct.PARENT_VALUE_3_PATH
PARENT_VALUE_3_SHA = ct.PARENT_WEIGHTS["value_3"]
EXPECTED_HELDOUT_COUNTS = ct.EXPECTED_HELDOUT_COUNTS
EXPECTED_HELDOUT_TOTAL = ct.EXPECTED_HELDOUT_TOTAL

A2_CUES = tuple(dict(c) for c in ct.cue_table() if c["group"] == "a2")
assert len(A2_CUES) == 30
assert sum(1 for c in A2_CUES if c.get("kind") == "resource_income") == 8
assert sum(1 for c in A2_CUES if c.get("kind") == "milestone") == 22

LOCKED_TRAIN_CONFIG = dict(ct.LOCKED_TRAIN_CONFIG)
LOCKED_TRAIN_CONFIG.update({"cue_preserve_a2": True, "cue_preserve_weight": 50.0})
assert len(LOCKED_TRAIN_CONFIG) == 24
LEGACY_CONFIG_KEYS = frozenset(ct.LOCKED_TRAIN_CONFIG.keys())
assert len(LEGACY_CONFIG_KEYS) == 22

CUE_PRESERVE_KEYS = (
    "enabled", "mode", "target_policy", "cue_count", "resource_income_cues", "milestone_cues",
    "rows_per_batch", "row_selection", "delta_policy", "eligibility", "weight", "parent_path",
    "parent_weights_sha256", "train_rows", "val_rows", "batches", "active_cue_terms",
    "active_cue_rows", "active_cues_nonzero", "per_cue_active_rows",
)
CONDITION_IDS = tuple(ct.CONDITION_IDS) + (
    "S_preserve_A2_member_delta_cycle8", "S_preserve_A2_member_delta_world_ps0",
)
assert len(CONDITION_IDS) == 19
LIVENESS_IDS = ct.LIVENESS_IDS

HELDOUT_DISCLOSURE = (
    "Sampled rows are only keep & heldout_mask(game,0.1) games (game-disjoint from gradient training); "
    "parent and candidate evaluation uses the same sampled rows; no champion/NETWORK/served inputs.")
IN_SAMPLE_DISCLOSURE = (
    "Both packs are zero-lineage self-play training packs for at least one parent member; the audit was "
    "in-sample descriptive, this held-out screen samples the canonical validation games for the held-out probe; "
    "any GO licenses only the bundle/gate/4k cell, not a play-strength claim.")
OFFLINE_DISCLOSURE = (
    "This is an offline hand-specified clip-aware score-twin plus frozen-parent A2 cue-Jacobian preservation "
    "regularizer on the same 54,000-game zero-lineage corpus (a direct repair of round 26's single failed A2 "
    "collateral condition); no new games, no new teacher, no new corpus, no new observational data, no deployed "
    "hand-written rule; the score perturbation is an off-manifold assumption; preserve weight 50, 256 rows/batch "
    "and the 0.50 margin-pt preserve bar are hand-set pre-registered choices (not tuned); the 0.50 bar is neither "
    "necessary nor sufficient for A2 non-firing and S_collateral_A2_member/trio remain the fire gate; milestone "
    "cue terms numerically dominate preserve loss units.")
FIT_SCOPE_TEXT = (
    "10 cue types (%s); PICK_PHASE/MULLIGAN excluded dedicated critics; "
    "SELL_CARDS absent under sell=false; 400 rows/type = 4000 rows/pack, 8000 rows pooled"
    % ",".join(CUE_TYPES))

POWER_DISCLOSURE = {
    "sampling": "10 cue types x 400 held-out rows/type/pack = 4000 rows/pack, 8000 pooled; "
                "PICK_PHASE/MULLIGAN excluded dedicated critics; SELL_CARDS absent; seed 47110.",
    "cue_bootstrap": "game-cluster ratio bootstrap B=4000 seed 47120; only status-ok pack/cue pairs draw; "
                     "insufficient rows consume no draw; 32 cues without multiplicity correction.",
    "fit_bootstrap": "game-cluster delta-R2 bootstrap B=4000 seed 47121, one draw per dataset order "
                     "cycle8/world_ps0/pooled shared by member and trio; pre-registered bars "
                     "dR2 -0.010/-0.005, AUC -0.005, pooled CI low -0.015.",
    "preserve_bar": "max over 30 A2 cue mean deltas <=0.50 margin pts per pack is a hand-set pre-registered bound, "
                    "neither necessary nor sufficient for A2 non-firing (parent heat_own is only 0.367 from the "
                    "-0.25 fire threshold; mc_own ~0.39, heat_op ~0.37-0.38, mc_op ~0.46-0.47); "
                    "S_collateral_A2_member/trio remain the fire gate and both bounds are conjunctive; "
                    "milestone terms dominate preserve loss units.",
    "cell_prior": "4k pooled swap cell SE ~0.79 (95% CI ~+/-1.55 pts); PASS bar 52.0 has ~50% power at true 52.0, "
                  "~74% at 52.5, ~90% at 53.0; no post-hoc threshold/cue/seed tuning.",
}


class ValidationError(Exception):
    pass


def _is_int(value):
    return isinstance(value, (int, np.integer)) and not isinstance(value, bool)


def _is_num(value):
    return isinstance(value, (int, float, np.integer, np.floating)) and not isinstance(value, bool) \
        and math.isfinite(float(value))


def norm_path(path):
    return os.path.normpath(path).replace("\\", "/")


def file_sha256(path):
    return ct.file_sha256(path)


def check_coplan27_out(path):
    if not isinstance(path, str) or not os.path.isabs(path):
        raise SystemExit("path must be an absolute C: path under C:/ares/tmp/coplan27/, got %r" % path)
    raw = path.replace("\\", "/")
    if any(part == ".." for part in raw.split("/")):
        raise SystemExit("path escapes via '..': %s" % path)
    norm = norm_path(path)
    if not norm.lower().startswith("c:/ares/tmp/coplan27/"):
        raise SystemExit("path must be canonical under C:/ares/tmp/coplan27/, got %s" % norm)
    return norm


def heldout_mask(game_ids, fraction=HELDOUT_FRACTION):
    return ct.heldout_mask(game_ids, fraction)


def heldout_counts_from_pack(pack, include_games=True):
    try:
        return ct.heldout_counts_from_pack(pack, include_games=include_games)
    except ct.ValidationError as error:
        raise ValidationError(str(error))


def validate_pack_manifest(pack):
    try:
        return ct.validate_pack_manifest(pack)
    except ct.ValidationError as error:
        raise ValidationError(str(error))


def cue_table():
    return ct.cue_table()


def validate_names_scales(names, scales=None):
    try:
        return ct.validate_names_scales(names, scales)
    except ct.ValidationError as error:
        raise ValidationError(str(error))


def validate_parent_models(parent_dir):
    try:
        return ct.load_parent_models(parent_dir)
    except ct.ValidationError as error:
        raise ValidationError(str(error))


def validate_candidate_model(candidate_dir):
    if not os.path.isdir(candidate_dir):
        raise ValidationError("candidate dir missing: %s" % candidate_dir)
    try:
        meta, params = audit.load_value_model(candidate_dir)
    except audit.ValidationError as error:
        raise ValidationError("candidate model invalid: %s" % error)
    if meta.get("weightsSha256") in KNOWN_WEIGHTS_SHA:
        raise ValidationError("candidate weightsSha256 equals a known excluded hash")
    if str(meta.get("tree_sha256", ""))[:16] in KNOWN_TREE_HASHES:
        raise ValidationError("candidate tree_sha256 equals a known zero_world tree hash")
    return {"meta": meta, "params": params}


def _walk_finite(value, path="report"):
    if isinstance(value, dict):
        for k, v in value.items():
            if not isinstance(k, str):
                raise ValidationError("non-string key at %s" % path)
            _walk_finite(v, path + "." + k)
    elif isinstance(value, (list, tuple)):
        for i, v in enumerate(value):
            _walk_finite(v, "%s[%d]" % (path, i))
    elif isinstance(value, (bool, type(None), str)):
        return
    elif isinstance(value, (int, np.integer)):
        return
    elif isinstance(value, (float, np.floating)):
        if not math.isfinite(float(value)):
            raise ValidationError("non-finite value at %s" % path)
    else:
        raise ValidationError("non-JSON value at %s: %r" % (path, type(value)))


def _validate_cue_twins(cue):
    keys = ("enabled", "mode", "target_policy", "own_column", "op_column", "delta_obs", "margin_scale",
            "target_clip", "clip_bounds_margin", "delta_formula", "delta_scaled_linear_own",
            "delta_scaled_linear_op", "weight", "train_rows", "val_rows", "saturated_abs_margin_ge",
            "saturated_train_rows", "saturated_train_fraction", "nonlinear_target_train_rows",
            "nonlinear_target_train_fraction")
    if not isinstance(cue, dict) or set(cue.keys()) != set(keys):
        raise ValidationError("cue_twins keys mismatch")
    exact = {
        "enabled": True, "mode": "clip_aware_paired_score_vp_consistency",
        "target_policy": "per_row_clipped_target_derivative", "own_column": 727, "op_column": 728,
        "delta_obs": 1.0, "margin_scale": 20.0, "target_clip": 3.0, "clip_bounds_margin": 60.0,
        "delta_formula": ct.DELTA_FORMULA, "delta_scaled_linear_own": 0.05,
        "delta_scaled_linear_op": -0.05, "weight": 50.0, "train_rows": 3548053,
        "val_rows": 394870, "saturated_abs_margin_ge": 60.0,
    }
    for k, want in exact.items():
        got = cue.get(k)
        if k == "enabled":
            ok = got is True
        elif k in ("own_column", "op_column", "train_rows", "val_rows"):
            ok = _is_int(got) and int(got) == want
        elif isinstance(want, float):
            ok = _is_num(got) and abs(float(got) - want) <= 1e-12
        else:
            ok = got == want
        if not ok:
            raise ValidationError("cue_twins.%s=%r != %r" % (k, got, want))
    for k in ("saturated_train_rows", "nonlinear_target_train_rows"):
        if not _is_int(cue.get(k)) or int(cue[k]) < 0:
            raise ValidationError("cue_twins.%s invalid" % k)
    for k in ("saturated_train_fraction", "nonlinear_target_train_fraction"):
        if not _is_num(cue.get(k)) or not (0.0 <= float(cue[k]) <= 1.0):
            raise ValidationError("cue_twins.%s invalid" % k)
    if int(cue["nonlinear_target_train_rows"]) < int(cue["saturated_train_rows"]):
        raise ValidationError("cue_twins nonlinear < saturated")
    for count_key, frac_key in (("saturated_train_rows", "saturated_train_fraction"),
                                ("nonlinear_target_train_rows", "nonlinear_target_train_fraction")):
        expected_frac = int(cue[count_key]) / float(int(cue["train_rows"]))
        if abs(float(cue[frac_key]) - expected_frac) > 1e-9:
            raise ValidationError("cue_twins.%s fraction inconsistent" % frac_key)


def _expected_top_keys():
    return {
        "rows_train", "rows_val", "target", "games", "label_mean", "config", "constant_val_loss",
        "best_epoch", "best_val_loss", "val_r2", "auc", "brier", "export_check", "calibration",
        "rows_per_game_cap", "batch_probe", "data", "observation_hash", "dropped_columns",
        "masked_gain", "token_twins", "drop_hand_identity", "drop_hand_all", "weight_by",
        "weight_stats", "device", "seconds", "weightsSha256", "cue_twins", "init_from", "cue_preserve",
    }


def validate_candidate_metrics(candidate_dir, candidate_meta=None):
    path = os.path.join(candidate_dir, "train_metrics.json")
    if not os.path.exists(path):
        raise ValidationError("candidate train_metrics.json missing")
    try:
        with open(path, encoding="utf-8") as handle:
            metrics = json.load(handle)
    except (ValueError, OSError) as error:
        raise ValidationError("candidate train_metrics.json invalid: %s" % error)
    if not isinstance(metrics, dict):
        raise ValidationError("candidate train_metrics must be object")
    if set(metrics.keys()) != _expected_top_keys():
        raise ValidationError("candidate train_metrics top-level keys mismatch: missing=%s extra=%s"
                              % (sorted(_expected_top_keys() - set(metrics)), sorted(set(metrics) - _expected_top_keys())))
    for key, want in (("rows_train", 3548053), ("rows_val", 394870), ("games", 54000),
                      ("target", "margin"), ("dropped_columns", 268), ("token_twins", 0),
                      ("data", "C:/ares/pack/cycle8,C:/ares/pack/world_ps0"),
                      ("observation_hash", OBS_HASH)):
        if metrics.get(key) != want:
            raise ValidationError("candidate metrics %s=%r != %r" % (key, metrics.get(key), want))
    if not _is_num(metrics.get("masked_gain")) or abs(float(metrics["masked_gain"])) > 1e-9:
        raise ValidationError("candidate masked_gain must be 0")
    if metrics.get("drop_hand_identity") is not False or metrics.get("drop_hand_all") is not False:
        raise ValidationError("candidate hand-drop flags must be false")
    if not _is_num(metrics.get("export_check")) or not (0.0 <= float(metrics["export_check"]) <= 5e-3):
        raise ValidationError("candidate export_check invalid")
    if not _is_num(metrics.get("val_r2")) or float(metrics["val_r2"]) <= 0.0:
        raise ValidationError("candidate val_r2 must be >0")
    if not isinstance(metrics.get("device"), str) or not metrics["device"].strip():
        raise ValidationError("candidate device missing")
    init_from = metrics.get("init_from")
    if not isinstance(init_from, dict) or norm_path(str(init_from.get("path", ""))).lower() != PARENT_VALUE_3_PATH.lower() \
            or init_from.get("weights_sha256") != PARENT_VALUE_3_SHA:
        raise ValidationError("candidate init_from path/hash mismatch")
    sha = metrics.get("weightsSha256")
    if not isinstance(sha, str) or len(sha) != 64:
        raise ValidationError("candidate weightsSha256 missing/invalid")
    if sha in KNOWN_WEIGHTS_SHA:
        raise ValidationError("candidate weightsSha256 equals an excluded known hash")
    if candidate_meta is not None and sha != candidate_meta.get("weightsSha256"):
        raise ValidationError("candidate metrics weightsSha256 != model.json weightsSha256")
    # legacy round-26 schema (22-key config, no cue_preserve) is explicitly rejected
    config = metrics.get("config")
    if not isinstance(config, dict) or set(config.keys()) != set(LOCKED_TRAIN_CONFIG.keys()):
        raise ValidationError("candidate config keys mismatch (must be exact 24-key preserve-on config)")
    for key, want in LOCKED_TRAIN_CONFIG.items():
        got = config[key]
        if isinstance(want, bool):
            ok = got is want
        elif isinstance(want, int):
            ok = _is_int(got) and int(got) == want
        elif isinstance(want, float):
            ok = _is_num(got) and abs(float(got) - want) <= 1e-12
        elif isinstance(want, list):
            ok = isinstance(got, list) and [int(x) for x in got] == want
        else:
            ok = got == want
        if not ok:
            raise ValidationError("candidate config.%s=%r != %r" % (key, got, want))
    _validate_cue_twins(metrics.get("cue_twins"))
    cp = metrics.get("cue_preserve")
    if not isinstance(cp, dict) or list(cp.keys()) != list(CUE_PRESERVE_KEYS):
        raise ValidationError("candidate cue_preserve keys/order mismatch")
    exact = {
        "enabled": True, "mode": "parent_a2_cue_jacobian_preservation",
        "target_policy": "frozen_parent_per_row_a2_cue_derivative", "cue_count": 30,
        "resource_income_cues": 8, "milestone_cues": 22, "rows_per_batch": 256,
        "row_selection": "first_min_256_rows_of_seeded_batch",
        "delta_policy": "cue_table_real_unit_step_before_model_normalization",
        "eligibility": "resources_all_rows; milestones_base_lt_0.5", "weight": 50.0,
        "parent_path": PARENT_VALUE_3_PATH, "parent_weights_sha256": PARENT_VALUE_3_SHA,
        "train_rows": 3548053, "val_rows": 394870, "batches": 867, "active_cues_nonzero": 30,
    }
    for key, want in exact.items():
        got = cp.get(key)
        if key == "enabled":
            ok = got is True
        elif key in ("cue_count", "resource_income_cues", "milestone_cues", "rows_per_batch",
                     "train_rows", "val_rows", "batches", "active_cues_nonzero"):
            ok = _is_int(got) and int(got) == want
        elif isinstance(want, float):
            ok = _is_num(got) and abs(float(got) - want) <= 1e-12
        else:
            ok = got == want
        if not ok:
            raise ValidationError("candidate cue_preserve.%s=%r != %r" % (key, got, want))
    for key in ("active_cue_terms", "active_cue_rows"):
        if not _is_int(cp.get(key)) or int(cp[key]) <= 0:
            raise ValidationError("candidate cue_preserve.%s invalid" % key)
    per_cue = cp.get("per_cue_active_rows")
    if not isinstance(per_cue, dict) or list(per_cue.keys()) != [c["id"] for c in A2_CUES]:
        raise ValidationError("candidate cue_preserve.per_cue_active_rows keys/order mismatch")
    for c in A2_CUES:
        val = per_cue[c["id"]]
        if not _is_int(val) or int(val) <= 0 or int(val) > 3548053:
            raise ValidationError("candidate per_cue_active_rows[%s] invalid" % c["id"])
    if int(cp["active_cue_rows"]) != sum(int(per_cue[c["id"]]) for c in A2_CUES):
        raise ValidationError("candidate active_cue_rows != sum(per_cue_active_rows)")
    if int(cp["active_cue_terms"]) < int(cp["batches"]) or int(cp["active_cue_terms"]) > int(cp["batches"]) * 30:
        raise ValidationError("candidate active_cue_terms out of range")
    history_path = os.path.join(candidate_dir, "history.json")
    if not os.path.exists(history_path):
        raise ValidationError("candidate history.json missing")
    try:
        with open(history_path, encoding="utf-8") as handle:
            history = json.load(handle)
    except (ValueError, OSError) as error:
        raise ValidationError("candidate history.json invalid: %s" % error)
    if not isinstance(history, list) or len(history) != 1:
        raise ValidationError("candidate history.json must be a one-row list")
    first = history[0]
    if not isinstance(first, dict) or first.get("epoch") != 1:
        raise ValidationError("candidate history epoch invalid")
    for key in ("train_loss", "val_loss", "auc", "brier", "twin_loss", "preserve_loss"):
        if not _is_num(first.get(key)) or float(first[key]) < 0.0:
            raise ValidationError("candidate history.%s invalid" % key)
    if not _is_num(first.get("twin_weight")) or abs(float(first["twin_weight"]) - 50.0) > 1e-12:
        raise ValidationError("candidate history.twin_weight invalid")
    if not _is_num(first.get("preserve_weight")) or abs(float(first["preserve_weight"]) - 50.0) > 1e-12:
        raise ValidationError("candidate history.preserve_weight invalid")
    if metrics.get("best_epoch") != 1:
        raise ValidationError("candidate best_epoch must be 1")
    return metrics


def validate_screen_report(doc):
    if not isinstance(doc, dict):
        raise ValidationError("screen report must be object")
    top = ("type", "schema", "verdict", "code", "heldout_disclosure", "in_sample_disclosure",
           "offline_regularizer_disclosure", "liveness", "candidate", "parent_models", "sampling",
           "fit_scope", "cue_audit", "fit", "a2_safety", "gates", "bootstrap", "power_disclosure", "hashes")
    if set(doc.keys()) != set(top):
        raise ValidationError("screen report top-level keys mismatch: missing=%s extra=%s"
                              % (sorted(set(top) - set(doc)), sorted(set(doc) - set(top))))
    if doc["type"] != "cue_preserve_screen" or doc["schema"] != "cue_preserve_screen_v1":
        raise ValidationError("screen report type/schema mismatch")
    _walk_finite(doc)
    if doc["heldout_disclosure"] != HELDOUT_DISCLOSURE:
        raise ValidationError("heldout_disclosure text mismatch")
    if doc["in_sample_disclosure"] != IN_SAMPLE_DISCLOSURE:
        raise ValidationError("in_sample_disclosure text mismatch")
    if doc["offline_regularizer_disclosure"] != OFFLINE_DISCLOSURE:
        raise ValidationError("offline_regularizer_disclosure text mismatch")
    if doc["fit_scope"] != FIT_SCOPE_TEXT:
        raise ValidationError("fit_scope text mismatch")
    liveness = doc["liveness"]
    if not isinstance(liveness, dict) or set(liveness.keys()) != set(LIVENESS_IDS):
        raise ValidationError("liveness keys mismatch")
    for vid in LIVENESS_IDS:
        if liveness.get(vid) is not True:
            raise ValidationError("liveness %s not true" % vid)
    candidate = doc["candidate"]
    if not isinstance(candidate, dict) or set(candidate.keys()) != {
            "path", "weightsSha256", "tree_sha256", "metrics_checks", "weights_distinct_known"}:
        raise ValidationError("candidate block keys mismatch")
    if candidate["weightsSha256"] in KNOWN_WEIGHTS_SHA or candidate["weights_distinct_known"] is not True:
        raise ValidationError("candidate distinctness invalid")
    if not isinstance(candidate["weightsSha256"], str) or len(candidate["weightsSha256"]) != 64:
        raise ValidationError("candidate weightsSha256 invalid")
    checks = candidate.get("metrics_checks")
    if not isinstance(checks, dict) or set(checks.keys()) != {
            "train_metrics_valid", "rows_train", "rows_val", "cue_twins_enabled",
            "cue_preserve_a2_enabled", "init_from_verified"}:
        raise ValidationError("candidate metrics_checks keys mismatch")
    parent_models = doc["parent_models"]
    if not isinstance(parent_models, dict) or set(parent_models.keys()) != {"value_1", "value_2", "value_3"}:
        raise ValidationError("parent_models keys mismatch")
    for name in ("value_1", "value_2", "value_3"):
        pm = parent_models[name]
        if not isinstance(pm, dict) or set(pm.keys()) != {"weightsSha256", "tree_sha256"} \
                or pm.get("weightsSha256") != PARENT_WEIGHTS[name] \
                or pm.get("tree_sha256") != PARENT_TREE[name]:
            raise ValidationError("parent_models %s mismatch" % name)
    sampling = doc["sampling"]
    if not isinstance(sampling, dict) or set(sampling.keys()) != {
            "packs", "rows_per_type", "seed", "types", "rows_per_pack", "heldout_fraction",
            "games_per_pack", "per_type_heldout_counts"}:
        raise ValidationError("sampling keys mismatch")
    if list(sampling["packs"]) != list(PACKS) or sampling["rows_per_type"] != 400 \
            or sampling["seed"] != SEED or list(sampling["types"]) != list(CUE_TYPES) \
            or sampling["rows_per_pack"] != {"cycle8": 4000, "world_ps0": 4000} \
            or abs(float(sampling["heldout_fraction"]) - 0.1) > 1e-12:
        raise ValidationError("sampling metadata mismatch")
    for pn in PACK_NAMES:
        counts = sampling["per_type_heldout_counts"].get(pn)
        if not isinstance(counts, dict):
            raise ValidationError("per_type_heldout_counts missing %s" % pn)
        for t in CUE_TYPES:
            if not _is_int(counts.get(t)) or int(counts[t]) < 400:
                raise ValidationError("per_type_heldout_counts invalid %s/%s" % (pn, t))
    _validate_cue_audit(doc["cue_audit"])
    _validate_fit(doc["fit"])
    _validate_a2(doc["a2_safety"])
    gates = doc["gates"]
    if not isinstance(gates, dict) or set(gates.keys()) != {"conditions", "fires", "condition_order"}:
        raise ValidationError("gates keys mismatch")
    conditions = gates["conditions"]
    if not isinstance(conditions, list) or [c.get("id") for c in conditions if isinstance(c, dict)] != list(CONDITION_IDS):
        raise ValidationError("gates condition order/ids mismatch")
    if gates["condition_order"] != list(CONDITION_IDS):
        raise ValidationError("gates condition_order mismatch")
    fires = False
    for c in conditions:
        if set(c.keys()) != {"id", "passed", "value", "bar"} or not isinstance(c["passed"], bool):
            raise ValidationError("condition %s malformed" % c.get("id"))
        if not c["passed"]:
            fires = True
    if gates["fires"] is not fires:
        raise ValidationError("gates fires mismatch")
    verdict = "CUE_PRESERVE_FILTER_REJECT" if fires else "CUE_PRESERVE_GO"
    code = 3 if fires else 0
    if doc["verdict"] != verdict or doc["code"] != code:
        raise ValidationError("verdict/code mismatch")
    if doc["bootstrap"] != {
            "cue_seed": 47120, "fit_seed": 47121, "n_resamples": 4000, "cluster": "game",
            "percentile": [2.5, 97.5], "insufficient_consumes_draw": False,
            "rng_order": "locked pack/cue; ok only; fit pack,pooled order"}:
        raise ValidationError("bootstrap block mismatch")
    power = doc["power_disclosure"]
    if not isinstance(power, dict) or set(power.keys()) != set(POWER_DISCLOSURE.keys()):
        raise ValidationError("power_disclosure keys mismatch")
    for k, v in power.items():
        if not isinstance(v, str) or not v:
            raise ValidationError("power_disclosure.%s invalid" % k)
    hashes = doc["hashes"]
    if not isinstance(hashes, dict) or set(hashes.keys()) != {
            "candidate_train_metrics_sha256", "candidate_model_json_sha256",
            "candidate_weights_sha256", "parent_metadata_sha256", "packs_manifest_sha256",
            "names_sha256"}:
        raise ValidationError("hashes keys mismatch")
    for k in ("candidate_train_metrics_sha256", "candidate_model_json_sha256",
              "candidate_weights_sha256", "parent_metadata_sha256", "names_sha256"):
        v = hashes[k]
        if not isinstance(v, str) or len(v) != 64:
            raise ValidationError("hash %s invalid" % k)
    pmh = hashes["packs_manifest_sha256"]
    if not isinstance(pmh, dict) or set(pmh.keys()) != set(PACK_NAMES) \
            or any(not isinstance(pmh[p], str) or len(pmh[p]) != 64 for p in PACK_NAMES):
        raise ValidationError("packs_manifest_sha256 invalid")
    return doc


def _validate_cue_audit(cue_audit):
    if not isinstance(cue_audit, dict) or set(cue_audit.keys()) != {
            "step_table", "expected_clipped_target_derivative", "cues"}:
        raise ValidationError("cue_audit keys mismatch")
    cues = cue_table()
    ids = [c["id"] for c in cues]
    if list(cue_audit["step_table"].keys()) != ids or list(cue_audit["cues"].keys()) != ids:
        raise ValidationError("cue_audit cue order mismatch")
    exp = cue_audit["expected_clipped_target_derivative"]
    if not isinstance(exp, dict) or set(exp.keys()) != set(PACK_NAMES):
        raise ValidationError("expected_clipped_target_derivative packs mismatch")
    for pn in PACK_NAMES:
        if not isinstance(exp[pn], dict):
            raise ValidationError("expected clipped derivative malformed %s" % pn)
        for k in ("own_mean", "op_mean", "saturated_fraction"):
            if not _is_num(exp[pn].get(k)):
                raise ValidationError("expected clipped derivative %s/%s invalid" % (pn, k))
    for c in cues:
        cid = c["id"]
        for pn in PACK_NAMES:
            e = cue_audit["cues"][cid].get(pn)
            if not isinstance(e, dict) or e.get("status") != "ok":
                raise ValidationError("cue %s/%s must be status ok in a valid report" % (cid, pn))
            if not isinstance(e.get("series"), dict) or set(e["series"].keys()) != {
                    "parent_value_1", "parent_value_2", "parent_value_3", "candidate_value_3",
                    "parent_trio", "candidate_trio"}:
                raise ValidationError("cue %s/%s series keys mismatch" % (cid, pn))
            for s in e["series"].values():
                if not isinstance(s, dict) or not all(_is_num(s.get(k)) for k in ("mean", "ci_low", "ci_high")):
                    raise ValidationError("cue %s/%s series invalid" % (cid, pn))


def _validate_fit(fit):
    if not isinstance(fit, dict) or "scope" not in fit:
        raise ValidationError("fit missing")
    for pn in ("cycle8", "world_ps0", "pooled"):
        if not isinstance(fit.get(pn), dict):
            raise ValidationError("fit %s missing" % pn)
        for k in ("parent_value_3", "candidate_value_3", "parent_trio", "candidate_trio",
                  "delta_member", "delta_trio"):
            if k not in fit[pn]:
                raise ValidationError("fit %s lacks %s" % (pn, k))
        for k in ("bootstrap_delta_member_r2_ci", "bootstrap_delta_trio_r2_ci"):
            arr = fit[pn].get(k)
            if not isinstance(arr, list) or len(arr) != 2 or not all(_is_num(x) for x in arr) \
                    or float(arr[0]) > float(arr[1]):
                raise ValidationError("fit %s/%s invalid" % (pn, k))


def _validate_a2(a2):
    if not isinstance(a2, dict) or set(a2.keys()) != {
            "parent_member_fires", "candidate_member_fires", "parent_trio_fires",
            "candidate_trio_fires", "series_means_cis", "member_delta_vs_parent"}:
        raise ValidationError("a2_safety keys mismatch")
    for k in ("parent_member_fires", "candidate_member_fires", "parent_trio_fires", "candidate_trio_fires"):
        if not isinstance(a2[k], list):
            raise ValidationError("a2_safety.%s must be list" % k)
    mdp = a2["member_delta_vs_parent"]
    if not isinstance(mdp, dict) or set(mdp.keys()) != set(PACK_NAMES):
        raise ValidationError("member_delta_vs_parent packs mismatch")
    expected_ids = [c["id"] for c in A2_CUES]
    for pn in PACK_NAMES:
        block = mdp[pn]
        if not isinstance(block, dict) or set(block.keys()) != {"per_cue", "max_abs_delta", "argmax"}:
            raise ValidationError("member_delta_vs_parent.%s keys mismatch" % pn)
        per = block["per_cue"]
        if not isinstance(per, dict) or list(per.keys()) != expected_ids:
            raise ValidationError("member_delta_vs_parent.%s.per_cue order/ids mismatch" % pn)
        max_val = -1.0
        max_id = None
        for cid in expected_ids:
            row = per[cid]
            if not isinstance(row, dict) or set(row.keys()) != {
                    "parent_mean", "candidate_mean", "delta", "abs_delta", "n_rows", "n_games",
                    "parent_ci", "candidate_ci"}:
                raise ValidationError("per_cue %s/%s keys mismatch" % (pn, cid))
            for k in ("parent_mean", "candidate_mean", "delta", "abs_delta"):
                if not _is_num(row[k]):
                    raise ValidationError("per_cue %s/%s.%s non-finite" % (pn, cid, k))
            if abs(float(row["delta"]) - (float(row["candidate_mean"]) - float(row["parent_mean"]))) > 1e-9:
                raise ValidationError("per_cue %s/%s delta mismatch" % (pn, cid))
            if abs(float(row["abs_delta"]) - abs(float(row["delta"]))) > 1e-9:
                raise ValidationError("per_cue %s/%s abs_delta mismatch" % (pn, cid))
            if not _is_int(row["n_rows"]) or int(row["n_rows"]) < 100 \
                    or not _is_int(row["n_games"]) or int(row["n_games"]) < 20:
                raise ValidationError("per_cue %s/%s counts invalid" % (pn, cid))
            for cik in ("parent_ci", "candidate_ci"):
                ci = row[cik]
                if not isinstance(ci, list) or len(ci) != 2 or not all(_is_num(x) for x in ci) \
                        or float(ci[0]) > float(ci[1]):
                    raise ValidationError("per_cue %s/%s.%s invalid" % (pn, cid, cik))
            if float(row["abs_delta"]) > max_val:
                max_val = float(row["abs_delta"])
                max_id = cid
        if not _is_num(block["max_abs_delta"]) or abs(float(block["max_abs_delta"]) - max_val) > 1e-9 \
                or block["argmax"] != max_id:
            raise ValidationError("member_delta_vs_parent.%s max/argmax mismatch" % pn)
