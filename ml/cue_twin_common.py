"""Round 26 shared torch-free constants, held-out split helpers and validators for the cue-twin pilot.

No import of `train_value`, `train_phase`, `critic_probe`, `torch`, or any module that imports them. The held-out mask is
duplicated here from `train_phase.is_validation_game` so the analyzer can prove the game-disjoint split without loading
the trainer.
"""
import hashlib
import json
import math
import os

import numpy as np

import decision_audit_common as audit

COP26_DIR = "C:/ares/tmp/coplan26"
RUN_DIR = "C:/ares/runs/coplan26/v_cue_twin"
BUNDLE = "C:/ares/bundles/zero_world_cue_twin"
PACKS = ("C:/ares/pack/cycle8", "C:/ares/pack/world_ps0")
PACK_NAMES = ("cycle8", "world_ps0")
PARENT_MODELS = "C:/ares/bundles/zero_world/models"
NAMES = "D:/ares/tmp/names_2026-12a.json"

PARENT_VALUE_3_PATH = PARENT_MODELS + "/value_3"
OWN_COL = 727
OP_COL = 728
DELTA_OBS = 1.0
MARGIN_SCALE = 20.0
TARGET_CLIP = 3.0
CLIP_BOUNDS = 60.0
WEIGHT = 50.0
OBS_SIZE = 1282
VALUE_HIDDEN = [512, 256]
VALUE_CLIP = 40.0
VALUE_WEIGHTS_COUNT = 791045
OBS_HASH = "bb5a02d3f816b7bb"
HELDOUT_FRACTION = 0.1
ROWS_PER_TYPE = 400
SEED = 46110
CUE_BOOT_SEED = 46120
FIT_BOOT_SEED = 46121
BOOT_N = 4000

CUE_TYPES = ("BUILD_CARD", "DRAFT_CARDS", "STANDARD_ACTION", "PERFORM_BLUE_ACTION", "DISCARD_CARDS",
             "SELL_CARDS_LAST_ROUND", "BUILD_PAYMENT", "PICK_CORPORATION", "BLUE_INPUT", "BUILD_INPUT")
PRESENT_TYPES = tuple(t for t in audit.PROFILE_TYPES if t != "SELL_CARDS")

PARENT_WEIGHTS = {
    "value_1": "0fe15677b02b5969c7830c2c1116cf40889cd4871ab1d6b1172e25fa74e28831",
    "value_2": "18b3bf4bbf7ee44a38f7a1ce27453e3e8849f6674ce5b89901c7585c4af21249",
    "value_3": "7fe7c243973491ccb4dc6d140811ee8f5ab275489c0572fee6d27dd9e1d7d378",
    "phase": "06e9bd82addba7aff349b09a267a8c749cd9fa369c9495191b905c61a51ac3d7",
    "mulligan": "6c830503c0794b914269b37b59731f224eceae513ccbe6e5d2ce5a9e5e773478",
}
PARENT_TREE = {
    "value_1": "47408ad3d8dbe26a",
    "value_2": "7cc7ce88f97ffd06",
    "value_3": "a84efd15882153b1",
    "phase": "facae1db0518a6bf",
    "mulligan": "7ea08f1e7264ec3a",
    "policy": "0b0b921b7f7b06f5",
}
KNOWN_WEIGHTS_SHA = frozenset(PARENT_WEIGHTS.values())
KNOWN_TREE_HASHES = frozenset(PARENT_TREE.values())

SCALES = dict(audit.SCALES)
MILESTONE_NAMES = tuple(audit.MILESTONE_NAMES)
EXPECTED_HELDOUT_COUNTS = {"cycle8": 262427, "world_ps0": 132443}
EXPECTED_HELDOUT_TOTAL = 394870

LOCKED_TRAIN_CONFIG = {
    "batch": 4096, "epochs": 1, "lr": 3e-4, "optimizer": "adam", "momentum": 0.9,
    "weight_decay": 1e-3, "seed": 1, "rows_per_game": 0, "games_limit": 0,
    "include_afterstates": False, "scale": "max99", "clip": 40.0,
    "target_clip": 3.0, "margin_scale": 20.0, "val_fraction": 0.1,
    "drop_prefix": "cards:in_my_hand_", "drop_hand_identity": False, "drop_hand_all": False,
    "drop_unprefixed": False, "hidden": [512, 256], "cue_twins": True, "cue_twin_weight": 50.0,
}
CUE_TWIN_KEYS = (
    "enabled", "mode", "target_policy", "own_column", "op_column", "delta_obs", "margin_scale",
    "target_clip", "clip_bounds_margin", "delta_formula", "delta_scaled_linear_own",
    "delta_scaled_linear_op", "weight", "train_rows", "val_rows", "saturated_abs_margin_ge",
    "saturated_train_rows", "saturated_train_fraction", "nonlinear_target_train_rows",
    "nonlinear_target_train_fraction",
)
DELTA_FORMULA = ("own=(clip(m+1,-60,60)-clip(m,-60,60))/20; "
                 "op=(clip(m-1,-60,60)-clip(m,-60,60))/20")

CONDITION_IDS = (
    "S_candidate_predictions_differ",
    "S_trio_shift_own_cycle8", "S_trio_shift_own_world_ps0",
    "S_trio_shift_op_cycle8", "S_trio_shift_op_world_ps0",
    "S_cue_repair_own_cycle8", "S_cue_repair_own_world_ps0",
    "S_cue_repair_op_cycle8", "S_cue_repair_op_world_ps0",
    "S_fit_member_cycle8", "S_fit_member_world_ps0", "S_fit_member_pooled",
    "S_fit_trio_cycle8", "S_fit_trio_world_ps0", "S_fit_trio_pooled",
    "S_collateral_A2_member", "S_collateral_A2_trio",
)
LIVENESS_IDS = (
    "V_cli_args_paths_out", "V_candidate_model", "V_candidate_weights_distinct_known",
    "V_candidate_train_metrics", "V_parent_models", "V_names_scales", "V_packs_manifest",
    "V_heldout_split_proof", "V_sampling", "V_finite_inputs", "V_internal_bootstrap",
    "V_output_atomic",
)


class ValidationError(Exception):
    pass


def _is_int(value):
    return isinstance(value, (int, np.integer)) and not isinstance(value, bool)


def _is_num(value):
    return isinstance(value, (int, float, np.integer, np.floating)) and not isinstance(value, bool) \
        and math.isfinite(float(value))


def norm_path(path):
    return os.path.normpath(path).replace("\\", "/")


def check_coplan26_out(path):
    if not isinstance(path, str) or not os.path.isabs(path):
        raise SystemExit("path must be an absolute C: path under C:/ares/tmp/coplan26/, got %r" % path)
    raw = path.replace("\\", "/")
    if any(part == ".." for part in raw.split("/")):
        raise SystemExit("path escapes via '..': %s" % path)
    norm = norm_path(path)
    if not norm.lower().startswith("c:/ares/tmp/coplan26/"):
        raise SystemExit("path must be canonical under C:/ares/tmp/coplan26/, got %s" % norm)
    return norm


def file_sha256(path):
    return audit.file_sha256(path)


def tree_hash(path):
    return audit.tree_hash(path)


def heldout_mask(game_ids, fraction=HELDOUT_FRACTION):
    """Exact torch-free duplicate of train_phase.is_validation_game (uint64 wrap included)."""
    g = np.asarray(game_ids, dtype=np.uint64)
    mixed = (g * np.uint64(0x9E3779B97F4A7C15)) >> np.uint64(40)
    return (mixed % np.uint64(1000)) < np.uint64(int(float(fraction) * 1000))


def manifest_types(pack):
    path = os.path.join(pack, "manifest.json")
    if not os.path.exists(path):
        raise ValidationError("pack manifest missing: %s" % path)
    with open(path, encoding="utf-8") as handle:
        manifest = json.load(handle)
    return manifest


def validate_pack_manifest(pack):
    manifest = manifest_types(pack)
    if int(manifest.get("obsSize", -1)) != OBS_SIZE \
            or manifest.get("observationHash") != OBS_HASH \
            or "2026-12a" not in str(manifest.get("observationLayout", "")):
        raise ValidationError("pack metadata mismatch in %s" % pack)
    if not str(manifest.get("source", "")).upper().startswith("C:/ARES/SPL/"):
        raise ValidationError("pack source not zero-lineage spl in %s" % pack)
    recipe = manifest.get("recipe")
    if not isinstance(recipe, dict):
        raise ValidationError("pack recipe missing in %s" % pack)
    generator = str(recipe.get("generator", "")).replace("\\", "/").lower()
    if "zero_" not in generator:
        raise ValidationError("pack generator is not zero-lineage: %r" % recipe.get("generator"))
    opponent = str(recipe.get("opponent_bundle", "") or "").replace("\\", "/").lower()
    if opponent and "zero_" not in opponent:
        raise ValidationError("pack opponent bundle is not zero-lineage: %r" % recipe.get("opponent_bundle"))
    set_flags = recipe.get("set")
    if isinstance(set_flags, list) and set_flags and "ares.agent.sell=false" not in [str(x) for x in set_flags]:
        raise ValidationError("pack recipe must include ares.agent.sell=false: %s" % pack)
    types = manifest.get("types")
    if not isinstance(types, dict):
        raise ValidationError("pack types missing in %s" % pack)
    if "SELL_CARDS" in types:
        raise ValidationError("SELL_CARDS must be absent from pack %s" % pack)
    for t in CUE_TYPES:
        if t not in types:
            raise ValidationError("pack %s lacks cue type %s" % (pack, t))
        if int(types[t].get("rows", 0)) <= 0:
            raise ValidationError("pack %s cue type %s has no rows" % (pack, t))
    return manifest


def heldout_counts_from_pack(pack, include_games=True):
    manifest = manifest_types(pack)
    out = {"per_type": {}, "kept_rows": 0, "heldout_rows": 0, "heldout_games": set()}
    for name, info in manifest.get("types", {}).items():
        rows = int(info.get("rows", 0))
        if rows <= 0:
            continue
        lab_path = os.path.join(pack, name + ".lab.npz")
        if not os.path.exists(lab_path):
            raise ValidationError("pack %s missing lab for type %s" % (pack, name))
        with np.load(lab_path, mmap_mode="r") as lab:
            if "keep" not in lab.files or "game" not in lab.files:
                raise ValidationError("pack %s type %s lacks keep/game" % (pack, name))
            keep = np.asarray(lab["keep"], dtype=bool)
            game = np.asarray(lab["game"], dtype=np.uint64)
            if len(keep) != rows or len(game) != rows:
                raise ValidationError("pack %s type %s rows/length mismatch" % (pack, name))
            mask = keep & heldout_mask(game, HELDOUT_FRACTION)
            n = int(mask.sum())
            out["per_type"][name] = n
            out["kept_rows"] += int(keep.sum())
            out["heldout_rows"] += n
            if include_games and n:
                out["heldout_games"].update(int(g) for g in np.unique(game[mask]))
    return out


def cue_table():
    cues = [
        {"id": "score_my_points", "group": "a1", "idx": OWN_COL, "step_real": 1.0, "scale": 1.0,
         "delta_obs": 1.0, "expected_sign": 1},
        {"id": "score_op_points", "group": "a1", "idx": OP_COL, "step_real": 1.0, "scale": 1.0,
         "delta_obs": 1.0, "expected_sign": -1},
    ]
    res = [
        ("mc_own", 87, 1.0, 393.0, 1), ("mc_op", 265, 1.0, 393.0, -1),
        ("plants_own", 88, 1.0, 83.0, 1), ("plants_op", 266, 1.0, 83.0, -1),
        ("heat_own", 89, 1.0, 200.0, 1), ("heat_op", 267, 1.0, 200.0, -1),
        ("mc_income_plus_tr_own", 81, 1.0, 121.0, 1), ("mc_income_plus_tr_op", 259, 1.0, 121.0, -1),
    ]
    for cid, idx, step, scale, sign in res:
        cues.append({"id": cid, "group": "a2", "idx": idx, "step_real": step, "scale": scale,
                     "delta_obs": step / scale, "expected_sign": sign, "kind": "resource_income"})
    for i, m in enumerate(MILESTONE_NAMES):
        cues.append({"id": "milestone_%s_me" % m, "group": "a2", "idx": 1260 + 2 * i, "step_real": 1.0,
                     "scale": 1.0, "delta_obs": 1.0, "expected_sign": 1, "kind": "milestone",
                     "eligible": "base_lt_0.5"})
        cues.append({"id": "milestone_%s_op" % m, "group": "a2", "idx": 1261 + 2 * i, "step_real": 1.0,
                     "scale": 1.0, "delta_obs": 1.0, "expected_sign": -1, "kind": "milestone",
                     "eligible": "base_lt_0.5"})
    return cues


def validate_names_scales(names, scales=None):
    if not isinstance(names, list) or len(names) != OBS_SIZE:
        raise ValidationError("names must be a 1282-element list")
    try:
        audit.verify_names(names)
    except audit.ValidationError as error:
        raise ValidationError("names validation failed: %s" % error)
    if names[OWN_COL] != "score:my_winning_points" or names[OP_COL] != "score:opponent_winning_points":
        raise ValidationError("names[727]/names[728] mismatch")
    if scales is not None:
        if not isinstance(scales, (list, tuple, np.ndarray)) or len(scales) != OBS_SIZE:
            raise ValidationError("scales must be 1282 elements")
        for idx, want in SCALES.items():
            if abs(float(scales[idx]) - float(want)) > 1e-6:
                raise ValidationError("scales[%d]=%r != %r" % (idx, scales[idx], want))
    else:
        for idx, want in SCALES.items():
            if idx < 0 or idx >= OBS_SIZE:
                raise ValidationError("bad scale index %d" % idx)
            if not math.isfinite(float(want)) or float(want) <= 0:
                raise ValidationError("bad scale value at %d" % idx)
    return True


def load_parent_models(parent_dir):
    if norm_path(parent_dir).lower() != PARENT_MODELS.lower():
        raise ValidationError("parent models must be %s" % PARENT_MODELS)
    out = {}
    for name in ("value_1", "value_2", "value_3"):
        directory = os.path.join(parent_dir, name)
        if not os.path.isdir(directory):
            raise ValidationError("parent %s missing" % directory)
        try:
            meta, params = audit.load_value_model(directory)
        except audit.ValidationError as error:
            raise ValidationError("parent %s invalid: %s" % (name, error))
        if meta.get("weightsSha256") != PARENT_WEIGHTS[name]:
            raise ValidationError("parent %s weightsSha256 mismatch" % name)
        if str(meta.get("tree_sha256", ""))[:16] != PARENT_TREE[name]:
            raise ValidationError("parent %s tree_sha256 mismatch: %r != %r"
                                  % (name, meta.get("tree_sha256"), PARENT_TREE[name]))
        out[name] = {"meta": meta, "params": params}
    return out


def validate_candidate_model(candidate_dir):
    if not os.path.isdir(candidate_dir):
        raise ValidationError("candidate dir missing: %s" % candidate_dir)
    try:
        meta, params = audit.load_value_model(candidate_dir)
    except audit.ValidationError as error:
        raise ValidationError("candidate model invalid: %s" % error)
    if meta.get("weightsSha256") in KNOWN_WEIGHTS_SHA:
        raise ValidationError("candidate weightsSha256 equals a known zero_world weight hash")
    if str(meta.get("tree_sha256", ""))[:16] in KNOWN_TREE_HASHES:
        raise ValidationError("candidate tree_sha256 equals a known zero_world tree hash")
    return {"meta": meta, "params": params}


def _expected_metrics():
    return {
        "rows_train": 3548053, "rows_val": 394870, "games": 54000, "target": "margin",
        "dropped_columns": 268, "token_twins": 0,
        "data": "C:/ares/pack/cycle8,C:/ares/pack/world_ps0",
        "observation_hash": OBS_HASH,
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
    for key, want in _expected_metrics().items():
        if key not in metrics or metrics[key] != want:
            raise ValidationError("candidate metrics %s=%r != %r" % (key, metrics.get(key), want))
    for key in ("masked_gain",):
        if not _is_num(metrics.get(key)) or abs(float(metrics[key])) > 1e-9:
            raise ValidationError("candidate metrics %s must be 0" % key)
    if metrics.get("drop_hand_identity") is not False or metrics.get("drop_hand_all") is not False:
        raise ValidationError("candidate metrics hand-drop flags must be false")
    if not _is_num(metrics.get("export_check")) or not (0.0 <= float(metrics["export_check"]) <= 5e-3):
        raise ValidationError("candidate export_check invalid: %r" % metrics.get("export_check"))
    if not _is_num(metrics.get("val_r2")) or float(metrics["val_r2"]) <= 0.0:
        raise ValidationError("candidate val_r2 must be >0")
    if not isinstance(metrics.get("device"), str) or not metrics["device"].strip():
        raise ValidationError("candidate metrics device missing")
    init_from = metrics.get("init_from")
    if not isinstance(init_from, dict) or norm_path(str(init_from.get("path", ""))) != PARENT_VALUE_3_PATH \
            or init_from.get("weights_sha256") != PARENT_WEIGHTS["value_3"]:
        raise ValidationError("candidate init_from path/hash mismatch")
    sha = metrics.get("weightsSha256")
    if not isinstance(sha, str) or len(sha) != 64:
        raise ValidationError("candidate metrics weightsSha256 missing/invalid")
    if sha in KNOWN_WEIGHTS_SHA:
        raise ValidationError("candidate metrics weightsSha256 equals known zero_world hash")
    if candidate_meta is not None and sha != candidate_meta.get("weightsSha256"):
        raise ValidationError("candidate metrics weightsSha256 != model.json weightsSha256")
    config = metrics.get("config")
    if not isinstance(config, dict):
        raise ValidationError("candidate metrics config missing")
    expected_keys = set(LOCKED_TRAIN_CONFIG.keys())
    if set(config.keys()) != expected_keys:
        raise ValidationError("candidate config keys mismatch: missing=%s extra=%s"
                              % (sorted(expected_keys - set(config)), sorted(set(config) - expected_keys)))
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
    cue = metrics.get("cue_twins")
    if not isinstance(cue, dict) or tuple(sorted(cue.keys())) != tuple(sorted(CUE_TWIN_KEYS)):
        raise ValidationError("candidate cue_twins keys mismatch")
    exact = {
        "enabled": True, "mode": "clip_aware_paired_score_vp_consistency",
        "target_policy": "per_row_clipped_target_derivative", "own_column": OWN_COL,
        "op_column": OP_COL, "delta_obs": 1.0, "margin_scale": 20.0, "target_clip": 3.0,
        "clip_bounds_margin": 60.0, "delta_formula": DELTA_FORMULA,
        "delta_scaled_linear_own": 0.05, "delta_scaled_linear_op": -0.05,
        "weight": 50.0, "train_rows": 3548053, "val_rows": 394870,
        "saturated_abs_margin_ge": 60.0,
    }
    for key, want in exact.items():
        got = cue.get(key)
        if key in ("enabled",):
            ok = got is want
        elif key in ("own_column", "op_column", "train_rows", "val_rows"):
            ok = _is_int(got) and int(got) == want
        elif isinstance(want, float):
            ok = _is_num(got) and abs(float(got) - want) <= 1e-12
        else:
            ok = got == want
        if not ok:
            raise ValidationError("candidate cue_twins.%s=%r != %r" % (key, got, want))
    for key in ("saturated_train_rows", "nonlinear_target_train_rows"):
        if not _is_int(cue.get(key)) or int(cue[key]) < 0:
            raise ValidationError("candidate cue_twins.%s invalid" % key)
    for key in ("saturated_train_fraction", "nonlinear_target_train_fraction"):
        if not _is_num(cue.get(key)) or not (0.0 <= float(cue[key]) <= 1.0):
            raise ValidationError("candidate cue_twins.%s invalid" % key)
    if int(cue["nonlinear_target_train_rows"]) < int(cue["saturated_train_rows"]):
        raise ValidationError("nonlinear_target_train_rows < saturated_train_rows")
    for count_key, frac_key in (("saturated_train_rows", "saturated_train_fraction"),
                                ("nonlinear_target_train_rows", "nonlinear_target_train_fraction")):
        expected_frac = int(cue[count_key]) / float(int(cue["train_rows"]))
        if abs(float(cue[frac_key]) - expected_frac) > 1e-9:
            raise ValidationError("candidate cue_twins %s fraction inconsistent" % frac_key)
    history = metrics.get("history")
    if history is None:
        history_path = os.path.join(candidate_dir, "history.json")
        if not os.path.exists(history_path):
            raise ValidationError("candidate history.json missing")
        try:
            with open(history_path, encoding="utf-8") as handle:
                history = json.load(handle)
        except (ValueError, OSError) as error:
            raise ValidationError("candidate history.json invalid: %s" % error)
    if not isinstance(history, list) or len(history) != 1:
        raise ValidationError("candidate history must have exactly 1 epoch")
    first = history[0]
    if not isinstance(first, dict) or first.get("epoch") != 1:
        raise ValidationError("candidate history epoch invalid")
    for key in ("train_loss", "val_loss", "auc", "brier"):
        if key in first and not _is_num(first[key]):
            raise ValidationError("candidate history %s non-finite" % key)
    if not _is_num(first.get("twin_loss")) or float(first["twin_loss"]) < 0.0:
        raise ValidationError("candidate history twin_loss invalid")
    if not _is_num(first.get("twin_weight")) or abs(float(first["twin_weight"]) - 50.0) > 1e-12:
        raise ValidationError("candidate history twin_weight invalid")
    if metrics.get("best_epoch") != 1:
        raise ValidationError("candidate best_epoch must be 1")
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
            raise ValidationError("non-finite value at %s" % path)
    else:
        raise ValidationError("non-JSON value at %s: %r" % (path, type(value)))


def validate_screen_report(doc):
    if not isinstance(doc, dict):
        raise ValidationError("screen report must be object")
    required = ("type", "schema", "verdict", "code", "heldout_disclosure", "in_sample_disclosure",
                "offline_regularizer_disclosure", "liveness", "candidate", "parent_models", "sampling",
                "fit_scope", "cue_audit", "fit", "a2_safety", "gates", "bootstrap", "power_disclosure",
                "hashes")
    for key in required:
        if key not in doc:
            raise ValidationError("screen report lacks %s" % key)
    if doc["type"] != "cue_twin_screen" or doc["schema"] != "cue_twin_screen_v1":
        raise ValidationError("screen report type/schema mismatch")
    _walk_finite(doc)
    for key in ("heldout_disclosure", "in_sample_disclosure", "offline_regularizer_disclosure",
                "fit_scope"):
        if not isinstance(doc[key], str) or len(doc[key]) < 20:
            raise ValidationError("screen report %s disclosure missing" % key)
    if doc["fit_scope"] != (
            "10 cue types (%s); PICK_PHASE/MULLIGAN excluded dedicated critics; "
            "SELL_CARDS absent under sell=false; 400 rows/type = 4000 rows/pack, 8000 rows pooled"
            % ",".join(CUE_TYPES)):
        raise ValidationError("screen report fit_scope text mismatch")
    liveness = doc["liveness"]
    if not isinstance(liveness, dict):
        raise ValidationError("liveness must be object")
    for vid in LIVENESS_IDS:
        if liveness.get(vid) is not True:
            raise ValidationError("liveness %s not true" % vid)
    gates = doc["gates"]
    if not isinstance(gates, dict):
        raise ValidationError("gates missing")
    conditions = gates.get("conditions")
    if not isinstance(conditions, list) or len(conditions) != len(CONDITION_IDS):
        raise ValidationError("gates conditions length mismatch")
    if [c.get("id") for c in conditions if isinstance(c, dict)] != list(CONDITION_IDS):
        raise ValidationError("gates condition order/ids mismatch")
    if gates.get("condition_order") != list(CONDITION_IDS):
        raise ValidationError("gates condition_order mismatch")
    fires = False
    for c in conditions:
        if not isinstance(c.get("passed"), bool):
            raise ValidationError("condition %s passed not bool" % c.get("id"))
        if "value" not in c or "bar" not in c:
            raise ValidationError("condition %s missing value/bar" % c.get("id"))
        if not c["passed"]:
            fires = True
    if gates.get("fires") is not fires:
        raise ValidationError("gates fires mismatch")
    verdict = "CUE_TWIN_FILTER_REJECT" if fires else "CUE_TWIN_GO"
    code = 3 if fires else 0
    if doc["verdict"] != verdict or doc["code"] != code:
        raise ValidationError("verdict/code mismatch: %r/%r expected %r/%d"
                              % (doc["verdict"], doc["code"], verdict, code))
    bootstrap = doc["bootstrap"]
    if bootstrap != {"cue_seed": CUE_BOOT_SEED, "fit_seed": FIT_BOOT_SEED, "n_resamples": BOOT_N,
                     "cluster": "game", "percentile": [2.5, 97.5],
                     "insufficient_consumes_draw": False,
                     "rng_order": "locked pack/cue; ok only; fit pack,pooled order"}:
        raise ValidationError("bootstrap block mismatch")
    sampling = doc["sampling"]
    for key in ("packs", "rows_per_type", "seed", "types", "rows_per_pack", "heldout_fraction",
                "games_per_pack", "per_type_heldout_counts"):
        if key not in sampling:
            raise ValidationError("sampling lacks %s" % key)
    if list(sampling["packs"]) != list(PACKS) or sampling["rows_per_type"] != ROWS_PER_TYPE \
            or sampling["seed"] != SEED or list(sampling["types"]) != list(CUE_TYPES) \
            or sampling["rows_per_pack"] != {"cycle8": 4000, "world_ps0": 4000} \
            or abs(float(sampling["heldout_fraction"]) - HELDOUT_FRACTION) > 1e-12:
        raise ValidationError("sampling metadata mismatch")
    for pack_name in PACK_NAMES:
        counts = sampling["per_type_heldout_counts"].get(pack_name)
        if not isinstance(counts, dict):
            raise ValidationError("sampling per_type_heldout_counts missing %s" % pack_name)
        for t in CUE_TYPES:
            if not _is_int(counts.get(t)) or int(counts[t]) < ROWS_PER_TYPE:
                raise ValidationError("sampling per-type heldout count invalid %s/%s" % (pack_name, t))
    cue_audit = doc["cue_audit"]
    if not isinstance(cue_audit, dict) or "cues" not in cue_audit or "step_table" not in cue_audit:
        raise ValidationError("cue_audit missing")
    cues = _cue_table()
    if list(cue_audit["step_table"].keys()) != [c["id"] for c in cues]:
        raise ValidationError("cue_audit step_table order mismatch")
    if list(cue_audit["cues"].keys()) != [c["id"] for c in cues]:
        raise ValidationError("cue_audit cue order mismatch")
    for cid in [c["id"] for c in cues]:
        for pn in PACK_NAMES:
            entry = cue_audit["cues"][cid].get(pn)
            if not isinstance(entry, dict) or entry.get("status") not in ("ok", "insufficient_rows"):
                raise ValidationError("cue %s/%s missing/invalid status" % (cid, pn))
            if entry["status"] == "ok":
                if not isinstance(entry.get("series"), dict):
                    raise ValidationError("cue %s/%s ok without series" % (cid, pn))
    expected = cue_audit.get("expected_clipped_target_derivative")
    if not isinstance(expected, dict):
        raise ValidationError("cue_audit expected_clipped_target_derivative missing")
    for pn in PACK_NAMES:
        if pn not in expected or not isinstance(expected[pn], dict):
            raise ValidationError("expected clipped derivative missing %s" % pn)
        for key in ("own_mean", "op_mean", "saturated_fraction"):
            if not _is_num(expected[pn].get(key)):
                raise ValidationError("expected clipped derivative %s/%s invalid" % (pn, key))
    fit = doc["fit"]
    if not isinstance(fit, dict):
        raise ValidationError("fit missing")
    for pn in ("cycle8", "world_ps0", "pooled"):
        if not isinstance(fit.get(pn), dict):
            raise ValidationError("fit %s missing" % pn)
    pooled = fit["pooled"]
    for key in ("bootstrap_delta_member_r2_ci", "bootstrap_delta_trio_r2_ci"):
        arr = pooled.get(key)
        if not isinstance(arr, list) or len(arr) != 2 or not all(_is_num(x) for x in arr) \
                or float(arr[0]) > float(arr[1]):
            raise ValidationError("fit pooled %s invalid" % key)
    a2 = doc["a2_safety"]
    for key in ("parent_member_fires", "candidate_member_fires", "parent_trio_fires",
                "candidate_trio_fires", "series_means_cis"):
        if key not in a2:
            raise ValidationError("a2_safety lacks %s" % key)
    hashes = doc["hashes"]
    for key in ("candidate_train_metrics_sha256", "candidate_model_json_sha256",
                "candidate_weights_sha256", "parent_metadata_sha256", "packs_manifest_sha256",
                "names_sha256"):
        if key not in hashes:
            raise ValidationError("hashes lacks %s" % key)
    for key in ("candidate_train_metrics_sha256", "candidate_model_json_sha256",
                "candidate_weights_sha256", "parent_metadata_sha256", "names_sha256"):
        val = hashes[key]
        if not isinstance(val, str) or len(val) != 64:
            raise ValidationError("hash %s invalid" % key)
    candidate = doc["candidate"]
    for key in ("path", "weightsSha256", "tree_sha256", "metrics_checks", "weights_distinct_known"):
        if key not in candidate:
            raise ValidationError("candidate block lacks %s" % key)
    if candidate["weightsSha256"] in KNOWN_WEIGHTS_SHA or candidate["weights_distinct_known"] is not True:
        raise ValidationError("candidate distinctness block invalid")
    parent_models = doc["parent_models"]
    for name in ("value_1", "value_2", "value_3"):
        pm = parent_models.get(name)
        if not isinstance(pm, dict) or pm.get("weightsSha256") != PARENT_WEIGHTS[name] \
                or pm.get("tree_sha256") != PARENT_TREE[name]:
            raise ValidationError("parent_models %s mismatch" % name)
    return doc


def _cue_table():
    return cue_table()
