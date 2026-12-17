"""Round 30 torch-free contracts for STOP-stratified paired-world blue outcome diagnostics."""
import hashlib
import json
import math
import os

import numpy as np

TYPE = "PERFORM_BLUE_ACTION"
STOP_ID = 65535
OBS_SIZE = 1282
CAND_FEATURES = 269
PI_NUM = 7594
PI_DEN = 31720
PI_TARGET = PI_NUM / float(PI_DEN)
SAMPLE_STOP_FRACTION = 0.75
SAMPLE_ACT_FRACTION = 0.25
W_STOP = PI_TARGET / SAMPLE_STOP_FRACTION
W_ACT = (1.0 - PI_TARGET) / SAMPLE_ACT_FRACTION
PREFIX = "c:/ares/tmp/coplan30/"
ESTIMAND = ("E[delta | labelStop=stratum, replay-safe across all K determinized worlds, "
            "captured under one-row-per-game reservoir sampling over turns 1..20]")
LOCKED_CONFIG = {
    "stopPositions": 1200, "actPositions": 400, "positions": 1600, "worlds": 16,
    "seed0": 4920000, "minTurn": 1, "maxTurn": 20, "threads": 14,
}
SMOKE_CONFIG = {
    "stopPositions": 8, "actPositions": 4, "positions": 12, "worlds": 16,
    "seed0": 4930000, "minTurn": 1, "maxTurn": 20, "threads": 14,
}
COUNTER_KEYS = (
    "positionsRequested", "rowsWritten", "stopRowsWritten", "actRowsWritten", "attemptsTotal",
    "captureAttemptsNoMatch", "captureAttemptsFreeBlueUnsafe", "captureAttemptsFailed",
    "positionsWithoutCapture", "countGe2MenusSeen", "unscoredActMenus", "outOfWindowMenusSeen",
    "count1StopOnlyMenus", "count1NonStopMalformedMenus", "count0BlueMenus", "malformedStopMenus",
    "missingScores", "invalidRows", "skippedNonMatchingMenusTarget", "matchingMenusSeen",
    "policyStopMenus", "policyArgmaxMismatch", "deployedLabelMismatch", "invalidChoiceErrors",
    "missingAfterChoiceErrors", "forceUseFailures", "forceMenuMismatchErrors", "freeBlueActionRows",
    "freeBlueCheckErrors",
)
REQUIRED_ZERO_COUNTERS = (
    "malformedStopMenus", "missingScores", "invalidRows", "policyStopMenus", "policyArgmaxMismatch",
    "deployedLabelMismatch", "invalidChoiceErrors", "missingAfterChoiceErrors", "forceUseFailures",
    "forceMenuMismatchErrors", "freeBlueActionRows", "freeBlueCheckErrors", "count0BlueMenus",
    "count1NonStopMalformedMenus",
)
DOC_KEYS = (
    "type", "schema", "stopPositions", "actPositions", "positions", "worlds", "seed0", "minTurn",
    "maxTurn", "threads", "estimand", "counters", "rejectedCaptures", "rows",
)
ROW_KEYS = (
    "positionKey", "gameKey", "stratum", "type", "turn", "seat", "count", "menuIds", "menuFeatures",
    "observation", "stopIndex", "rawStopScore", "matchedStopScore", "bestActIndex", "bestActId",
    "bestActScore", "gapRaw", "gap", "labelStop", "policyIndex", "policyId", "deployedIndex",
    "deployedId", "deployedIsStop", "freeBlueActionEmpty", "stopWorlds", "actWorlds", "worldSeeds",
)
REJECTED_KEYS = (
    "positionKey", "gameKey", "attempt", "stratum", "turn", "seat", "count", "stopIndex",
    "bestActIndex", "gap", "labelStop", "reason", "failingWorld",
)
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


class ValidationError(Exception):
    pass


def _is_int(v):
    return isinstance(v, (int, np.integer)) and not isinstance(v, bool)


def _is_num(v):
    return isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, bool) and math.isfinite(float(v))


def check_coplan30_path(path, script="blue_stop2"):
    if not isinstance(path, str) or not os.path.isabs(path):
        raise SystemExit("%s: path must be an absolute C: path under %s, got %r" % (script, PREFIX, path))
    raw = path.replace("\\", "/")
    if any(part == ".." for part in raw.split("/")):
        raise SystemExit("%s: path escapes via '..': %r" % (script, path))
    norm = os.path.normpath(path).replace("\\", "/")
    if not norm.lower().startswith(PREFIX):
        raise SystemExit("%s: path must be under %s, got %s" % (script, PREFIX, norm))
    return norm


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _reject_constant(value):
    raise ValueError("non-finite JSON constant %r" % value)


def load_json_strict(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle, parse_constant=_reject_constant)


def load_bundle_flags(bundle, script="blue_stop2"):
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
        raise SystemExit("%s: bundle flags must be exact 16-key set" % script)
    for key in keys:
        if any(marker in key.lower() for marker in GENERATOR_KEY_MARKERS):
            raise SystemExit("%s: bundle carries generator-only key: %s" % (script, key))
        if not isinstance(flags[key], str) or not flags[key].strip():
            raise SystemExit("%s: bundle flag %s non-string/empty" % (script, key))
    if flags["ares.agent.search"] != "oneply":
        raise SystemExit("%s: bundle must have search=oneply" % script)
    types = flags["ares.agent.search.types"].split(",")
    if TYPE not in types:
        raise SystemExit("%s: bundle search.types lacks %s" % (script, TYPE))
    return dict(flags)


def _validate_config(doc, expected):
    if not isinstance(doc, dict):
        raise ValidationError("outcome doc must be object")
    if set(doc.keys()) != set(DOC_KEYS):
        raise ValidationError("outcome top-level keys mismatch: %s" % sorted(doc.keys()))
    if doc["type"] != "bluestopoutcome2" or doc["schema"] != "bluestopoutcome2_v1":
        raise ValidationError("outcome type/schema mismatch")
    for key, want in expected.items():
        if key not in doc:
            raise ValidationError("outcome lacks %s" % key)
        if not _is_int(doc[key]) or int(doc[key]) != int(want):
            raise ValidationError("outcome config %s=%r != %r" % (key, doc[key], want))
    if int(doc["positions"]) != int(doc["stopPositions"]) + int(doc["actPositions"]):
        raise ValidationError("positions != stopPositions + actPositions")
    if doc["estimand"] != ESTIMAND:
        raise ValidationError("estimand mismatch")


def _validate_counters(counters, config):
    if not isinstance(counters, dict):
        raise ValidationError("counters must be object")
    expected = set(COUNTER_KEYS) | {"byStratum"}
    if set(counters.keys()) != expected:
        raise ValidationError("counters key set mismatch")
    for key in COUNTER_KEYS:
        if not _is_int(counters[key]) or int(counters[key]) < 0:
            raise ValidationError("counter %s invalid" % key)
    by = counters["byStratum"]
    if not isinstance(by, dict) or set(by.keys()) != {"STOP", "ACT"}:
        raise ValidationError("byStratum keys mismatch")
    for st in ("STOP", "ACT"):
        block = by[st]
        if not isinstance(block, dict) or set(block.keys()) != set(COUNTER_KEYS):
            raise ValidationError("byStratum.%s keys mismatch" % st)
        for key in COUNTER_KEYS:
            if not _is_int(block[key]) or int(block[key]) < 0:
                raise ValidationError("byStratum.%s.%s invalid" % (st, key))
    for key in COUNTER_KEYS:
        want = int(by["STOP"][key]) + int(by["ACT"][key])
        if int(counters[key]) != want:
            raise ValidationError("global counter %s != STOP+ACT" % key)
    return by


def validate_outcome2(doc, config=None):
    expected = LOCKED_CONFIG if config is None else config
    _validate_config(doc, expected)
    counters = doc["counters"]
    by = _validate_counters(counters, expected)
    stop_pos = int(expected["stopPositions"])
    act_pos = int(expected["actPositions"])
    positions = int(expected["positions"])
    worlds = int(expected["worlds"])
    seed0 = int(expected["seed0"])
    for key in REQUIRED_ZERO_COUNTERS:
        if int(counters[key]) != 0:
            raise ValidationError("required-zero counter %s=%d" % (key, counters[key]))
        for st in ("STOP", "ACT"):
            if int(by[st][key]) != 0:
                raise ValidationError("required-zero stratum %s.%s=%d" % (st, key, by[st][key]))
    if int(counters["positionsRequested"]) != positions \
            or int(counters["rowsWritten"]) != positions \
            or int(by["STOP"]["positionsRequested"]) != stop_pos \
            or int(by["ACT"]["positionsRequested"]) != act_pos \
            or int(counters["stopRowsWritten"]) != stop_pos \
            or int(counters["actRowsWritten"]) != act_pos \
            or int(by["STOP"]["rowsWritten"]) != stop_pos \
            or int(by["STOP"]["stopRowsWritten"]) != stop_pos \
            or int(by["STOP"]["actRowsWritten"]) != 0 \
            or int(by["ACT"]["rowsWritten"]) != act_pos \
            or int(by["ACT"]["stopRowsWritten"]) != 0 \
            or int(by["ACT"]["actRowsWritten"]) != act_pos:
        raise ValidationError("row/stratum position counters mismatch")
    if int(counters["positionsWithoutCapture"]) != 0:
        raise ValidationError("positionsWithoutCapture must be 0")
    for st in ("STOP", "ACT"):
        if int(by[st]["positionsWithoutCapture"]) != 0:
            raise ValidationError("byStratum.%s.positionsWithoutCapture != 0" % st)
        if int(by[st]["attemptsTotal"]) != int(by[st]["positionsRequested"]) + int(by[st]["captureAttemptsFailed"]):
            raise ValidationError("attemptsTotal identity failed for %s" % st)
        if int(by[st]["captureAttemptsFailed"]) != int(by[st]["captureAttemptsNoMatch"]) \
                + int(by[st]["captureAttemptsFreeBlueUnsafe"]):
            raise ValidationError("captureAttemptsFailed split identity failed for %s" % st)
        if int(by[st]["countGe2MenusSeen"]) != int(by[st]["unscoredActMenus"]) \
                + int(by[st]["skippedNonMatchingMenusTarget"]) + int(by[st]["matchingMenusSeen"]):
            raise ValidationError("countGe2MenusSeen identity failed for %s" % st)
        if int(by[st]["matchingMenusSeen"]) < int(by[st]["rowsWritten"]):
            raise ValidationError("matchingMenusSeen < rowsWritten for %s" % st)
    if int(counters["attemptsTotal"]) != int(counters["positionsRequested"]) + int(counters["captureAttemptsFailed"]):
        raise ValidationError("attemptsTotal identity failed")
    if int(counters["captureAttemptsFailed"]) != int(counters["captureAttemptsNoMatch"]) \
            + int(counters["captureAttemptsFreeBlueUnsafe"]):
        raise ValidationError("captureAttemptsFailed split identity failed")
    if int(counters["countGe2MenusSeen"]) != int(counters["unscoredActMenus"]) \
            + int(counters["skippedNonMatchingMenusTarget"]) + int(counters["matchingMenusSeen"]):
        raise ValidationError("countGe2MenusSeen identity failed")
    if int(counters["matchingMenusSeen"]) < int(counters["rowsWritten"]):
        raise ValidationError("matchingMenusSeen < rowsWritten")
    rows = doc["rows"]
    if not isinstance(rows, list) or len(rows) != positions:
        raise ValidationError("rows length != positions")
    expected_stop_keys = list(range(seed0 + 1, seed0 + 1 + stop_pos))
    expected_act_keys = list(range(seed0 + 1 + stop_pos, seed0 + 1 + positions))
    seen_pos = []
    world_seeds_seen = set()
    for idx, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValidationError("row %d not object" % idx)
        if set(row.keys()) != set(ROW_KEYS):
            raise ValidationError("row %d key set mismatch" % idx)
        pos = row["positionKey"]
        if not _is_int(pos) or int(pos) <= 0:
            raise ValidationError("row %d invalid positionKey" % idx)
        pos = int(pos)
        seen_pos.append(pos)
        if pos in expected_stop_keys:
            want_stratum = "STOP"
            label_want = True
        elif pos in expected_act_keys:
            want_stratum = "ACT"
            label_want = False
        else:
            raise ValidationError("row %d positionKey outside locked ranges" % idx)
        if row["stratum"] != want_stratum:
            raise ValidationError("row %d stratum mismatch" % idx)
        if row["type"] != TYPE:
            raise ValidationError("row %d type mismatch" % idx)
        gk = row["gameKey"]
        if not _is_int(gk) or int(gk) <= 0:
            raise ValidationError("row %d invalid gameKey" % idx)
        gk = int(gk)
        attempt = gk - pos * 1_000_003
        if not (0 <= attempt <= 9):
            raise ValidationError("row %d gameKey does not derive attempt 0..9" % idx)
        if gk != pos * 1_000_003 + attempt:
            raise ValidationError("row %d gameKey formula mismatch" % idx)
        for key in ("turn", "seat", "count"):
            if not _is_int(row[key]):
                raise ValidationError("row %d %s must be int" % (idx, key))
        turn, seat, count = int(row["turn"]), int(row["seat"]), int(row["count"])
        if not (1 <= turn <= 20) or seat not in (0, 1) or count < 2:
            raise ValidationError("row %d invalid turn/seat/count" % idx)
        ids = row["menuIds"]
        if not isinstance(ids, list) or len(ids) != count or not all(_is_int(x) for x in ids):
            raise ValidationError("row %d menuIds invalid" % idx)
        ids = [int(x) for x in ids]
        if ids.count(STOP_ID) != 1:
            raise ValidationError("row %d menuIds STOP count != 1" % idx)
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
                raise ValidationError("row %d %s invalid" % (idx, key))
        raw = float(row["rawStopScore"])
        matched = float(row["matchedStopScore"])
        act = float(row["bestActScore"])
        if raw != matched:
            raise ValidationError("row %d rawStopScore != matchedStopScore" % idx)
        gap_raw = float(row["gapRaw"])
        gap = float(row["gap"])
        if gap_raw != gap:
            raise ValidationError("row %d gapRaw != gap" % idx)
        if abs(gap - (act - matched)) > 1e-9 or abs(gap_raw - (act - raw)) > 1e-9:
            raise ValidationError("row %d gap arithmetic mismatch" % idx)
        if not isinstance(row["labelStop"], bool) or row["labelStop"] != (gap < 0.0) \
                or row["labelStop"] != label_want:
            raise ValidationError("row %d labelStop mismatch" % idx)
        for key in ("policyIndex", "deployedIndex"):
            if not _is_int(row[key]) or not (0 <= int(row[key]) < count):
                raise ValidationError("row %d %s out of range" % (idx, key))
        if not _is_int(row["policyId"]) or int(row["policyId"]) != ids[int(row["policyIndex"])] \
                or int(row["policyId"]) == STOP_ID:
            raise ValidationError("row %d policyId invalid/STOP" % idx)
        if not _is_int(row["deployedId"]) or int(row["deployedId"]) != ids[int(row["deployedIndex"])]:
            raise ValidationError("row %d deployedId mismatch" % idx)
        if not isinstance(row["deployedIsStop"], bool) \
                or row["deployedIsStop"] != (int(row["deployedId"]) == STOP_ID) \
                or row["deployedIsStop"] != row["labelStop"]:
            raise ValidationError("row %d deployedIsStop mismatch" % idx)
        expected_deployed_idx = int(stop_idx) if want_stratum == "STOP" else int(best_idx)
        if int(row["deployedIndex"]) != expected_deployed_idx:
            raise ValidationError("row %d deployedIndex protocol mismatch" % idx)
        if row["freeBlueActionEmpty"] is not True:
            raise ValidationError("row %d freeBlueActionEmpty must be true" % idx)
        for key in ("stopWorlds", "actWorlds"):
            arr = row[key]
            if not isinstance(arr, list) or len(arr) != worlds or not all(_is_num(x) for x in arr):
                raise ValidationError("row %d %s invalid length/values" % (idx, key))
        seeds = row["worldSeeds"]
        if not isinstance(seeds, list) or len(seeds) != worlds or not all(_is_int(x) for x in seeds):
            raise ValidationError("row %d worldSeeds invalid length/values" % idx)
        for w, ws in enumerate(seeds):
            if int(ws) <= 0 or int(ws) != 7919 * pos + attempt + w:
                raise ValidationError("row %d worldSeeds[%d] formula mismatch" % (idx, w))
            if int(ws) in world_seeds_seen:
                raise ValidationError("row %d worldSeeds duplicate globally" % idx)
            world_seeds_seen.add(int(ws))
    if seen_pos != expected_stop_keys + expected_act_keys:
        raise ValidationError("rows not sorted/exact positionKey ranges")
    rejects = doc["rejectedCaptures"]
    if not isinstance(rejects, list) or len(rejects) != int(counters["captureAttemptsFreeBlueUnsafe"]):
        raise ValidationError("rejectedCaptures length != captureAttemptsFreeBlueUnsafe")
    reject_by_stratum = {"STOP": 0, "ACT": 0}
    reject_pairs = []
    for idx, r in enumerate(rejects):
        if not isinstance(r, dict) or set(r.keys()) != set(REJECTED_KEYS):
            raise ValidationError("rejectedCaptures[%d] schema mismatch" % idx)
        pos = r["positionKey"]
        attempt = r["attempt"]
        if not _is_int(pos) or int(pos) <= 0 or not _is_int(attempt) or not (0 <= int(attempt) <= 9):
            raise ValidationError("rejectedCaptures[%d] position/attempt invalid" % idx)
        pos, attempt = int(pos), int(attempt)
        gk = r["gameKey"]
        if not _is_int(gk) or int(gk) != pos * 1_000_003 + attempt:
            raise ValidationError("rejectedCaptures[%d] gameKey formula mismatch" % idx)
        if pos in expected_stop_keys:
            want_stratum = "STOP"
            label_want = True
        elif pos in expected_act_keys:
            want_stratum = "ACT"
            label_want = False
        else:
            raise ValidationError("rejectedCaptures[%d] position outside ranges" % idx)
        if r["stratum"] != want_stratum:
            raise ValidationError("rejectedCaptures[%d] stratum mismatch" % idx)
        for key in ("turn", "seat", "count", "stopIndex", "bestActIndex", "failingWorld"):
            if not _is_int(r[key]):
                raise ValidationError("rejectedCaptures[%d] %s must be int" % (idx, key))
        if not (1 <= int(r["turn"]) <= 20) or int(r["seat"]) not in (0, 1) or int(r["count"]) < 2 \
                or int(r["stopIndex"]) < 0 or int(r["stopIndex"]) >= int(r["count"]) \
                or int(r["bestActIndex"]) < 0 or int(r["bestActIndex"]) >= int(r["count"]) \
                or not (0 <= int(r["failingWorld"]) < worlds):
            raise ValidationError("rejectedCaptures[%d] field bounds invalid" % idx)
        if not _is_num(r["gap"]):
            raise ValidationError("rejectedCaptures[%d] gap invalid" % idx)
        if not isinstance(r["labelStop"], bool) or r["labelStop"] != label_want:
            raise ValidationError("rejectedCaptures[%d] labelStop mismatch" % idx)
        if r["reason"] != "free_blue_unsafe":
            raise ValidationError("rejectedCaptures[%d] reason mismatch" % idx)
        reject_by_stratum[want_stratum] += 1
        reject_pairs.append((pos, attempt))
    if reject_pairs != sorted(reject_pairs) or len(set(reject_pairs)) != len(reject_pairs):
        raise ValidationError("rejectedCaptures not sorted/unique")
    for st in ("STOP", "ACT"):
        if reject_by_stratum[st] != int(by[st]["captureAttemptsFreeBlueUnsafe"]):
            raise ValidationError("rejectedCaptures count mismatch for %s" % st)
    return doc


def validate_smoke_outcome2(doc):
    return validate_outcome2(doc, config=SMOKE_CONFIG)


def row_delta(row):
    stop = np.asarray(row["stopWorlds"], dtype=np.float64)
    act = np.asarray(row["actWorlds"], dtype=np.float64)
    return float(np.mean(stop - act))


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


def auc_tie_ranked(scores, positive):
    scores = np.asarray(scores, dtype=np.float64)
    positive = np.asarray(positive, dtype=bool)
    n_pos = int(positive.sum())
    n_neg = int(len(positive) - n_pos)
    if n_pos == 0 or n_neg == 0:
        return None
    ranks = _ranks(scores)
    return float((np.sum(ranks[positive]) - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg))


def prevalence_weighted_auc(rows, deltas):
    s = np.asarray([-float(r["gap"]) for r in rows], dtype=np.float64)
    z = np.asarray(deltas, dtype=np.float64) > 0.0
    w = np.asarray([W_STOP if r["labelStop"] else W_ACT for r in rows], dtype=np.float64)
    pos = z
    neg = ~z
    if not pos.any() or not neg.any():
        return None
    pos_s = s[pos]
    pos_w = w[pos]
    neg_s = s[neg]
    neg_w = w[neg]
    den = float(np.sum(pos_w) * np.sum(neg_w))
    if den <= 0.0:
        return None
    greater = (pos_s[:, None] > neg_s[None, :]).astype(np.float64)
    ties = (pos_s[:, None] == neg_s[None, :]).astype(np.float64)
    num = float(np.sum((pos_w[:, None] * neg_w[None, :]) * (greater + 0.5 * ties)))
    return num / den


def spearman(x, y):
    rx, ry = _ranks(x), _ranks(y)
    if np.std(rx) == 0 or np.std(ry) == 0:
        return None
    return float(np.corrcoef(rx, ry)[0, 1])


def power_table():
    z975 = 1.959963984540054
    z80 = 0.8416212335729143
    rows = []
    for sd in (5.25, 6.0, 7.0):
        se_stop = sd / math.sqrt(1200.0)
        se_diff = math.sqrt(sd * sd / 1200.0 + sd * sd / 400.0)
        def phi(x):
            return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))
        rows.append({
            "sd": sd,
            "se_stop": se_stop,
            "stop_ci_low_mde80": (z975 + z80) * se_stop,
            "stop_conjunctive_mde80": 0.5 + z80 * se_stop,
            "stop_ci_low_power_at_point5": phi(0.5 / se_stop - z975),
            "stop_joint_power_at_point5": 0.5,
            "stop_joint_power_at_point75": phi(0.25 / se_stop),
            "se_diff": se_diff,
            "diff_ci_low_mde80": (z975 + z80) * se_diff,
            "diff_conjunctive_mde80": 1.0 + z80 * se_diff,
            "diff_ci_low_power_at_point1": phi(1.0 / se_diff - z975),
            "diff_joint_power_at_point1": 0.5,
            "diff_joint_power_at_point2_176": phi((2.175918 - 1.0) / se_diff),
        })
    return {
        "assumptions": "normal approximation; design sd 5.25/6.0/7.0 both strata; n_stop=1200, n_act=400, "
                       "K=16; heavy-tailed/bootstrap caveats; CI-low-only and conjunctive point+CI bars separated",
        "rows": rows,
        "formulas": "SE_stop=sd/sqrt(1200); stop_ci_low_mde80=(z975+z80)*SE_stop; "
                    "stop_conjunctive_mde80=0.5+z80*SE_stop; stop_joint_power(mu=0.5+d)=Phi(d/SE_stop); "
                    "SE_diff=sqrt(sd^2/1200+sd^2/400); diff_ci_low_mde80=(z975+z80)*SE_diff; "
                    "diff_conjunctive_mde80=1.0+z80*SE_diff; diff_joint_power(true=1+d)=Phi(d/SE_diff)",
        "all_five_bars_power": "not_closed_form_not_claimed",
        "labels": "stop-subset/diff figures are those bar groups only, not all-five; post-result observed values "
                  "are separate and not used for verdict",
    }
