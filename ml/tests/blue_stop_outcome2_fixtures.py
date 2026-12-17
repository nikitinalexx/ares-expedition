"""Synthetic fixtures for round-30 STOP-stratified outcome tests (not a test module)."""
import copy
import os

import blue_stop_outcome2_common as common

ZERO_OBS = [0.0] * common.OBS_SIZE
ZERO_FEATS2 = [[0.0] * (common.CAND_FEATURES - 1) + [1.0], [1.0] + [0.0] * (common.CAND_FEATURES - 1)]


def row(pos, stratum, label_stop, gap, best_act_score, stop_delta, act_delta, worlds, attempt=0,
        turn=None, seat=None, count=2, turn_override=None, seat_override=None):
    pos = int(pos)
    gk = pos * 1_000_003 + attempt
    label = bool(label_stop)
    label_turn = turn if turn is not None else (5 if pos % 2 == 0 else 10)
    label_seat = seat if seat is not None else pos % 2
    if turn_override is not None:
        label_turn = turn_override
    if seat_override is not None:
        label_seat = seat_override
    if label:
        stop_worlds = [float(stop_delta)] * worlds
        act_worlds = [float(act_delta)] * worlds
        deployed_idx, deployed_id, deployed_stop = 1, common.STOP_ID, True
    else:
        stop_worlds = [float(stop_delta)] * worlds
        act_worlds = [float(act_delta)] * worlds
        deployed_idx, deployed_id, deployed_stop = 0, 5, False
    ids = [5, common.STOP_ID] if count == 2 else [5, 6, common.STOP_ID]
    stop_idx = len(ids) - 1
    feats = [list(f) for f in ZERO_FEATS2]
    while len(feats) < count:
        feats.append([0.0] * common.CAND_FEATURES)
    raw = 0.0
    matched = 0.0
    return {
        "positionKey": pos, "gameKey": gk, "stratum": stratum, "type": common.TYPE,
        "turn": int(label_turn), "seat": int(label_seat), "count": len(ids),
        "menuIds": ids, "menuFeatures": feats, "observation": list(ZERO_OBS),
        "stopIndex": stop_idx, "rawStopScore": raw, "matchedStopScore": matched,
        "bestActIndex": 0, "bestActId": 5, "bestActScore": float(best_act_score),
        "gapRaw": float(gap), "gap": float(gap), "labelStop": label,
        "policyIndex": 0, "policyId": 5,
        "deployedIndex": deployed_idx, "deployedId": deployed_id,
        "deployedIsStop": deployed_stop, "freeBlueActionEmpty": True,
        "stopWorlds": stop_worlds, "actWorlds": act_worlds,
        "worldSeeds": [7919 * pos + attempt + w for w in range(worlds)],
    }


def make_doc(config, mode="go", shared_arrays=False):
    stop_pos = int(config["stopPositions"])
    act_pos = int(config["actPositions"])
    positions = stop_pos + act_pos
    worlds = int(config["worlds"])
    seed0 = int(config["seed0"])
    rows = []
    for i in range(positions):
        pos = seed0 + i + 1
        is_stop = i < stop_pos
        stratum = "STOP" if is_stop else "ACT"
        if mode == "go":
            delta = 1.0 if is_stop else -1.0
            gap = -1.0 if is_stop else 1.0
        elif mode == "filter":
            delta = 0.1 if is_stop else 0.0
            gap = -1.0 if is_stop else 1.0
        elif mode == "all_positive":
            delta = 1.0
            gap = -1.0 if is_stop else 1.0
        elif mode == "all_seat0":
            delta = 1.0 if is_stop else -1.0
            gap = -1.0 if is_stop else 1.0
        else:
            raise ValueError(mode)
        r = row(pos, stratum, is_stop, gap, gap, delta, 0.0, worlds, attempt=0)
        if mode == "all_seat0":
            r["seat"] = 0
        if shared_arrays:
            r["observation"] = ZERO_OBS
            r["menuFeatures"] = ZERO_FEATS2
        rows.append(r)

    def zero_block():
        return {k: 0 for k in common.COUNTER_KEYS}

    stop = zero_block()
    act = zero_block()
    stop.update({"positionsRequested": stop_pos, "rowsWritten": stop_pos, "stopRowsWritten": stop_pos,
                 "actRowsWritten": 0, "attemptsTotal": stop_pos + 2, "captureAttemptsNoMatch": 2,
                 "captureAttemptsFreeBlueUnsafe": 0, "captureAttemptsFailed": 2, "positionsWithoutCapture": 0,
                 "countGe2MenusSeen": stop_pos + 2, "unscoredActMenus": 2, "outOfWindowMenusSeen": 0,
                 "count1StopOnlyMenus": 0, "count1NonStopMalformedMenus": 0, "count0BlueMenus": 0,
                 "malformedStopMenus": 0, "missingScores": 0, "invalidRows": 0,
                 "skippedNonMatchingMenusTarget": 0, "matchingMenusSeen": stop_pos, "policyStopMenus": 0,
                 "policyArgmaxMismatch": 0, "deployedLabelMismatch": 0, "invalidChoiceErrors": 0,
                 "missingAfterChoiceErrors": 0, "forceUseFailures": 0, "forceMenuMismatchErrors": 0,
                 "freeBlueActionRows": 0, "freeBlueCheckErrors": 0})
    act.update({"positionsRequested": act_pos, "rowsWritten": act_pos, "stopRowsWritten": 0,
                "actRowsWritten": act_pos, "attemptsTotal": act_pos + 1, "captureAttemptsNoMatch": 1,
                "captureAttemptsFreeBlueUnsafe": 0, "captureAttemptsFailed": 1, "positionsWithoutCapture": 0,
                "countGe2MenusSeen": act_pos, "unscoredActMenus": 0, "outOfWindowMenusSeen": 0,
                "count1StopOnlyMenus": 0, "count1NonStopMalformedMenus": 0, "count0BlueMenus": 0,
                "malformedStopMenus": 0, "missingScores": 0, "invalidRows": 0,
                "skippedNonMatchingMenusTarget": 0, "matchingMenusSeen": act_pos, "policyStopMenus": 0,
                "policyArgmaxMismatch": 0, "deployedLabelMismatch": 0, "invalidChoiceErrors": 0,
                "missingAfterChoiceErrors": 0, "forceUseFailures": 0, "forceMenuMismatchErrors": 0,
                "freeBlueActionRows": 0, "freeBlueCheckErrors": 0})
    counters = {}
    for key in common.COUNTER_KEYS:
        counters[key] = stop[key] + act[key]
    counters["byStratum"] = {"STOP": stop, "ACT": act}
    doc = {
        "type": "bluestopoutcome2", "schema": "bluestopoutcome2_v1",
        "stopPositions": stop_pos, "actPositions": act_pos, "positions": positions,
        "worlds": worlds, "seed0": seed0, "minTurn": int(config["minTurn"]),
        "maxTurn": int(config["maxTurn"]), "threads": int(config["threads"]),
        "estimand": common.ESTIMAND, "counters": counters, "rejectedCaptures": [], "rows": rows,
    }
    return doc


def make_locked(mode="go"):
    return make_doc(common.LOCKED_CONFIG, mode=mode, shared_arrays=True)


def make_smoke(mode="go"):
    return make_doc(common.SMOKE_CONFIG, mode=mode, shared_arrays=True)


def make_small(mode="go", stop=3, act=2, worlds=4):
    cfg = {"stopPositions": stop, "actPositions": act, "positions": stop + act, "worlds": worlds,
           "seed0": 4910000, "minTurn": 1, "maxTurn": 20, "threads": 14}
    return cfg, make_doc(cfg, mode=mode)
