"""Round 29 torch-free shared contracts for corrected blue STOP labels, paired outcome diagnostics and reports."""
import hashlib
import json
import math
import os

import numpy as np

TYPE = "PERFORM_BLUE_ACTION"
STOP_ID = 65535
OBS_SIZE = 1282
CAND_FEATURES = 269
BLUE_MODEL_HASH = "29c87e7dca43c8b6"
BLUE_SCHEMA_HASH = "ec2a788c8c3ea27a"
BLUE_WEIGHTS_COUNT = 432901
BLUE_WEIGHTS_SHA256 = "a6b32e09a718c8be9b03ab78daf3e782684bdb6ab5653626d3ac8d574ee05ab5"
BLUE_HIDDEN = [256, 128]
BLUE_CLIP = 5.0
PREFIX = "c:/ares/tmp/coplan29/"
PARENT_PREV = "C:/ares/runs/zero_cycle8/policy"

EXPECTED_FLAG_KEYS = frozenset({
    "ares.agent.search", "ares.agent.search.symmetric", "ares.agent.search.pairs",
    "ares.agent.search.phasePlayout", "ares.agent.search.playout", "ares.agent.search.junkGate",
    "ares.agent.search.junkMargin", "ares.agent.search.determinize", "ares.agent.search.determinizeSamples",
    "ares.agent.search.types", "ares.obs.layout", "ares.agent.sell",
    "ares.agent.models", "ares.agent.valueModel", "ares.agent.valueModel.phase",
    "ares.agent.valueModel.mulligan",
})
GENERATOR_KEY_MARKERS = (
    "explore", "buildalways", "prefer", "phaseprofile", "planrandom", "plannudges", "generation.",
    "opponent", "noswap", "pressblueactions", "policychoice", "fulltypes", "stopmargin", "mustbuild",
)

PREVALENCE_COUNTERS = (
    "menus", "count1Menus", "countGe2Menus", "countGe2StopPresentMenus", "malformedStopMenus",
    "policyStopGe2Menus", "parentStopArgmaxGe2Menus", "deployedStopGe2Menus", "policyArgmaxMismatch",
    "invalidChoiceErrors", "missingAfterChoiceErrors",
)
LABEL_COUNTERS = (
    "count1StopOnlyMenus", "countGe2Menus", "eligibleMenus", "rowsWritten", "unscoredActMenus",
    "malformedStopMenus", "policyStopMenus", "deployedStopMenus", "freeBlueActionRows", "stopLabels",
    "actLabels", "missingScores", "invalidRows", "policyArgmaxMismatch", "deployedLabelMismatch",
)
OUTCOME_COUNTERS = (
    "positionsRequested", "rowsWritten", "captureAttemptsFailed", "positionsWithoutCapture",
    "malformedStopMenus", "unscoredActMenus", "policyStopMenus", "missingAfterChoiceErrors",
    "invalidChoiceErrors", "forceUseFailures", "forceMenuMismatchErrors", "policyArgmaxMismatch",
    "deployedLabelMismatch", "invalidRows", "freeBlueActionRows",
)
LABEL_ROW_FIELDS = (
    "positionKey", "gameKey", "type", "turn", "seat", "count", "menuIds", "menuFeatures", "observation",
    "stopIndex", "rawStopScore", "matchedStopScore", "bestActIndex", "bestActId", "bestActScore",
    "gapRaw", "gap", "labelStop", "policyIndex", "policyId", "deployedIndex", "deployedId",
    "deployedIsStop", "freeBlueActionEmpty",
)
OUTCOME_ROW_FIELDS = LABEL_ROW_FIELDS + ("stopWorlds", "actWorlds", "worldSeeds")
REPLAY_ROW_FIELDS = (
    "positionKey", "type", "turn", "seat", "count", "menuIds", "menuFeatures", "observation",
    "stopIndex", "bestActIndex", "bestActId", "rawStopScore", "matchedStopScore", "bestActScore",
    "gapRaw", "gap", "labelStop", "policyIndex", "policyId", "deployedIndex", "deployedId",
)
REPLAY_COUNTERS = (
    "positionsRequested", "rowsWritten", "noCaptureRetries", "rejectedDeployedStopPositions",
    "rejectedDeployedStopEvents", "missingAfterChoiceErrors", "invalidChoiceErrors",
    "policyArgmaxMismatch", "invalidRows", "unscoredActMenus",
)


class ValidationError(Exception):
    pass


def _is_int(v):
    return isinstance(v, (int, np.integer)) and not isinstance(v, bool)


def _is_num(v):
    return isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, bool) and math.isfinite(float(v))


def check_coplan29_path(path, script="blue_stop"):
    if not isinstance(path, str) or not os.path.isabs(path):
        raise SystemExit("%s: path must be an absolute C: path under %s, got %r" % (script, PREFIX, path))
    raw = path.replace("\\", "/")
    if any(part == ".." for part in raw.split("/")):
        raise SystemExit("%s: path escapes via '..': %r" % (script, path))
    norm = os.path.normpath(path).replace("\\", "/")
    if not norm.lower().startswith(PREFIX):
        raise SystemExit("%s: path must be canonical under %s, got %s" % (script, PREFIX, norm))
    return norm


def check_c_path(path, script="blue_stop"):
    if not isinstance(path, str) or not os.path.isabs(path):
        raise SystemExit("%s: path must be an absolute C: path, got %r" % (script, path))
    raw = path.replace("\\", "/")
    if any(part == ".." for part in raw.split("/")):
        raise SystemExit("%s: path escapes via '..': %r" % (script, path))
    norm = os.path.normpath(path).replace("\\", "/")
    if not norm.lower().startswith("c:/"):
        raise SystemExit("%s: path must be canonical C:, got %s" % (script, norm))
    return norm


def output_paths(out_path, script="blue_stop"):
    norm = check_coplan29_path(out_path, script)
    return norm, norm + ".log", norm + ".log.meta.json"


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_bundle_flags(bundle, script="blue_stop"):
    path = os.path.join(bundle, "RUN.json")
    if not os.path.exists(path):
        raise SystemExit("%s: bundle RUN.json not found: %s" % (script, path))
    with open(path, encoding="utf-8-sig") as handle:
        blob = json.load(handle)
    flags = blob.get("flags")
    if not isinstance(flags, dict):
        raise SystemExit("%s: bundle RUN.json has no flags object" % script)
    keys = set(flags.keys())
    if keys != EXPECTED_FLAG_KEYS:
        raise SystemExit("%s: bundle flags must be exact 16-key set (missing=%s extra=%s)"
                         % (script, sorted(EXPECTED_FLAG_KEYS - keys), sorted(keys - EXPECTED_FLAG_KEYS)))
    for key in keys:
        if any(marker in key.lower() for marker in GENERATOR_KEY_MARKERS):
            raise SystemExit("%s: bundle carries generator-only key: %s" % (script, key))
        if not isinstance(flags[key], str) or not flags[key].strip():
            raise SystemExit("%s: bundle flag %s non-string/empty" % (script, key))
    if flags["ares.agent.search"] != "oneply":
        raise SystemExit("%s: bundle must have search=oneply" % script)
    types = flags["ares.agent.search.types"].split(",")
    for needed in (TYPE, "STANDARD_ACTION"):
        if needed not in types:
            raise SystemExit("%s: bundle search.types lacks %s" % (script, needed))
    return dict(flags)


def build_java_command(flags, script, mode, out_path, extra_args, cp):
    if set(flags.keys()) != EXPECTED_FLAG_KEYS:
        raise ValueError("flags must be exact 16-key set")
    for key in flags:
        if any(marker in key.lower() for marker in GENERATOR_KEY_MARKERS):
            raise ValueError("generator-only flag %s" % key)
    cmd = ["java", "-Xmx12g"]
    for key in sorted(flags):
        cmd.append("-D%s=%s" % (key, flags[key]))
    cmd.extend(["-cp", cp, "com.terraforming.ares.selfplay.SelfPlayMain", "--mode", mode, "--out", out_path])
    cmd.extend([str(x) for x in extra_args])
    return cmd


def parse_marker(line, marker, expected_fields, script):
    prefix = marker + " "
    if not line.startswith(prefix):
        raise SystemExit("%s: bad marker line" % script)
    import re
    parsed = {}
    for token, value in re.findall(r"(\w+)=([A-Za-z0-9_.+-]+)", line[len(prefix):]):
        if token in parsed:
            raise SystemExit("%s: duplicate %s field %s" % (script, marker, token))
        parsed[token] = value
    if set(parsed.keys()) != set(expected_fields):
        raise SystemExit("%s: %s fields mismatch: got %s expected %s"
                         % (script, marker, sorted(parsed.keys()), sorted(expected_fields)))
    return parsed


def validate_log_config(lines, flags, mode, script, model_dir=None):
    configs = {}
    for line in lines:
        if line.startswith("[CONFIG] ") and "=" in line and not line.startswith("[CONFIG] args="):
            key, value = line[len("[CONFIG] "):].split("=", 1)
            if key.startswith("ares."):
                configs[key] = value
                if key not in EXPECTED_FLAG_KEYS and key != "ares.haltOnOutOfMemory":
                    raise SystemExit("%s: unexpected/generator config line %s" % (script, key))
    for key, value in flags.items():
        if configs.get(key) != value:
            raise SystemExit("%s: missing/mismatched config %s" % (script, key))
    extra = sorted(set(configs) - set(EXPECTED_FLAG_KEYS) - {"ares.haltOnOutOfMemory"})
    if extra:
        raise SystemExit("%s: unexpected config keys %s" % (script, extra))
    if not any("[SEARCH] one-ply on" in line for line in lines):
        raise SystemExit("%s: missing [SEARCH] one-ply on" % script)
    wanted_model_dir = model_dir or flags["ares.agent.models"]
    if not any(("[POLICY] models=14" in line and ("from " + wanted_model_dir) in line) for line in lines):
        raise SystemExit("%s: missing [POLICY] models=14 from %s" % (script, wanted_model_dir))
    if not any("[CONFIG] args=" in line and ("--mode " + mode) in line for line in lines):
        raise SystemExit("%s: missing args --mode %s" % (script, mode))
    return configs


def validate_tail(lines, marker, expected_fields, mode, script, numeric_fields):
    markers = [line for line in lines if line.startswith(marker + " ")]
    if len(markers) != 1:
        raise SystemExit("%s: expected exactly one %s line, got %d" % (script, marker, len(markers)))
    parsed = parse_marker(markers[0], marker, expected_fields, script)
    if parsed["mode"] != mode:
        raise SystemExit("%s: log mode %r != %r" % (script, parsed["mode"], mode))
    out = {}
    for field in expected_fields:
        if field == "mode":
            out[field] = parsed[field]
        elif field in numeric_fields:
            try:
                out[field] = int(parsed[field])
            except ValueError:
                raise SystemExit("%s: %s non-integer field %s" % (script, marker, field))
        else:
            out[field] = parsed[field]
    return out


def split_key(game_key):
    if not _is_int(game_key) or int(game_key) <= 0:
        raise ValidationError("game_key must be a positive integer")
    u = int(game_key) & 0xFFFFFFFFFFFFFFFF
    return ((u * 2654435761) & 0xFFFFFFFFFFFFFFFF) % 1000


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


def validate_prevalence(doc):
    if not isinstance(doc, dict):
        raise ValidationError("prevalence doc must be object")
    for key in ("type", "schema", "games", "seed", "threads", "counters", "byType"):
        if key not in doc:
            raise ValidationError("prevalence lacks %s" % key)
    if doc["type"] != "bluestopprevalence" or doc["schema"] != "bluestopprevalence_v1":
        raise ValidationError("prevalence type/schema mismatch")
    for key in ("games", "threads"):
        if not _is_int(doc[key]) or int(doc[key]) <= 0:
            raise ValidationError("%s must be positive int" % key)
    if not _is_int(doc["seed"]) or int(doc["seed"]) <= 0:
        raise ValidationError("seed must be positive int")
    counters = doc["counters"]
    if not isinstance(counters, dict) or set(counters.keys()) != set(PREVALENCE_COUNTERS):
        raise ValidationError("prevalence counters keys mismatch")
    for key in PREVALENCE_COUNTERS:
        if not _is_int(counters[key]) or int(counters[key]) < 0:
            raise ValidationError("prevalence counter %s invalid" % key)
    c = {k: int(counters[k]) for k in PREVALENCE_COUNTERS}
    if c["parentStopArgmaxGe2Menus"] != c["policyStopGe2Menus"]:
        raise ValidationError("parentStopArgmaxGe2Menus != policyStopGe2Menus")
    if c["menus"] != c["count1Menus"] + c["countGe2Menus"]:
        raise ValidationError("menus != count1Menus + countGe2Menus")
    if c["countGe2Menus"] != c["countGe2StopPresentMenus"] + c["malformedStopMenus"]:
        raise ValidationError("countGe2Menus identity violated")
    for key in ("malformedStopMenus", "policyArgmaxMismatch", "invalidChoiceErrors", "missingAfterChoiceErrors"):
        if c[key] != 0:
            raise ValidationError("prevalence counter %s must be 0 on valid doc" % key)
    if c["policyStopGe2Menus"] + c["deployedStopGe2Menus"] > c["countGe2Menus"]:
        raise ValidationError("stop counter exceeds countGe2Menus")
    by_type = doc["byType"]
    if not isinstance(by_type, dict) or set(by_type.keys()) != {TYPE}:
        raise ValidationError("byType must carry exactly PERFORM_BLUE_ACTION")
    if by_type[TYPE] != counters:
        raise ValidationError("byType.PERFORM_BLUE_ACTION != counters")
    return doc


def _validate_common_stop_row(row, idx, fields, obs_size, cand_width, stop_id, require_worlds=None):
    if not isinstance(row, dict):
        raise ValidationError("row %d not object" % idx)
    for key in fields:
        if key not in row:
            raise ValidationError("row %d lacks %s" % (idx, key))
    if row["type"] != TYPE:
        raise ValidationError("row %d type mismatch" % idx)
    pos = row["positionKey"]
    if not _is_int(pos) or int(pos) <= 0:
        raise ValidationError("row %d invalid positionKey" % idx)
    gk = row["gameKey"]
    if not _is_int(gk) or int(gk) <= 0:
        raise ValidationError("row %d invalid gameKey" % idx)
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
    if ids.count(stop_id) != 1:
        raise ValidationError("row %d menuIds must contain STOP once" % idx)
    stop_idx = row["stopIndex"]
    if not _is_int(stop_idx) or not (0 <= int(stop_idx) < count) or ids[int(stop_idx)] != stop_id:
        raise ValidationError("row %d stopIndex invalid" % idx)
    best_idx = row["bestActIndex"]
    if not _is_int(best_idx) or not (0 <= int(best_idx) < count) or ids[int(best_idx)] == stop_id:
        raise ValidationError("row %d bestActIndex invalid" % idx)
    if not _is_int(row["bestActId"]) or int(row["bestActId"]) != ids[int(best_idx)]:
        raise ValidationError("row %d bestActId mismatch" % idx)
    feats = row["menuFeatures"]
    if not isinstance(feats, list) or len(feats) != count:
        raise ValidationError("row %d menuFeatures count mismatch" % idx)
    for j, feat in enumerate(feats):
        if not isinstance(feat, list) or len(feat) != cand_width or not all(_is_num(x) for x in feat):
            raise ValidationError("row %d menuFeatures[%d] invalid" % (idx, j))
    obs = row["observation"]
    if not isinstance(obs, list) or len(obs) != obs_size or not all(_is_num(x) for x in obs):
        raise ValidationError("row %d observation invalid" % idx)
    for key in ("rawStopScore", "matchedStopScore", "bestActScore", "gapRaw", "gap"):
        if not _is_num(row[key]):
            raise ValidationError("row %d %s invalid" % (idx, key))
    raw = float(row["rawStopScore"])
    matched = float(row["matchedStopScore"])
    act = float(row["bestActScore"])
    if raw != matched:
        raise ValidationError("row %d C.2 rawStopScore != matchedStopScore" % idx)
    gap_raw = float(row["gapRaw"])
    gap = float(row["gap"])
    if gap_raw != gap:
        raise ValidationError("row %d C.2 gapRaw != gap" % idx)
    if abs(gap - (act - matched)) > 1e-9:
        raise ValidationError("row %d gap arithmetic mismatch" % idx)
    if abs(gap_raw - (act - raw)) > 1e-9:
        raise ValidationError("row %d gapRaw arithmetic mismatch" % idx)
    if not isinstance(row["labelStop"], bool) or row["labelStop"] != (gap < 0.0):
        raise ValidationError("row %d labelStop mismatch" % idx)
    for key in ("policyIndex", "deployedIndex"):
        if not _is_int(row[key]) or not (0 <= int(row[key]) < count):
            raise ValidationError("row %d %s out of range" % (idx, key))
    if not _is_int(row["policyId"]) or int(row["policyId"]) != ids[int(row["policyIndex"])]:
        raise ValidationError("row %d policyId mismatch" % idx)
    if not _is_int(row["deployedId"]) or int(row["deployedId"]) != ids[int(row["deployedIndex"])]:
        raise ValidationError("row %d deployedId mismatch" % idx)
    if not isinstance(row["deployedIsStop"], bool) or row["deployedIsStop"] != (int(row["deployedId"]) == stop_id):
        raise ValidationError("row %d deployedIsStop mismatch" % idx)
    if row["freeBlueActionEmpty"] is not True:
        raise ValidationError("row %d freeBlueActionEmpty must be true (vacuous non-free path)" % idx)
    if require_worlds is not None:
        k = int(require_worlds)
        for key in ("stopWorlds", "actWorlds"):
            arr = row[key]
            if not isinstance(arr, list) or len(arr) != k or not all(_is_num(x) for x in arr):
                raise ValidationError("row %d %s invalid length %d" % (idx, key, k))
        seeds = row["worldSeeds"]
        if not isinstance(seeds, list) or len(seeds) != k or not all(_is_int(x) for x in seeds):
            raise ValidationError("row %d worldSeeds invalid length %d" % (idx, k))
    return ids


def validate_blue_labels(doc):
    if not isinstance(doc, dict):
        raise ValidationError("blue label doc must be object")
    for key in ("type", "schema", "games", "seed", "threads", "counters", "rows"):
        if key not in doc:
            raise ValidationError("blue label doc lacks %s" % key)
    if doc["type"] != "bluestop" or doc["schema"] != "bluestop_v1":
        raise ValidationError("blue label type/schema mismatch")
    for key in ("games", "threads"):
        if not _is_int(doc[key]) or int(doc[key]) <= 0:
            raise ValidationError("%s must be positive int" % key)
    if not _is_int(doc["seed"]) or int(doc["seed"]) <= 0:
        raise ValidationError("seed must be positive int")
    counters = doc["counters"]
    if not isinstance(counters, dict) or set(counters.keys()) != set(LABEL_COUNTERS):
        raise ValidationError("label counters keys mismatch")
    for key in LABEL_COUNTERS:
        if not _is_int(counters[key]) or int(counters[key]) < 0:
            raise ValidationError("label counter %s invalid" % key)
    c = {k: int(counters[k]) for k in LABEL_COUNTERS}
    for key in ("malformedStopMenus", "missingScores", "invalidRows", "policyArgmaxMismatch",
                "deployedLabelMismatch", "freeBlueActionRows"):
        if c[key] != 0:
            raise ValidationError("label counter %s must be 0 on valid labels" % key)
    if c["policyStopMenus"] != 0:
        raise ValidationError("label policyStopMenus must be 0 (parent premise)")
    if c["eligibleMenus"] != c["rowsWritten"] + c["unscoredActMenus"]:
        raise ValidationError("label eligibleMenus identity violated")
    if c["rowsWritten"] != c["stopLabels"] + c["actLabels"]:
        raise ValidationError("label rowsWritten != stopLabels + actLabels")
    if c["stopLabels"] != c["deployedStopMenus"]:
        raise ValidationError("label stopLabels != deployedStopMenus")
    if c["countGe2Menus"] != c["eligibleMenus"]:
        raise ValidationError("label countGe2Menus != eligibleMenus")
    rows = doc["rows"]
    if not isinstance(rows, list) or len(rows) != c["rowsWritten"]:
        raise ValidationError("label rows length != rowsWritten")
    seen_pos = set()
    stop_count = 0
    deployed_stop = 0
    for idx, row in enumerate(rows):
        _validate_common_stop_row(row, idx, LABEL_ROW_FIELDS, OBS_SIZE, CAND_FEATURES, STOP_ID)
        pos = int(row["positionKey"])
        if pos in seen_pos:
            raise ValidationError("row %d duplicate positionKey" % idx)
        seen_pos.add(pos)
        if int(row["policyId"]) == STOP_ID:
            raise ValidationError("row %d policyId STOP despite policyStopMenus=0" % idx)
        if bool(row["deployedIsStop"]) != bool(row["labelStop"]):
            raise ValidationError("row %d deployedIsStop != labelStop" % idx)
        if row["labelStop"]:
            stop_count += 1
        if row["deployedIsStop"]:
            deployed_stop += 1
    if stop_count != c["stopLabels"] or len(rows) - stop_count != c["actLabels"]:
        raise ValidationError("label counts do not match rows")
    if deployed_stop != c["deployedStopMenus"]:
        raise ValidationError("deployedStopMenus does not match rows")
    return doc


def validate_outcome(doc, positions=None, worlds=None, seed0=None):
    if not isinstance(doc, dict):
        raise ValidationError("outcome doc must be object")
    for key in ("type", "schema", "positions", "worlds", "seed0", "minTurn", "maxTurn", "threads",
                "counters", "rows"):
        if key not in doc:
            raise ValidationError("outcome doc lacks %s" % key)
    if doc["type"] != "bluestopoutcome" or doc["schema"] != "bluestopoutcome_v1":
        raise ValidationError("outcome type/schema mismatch")
    for key in ("positions", "worlds", "threads"):
        if not _is_int(doc[key]) or int(doc[key]) <= 0:
            raise ValidationError("%s must be positive int" % key)
    if not _is_int(doc["seed0"]) or int(doc["seed0"]) <= 0:
        raise ValidationError("seed0 must be positive int")
    for key in ("minTurn", "maxTurn"):
        if not _is_int(doc[key]) or int(doc[key]) < 0:
            raise ValidationError("%s invalid" % key)
    if int(doc["maxTurn"]) > 0 and int(doc["maxTurn"]) < int(doc["minTurn"]):
        raise ValidationError("maxTurn < minTurn")
    if positions is not None and int(doc["positions"]) != int(positions):
        raise ValidationError("positions mismatch")
    if worlds is not None and int(doc["worlds"]) != int(worlds):
        raise ValidationError("worlds mismatch")
    if seed0 is not None and int(doc["seed0"]) != int(seed0):
        raise ValidationError("seed0 mismatch")
    counters = doc["counters"]
    if not isinstance(counters, dict) or set(counters.keys()) != set(OUTCOME_COUNTERS):
        raise ValidationError("outcome counters keys mismatch")
    for key in OUTCOME_COUNTERS:
        if not _is_int(counters[key]) or int(counters[key]) < 0:
            raise ValidationError("outcome counter %s invalid" % key)
    c = {k: int(counters[k]) for k in OUTCOME_COUNTERS}
    if c["positionsRequested"] != int(doc["positions"]):
        raise ValidationError("positionsRequested != positions")
    if c["rowsWritten"] != int(doc["positions"]):
        raise ValidationError("rowsWritten != positions")
    for key in ("positionsWithoutCapture", "malformedStopMenus", "policyStopMenus", "missingAfterChoiceErrors",
                "invalidChoiceErrors", "forceUseFailures", "forceMenuMismatchErrors", "policyArgmaxMismatch",
                "deployedLabelMismatch", "invalidRows", "freeBlueActionRows"):
        if c[key] != 0:
            raise ValidationError("outcome counter %s must be 0" % key)
    rows = doc["rows"]
    if not isinstance(rows, list) or len(rows) != int(doc["positions"]):
        raise ValidationError("outcome rows length != positions")
    expected_keys = set(range(int(doc["seed0"]) + 1, int(doc["seed0"]) + 1 + int(doc["positions"])))
    seen = set()
    n_stop = 0
    n_deployed_stop = 0
    k = int(doc["worlds"])
    for idx, row in enumerate(rows):
        _validate_common_stop_row(row, idx, OUTCOME_ROW_FIELDS, OBS_SIZE, CAND_FEATURES, STOP_ID,
                                  require_worlds=k)
        pos = int(row["positionKey"])
        if pos in seen:
            raise ValidationError("outcome duplicate positionKey")
        seen.add(pos)
        if int(row["policyId"]) == STOP_ID:
            raise ValidationError("outcome policyId STOP despite policyStopMenus=0")
        if bool(row["deployedIsStop"]) != bool(row["labelStop"]):
            raise ValidationError("outcome deployedIsStop != labelStop")
        if row["labelStop"]:
            n_stop += 1
        if row["deployedIsStop"]:
            n_deployed_stop += 1
    if seen != expected_keys:
        raise ValidationError("outcome positionKey set mismatch")
    if n_stop != n_deployed_stop:
        raise ValidationError("outcome n_stop != n_deployed_stop")
    return doc


def validate_corrected_replay_doc(doc, positions=240, threads=14, seed0=4110000, min_turn=1, max_turn=20):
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
    if not isinstance(counters, dict) or set(counters.keys()) != set(REPLAY_COUNTERS):
        raise ValidationError("replay counters keys mismatch (corrected schema)")
    for key in REPLAY_COUNTERS:
        if not _is_int(counters[key]) or int(counters[key]) < 0:
            raise ValidationError("replay counter %s invalid" % key)
    c = {k: int(counters[k]) for k in REPLAY_COUNTERS}
    if c["positionsRequested"] != int(positions) or c["rowsWritten"] != int(positions):
        raise ValidationError("replay positionsRequested/rowsWritten mismatch")
    for key in ("missingAfterChoiceErrors", "invalidChoiceErrors", "policyArgmaxMismatch", "invalidRows",
                "unscoredActMenus"):
        if c[key] != 0:
            raise ValidationError("replay integrity counter %s must be 0" % key)
    rows = doc.get("rows")
    if not isinstance(rows, list) or len(rows) != int(positions):
        raise ValidationError("replay rows length != positions")
    expected_keys = set(range(int(seed0) + 1, int(seed0) + 1 + int(positions)))
    seen = set()
    for idx, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValidationError("replay row %d not object" % idx)
        for key in REPLAY_ROW_FIELDS:
            if key not in row:
                raise ValidationError("replay row %d lacks %s" % (idx, key))
        if row["type"] != "STANDARD_ACTION":
            raise ValidationError("replay row %d type mismatch" % idx)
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
        if not isinstance(obs, list) or len(obs) != OBS_SIZE or not all(_is_num(x) for x in obs):
            raise ValidationError("replay row %d observation invalid" % idx)
        for key in ("rawStopScore", "matchedStopScore", "bestActScore", "gapRaw", "gap"):
            if not _is_num(row[key]):
                raise ValidationError("replay row %d %s non-finite/invalid" % (idx, key))
        raw = float(row["rawStopScore"])
        matched = float(row["matchedStopScore"])
        act = float(row["bestActScore"])
        if raw != matched:
            raise ValidationError("replay row %d rawStopScore != matchedStopScore" % idx)
        gap_raw = float(row["gapRaw"])
        gap = float(row["gap"])
        if gap_raw != gap:
            raise ValidationError("replay row %d gapRaw != gap" % idx)
        if abs(gap - (act - matched)) > 1e-9 or abs(gap_raw - (act - raw)) > 1e-9:
            raise ValidationError("replay row %d gap arithmetic mismatch" % idx)
        if not isinstance(row["labelStop"], bool) or row["labelStop"] != (gap < 0.0):
            raise ValidationError("replay row %d labelStop mismatch" % idx)
        for key in ("policyIndex", "deployedIndex"):
            if not _is_int(row[key]) or not (0 <= int(row[key]) < count):
                raise ValidationError("replay row %d %s out of range" % (idx, key))
        if not _is_int(row["policyId"]) or int(row["policyId"]) != ids[int(row["policyIndex"])] \
                or int(row["policyId"]) == 0:
            raise ValidationError("replay row %d policyId invalid/STOP" % idx)
        if int(row["deployedIndex"]) != int(best_idx) or not _is_int(row["deployedId"]) \
                or int(row["deployedId"]) != ids[int(row["deployedIndex"])] or int(row["deployedId"]) == 0:
            raise ValidationError("replay row %d deployedIndex/deployedId invalid for a written row" % idx)
    if seen != expected_keys:
        raise ValidationError("replay positionKey set mismatch")
    return doc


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
