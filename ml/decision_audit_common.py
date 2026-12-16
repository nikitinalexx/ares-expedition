"""Round 25 shared constants/validation/model loader for the live decision-value audit (torch-free)."""
import hashlib
import json
import math
import os

import numpy as np

PROFILE_TYPES = ("BUILD_CARD", "DRAFT_CARDS", "PICK_PHASE", "STANDARD_ACTION", "PERFORM_BLUE_ACTION",
                 "DISCARD_CARDS", "SELL_CARDS", "SELL_CARDS_LAST_ROUND", "BUILD_PAYMENT", "PICK_CORPORATION",
                 "BLUE_INPUT", "BUILD_INPUT", "MULLIGAN")
DIRECT_PATH_TYPES = frozenset({"PICK_CORPORATION", "BUILD_PAYMENT", "BUILD_INPUT", "BLUE_INPUT"})
SEARCH_PATH_TYPES = frozenset(set(PROFILE_TYPES) - set(DIRECT_PATH_TYPES))
STOP_TYPES = ("STANDARD_ACTION", "BUILD_CARD", "PERFORM_BLUE_ACTION", "SELL_CARDS", "SELL_CARDS_LAST_ROUND",
              "MULLIGAN")
STOP_ID_BY_TYPE = {"STANDARD_ACTION": 0, "BUILD_CARD": 65535, "PERFORM_BLUE_ACTION": 65535,
                   "SELL_CARDS": 65535, "SELL_CARDS_LAST_ROUND": 65535, "MULLIGAN": 65535}
INTERNAL_INPUT_STOP_IDS = {"BUILD_INPUT": 0xFFF7, "BLUE_INPUT": 0xFFF8}
LOW_CONF_GAP = 50.0
GAP_BUCKETS = ("lt0", "0_50", "50_100", "100_250", "250_500", "500_1000", "gt1000")
GAP_BOUNDS = {"0_50": (0.0, 50.0), "50_100": (50.0, 100.0), "100_250": (100.0, 250.0),
              "250_500": (250.0, 500.0), "500_1000": (500.0, 1000.0)}
OBS_SIZE = 1282
VALUE_HIDDEN = [512, 256]
VALUE_CLIP = 40.0
VALUE_WEIGHTS_COUNT = 791045
OBSERVATION_HASH = "bb5a02d3f816b7bb"
MODEL_DIR = "C:/ares/bundles/zero_world/models"
PACKS = ("C:/ares/pack/cycle8", "C:/ares/pack/world_ps0")
EXPECTED_WEIGHTS_SHA = {
    "value_1": "0fe15677b02b5969c7830c2c1116cf40889cd4871ab1d6b1172e25fa74e28831",
    "value_2": "18b3bf4bbf7ee44a38f7a1ce27453e3e8849f6674ce5b89901c7585c4af21249",
    "value_3": "7fe7c243973491ccb4dc6d140811ee8f5ab275489c0572fee6d27dd9e1d7d378",
    "phase": "06e9bd82addba7aff349b09a267a8c749cd9fa369c9495191b905c61a51ac3d7",
    "mulligan": "6c830503c0794b914269b37b59731f224eceae513ccbe6e5d2ce5a9e5e773478",
}
REQUIRED_NAMES = {
    81: "mc_income", 87: "mc", 88: "plants", 89: "heat",
    259: "op_mc_income", 265: "op_mc", 266: "op_plants", 267: "op_heat",
    727: "score:my_winning_points", 728: "score:opponent_winning_points",
}
MILESTONE_NAMES = ("DIVERSIFIER", "ENERGIZER", "FARMER", "LEGEND", "MAGNATE", "PLANNER", "SPACE_BARON",
                   "TERRAFORMER", "TYCOON", "GARDENER", "BUILDER")
for _i, _m in enumerate(MILESTONE_NAMES):
    REQUIRED_NAMES[1260 + 2 * _i] = "milestone_%s_achievedByMe" % _m
    REQUIRED_NAMES[1261 + 2 * _i] = "milestone_%s_achievedByOpponent" % _m
SCALES = {81: 121.0, 87: 393.0, 88: 83.0, 89: 200.0, 259: 121.0, 265: 393.0, 266: 83.0, 267: 200.0,
          727: 1.0, 728: 1.0}
for _k in range(1260, 1282):
    SCALES[_k] = 1.0


class ValidationError(Exception):
    pass


def check_coplan25_out(path):
    if not isinstance(path, str) or not os.path.isabs(path):
        raise SystemExit("path must be absolute C: under C:/ares/tmp/coplan25/, got %r" % path)
    raw = path.replace("\\", "/")
    if any(p == ".." for p in raw.split("/")):
        raise SystemExit("path escapes via '..': %s" % path)
    norm = os.path.normpath(path).replace("\\", "/")
    if not norm.lower().startswith("c:/ares/tmp/coplan25/"):
        raise SystemExit("path must be under C:/ares/tmp/coplan25/, got %s" % norm)
    return norm


def tree_hash(path):
    h = hashlib.sha256()
    for base, dirs, files in os.walk(path):
        dirs.sort()
        for fn in sorted(files):
            fp = os.path.join(base, fn)
            h.update(os.path.relpath(fp, path).replace("\\", "/").encode())
            with open(fp, "rb") as fh:
                h.update(fh.read())
    return h.hexdigest()


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _is_int(v):
    return isinstance(v, (int, np.integer)) and not isinstance(v, bool)


def _is_num(v):
    return isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, bool) and math.isfinite(float(v))


def validate_profile(doc, check_liveness=True):
    if not isinstance(doc, dict):
        raise ValidationError("profile must be object")
    if doc.get("type") != "decprofile" or doc.get("schema") != "decprofile_v1":
        raise ValidationError("profile type/schema mismatch")
    for key in ("games", "seed", "threads"):
        if not _is_int(doc.get(key)):
            raise ValidationError("profile %s invalid" % key)
    counters = doc.get("counters")
    by_type = doc.get("byType")
    if not isinstance(counters, dict) or not isinstance(by_type, dict):
        raise ValidationError("profile counters/byType missing")
    expected_counter_keys = ("totalMenus", "otherMenus", "countGe2Menus", "searchPublishedMenus", "directPathMenus",
                             "rankedMenus", "unrankedMenus", "noFiniteMenus", "singleFiniteMenus",
                             "policyArgmaxMissing", "invalidChoiceErrors", "missingAfterChoiceErrors",
                             "nonFiniteErrors")
    for key in expected_counter_keys:
        if key not in counters or not _is_int(counters[key]) or int(counters[key]) < 0:
            raise ValidationError("profile counter %s invalid" % key)
    for key in ("policyArgmaxMissing", "invalidChoiceErrors", "missingAfterChoiceErrors", "nonFiniteErrors"):
        if int(counters[key]) != 0:
            raise ValidationError("profile error counter %s != 0" % key)
    if tuple(by_type.keys()) != PROFILE_TYPES:
        raise ValidationError("profile byType keys/order mismatch")
    sums = {"menus": 0, "count1Menus": 0, "countGe2Menus": 0, "rankedMenus": 0, "unrankedMenus": 0,
            "noFiniteMenus": 0, "singleFiniteMenus": 0}
    for t in PROFILE_TYPES:
        st = by_type[t]
        if not isinstance(st, dict):
            raise ValidationError("byType[%s] not object" % t)
        path = "direct" if t in DIRECT_PATH_TYPES else "search"
        if st.get("selectionPath") != path:
            raise ValidationError("byType[%s].selectionPath mismatch" % t)
        int_fields = ("menus", "count1Menus", "countGe2Menus", "policyArgmaxEqualsDeployedMenus",
                      "policyArgmaxDiffersDeployedMenus", "rankedMenus", "unrankedMenus", "noFiniteMenus",
                      "singleFiniteMenus", "stopIdMenus", "policyStopMenus", "deployedStopMenus", "top1StopMenus",
                      "top1EqualsDeployedMenus", "gapMenus", "lowConfMenus")
        for key in int_fields:
            if key not in st or not _is_int(st[key]) or int(st[key]) < 0:
                raise ValidationError("byType[%s].%s invalid" % (t, key))
        if int(st["count1Menus"]) + int(st["countGe2Menus"]) != int(st["menus"]):
            raise ValidationError("byType[%s] count1+countGe2 != menus" % t)
        if int(st["policyArgmaxEqualsDeployedMenus"]) + int(st["policyArgmaxDiffersDeployedMenus"]) != int(st["menus"]):
            raise ValidationError("byType[%s] policy argmax identity failed" % t)
        if int(st["rankedMenus"]) + int(st["unrankedMenus"]) != int(st["countGe2Menus"]):
            raise ValidationError("byType[%s] ranked+unranked != countGe2" % t)
        if int(st["noFiniteMenus"]) + int(st["singleFiniteMenus"]) > int(st["rankedMenus"]):
            raise ValidationError("byType[%s] finite subsets exceed ranked" % t)
        buckets = st.get("gapBucketCounts")
        if not isinstance(buckets, dict) or tuple(buckets.keys()) != GAP_BUCKETS:
            raise ValidationError("byType[%s] gapBucketCounts keys mismatch" % t)
        for b in GAP_BUCKETS:
            if not _is_int(buckets[b]) or int(buckets[b]) < 0:
                raise ValidationError("byType[%s] gap bucket %s invalid" % (t, b))
        if sum(int(buckets[b]) for b in GAP_BUCKETS) != int(st["gapMenus"]):
            raise ValidationError("byType[%s] gap buckets sum != gapMenus" % t)
        if int(st["gapMenus"]) != int(st["rankedMenus"]) - int(st["noFiniteMenus"]) - int(st["singleFiniteMenus"]):
            raise ValidationError("byType[%s] gapMenus identity failed" % t)
        if int(st["lowConfMenus"]) != int(buckets["0_50"]):
            raise ValidationError("byType[%s] lowConfMenus != 0_50 bucket" % t)
        if int(buckets["lt0"]) != 0:
            raise ValidationError("byType[%s] lt0 gap bucket must be 0" % t)
        if int(st["gapMenus"]) > 0:
            for key in ("gapSum", "gapMin", "gapMax"):
                if not _is_num(st.get(key)):
                    raise ValidationError("byType[%s].%s non-finite/missing" % (t, key))
            if float(st["gapMin"]) > float(st["gapMax"]) or float(st["gapMin"]) < 0:
                raise ValidationError("byType[%s] gapMin/gapMax invalid" % t)
        else:
            for key in ("gapSum", "gapMin", "gapMax"):
                if st.get(key) is not None:
                    raise ValidationError("byType[%s].%s must be null when no gap" % (t, key))
        if t in STOP_TYPES:
            pass
        else:
            for key in ("stopIdMenus", "policyStopMenus", "deployedStopMenus", "top1StopMenus"):
                if int(st[key]) != 0:
                    raise ValidationError("non-STOP type %s.%s must be 0" % (t, key))
        seats = st.get("seats")
        if not isinstance(seats, dict) or set(seats.keys()) != {"0", "1"} or any(not _is_int(seats[k]) or int(seats[k]) < 0 for k in seats):
            raise ValidationError("byType[%s].seats invalid" % t)
        if int(seats["0"]) + int(seats["1"]) != int(st["menus"]):
            raise ValidationError("byType[%s] seats sum != menus" % t)
        bands = st.get("turnBands")
        if not isinstance(bands, dict) or set(bands.keys()) != {"turn_le_8", "turn_9_14", "turn_ge_15"} \
                or any(not _is_int(bands[k]) or int(bands[k]) < 0 for k in bands):
            raise ValidationError("byType[%s].turnBands invalid" % t)
        if sum(int(bands[k]) for k in bands) != int(st["menus"]):
            raise ValidationError("byType[%s] turnBands sum != menus" % t)
        if t == "STANDARD_ACTION":
            for key in ("policyArgmaxIdHistogram", "deployedIdHistogram"):
                h = st.get(key)
                if not isinstance(h, dict) or any(not _is_int(v) or int(v) < 0 for v in h.values()):
                    raise ValidationError("STANDARD_ACTION %s invalid" % key)
                if sum(int(v) for v in h.values()) != int(st["countGe2Menus"]):
                    raise ValidationError("STANDARD_ACTION %s sum != countGe2" % key)
        for key in sums:
            sums[key] += int(st[key])
    if int(counters["totalMenus"]) != sums["menus"]:
        raise ValidationError("totalMenus != sum(byType menus)")
    if int(counters["countGe2Menus"]) != sums["countGe2Menus"]:
        raise ValidationError("countGe2Menus != sum(byType countGe2)")
    if int(counters["rankedMenus"]) != sums["rankedMenus"] or int(counters["unrankedMenus"]) != sums["unrankedMenus"]:
        raise ValidationError("top-level ranked/unranked mismatch")
    if int(counters["noFiniteMenus"]) != sums["noFiniteMenus"] or int(counters["singleFiniteMenus"]) != sums["singleFiniteMenus"]:
        raise ValidationError("top-level finite subset mismatch")
    exp_direct = sum(int(by_type[t]["countGe2Menus"]) for t in DIRECT_PATH_TYPES)
    exp_published = sum(int(by_type[t]["rankedMenus"]) for t in SEARCH_PATH_TYPES)
    if int(counters["directPathMenus"]) != exp_direct or int(counters["searchPublishedMenus"]) != exp_published:
        raise ValidationError("directPathMenus/searchPublishedMenus mismatch")
    if check_liveness:
        if int(doc["games"]) != 200 or int(doc["seed"]) != 45100 or int(doc["threads"]) != 14:
            raise ValidationError("profile liveness games/seed/threads mismatch")
        if int(counters["totalMenus"]) < 20000 or int(counters["countGe2Menus"]) < 10000:
            raise ValidationError("profile liveness menu floors failed")
        if int(counters["directPathMenus"]) <= 0 or int(counters["searchPublishedMenus"]) <= 0:
            raise ValidationError("profile liveness direct/published floors failed")
        for t in PROFILE_TYPES:
            st = by_type[t]
            if t == "SELL_CARDS":
                if int(st["menus"]) != 0:
                    raise ValidationError("SELL_CARDS exercised under sell=false")
                continue
            if int(st["menus"]) < 100:
                raise ValidationError("exercised type %s menus < 100" % t)
            if int(st["seats"]["0"]) <= 0 or int(st["seats"]["1"]) <= 0:
                raise ValidationError("exercised type %s lacks a seat" % t)
    return doc


def verify_names(names):
    if not isinstance(names, list) or len(names) != OBS_SIZE:
        raise ValidationError("names must be 1282 list")
    for idx, want in REQUIRED_NAMES.items():
        if idx >= len(names) or names[idx] != want:
            raise ValidationError("names[%d]=%r != %r" % (idx, names[idx] if idx < len(names) else None, want))
    return True


def verify_scales(scales):
    if not isinstance(scales, (list, np.ndarray)) or len(scales) != OBS_SIZE:
        raise ValidationError("scales must be 1282 list")
    for idx, want in SCALES.items():
        if abs(float(scales[idx]) - float(want)) > 1e-6:
            raise ValidationError("scales[%d]=%r != %r" % (idx, scales[idx], want))
    return True


def load_value_model(model_dir):
    if not os.path.isdir(model_dir):
        raise ValidationError("model dir missing: %s" % model_dir)
    with open(os.path.join(model_dir, "model.json"), encoding="utf-8") as handle:
        meta = json.load(handle)
    kind = meta.get("kind")
    if kind not in ("value_mlp", "value_mlp_residual") or int(meta.get("obsSize", -1)) != OBS_SIZE \
            or list(meta.get("hidden", [])) != VALUE_HIDDEN \
            or abs(float(meta.get("clip", -1)) - VALUE_CLIP) > 1e-9 \
            or int(meta.get("weightsCount", -1)) != VALUE_WEIGHTS_COUNT \
            or meta.get("observationHash") != OBSERVATION_HASH:
        raise ValidationError("value model metadata mismatch in %s" % model_dir)
    if kind == "value_mlp" and "residual" in meta:
        raise ValidationError("legacy value_mlp must not carry residual metadata in %s" % model_dir)
    if kind == "value_mlp_residual":
        r = meta.get("residual")
        if not isinstance(r, dict) or set(r.keys()) != {"ownColumn", "oppColumn", "marginScale"} \
                or r.get("ownColumn") != 727 or r.get("oppColumn") != 728 \
                or not isinstance(r.get("marginScale"), (int, float)) or isinstance(r.get("marginScale"), bool) \
                or not np.isfinite(float(r["marginScale"])) or abs(float(r["marginScale"]) - 20.0) > 1e-12:
            raise ValidationError("residual metadata mismatch in %s" % model_dir)
    weights_path = os.path.join(model_dir, "weights.bin")
    if not os.path.exists(weights_path):
        raise ValidationError("weights.bin missing in %s" % model_dir)
    with open(weights_path, "rb") as handle:
        raw = handle.read()
    sha = hashlib.sha256(raw).hexdigest()
    if sha != meta.get("weightsSha256"):
        raise ValidationError("weightsSha256 mismatch in %s" % model_dir)
    name = os.path.basename(model_dir.rstrip("/\\"))
    if name in EXPECTED_WEIGHTS_SHA and sha != EXPECTED_WEIGHTS_SHA[name]:
        raise ValidationError("weightsSha256 %s != expected for %s" % (sha, name))
    flat = np.frombuffer(raw, dtype="<f4")
    layout = [("mean", (OBS_SIZE,)), ("std", (OBS_SIZE,)), ("w1", (512, OBS_SIZE)), ("b1", (512,)),
              ("w2", (256, 512)), ("b2", (256,)), ("w3", (256,)), ("b3", (1,))]
    if flat.size != VALUE_WEIGHTS_COUNT:
        raise ValidationError("weights.bin size mismatch")
    params = {}
    pos = 0
    for key, shape in layout:
        n = int(np.prod(shape))
        params[key] = flat[pos:pos + n].reshape(shape).astype(np.float32)
        pos += n
    if not np.isfinite(params["mean"]).all() or not np.isfinite(params["std"]).all() or np.any(params["std"] == 0):
        raise ValidationError("invalid mean/std in %s" % model_dir)
    if kind == "value_mlp_residual":
        for col in (727, 728):
            if params["mean"][col] != 0.0 or params["std"][col] != 1.0:
                raise ValidationError("residual model requires mean=0/std=1 on score column %d" % col)
            if np.any(params["w1"][:, col] != 0.0):
                raise ValidationError("residual model has nonzero first-layer weights on score column %d" % col)
    params["kind"] = kind
    if kind == "value_mlp_residual":
        params["residual"] = dict(meta["residual"])
    meta = dict(meta)
    meta["tree_sha256"] = tree_hash(model_dir)
    meta["dir"] = model_dir
    return meta, params


def forward_value_raw(params, clip, obs):
    obs = np.asarray(obs, dtype=np.float32)
    single = obs.ndim == 1
    if single:
        obs = obs[None, :]
    z = np.clip((obs - params["mean"][None, :]) / params["std"][None, :], -float(clip), float(clip))
    h1 = np.maximum(z @ params["w1"].T + params["b1"][None, :], 0.0)
    h2 = np.maximum(h1 @ params["w2"].T + params["b2"][None, :], 0.0)
    out = h2 @ params["w3"] + params["b3"][0]
    return out.astype(np.float64) if not single else np.asarray(out, dtype=np.float64)[0]


def forward_value(params, clip, obs):
    """Raw forward; refuses a residual model without validated metadata (no silent raw scoring)."""
    if params.get("kind") == "value_mlp_residual":
        raise ValidationError("residual model unsupported without metadata; refusing raw scoring")
    return forward_value_raw(params, clip, obs)


def forward_value_absolute(meta, params, clip, obs):
    """Absolute value output (margin/20 units): raw network output + exact score difference for residual models."""
    import residual_common as rc
    if not isinstance(meta, dict) or meta.get("kind") not in (rc.LEGACY_KIND, rc.KIND):
        raise ValidationError("forward_value_absolute requires validated model metadata kind")
    try:
        rc.validate_residual_metadata(meta, require_kind=False)
        if meta.get("kind") == rc.KIND:
            rc.validate_residual_params(meta, params)
    except rc.ValidationError as error:
        raise ValidationError(str(error))
    raw = forward_value_raw(params, clip, obs)
    if meta.get("kind") == rc.KIND:
        r = meta["residual"]
        obs_arr = np.asarray(obs, dtype=np.float64)
        if obs_arr.shape[-1] != OBS_SIZE:
            raise ValidationError("observation width mismatch for residual model")
        own = obs_arr[..., int(r["ownColumn"])]
        opp = obs_arr[..., int(r["oppColumn"])]
        raw = np.asarray(raw, dtype=np.float64) + (own - opp) / float(r["marginScale"])
    return np.asarray(raw, dtype=np.float64) if not np.isscalar(raw) else float(raw)
