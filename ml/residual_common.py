"""Round 28 shared torch-free residual-target value-model constants, scoring and validators."""
import hashlib
import json
import math
import os

import numpy as np

import decision_audit_common as audit
import cue_twin_common as ct

COP28_DIR = "C:/ares/tmp/coplan28"
PARENT_MODELS = "C:/ares/bundles/zero_world/models"
PACKS = ct.PACKS
PACK_NAMES = ct.PACK_NAMES
NAMES = ct.NAMES
OWN_COL = 727
OP_COL = 728
SCORE_SCALE = 1.0
MARGIN_SCALE = 20.0
TARGET_CLIP = 3.0
CLIP_BOUNDS = 60.0
OBS_SIZE = ct.OBS_SIZE
OBS_HASH = ct.OBS_HASH
VALUE_HIDDEN = ct.VALUE_HIDDEN
VALUE_CLIP = ct.VALUE_CLIP
VALUE_WEIGHTS_COUNT = ct.VALUE_WEIGHTS_COUNT
KIND = "value_mlp_residual"
LEGACY_KIND = "value_mlp"
RESIDUAL_META = {"ownColumn": OWN_COL, "oppColumn": OP_COL, "marginScale": MARGIN_SCALE}
ROWS_PER_TYPE = 400
SEED = 48110
CUE_BOOT_SEED = 48120
FIT_BOOT_SEED = 48121
BOOT_N = 4000
HELDOUT_FRACTION = 0.1
CUE_TYPES = ct.CUE_TYPES
PRESENT_TYPES = ct.PRESENT_TYPES
SCALES = ct.SCALES
MILESTONE_NAMES = ct.MILESTONE_NAMES
PARENT_WEIGHTS = ct.PARENT_WEIGHTS
PARENT_TREE = ct.PARENT_TREE
EXPECTED_HELDOUT_COUNTS = ct.EXPECTED_HELDOUT_COUNTS
EXPECTED_HELDOUT_TOTAL = ct.EXPECTED_HELDOUT_TOTAL
ROUND26_CANDIDATE_SHA = "4ccff5c8f770b5d0487080a09892c65bb8b69a09b101fc15eac75e969324615b"
ROUND27_CANDIDATE_SHA = "5cbcd0539ee1c130391a3aac253b8121f09e85f81212ecb65eb46df375f00c19"
KNOWN_WEIGHTS_SHA = frozenset(set(ct.KNOWN_WEIGHTS_SHA) | {ROUND26_CANDIDATE_SHA, ROUND27_CANDIDATE_SHA})
KNOWN_TREE_HASHES = ct.KNOWN_TREE_HASHES
RUN_DIRS = {
    "value_1": "C:/ares/runs/coplan28/res_c8",
    "value_2": "C:/ares/runs/coplan28/res_world",
    "value_3": "C:/ares/runs/coplan28/res_both",
}
CANONICAL_TRAINING = {
    "C:/ares/pack/cycle8": {
        "out": RUN_DIRS["value_1"], "slot": "value_1", "data": "C:/ares/pack/cycle8",
        "rows_train": 2356780, "rows_val": 262427, "games": 36000,
    },
    "C:/ares/pack/world_ps0": {
        "out": RUN_DIRS["value_2"], "slot": "value_2", "data": "C:/ares/pack/world_ps0",
        "rows_train": 1191273, "rows_val": 132443, "games": 18000,
    },
    "C:/ares/pack/cycle8,C:/ares/pack/world_ps0": {
        "out": RUN_DIRS["value_3"], "slot": "value_3",
        "data": "C:/ares/pack/cycle8,C:/ares/pack/world_ps0",
        "rows_train": 3548053, "rows_val": 394870, "games": 54000,
    },
}

A2_CUES = tuple(dict(c) for c in ct.cue_table() if c["group"] == "a2")
assert len(A2_CUES) == 30

CONFIG_KEYS = (
    "batch", "epochs", "lr", "optimizer", "momentum", "weight_decay", "seed", "rows_per_game",
    "games_limit", "include_afterstates", "scale", "clip", "target_clip", "margin_scale",
    "val_fraction", "drop_prefix", "drop_hand_identity", "drop_hand_all", "drop_unprefixed",
    "hidden", "cue_twins", "cue_twin_weight", "residual_score",
)
EXPECTED_CONFIG = {
    "batch": 4096, "epochs": 4, "lr": 0.001, "optimizer": "adam", "momentum": 0.9,
    "weight_decay": 0.001, "seed": 1, "rows_per_game": 0, "games_limit": 0,
    "include_afterstates": False, "scale": "max99", "clip": 40.0, "target_clip": 3.0,
    "margin_scale": 20.0, "val_fraction": 0.1, "drop_prefix": "cards:in_my_hand_",
    "drop_hand_identity": False, "drop_hand_all": False, "drop_unprefixed": False,
    "hidden": [512, 256], "cue_twins": False, "cue_twin_weight": 0.0, "residual_score": True,
}
assert len(CONFIG_KEYS) == 23

RESIDUAL_SCORE_KEYS = (
    "enabled", "mode", "own_column", "opp_column", "own_name", "opp_name", "score_scale",
    "margin_scale", "target_clip", "target_policy", "inference_policy",
    "score_columns_masked_in_network", "hand_prefix_dropped", "residual_score_columns_dropped",
    "dropped_columns_total", "network_weights_on_score_columns_zero", "train_rows", "val_rows",
    "all_rows", "train_score_diff_mean", "train_score_diff_sd", "val_score_diff_mean",
    "val_score_diff_sd", "all_score_diff_mean", "all_score_diff_sd", "train_residual_target_mean",
    "train_residual_target_sd", "val_residual_target_mean", "val_residual_target_sd",
    "all_residual_target_mean", "all_residual_target_sd", "train_residual_saturated_rows",
    "train_residual_saturated_fraction", "val_residual_saturated_rows",
    "val_residual_saturated_fraction", "all_residual_saturated_rows",
    "all_residual_saturated_fraction", "all_abs_margin_saturated_rows",
    "all_abs_margin_saturated_fraction", "residual_val_r2", "absolute_val_r2",
)
assert len(RESIDUAL_SCORE_KEYS) == 41

TOP_LEVEL_METRICS_KEYS = (
    "rows_train", "rows_val", "target", "games", "label_mean", "config", "constant_val_loss",
    "best_epoch", "best_val_loss", "val_r2", "auc", "brier", "export_check", "calibration",
    "rows_per_game_cap", "batch_probe", "data", "observation_hash", "dropped_columns",
    "masked_gain", "token_twins", "drop_hand_identity", "drop_hand_all", "weight_by",
    "weight_stats", "device", "seconds", "weightsSha256", "cue_twins", "residual_score",
    "residual_val_r2", "absolute_val_r2",
)
assert len(TOP_LEVEL_METRICS_KEYS) == 32
HISTORY_KEYS = ("epoch", "train_loss", "val_loss", "constant_val_loss", "auc", "brier", "batches")
assert len(HISTORY_KEYS) == 7

LIVENESS_IDS = (
    "V_cli_args_paths_out", "V_candidate_model", "V_candidate_weights_distinct_known",
    "V_candidate_train_metrics", "V_parent_models", "V_names_scales", "V_packs_manifest",
    "V_heldout_split_proof", "V_sampling", "V_finite_inputs", "V_internal_bootstrap",
    "V_output_atomic",
)
CONDITION_IDS = (
    "S_candidate_predictions_differ",
    "S_derivative_own_cycle8", "S_derivative_own_world_ps0",
    "S_derivative_op_cycle8", "S_derivative_op_world_ps0",
    "S_fit_trio_r2_cycle8", "S_fit_trio_auc_cycle8",
    "S_fit_trio_r2_world_ps0", "S_fit_trio_auc_world_ps0",
    "S_fit_trio_pooled", "S_fit_residual_pooled",
    "S_fit_members_pooled_r2", "S_fit_members_pooled_auc",
    "S_collateral_A2_member", "S_collateral_A2_trio",
    "S_preserve_A2_trio_delta_cycle8", "S_preserve_A2_trio_delta_world_ps0",
)
assert len(CONDITION_IDS) == 17

HELDOUT_DISCLOSURE = (
    "Sampled rows are only keep & heldout_mask(game,0.1) games (game-disjoint from gradient training); "
    "parent and candidate evaluation uses the same sampled rows; no champion/NETWORK/served inputs.")
IN_SAMPLE_DISCLOSURE = (
    "Both packs are zero-lineage self-play training packs for at least one member; the held-out probe "
    "samples canonical validation games; any GO licenses only bundle/gate/liveness/4k cell, not a play-strength claim.")
OFFLINE_DISCLOSURE = (
    "This is a from-scratch residual-target value trio (new value_mlp_residual kind) trained on the same two "
    "zero-lineage self-play packs with exact raw score-difference addition at inference; no new games, no new "
    "teacher, no new corpus, no observational layout change, no deployed hand-written rule; the added score term "
    "is inert across candidate afterstates that share the same current score difference and changes ranking only "
    "where candidates differ in current score difference (other changes come from retrained weights); the 0.50 "
    "margin-pt A2 preservation bound is warm-start-derived and untested for from-scratch members; residual target "
    "+/-60 clipping plus unclipped inference addition can exceed the +/-3 clipped target and saturated vs "
    "unsaturated fit splits are reported; no play-strength claim.")
FIT_SCOPE_TEXT = (
    "10 cue types (BUILD_CARD,DRAFT_CARDS,STANDARD_ACTION,PERFORM_BLUE_ACTION,DISCARD_CARDS,"
    "SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT); PICK_PHASE/MULLIGAN "
    "excluded dedicated critics; SELL_CARDS absent under sell=false; 400 rows/type = 4000 rows/pack, "
    "8000 rows pooled; targets clipped at +/-3 (margin/20 or (margin-score_diff)/20)")
POWER_DISCLOSURE = {
    "sampling": "10 cue types x 400 held-out rows/type/pack = 4000 rows/pack, 8000 pooled; seed 48110; "
                "PICK_PHASE/MULLIGAN excluded; SELL_CARDS absent.",
    "cue_bootstrap": "game-cluster ratio bootstrap B=4000 seed 48120; only status-ok pack/cue pairs draw; "
                     "insufficient rows consume no draw; 32 cues without multiplicity correction.",
    "fit_bootstrap": "game-cluster delta-R2 bootstrap B=4000 seed 48121 in cycle8/world_ps0/pooled order, "
                     "one draw per dataset shared across models; clipped targets +/-3; dR2/dAUC bars "
                     "-0.005/-0.002 trio, -0.010/-0.005 per member; pooled CI low -0.015.",
    "saturated_split": "fit reports saturated/unsaturated splits separately: |margin|>=60 for absolute clipped "
                      "target and |margin-score_diff|>=60 for residual clipped target, because residual target "
                      "clipping plus unclipped inference addition can exceed +/-3 clipped target; splits are "
                      "reported, acceptance bars use all rows.",
    "a2_bar": "max A2 trio delta <=0.50 margin pts is warm-start-derived and untested for from-scratch members; "
              "neither necessary nor sufficient for non-firing; A2 fire gate S_collateral_A2_member/trio remains "
              "the safety gate; both bounds conjunctive.",
    "cell_prior": "4k pooled swap cell SE ~0.79 (95% CI ~+/-1.55 pts); PASS 52.0 has ~50% power at true 52.0, "
                  "~74% at 52.5, ~90% at 53.0; no post-hoc tuning.",
}


class ValidationError(Exception):
    pass


def _is_int(v):
    return isinstance(v, (int, np.integer)) and not isinstance(v, bool)


def _is_num(v):
    return isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, bool) and math.isfinite(float(v))


def norm_path(p):
    return os.path.normpath(p).replace("\\", "/")


def file_sha256(path):
    return ct.file_sha256(path)


def tree_hash(path):
    return ct.tree_hash(path)


def check_coplan28_out(path):
    if not isinstance(path, str) or not os.path.isabs(path):
        raise SystemExit("path must be absolute C: under C:/ares/tmp/coplan28/, got %r" % path)
    raw = path.replace("\\", "/")
    if any(part == ".." for part in raw.split("/")):
        raise SystemExit("path escapes via '..': %s" % path)
    norm = norm_path(path)
    if not norm.lower().startswith("c:/ares/tmp/coplan28/"):
        raise SystemExit("path must be canonical under C:/ares/tmp/coplan28/, got %s" % norm)
    return norm


def heldout_mask(game_ids, fraction=HELDOUT_FRACTION):
    return ct.heldout_mask(game_ids, fraction)


def heldout_counts_from_pack(pack, include_games=True):
    try:
        return ct.heldout_counts_from_pack(pack, include_games=include_games)
    except ct.ValidationError as e:
        raise ValidationError(str(e))


def validate_pack_manifest(pack):
    try:
        return ct.validate_pack_manifest(pack)
    except ct.ValidationError as e:
        raise ValidationError(str(e))


def cue_table():
    return ct.cue_table()


def validate_names_scales(names, scales=None):
    try:
        return ct.validate_names_scales(names, scales)
    except ct.ValidationError as e:
        raise ValidationError(str(e))


def validate_parent_models(parent_dir):
    try:
        out = ct.load_parent_models(parent_dir)
    except ct.ValidationError as e:
        raise ValidationError(str(e))
    for name, item in out.items():
        meta = item.get("meta") if isinstance(item, dict) else None
        if not isinstance(meta, dict) or meta.get("kind") != LEGACY_KIND:
            raise ValidationError("parent %s must be a legacy value_mlp model" % name)
        validate_residual_metadata(meta, require_kind=False)
    return out


def validate_residual_metadata(meta, require_kind=True):
    if not isinstance(meta, dict):
        raise ValidationError("model metadata must be object")
    kind = meta.get("kind")
    if require_kind and kind != KIND:
        raise ValidationError("model kind must be value_mlp_residual")
    if kind not in (KIND, LEGACY_KIND):
        raise ValidationError("unknown model kind %r" % kind)
    if kind == LEGACY_KIND:
        # Legacy value_mlp metadata/arithmetic stays exactly as before; only silent mislabeling is refused.
        if "residual" in meta:
            raise ValidationError("legacy value_mlp must not carry residual metadata")
        return True
    if meta.get("version") != 1 or int(meta.get("obsSize", -1)) != OBS_SIZE \
            or list(meta.get("hidden", [])) != VALUE_HIDDEN \
            or abs(float(meta.get("clip", -1)) - VALUE_CLIP) > 1e-9 \
            or int(meta.get("weightsCount", -1)) != VALUE_WEIGHTS_COUNT \
            or meta.get("observationHash") != OBS_HASH:
        raise ValidationError("value model metadata mismatch")
    r = meta.get("residual")
    if not isinstance(r, dict) or set(r.keys()) != set(RESIDUAL_META.keys()):
        raise ValidationError("residual metadata keys mismatch")
    if r.get("ownColumn") != OWN_COL or r.get("oppColumn") != OP_COL \
            or isinstance(r.get("ownColumn"), bool) or isinstance(r.get("oppColumn"), bool) \
            or not _is_num(r.get("marginScale")) or abs(float(r["marginScale"]) - MARGIN_SCALE) > 1e-12:
        raise ValidationError("residual metadata values mismatch")
    return True


def validate_residual_params(meta, params):
    """Defense in depth at load/use: residual metadata exact and exported score columns provably masked."""
    validate_residual_metadata(meta, require_kind=True)
    if not isinstance(params, dict):
        raise ValidationError("model params must be object")
    for key in ("mean", "std", "w1", "b1", "w2", "b2", "w3", "b3"):
        if key not in params:
            raise ValidationError("model params missing %s" % key)
    mean = np.asarray(params["mean"], dtype=np.float64)
    std = np.asarray(params["std"], dtype=np.float64)
    w1 = np.asarray(params["w1"], dtype=np.float64)
    if mean.shape != (OBS_SIZE,) or std.shape != (OBS_SIZE,)             or w1.ndim != 2 or w1.shape[1] != OBS_SIZE:
        raise ValidationError("residual model parameter shapes mismatch")
    for key in ("mean", "std", "w1", "b1", "w2", "b2", "w3", "b3"):
        arr = np.asarray(params[key], dtype=np.float64)
        if not np.isfinite(arr).all():
            raise ValidationError("residual model %s contains non-finite values" % key)
    if np.any(std <= 0):
        raise ValidationError("residual model std must be positive")
    for col in (OWN_COL, OP_COL):
        if mean[col] != 0.0 or std[col] != 1.0:
            raise ValidationError("residual score column %d requires mean=0/std=1" % col)
        if np.any(w1[:, col] != 0.0):
            raise ValidationError("residual model has nonzero first-layer weights on score column %d" % col)
    return True


def absolute_from_raw(meta, raw_outputs, obs):
    arr = np.asarray(raw_outputs, dtype=np.float64)
    if meta.get("kind") == LEGACY_KIND:
        validate_residual_metadata(meta, require_kind=False)
        return arr
    validate_residual_metadata(meta, require_kind=True)
    obs_arr = np.asarray(obs, dtype=np.float64)
    if obs_arr.shape[-1] != OBS_SIZE:
        raise ValidationError("observation width mismatch")
    if not np.isfinite(obs_arr[..., [OWN_COL, OP_COL]]).all():
        raise ValidationError("non-finite residual score observation")
    r = meta["residual"]
    out = arr + (obs_arr[..., int(r["ownColumn"])] - obs_arr[..., int(r["oppColumn"])]) / float(r["marginScale"])
    if not np.isfinite(out).all():
        raise ValidationError("non-finite residual absolute output")
    return out


def forward_absolute(meta, params, clip, obs):
    try:
        return audit.forward_value_absolute(meta, params, clip, obs)
    except audit.ValidationError as e:
        raise ValidationError(str(e))


def load_model_absolute(directory):
    try:
        meta, params = audit.load_value_model(directory)
    except audit.ValidationError as e:
        raise ValidationError(str(e))
    validate_residual_metadata(meta, require_kind=False)
    if meta.get("kind") == KIND:
        validate_residual_params(meta, params)
    return meta, params


def validate_reference_absolute(directory, meta, params):
    validate_residual_metadata(meta, require_kind=True)
    validate_residual_params(meta, params)
    path = os.path.join(directory, "reference.json")
    if not os.path.exists(path):
        raise ValidationError("reference.json missing in %s" % directory)
    try:
        doc = json.load(open(path, encoding="utf-8"))
    except (ValueError, OSError) as e:
        raise ValidationError("reference.json invalid: %s" % e)
    if not isinstance(doc, dict) or set(doc.keys()) != {"inputs", "logits"}:
        raise ValidationError("reference.json keys must be inputs/logits")
    try:
        inputs = np.asarray(doc["inputs"], dtype=np.float64)
        logits = np.asarray(doc["logits"], dtype=np.float64)
    except (ValueError, TypeError) as e:
        raise ValidationError("reference.json malformed: %s" % e)
    if inputs.ndim != 2 or inputs.shape[0] == 0 or inputs.shape[1] != OBS_SIZE             or logits.shape != (inputs.shape[0],):
        raise ValidationError("reference.json inputs/logits shape mismatch")
    if not (np.isfinite(inputs).all() and np.isfinite(logits).all()):
        raise ValidationError("reference.json contains non-finite values")
    scores = inputs[:, OWN_COL] - inputs[:, OP_COL]
    if not np.any(scores != 0.0):
        raise ValidationError("residual reference inputs must include a nonzero raw score difference")
    got = np.asarray(forward_absolute(meta, params, VALUE_CLIP, inputs), dtype=np.float64)
    worst = float(np.max(np.abs(got - logits)))
    if not math.isfinite(worst) or worst > 5e-3:
        raise ValidationError("residual reference absolute logit mismatch %.6g > 5e-3" % worst)
    return worst


def validate_candidate_model_meta(meta):
    validate_residual_metadata(meta, require_kind=True)
    sha = meta.get("weightsSha256")
    if not isinstance(sha, str) or len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha):
        raise ValidationError("candidate weightsSha256 invalid")
    if sha in KNOWN_WEIGHTS_SHA:
        raise ValidationError("candidate weightsSha256 equals excluded known hash")
    tree = str(meta.get("tree_sha256", ""))[:16]
    if len(tree) != 16 or any(c not in "0123456789abcdef" for c in tree):
        raise ValidationError("candidate tree_sha256 invalid")
    if tree in KNOWN_TREE_HASHES:
        raise ValidationError("candidate tree_sha256 equals excluded known hash")
    return True


def validate_residual_history(history):
    if not isinstance(history, list) or len(history) != 4:
        raise ValidationError("residual history.json must contain 4 epoch rows")
    for i, row in enumerate(history):
        if not isinstance(row, dict) or tuple(row.keys()) != HISTORY_KEYS:
            raise ValidationError("residual history row %d keys mismatch" % i)
        if not _is_int(row.get("epoch")) or int(row["epoch"]) != i + 1:
            raise ValidationError("residual history epoch mismatch at row %d" % i)
        for k in ("train_loss", "val_loss", "constant_val_loss"):
            if not _is_num(row.get(k)) or float(row[k]) < 0:
                raise ValidationError("residual history %s invalid at row %d" % (k, i))
        for k in ("auc", "brier"):
            if not _is_num(row.get(k)) or not (0.0 <= float(row[k]) <= 1.0):
                raise ValidationError("residual history %s invalid at row %d" % (k, i))
        if not _is_int(row.get("batches")) or int(row["batches"]) <= 0:
            raise ValidationError("residual history batches invalid at row %d" % i)
    return history


def validate_cue_twins_disabled(cue, rows_train, rows_val):
    keys = ("enabled", "mode", "target_policy", "own_column", "op_column", "delta_obs", "margin_scale",
            "target_clip", "clip_bounds_margin", "delta_formula", "delta_scaled_linear_own",
            "delta_scaled_linear_op", "weight", "train_rows", "val_rows", "saturated_abs_margin_ge",
            "saturated_train_rows", "saturated_train_fraction", "nonlinear_target_train_rows",
            "nonlinear_target_train_fraction")
    if not isinstance(cue, dict) or tuple(cue.keys()) != keys:
        raise ValidationError("cue_twins keys/order mismatch")
    if cue.get("enabled") is not False or abs(float(cue.get("weight", -1))) > 1e-12:
        raise ValidationError("residual trainer cue_twins must be disabled")
    if cue.get("mode") != "clip_aware_paired_score_vp_consistency" \
            or cue.get("target_policy") != "per_row_clipped_target_derivative" \
            or cue.get("own_column") != 727 or cue.get("op_column") != 728 \
            or abs(float(cue.get("delta_obs", 0)) - 1.0) > 1e-12 \
            or abs(float(cue.get("margin_scale", 0)) - 20.0) > 1e-12 \
            or abs(float(cue.get("target_clip", 0)) - 3.0) > 1e-12 \
            or abs(float(cue.get("clip_bounds_margin", 0)) - 60.0) > 1e-12:
        raise ValidationError("cue_twins static fields mismatch")
    if cue.get("delta_formula") != ct.DELTA_FORMULA:
        raise ValidationError("cue_twins delta_formula mismatch")
    if abs(float(cue.get("delta_scaled_linear_own", 0)) - 0.05) > 1e-12 \
            or abs(float(cue.get("delta_scaled_linear_op", 0)) + 0.05) > 1e-12 \
            or abs(float(cue.get("saturated_abs_margin_ge", 0)) - 60.0) > 1e-12:
        raise ValidationError("cue_twins constants mismatch")
    if int(cue.get("train_rows", -1)) != rows_train or int(cue.get("val_rows", -1)) != rows_val:
        raise ValidationError("cue_twins row counts mismatch")
    for k in ("saturated_train_rows", "nonlinear_target_train_rows"):
        if int(cue.get(k, -1)) != 0:
            raise ValidationError("disabled cue_twins %s must be 0" % k)
    for k in ("saturated_train_fraction", "nonlinear_target_train_fraction"):
        if abs(float(cue.get(k, -1))) > 1e-12:
            raise ValidationError("disabled cue_twins %s must be 0" % k)
    return True


def validate_residual_score_obj(obj, metrics):
    if not isinstance(obj, dict) or tuple(obj.keys()) != RESIDUAL_SCORE_KEYS:
        raise ValidationError("residual_score keys/order mismatch")
    exact = {
        "enabled": True, "mode": "exact_additive_score_difference", "own_column": 727,
        "opp_column": 728, "own_name": "score:my_winning_points",
        "opp_name": "score:opponent_winning_points", "score_scale": 1.0, "margin_scale": 20.0,
        "target_clip": 3.0,
        "target_policy": "clip((final_margin - (own_points - opp_points))/20, -3, 3)",
        "inference_policy": "raw_network_logit + (own_points - opp_points) / 20",
        "score_columns_masked_in_network": True, "hand_prefix_dropped": 268,
        "residual_score_columns_dropped": 2, "dropped_columns_total": 270,
        "network_weights_on_score_columns_zero": True,
    }
    for k, want in exact.items():
        got = obj.get(k)
        if k in ("own_column", "opp_column", "hand_prefix_dropped", "residual_score_columns_dropped",
                 "dropped_columns_total"):
            ok = _is_int(got) and int(got) == want
        elif isinstance(want, bool):
            ok = got is want
        elif isinstance(want, float):
            ok = _is_num(got) and abs(float(got) - want) <= 1e-12
        else:
            ok = got == want
        if not ok:
            raise ValidationError("residual_score.%s=%r != %r" % (k, got, want))
    rt, rv = metrics["rows_train"], metrics["rows_val"]
    if not _is_int(obj.get("train_rows")) or int(obj["train_rows"]) != rt \
            or not _is_int(obj.get("val_rows")) or int(obj["val_rows"]) != rv \
            or not _is_int(obj.get("all_rows")) or int(obj["all_rows"]) != rt + rv:
        raise ValidationError("residual_score row counts mismatch")
    for k in RESIDUAL_SCORE_KEYS:
        if k in exact or k in ("train_rows", "val_rows", "all_rows"):
            continue
        if "saturated_rows" in k:
            if not _is_int(obj[k]) or int(obj[k]) < 0:
                raise ValidationError("residual_score.%s invalid" % k)
        elif not _is_num(obj[k]):
            raise ValidationError("residual_score.%s non-finite/invalid" % k)
    for prefix, rows in (("train", rt), ("val", rv), ("all", rt + rv)):
        for k in ("%s_residual_saturated_rows" % prefix,):
            if int(obj[k]) > rows:
                raise ValidationError("residual_score.%s > rows" % k)
            frac = float(obj["%s_residual_saturated_fraction" % prefix])
            if not (0.0 <= frac <= 1.0) or abs(frac - int(obj[k]) / float(rows)) > 1e-5:
                raise ValidationError("residual_score %s saturated fraction mismatch" % prefix)
    if int(obj["all_abs_margin_saturated_rows"]) > rt + rv:
        raise ValidationError("all_abs_margin_saturated_rows > rows")
    frac = float(obj["all_abs_margin_saturated_fraction"])
    if not (0.0 <= frac <= 1.0) or abs(frac - int(obj["all_abs_margin_saturated_rows"]) / float(rt + rv)) > 1e-5:
        raise ValidationError("all_abs_margin_saturated_fraction mismatch")
    if abs(float(obj["residual_val_r2"]) - float(metrics["residual_val_r2"])) > 1e-12 \
            or abs(float(obj["absolute_val_r2"]) - float(metrics["absolute_val_r2"])) > 1e-12:
        raise ValidationError("residual_score top-level R2 mismatch")
    return True


def validate_metrics_doc(metrics, history, candidate_meta=None, expected=None):
    if not isinstance(metrics, dict) or tuple(metrics.keys()) != TOP_LEVEL_METRICS_KEYS:
        raise ValidationError("residual train_metrics top-level keys/order mismatch: got %s"
                              % (list(metrics.keys()) if isinstance(metrics, dict) else type(metrics)))
    if expected is None:
        raise ValidationError("expected slot config required")
    for key, want in (("rows_train", expected["rows_train"]), ("rows_val", expected["rows_val"]),
                      ("games", expected["games"]), ("target", "margin"),
                      ("dropped_columns", 270), ("token_twins", 0), ("data", expected["data"]),
                      ("observation_hash", OBS_HASH)):
        if metrics.get(key) != want:
            raise ValidationError("metrics %s=%r != %r" % (key, metrics.get(key), want))
    if not _is_num(metrics.get("masked_gain")) or abs(float(metrics["masked_gain"])) > 1e-9:
        raise ValidationError("masked_gain must be 0")
    if metrics.get("drop_hand_identity") is not False or metrics.get("drop_hand_all") is not False:
        raise ValidationError("hand-drop flags must be false")
    if metrics.get("weight_by") != "off" or metrics.get("weight_stats") is not None:
        raise ValidationError("weight_by/weight_stats mismatch")
    if metrics.get("brier") is not None or metrics.get("batch_probe") != [] \
            or metrics.get("rows_per_game_cap") != 0:
        raise ValidationError("brier/batch_probe/rows_per_game_cap mismatch")
    if not isinstance(metrics.get("device"), str) or not metrics["device"].strip():
        raise ValidationError("device missing")
    if not _is_num(metrics.get("seconds")) or float(metrics["seconds"]) < 0:
        raise ValidationError("seconds invalid")
    if not _is_num(metrics.get("export_check")) or not (0 <= float(metrics["export_check"]) <= 5e-3):
        raise ValidationError("export_check invalid")
    if not _is_num(metrics.get("val_r2")) or float(metrics["val_r2"]) <= 0:
        raise ValidationError("val_r2 must be >0")
    if not _is_num(metrics.get("residual_val_r2")) or not _is_num(metrics.get("absolute_val_r2")):
        raise ValidationError("residual/absolute val_r2 invalid")
    if abs(float(metrics["val_r2"]) - float(metrics["absolute_val_r2"])) > 1e-12:
        raise ValidationError("val_r2 != absolute_val_r2")
    cfg = metrics.get("config")
    if not isinstance(cfg, dict) or tuple(cfg.keys()) != CONFIG_KEYS:
        raise ValidationError("residual config keys mismatch")
    for k, want in EXPECTED_CONFIG.items():
        got = cfg.get(k)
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
            raise ValidationError("config.%s=%r != %r" % (k, got, want))
    validate_cue_twins_disabled(metrics.get("cue_twins"), expected["rows_train"], expected["rows_val"])
    validate_residual_score_obj(metrics.get("residual_score"), metrics)
    history = validate_residual_history(history)
    vals = [float(r["val_loss"]) for r in history]
    best_epoch = int(np.argmin(vals)) + 1
    if metrics.get("best_epoch") != best_epoch:
        raise ValidationError("best_epoch %r != argmin val_loss epoch %d" % (metrics.get("best_epoch"), best_epoch))
    if not _is_num(metrics.get("best_val_loss")) \
            or abs(float(metrics["best_val_loss"]) - round(vals[best_epoch - 1], 4)) > 1e-9:
        raise ValidationError("best_val_loss mismatch")
    if not _is_num(metrics.get("auc")) or not (0.0 <= float(metrics["auc"]) <= 1.0) \
            or not _is_num(metrics.get("label_mean")):
        raise ValidationError("auc/label_mean invalid")
    if not _is_int(metrics.get("best_epoch")):
        raise ValidationError("best_epoch must be int")
    if not isinstance(metrics.get("calibration"), list):
        raise ValidationError("calibration must be list")
    expected_batches = (int(expected["rows_train"]) + int(EXPECTED_CONFIG["batch"]) - 1) // int(EXPECTED_CONFIG["batch"])
    for row in history:
        if int(row["batches"]) != expected_batches:
            raise ValidationError("history batches %d != %d" % (int(row["batches"]), expected_batches))
    _walk_finite(metrics, "metrics")
    sha = metrics.get("weightsSha256")
    if not isinstance(sha, str) or len(sha) != 64:
        raise ValidationError("weightsSha256 invalid")
    if sha in KNOWN_WEIGHTS_SHA:
        raise ValidationError("candidate weightsSha256 equals excluded hash")
    if candidate_meta is not None and sha != candidate_meta.get("weightsSha256"):
        raise ValidationError("metrics weightsSha256 != model.json")
    return metrics


def validate_candidate_metrics(candidate_dir, candidate_meta=None):
    norm = norm_path(candidate_dir).lower()
    expected = None
    for cfg in CANONICAL_TRAINING.values():
        if norm == norm_path(cfg["out"]).lower():
            expected = cfg
            break
    if expected is None:
        raise ValidationError("non-canonical candidate directory: %s" % candidate_dir)
    mp = os.path.join(candidate_dir, "train_metrics.json")
    hp = os.path.join(candidate_dir, "history.json")
    if not os.path.exists(mp) or not os.path.exists(hp):
        raise ValidationError("train_metrics.json/history.json missing")
    try:
        metrics = json.load(open(mp, encoding="utf-8"))
        history = json.load(open(hp, encoding="utf-8"))
    except (ValueError, OSError) as e:
        raise ValidationError("invalid metrics/history JSON: %s" % e)
    validate_metrics_doc(metrics, history, candidate_meta, expected)
    return metrics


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
            raise ValidationError("non-finite at %s" % path)
    else:
        raise ValidationError("non-JSON value at %s: %r" % (path, type(value)))


def _need_keys(obj, keys, where, ordered=True):
    if not isinstance(obj, dict):
        raise ValidationError("%s must be object" % where)
    if ordered:
        if tuple(obj.keys()) != tuple(keys):
            raise ValidationError("%s keys/order mismatch: got %s" % (where, list(obj.keys())))
    elif set(obj.keys()) != set(keys):
        raise ValidationError("%s keys mismatch: got %s" % (where, list(obj.keys())))


def _need_hex(v, n, where):
    if not isinstance(v, str) or len(v) != n or any(c not in "0123456789abcdef" for c in v):
        raise ValidationError("%s must be %d lowercase hex chars" % (where, n))


def _need_metric(obj, where):
    _need_keys(obj, ("r2", "auc", "slope", "rmse"), where)
    for k in ("r2", "auc", "slope", "rmse"):
        if not _is_num(obj[k]):
            raise ValidationError("%s.%s non-finite/invalid" % (where, k))
    if not (0.0 <= float(obj["auc"]) <= 1.0):
        raise ValidationError("%s.auc outside [0,1]" % where)
    if float(obj["rmse"]) < 0:
        raise ValidationError("%s.rmse negative" % where)


def _need_ci(v, where):
    if not isinstance(v, list) or len(v) != 2 or not all(_is_num(x) for x in v) or float(v[0]) > float(v[1]):
        raise ValidationError("%s must be [low, high] finite" % where)


def _need_split_block(obj, where):
    _need_keys(obj, ("rows", "parent_trio_r2", "candidate_trio_r2", "parent_trio_auc", "candidate_trio_auc"), where)
    if not _is_int(obj["rows"]) or int(obj["rows"]) < 0:
        raise ValidationError("%s.rows invalid" % where)
    if int(obj["rows"]) == 0:
        for k in ("parent_trio_r2", "candidate_trio_r2", "parent_trio_auc", "candidate_trio_auc"):
            if obj[k] is not None:
                raise ValidationError("%s.%s must be null for zero rows" % (where, k))
    else:
        for k in ("parent_trio_r2", "candidate_trio_r2", "parent_trio_auc", "candidate_trio_auc"):
            if not _is_num(obj[k]):
                raise ValidationError("%s.%s invalid" % (where, k))
        for k in ("parent_trio_auc", "candidate_trio_auc"):
            if not (0.0 <= float(obj[k]) <= 1.0):
                raise ValidationError("%s.%s outside [0,1]" % (where, k))


def validate_screen_report(doc):
    if not isinstance(doc, dict):
        raise ValidationError("screen report must be object")
    top = ("type", "schema", "verdict", "code", "heldout_disclosure", "in_sample_disclosure",
           "offline_mechanism_disclosure", "liveness", "candidate", "parent_models", "sampling",
           "fit_scope", "cue_audit", "fit", "a2_safety", "gates", "bootstrap", "power_disclosure", "hashes")
    _need_keys(doc, top, "report")
    if doc["type"] != "residual_screen" or doc["schema"] != "residual_screen_v1":
        raise ValidationError("screen report type/schema mismatch")
    _walk_finite(doc, "report")
    if doc["heldout_disclosure"] != HELDOUT_DISCLOSURE \
            or doc["in_sample_disclosure"] != IN_SAMPLE_DISCLOSURE \
            or doc["offline_mechanism_disclosure"] != OFFLINE_DISCLOSURE \
            or doc["fit_scope"] != FIT_SCOPE_TEXT:
        raise ValidationError("disclosure/fit_scope text mismatch")
    _need_keys(doc["liveness"], LIVENESS_IDS, "liveness")
    if not all(v is True for v in doc["liveness"].values()):
        raise ValidationError("liveness block values must all be true")
    gates = doc["gates"]
    _need_keys(gates, ("conditions", "condition_order", "fires"), "gates")
    conds = gates["conditions"]
    if not isinstance(conds, list) or [c.get("id") if isinstance(c, dict) else None for c in conds] != list(CONDITION_IDS):
        raise ValidationError("condition ids/order mismatch")
    if gates["condition_order"] != list(CONDITION_IDS):
        raise ValidationError("condition_order mismatch")
    fires = False
    for c in conds:
        _need_keys(c, ("id", "passed", "value", "bar"), "condition %s" % c.get("id"))
        if not isinstance(c["passed"], bool):
            raise ValidationError("condition passed must be bool")
        if not c["passed"]:
            fires = True
    if not isinstance(gates["fires"], bool) or gates["fires"] is not fires:
        raise ValidationError("gates fires mismatch")
    verdict, code = ("RESIDUAL_FILTER_REJECT", 3) if fires else ("RESIDUAL_GO", 0)
    if doc["verdict"] != verdict or doc["code"] != code:
        raise ValidationError("verdict/code mismatch")
    _need_keys(doc["bootstrap"], ("cue_seed", "fit_seed", "n_resamples", "cluster", "percentile",
                                 "insufficient_consumes_draw", "rng_order"), "bootstrap")
    if doc["bootstrap"] != {
            "cue_seed": 48120, "fit_seed": 48121, "n_resamples": 4000, "cluster": "game",
            "percentile": [2.5, 97.5], "insufficient_consumes_draw": False,
            "rng_order": "locked pack/cue ok-only; fit pack then pooled"}:
        raise ValidationError("bootstrap block mismatch")
    cand = doc["candidate"]
    _need_keys(cand, ("slots", "weights_distinct_known", "excluded_hashes"), "candidate")
    slots = cand["slots"]
    if not isinstance(slots, list) or len(slots) != 3:
        raise ValidationError("candidate slots must be 3")
    slot_keys = ("slot", "path", "weightsSha256", "tree_sha256", "data", "rows_train", "rows_val",
                 "games", "kind", "residual", "metrics_valid")
    shas = []
    for i, s in enumerate(slots):
        slot = ("value_1", "value_2", "value_3")[i]
        _need_keys(s, slot_keys, "candidate.slots[%d]" % i)
        if s["slot"] != slot:
            raise ValidationError("candidate slot order mismatch at %d" % i)
        cfg = None
        for c in CANONICAL_TRAINING.values():
            if c["slot"] == slot:
                cfg = c
                break
        if cfg is None or norm_path(s["path"]) != norm_path(cfg["out"]) \
                or s["data"] != cfg["data"] or s["rows_train"] != cfg["rows_train"] \
                or s["rows_val"] != cfg["rows_val"] or s["games"] != cfg["games"]:
            raise ValidationError("candidate slot %s canonical mapping mismatch" % slot)
        _need_hex(s["weightsSha256"], 64, "candidate slot %s weights" % slot)
        if s["weightsSha256"] in KNOWN_WEIGHTS_SHA:
            raise ValidationError("candidate slot %s weights equals excluded known hash" % slot)
        _need_hex(s["tree_sha256"], 16, "candidate slot %s tree" % slot)
        if s["kind"] != KIND or s["residual"] != RESIDUAL_META or s["metrics_valid"] is not True:
            raise ValidationError("candidate slot %s residual metadata/metrics_valid mismatch" % slot)
        shas.append(s["weightsSha256"])
    if len(set(shas)) != 3 or cand["weights_distinct_known"] is not True:
        raise ValidationError("candidate weights_distinct_known mismatch")
    ex = cand["excluded_hashes"]
    _need_keys(ex, ("parent_value_1", "parent_value_2", "parent_value_3", "round26_candidate",
                    "round27_candidate", "candidate_slots", "all_distinct"), "candidate.excluded_hashes")
    if ex["parent_value_1"] != PARENT_WEIGHTS["value_1"] or ex["parent_value_2"] != PARENT_WEIGHTS["value_2"] \
            or ex["parent_value_3"] != PARENT_WEIGHTS["value_3"] \
            or ex["round26_candidate"] != ROUND26_CANDIDATE_SHA \
            or ex["round27_candidate"] != ROUND27_CANDIDATE_SHA \
            or ex["candidate_slots"] != shas or ex["all_distinct"] is not True:
        raise ValidationError("candidate excluded_hashes mismatch")
    pms = doc["parent_models"]
    _need_keys(pms, ("value_1", "value_2", "value_3"), "parent_models")
    for name in ("value_1", "value_2", "value_3"):
        _need_keys(pms[name], ("path", "weightsSha256", "tree_sha256"), "parent_models.%s" % name)
        if norm_path(pms[name]["path"]) != norm_path(os.path.join(PARENT_MODELS, name)) \
                or pms[name]["weightsSha256"] != PARENT_WEIGHTS[name] \
                or pms[name]["tree_sha256"] != PARENT_TREE[name]:
            raise ValidationError("parent_models %s mismatch" % name)
    samp = doc["sampling"]
    _need_keys(samp, ("packs", "rows_per_type", "seed", "types", "rows_per_pack", "heldout_fraction",
                      "games_per_pack", "per_type_heldout_counts"), "sampling")
    if list(samp["packs"]) != list(PACKS) or samp["rows_per_type"] != ROWS_PER_TYPE \
            or samp["seed"] != SEED or list(samp["types"]) != list(CUE_TYPES) \
            or samp["rows_per_pack"] != {"cycle8": 4000, "world_ps0": 4000} \
            or not _is_num(samp["heldout_fraction"]) or abs(float(samp["heldout_fraction"]) - HELDOUT_FRACTION) > 1e-12:
        raise ValidationError("sampling metadata mismatch")
    _need_keys(samp["games_per_pack"], PACK_NAMES, "sampling.games_per_pack")
    _need_keys(samp["per_type_heldout_counts"], PACK_NAMES, "sampling.per_type_heldout_counts")
    for pn in PACK_NAMES:
        if not _is_int(samp["games_per_pack"][pn]) or int(samp["games_per_pack"][pn]) <= 0:
            raise ValidationError("sampling games_per_pack.%s invalid" % pn)
        counts = samp["per_type_heldout_counts"][pn]
        if not isinstance(counts, dict) or not counts:
            raise ValidationError("per_type_heldout_counts invalid %s" % pn)
        for t, v in counts.items():
            if not isinstance(t, str) or not _is_int(v) or int(v) < 0:
                raise ValidationError("per_type_heldout_counts invalid %s/%s" % (pn, t))
        total = 0
        for t in CUE_TYPES:
            if not _is_int(counts.get(t)) or int(counts[t]) < ROWS_PER_TYPE:
                raise ValidationError("per_type_heldout_counts invalid %s/%s" % (pn, t))
        total = sum(int(v) for v in counts.values())
        if total != int(EXPECTED_HELDOUT_COUNTS[pn]):
            raise ValidationError("per_type_heldout_counts sum mismatch %s" % pn)
    ca = doc["cue_audit"]
    _need_keys(ca, ("step_table", "expected_clipped_target_derivative", "saturated_split_definition",
                    "cues"), "cue_audit")
    cues = cue_table()
    ids = [c["id"] for c in cues]
    if ca["saturated_split_definition"] != "abs_margin: |margin|>=60; residual: |margin-score_diff|>=60":
        raise ValidationError("saturated_split_definition mismatch")
    _need_keys(ca["step_table"], ids, "cue_audit.step_table")
    for c in cues:
        if ca["step_table"][c["id"]] != c:
            raise ValidationError("step_table mismatch for %s" % c["id"])
    exp = ca["expected_clipped_target_derivative"]
    _need_keys(exp, PACK_NAMES, "cue_audit.expected_clipped_target_derivative")
    for pn in PACK_NAMES:
        _need_keys(exp[pn], ("own_mean", "op_mean", "saturated_fraction", "rows"),
                   "expected_clipped_target_derivative.%s" % pn)
        for k in ("own_mean", "op_mean", "saturated_fraction"):
            if not _is_num(exp[pn][k]):
                raise ValidationError("expected_clipped_target_derivative %s/%s invalid" % (pn, k))
        if not _is_int(exp[pn]["rows"]) or int(exp[pn]["rows"]) <= 0:
            raise ValidationError("expected_clipped_target_derivative rows invalid %s" % pn)
    _need_keys(ca["cues"], ids, "cue_audit.cues")
    series_names = ("parent_value_1", "parent_value_2", "parent_value_3", "parent_trio",
                    "candidate_value_1", "candidate_value_2", "candidate_value_3", "candidate_trio")
    for cue in cues:
        cid = cue["id"]
        _need_keys(ca["cues"][cid], PACK_NAMES, "cue_audit.cues.%s" % cid)
        for pn in PACK_NAMES:
            e = ca["cues"][cid][pn]
            _need_keys(e, ("n_rows", "n_games", "clusters_G", "status", "series"),
                       "cue_audit.cues.%s.%s" % (cid, pn))
            if e["status"] != "ok":
                raise ValidationError("cue %s/%s status must be ok" % (cid, pn))
            if not _is_int(e["n_rows"]) or int(e["n_rows"]) < 100 \
                    or not _is_int(e["n_games"]) or int(e["n_games"]) < 20 \
                    or not _is_int(e["clusters_G"]) or int(e["clusters_G"]) <= 0 \
                    or int(e["clusters_G"]) > int(e["n_games"]):
                raise ValidationError("cue %s/%s counts invalid" % (cid, pn))
            _need_keys(e["series"], series_names, "cue_audit.cues.%s.%s.series" % (cid, pn))
            for sname in series_names:
                st = e["series"][sname]
                _need_keys(st, ("mean", "ci_low", "ci_high"), "cue %s/%s/%s" % (cid, pn, sname))
                if not all(_is_num(st[k]) for k in ("mean", "ci_low", "ci_high")):
                    raise ValidationError("cue series stat invalid %s/%s/%s" % (cid, pn, sname))
    fit = doc["fit"]
    _need_keys(fit, ("cycle8", "world_ps0", "pooled"), "fit")
    base_fit_keys = ("rows", "games", "clusters_G", "parent_trio", "candidate_trio", "parent_members",
                     "candidate_members", "delta_trio", "delta_members", "residual", "saturated_split")
    for pn in ("cycle8", "world_ps0", "pooled"):
        f = fit[pn]
        keys = base_fit_keys + (("bootstrap_delta_trio_r2_ci", "bootstrap_delta_residual_r2_ci")
                                if pn == "pooled" else ())
        _need_keys(f, keys, "fit.%s" % pn)
        want_rows = 8000 if pn == "pooled" else 4000
        if f["rows"] != want_rows or not _is_int(f["games"]) or int(f["games"]) <= 0 \
                or not _is_int(f["clusters_G"]) or int(f["clusters_G"]) <= 0 \
                or int(f["clusters_G"]) > int(f["games"]):
            raise ValidationError("fit %s rows/games/clusters invalid" % pn)
        _need_metric(f["parent_trio"], "fit.%s.parent_trio" % pn)
        _need_metric(f["candidate_trio"], "fit.%s.candidate_trio" % pn)
        for side in ("parent_members", "candidate_members"):
            _need_keys(f[side], ("value_1", "value_2", "value_3"), "fit.%s.%s" % (pn, side))
            for slot in ("value_1", "value_2", "value_3"):
                _need_metric(f[side][slot], "fit.%s.%s.%s" % (pn, side, slot))
        _need_keys(f["delta_trio"], ("r2", "auc"), "fit.%s.delta_trio" % pn)
        if not (_is_num(f["delta_trio"]["r2"]) and _is_num(f["delta_trio"]["auc"])):
            raise ValidationError("fit.%s.delta_trio invalid" % pn)
        _need_keys(f["delta_members"], ("value_1", "value_2", "value_3"), "fit.%s.delta_members" % pn)
        for slot in ("value_1", "value_2", "value_3"):
            _need_keys(f["delta_members"][slot], ("r2", "auc"), "fit.%s.delta_members.%s" % (pn, slot))
            if not (_is_num(f["delta_members"][slot]["r2"]) and _is_num(f["delta_members"][slot]["auc"])):
                raise ValidationError("fit.%s.delta_members.%s invalid" % (pn, slot))
        res = f["residual"]
        _need_keys(res, ("target_policy", "parent_res_r2", "candidate_res_r2", "delta_r2", "bootstrap_ci"),
                   "fit.%s.residual" % pn)
        if res["target_policy"] != "clip((final_margin - (own_points - opp_points))/20, -3, 3)" \
                or not all(_is_num(res[k]) for k in ("parent_res_r2", "candidate_res_r2", "delta_r2")):
            raise ValidationError("fit.%s.residual invalid" % pn)
        _need_ci(res["bootstrap_ci"], "fit.%s.residual.bootstrap_ci" % pn)
        ss = f["saturated_split"]
        _need_keys(ss, ("abs_margin", "residual"), "fit.%s.saturated_split" % pn)
        for split_name in ("abs_margin", "residual"):
            _need_keys(ss[split_name], ("saturated", "unsaturated"),
                       "fit.%s.saturated_split.%s" % (pn, split_name))
            for sub in ("saturated", "unsaturated"):
                _need_split_block(ss[split_name][sub], "fit.%s.saturated_split.%s.%s" % (pn, split_name, sub))
        if pn == "pooled":
            _need_ci(f["bootstrap_delta_trio_r2_ci"], "fit.pooled.bootstrap_delta_trio_r2_ci")
            _need_ci(f["bootstrap_delta_residual_r2_ci"], "fit.pooled.bootstrap_delta_residual_r2_ci")
    a2 = doc["a2_safety"]
    _need_keys(a2, ("parent_member_fires", "candidate_member_fires", "parent_trio_fires",
                    "candidate_trio_fires", "series_means_cis", "member_delta_vs_parent"), "a2_safety")
    a2_ids = [c["id"] for c in A2_CUES]
    a2_id_set = set(a2_ids)
    for key in ("parent_member_fires", "candidate_member_fires"):
        _need_keys(a2[key], ("value_1", "value_2", "value_3"), "a2_safety.%s" % key)
        for slot in ("value_1", "value_2", "value_3"):
            lst = a2[key][slot]
            if not isinstance(lst, list) or any(not isinstance(x, str) or x not in a2_id_set for x in lst):
                raise ValidationError("a2_safety.%s.%s fire list invalid" % (key, slot))
    for key in ("parent_trio_fires", "candidate_trio_fires"):
        lst = a2[key]
        if not isinstance(lst, list) or any(not isinstance(x, str) or x not in a2_id_set for x in lst):
            raise ValidationError("a2_safety.%s invalid" % key)
    _need_keys(a2["series_means_cis"], PACK_NAMES, "a2_safety.series_means_cis")
    for pn in PACK_NAMES:
        sm = a2["series_means_cis"][pn]
        _need_keys(sm, a2_ids, "a2_safety.series_means_cis.%s" % pn)
        for cid in a2_ids:
            _need_keys(sm[cid], series_names, "a2_safety.series_means_cis.%s.%s" % (pn, cid))
            for sname in series_names:
                st = sm[cid][sname]
                _need_keys(st, ("mean", "ci_low", "ci_high"),
                           "a2_safety.series_means_cis.%s.%s.%s" % (pn, cid, sname))
                if not all(_is_num(st[k]) for k in ("mean", "ci_low", "ci_high")):
                    raise ValidationError("a2 series stat invalid %s/%s/%s" % (pn, cid, sname))
    mdp = a2["member_delta_vs_parent"]
    _need_keys(mdp, PACK_NAMES, "a2_safety.member_delta_vs_parent")
    for pn in PACK_NAMES:
        block = mdp[pn]
        _need_keys(block, ("per_slot", "per_trio", "max_abs_delta_member_by_slot", "max_abs_delta_trio"),
                   "a2_safety.member_delta_vs_parent.%s" % pn)
        _need_keys(block["per_slot"], ("value_1", "value_2", "value_3"),
                   "member_delta_vs_parent.%s.per_slot" % pn)
        for slot in ("value_1", "value_2", "value_3"):
            _need_keys(block["per_slot"][slot], a2_ids, "member_delta_vs_parent.%s.per_slot.%s" % (pn, slot))
            for cid in a2_ids:
                row = block["per_slot"][slot][cid]
                _need_keys(row, ("parent_mean", "candidate_mean", "delta", "abs_delta", "n_rows", "n_games"),
                           "member_delta_vs_parent.%s.%s.%s" % (pn, slot, cid))
                if not all(_is_num(row[k]) for k in ("parent_mean", "candidate_mean", "delta", "abs_delta")) \
                        or not _is_int(row["n_rows"]) or not _is_int(row["n_games"]) \
                        or abs(float(row["abs_delta"]) - abs(float(row["delta"]))) > 1e-9:
                    raise ValidationError("member_delta_vs_parent %s/%s/%s invalid" % (pn, slot, cid))
        _need_keys(block["per_trio"], a2_ids, "member_delta_vs_parent.%s.per_trio" % pn)
        for cid in a2_ids:
            row = block["per_trio"][cid]
            _need_keys(row, ("parent_mean", "candidate_mean", "delta", "abs_delta", "n_rows", "n_games"),
                       "member_delta_vs_parent.%s.trio.%s" % (pn, cid))
            if not all(_is_num(row[k]) for k in ("parent_mean", "candidate_mean", "delta", "abs_delta")) \
                    or not _is_int(row["n_rows"]) or not _is_int(row["n_games"]) \
                    or abs(float(row["abs_delta"]) - abs(float(row["delta"]))) > 1e-9:
                raise ValidationError("member_delta_vs_parent %s/trio/%s invalid" % (pn, cid))
        _need_keys(block["max_abs_delta_member_by_slot"], ("value_1", "value_2", "value_3"),
                   "max_abs_delta_member_by_slot.%s" % pn)
        for slot in ("value_1", "value_2", "value_3"):
            b = block["max_abs_delta_member_by_slot"][slot]
            _need_keys(b, ("max_abs_delta", "argmax"), "max_abs_delta_member_by_slot.%s.%s" % (pn, slot))
            if not _is_num(b["max_abs_delta"]) or float(b["max_abs_delta"]) < 0 or b["argmax"] not in a2_id_set:
                raise ValidationError("max_abs_delta_member_by_slot %s/%s invalid" % (pn, slot))
        b = block["max_abs_delta_trio"]
        _need_keys(b, ("max_abs_delta", "argmax"), "max_abs_delta_trio.%s" % pn)
        if not _is_num(b["max_abs_delta"]) or float(b["max_abs_delta"]) < 0 or b["argmax"] not in a2_id_set:
            raise ValidationError("max_abs_delta_trio %s invalid" % pn)
    hashes = doc["hashes"]
    _need_keys(hashes, ("candidate_train_metrics_sha256", "candidate_model_json_sha256",
                        "candidate_weights_sha256", "parent_metadata_sha256", "packs_manifest_sha256",
                        "names_sha256"), "hashes")
    for k in ("candidate_train_metrics_sha256", "candidate_model_json_sha256", "candidate_weights_sha256"):
        _need_keys(hashes[k], ("value_1", "value_2", "value_3"), "hashes.%s" % k)
        for slot in ("value_1", "value_2", "value_3"):
            _need_hex(hashes[k][slot], 64, "hashes.%s.%s" % (k, slot))
    _need_hex(hashes["parent_metadata_sha256"], 64, "hashes.parent_metadata_sha256")
    _need_keys(hashes["packs_manifest_sha256"], PACK_NAMES, "hashes.packs_manifest_sha256")
    for pn in PACK_NAMES:
        _need_hex(hashes["packs_manifest_sha256"][pn], 64, "hashes.packs_manifest_sha256.%s" % pn)
    _need_hex(hashes["names_sha256"], 64, "hashes.names_sha256")
    _need_keys(doc["power_disclosure"], tuple(POWER_DISCLOSURE.keys()), "power_disclosure")
    if dict(doc["power_disclosure"]) != POWER_DISCLOSURE:
        raise ValidationError("power_disclosure text mismatch")
    return doc


def validate_bundle_value_member(directory):
    """Exact residual gate contract: residual kind/metadata, 270 mask, masked_gain 0, score-weight contract,
    full metrics/history/residual_score schema, and absolute reference check."""
    meta, params = load_model_absolute(directory)
    if meta.get("kind") != KIND:
        raise ValidationError("bundle value member must have kind value_mlp_residual")
    validate_residual_metadata(meta, require_kind=True)
    validate_residual_params(meta, params)
    validate_reference_absolute(directory, meta, params)
    tp = os.path.join(directory, "train_metrics.json")
    hp = os.path.join(directory, "history.json")
    if not os.path.exists(tp) or not os.path.exists(hp):
        raise ValidationError("residual bundle member train_metrics.json/history.json missing")
    try:
        metrics = json.load(open(tp, encoding="utf-8"))
        history = json.load(open(hp, encoding="utf-8"))
    except (ValueError, OSError) as e:
        raise ValidationError("residual bundle member metrics invalid: %s" % e)
    if not isinstance(metrics, dict):
        raise ValidationError("residual bundle member metrics must be object")
    data = metrics.get("data")
    expected = CANONICAL_TRAINING.get(data) if isinstance(data, str) else None
    if expected is None:
        raise ValidationError("residual bundle member data provenance not canonical: %r" % data)
    validate_metrics_doc(metrics, history, meta, expected)
    if metrics.get("dropped_columns") != 270:
        raise ValidationError("residual bundle member dropped_columns must be 270")
    if not _is_num(metrics.get("masked_gain")) or abs(float(metrics["masked_gain"])) > 1e-9:
        raise ValidationError("residual bundle member masked_gain must be 0")
    rs = metrics.get("residual_score")
    if not isinstance(rs, dict) or rs.get("dropped_columns_total") != 270 \
            or rs.get("network_weights_on_score_columns_zero") is not True \
            or rs.get("score_columns_masked_in_network") is not True:
        raise ValidationError("residual bundle member residual_score contract invalid")
    return True
