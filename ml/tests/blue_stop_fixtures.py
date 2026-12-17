"""Synthetic fixtures for round-29 blue STOP tests (not a test module)."""
import copy
import json
import os

import blue_stop_common as common

ZERO_OBS = [0.0] * common.OBS_SIZE
ZERO_FEATS2 = [[0.0] * (common.CAND_FEATURES - 1) + [1.0], [1.0] + [0.0] * (common.CAND_FEATURES - 1)]


def keys_for_split(split, n, start=49100001):
    out = []
    k = start
    while len(out) < n:
        if common.split_name(k) == split:
            out.append(k)
        k += 1
    return out


def make_label_row(position_key, game_key, label_stop, turn=5, seat=0, count=2):
    matched = 0.0
    if label_stop:
        best_act_score = -1.0
        gap = -1.0
        best_idx, deployed_idx, deployed_id, deployed_stop = 1, 1, common.STOP_ID, True
    else:
        best_act_score = 1.0
        gap = 1.0
        best_idx, deployed_idx, deployed_id, deployed_stop = 0, 0, 5, False
    ids = [5, common.STOP_ID] if count == 2 else [5, 6, common.STOP_ID]
    stop_idx = len(ids) - 1
    if label_stop:
        best_idx, deployed_idx = 0, stop_idx
    else:
        best_idx, deployed_idx = 0, 0
    feats = [list(f) for f in ZERO_FEATS2]
    while len(feats) < count:
        feats.append([0.0] * common.CAND_FEATURES)
    return {
        "positionKey": int(position_key), "gameKey": int(game_key), "type": common.TYPE,
        "turn": int(turn), "seat": int(seat), "count": len(ids),
        "menuIds": ids, "menuFeatures": feats, "observation": list(ZERO_OBS),
        "stopIndex": stop_idx, "rawStopScore": matched, "matchedStopScore": matched,
        "bestActIndex": best_idx, "bestActId": ids[best_idx], "bestActScore": best_act_score,
        "gapRaw": gap, "gap": gap, "labelStop": bool(label_stop),
        "policyIndex": 0, "policyId": 5,
        "deployedIndex": deployed_idx, "deployedId": deployed_id,
        "deployedIsStop": bool(deployed_stop), "freeBlueActionEmpty": True,
    }


def make_label_doc(n_train=3, n_val=3, n_test=3, stop_every=2, games=200, seed=49100, threads=14,
                   unscored=0, count1=0, game_key_base=49200001):
    rows = []
    pos = 492000001
    for split_name, count in (("train", n_train), ("val", n_val), ("test", n_test)):
        gkeys = keys_for_split(split_name, max(1, (count + 1) // 2), game_key_base +
                               {"train": 0, "val": 100000, "test": 200000}[split_name])
        for i in range(count):
            label = (i % stop_every) == 0 if stop_every > 0 else False
            rows.append(make_label_row(pos, gkeys[i % len(gkeys)], label,
                                       turn=5 if i % 2 == 0 else 10, seat=i % 2))
            pos += 1
    n_stop = sum(1 for r in rows if r["labelStop"])
    n_act = len(rows) - n_stop
    counters = {
        "count1StopOnlyMenus": count1, "countGe2Menus": len(rows) + unscored,
        "eligibleMenus": len(rows) + unscored, "rowsWritten": len(rows), "unscoredActMenus": unscored,
        "malformedStopMenus": 0, "policyStopMenus": 0, "deployedStopMenus": n_stop,
        "freeBlueActionRows": 0, "stopLabels": n_stop, "actLabels": n_act,
        "missingScores": 0, "invalidRows": 0, "policyArgmaxMismatch": 0, "deployedLabelMismatch": 0,
    }
    return {"type": "bluestop", "schema": "bluestop_v1", "games": games, "seed": seed,
            "threads": threads, "counters": counters, "rows": rows}


def make_prevalence_doc(count_ge2=100, parent_stop=0, deployed_stop=24, count1=50, seed=49110):
    counters = {
        "menus": count1 + count_ge2, "count1Menus": count1, "countGe2Menus": count_ge2,
        "countGe2StopPresentMenus": count_ge2, "malformedStopMenus": 0,
        "policyStopGe2Menus": parent_stop, "parentStopArgmaxGe2Menus": parent_stop,
        "deployedStopGe2Menus": deployed_stop, "policyArgmaxMismatch": 0,
        "invalidChoiceErrors": 0, "missingAfterChoiceErrors": 0,
    }
    return {"type": "bluestopprevalence", "schema": "bluestopprevalence_v1", "games": 500,
            "seed": seed, "threads": 14, "counters": counters,
            "byType": {common.TYPE: dict(counters)}}


def make_outcome_row(position_key, game_key, label_stop, turn, seat, delta_sign=1, worlds=16):
    r = make_label_row(position_key, game_key, label_stop, turn=turn, seat=seat)
    if delta_sign > 0:
        stop_worlds = [1.0] * worlds
        act_worlds = [0.0] * worlds
    else:
        stop_worlds = [-1.0] * worlds
        act_worlds = [0.0] * worlds
    r.update({"stopWorlds": stop_worlds, "actWorlds": act_worlds,
              "worldSeeds": [7919 * position_key + w for w in range(worlds)]})
    return r


def make_outcome_doc(positions=240, worlds=16, seed0=4910000, n_stop=120, delta_mode="mixed"):
    rows = []
    for i in range(positions):
        pos = seed0 + i + 1
        label = i < n_stop
        turn = 5 if i % 2 == 0 else 10
        seat = i % 2
        if delta_mode == "mixed":
            sign = 1 if label else -1
        elif delta_mode == "all_positive":
            sign = 1
        elif delta_mode == "small":
            sign = 1
        else:
            sign = 1
        row = make_outcome_row(pos, pos * 1_000_003 + i % 10, label, turn, seat, sign, worlds)
        if delta_mode == "small":
            if label:
                row["stopWorlds"] = [0.1] * worlds
                row["actWorlds"] = [0.0] * worlds
            else:
                row["stopWorlds"] = [0.0] * worlds
                row["actWorlds"] = [0.0] * worlds
        rows.append(row)
    counters = {
        "positionsRequested": positions, "rowsWritten": positions, "captureAttemptsFailed": 3,
        "positionsWithoutCapture": 0, "malformedStopMenus": 0, "unscoredActMenus": 0,
        "policyStopMenus": 0, "missingAfterChoiceErrors": 0, "invalidChoiceErrors": 0,
        "forceUseFailures": 0, "forceMenuMismatchErrors": 0, "policyArgmaxMismatch": 0,
        "deployedLabelMismatch": 0, "invalidRows": 0, "freeBlueActionRows": 0,
    }
    return {"type": "bluestopoutcome", "schema": "bluestopoutcome_v1", "positions": positions,
            "worlds": worlds, "seed0": seed0, "minTurn": 1, "maxTurn": 20, "threads": 14,
            "counters": counters, "rows": rows}


def make_replay_doc(positions=2, seed0=4110000):
    rows = []
    for i in range(positions):
        pos = seed0 + i + 1
        matched = 0.0
        rows.append({
            "positionKey": pos, "type": "STANDARD_ACTION", "turn": 5, "seat": i % 2, "count": 2,
            "menuIds": [0, 10], "menuFeatures": [[0.0] * 19 + [1.0], [1.0] + [0.0] * 19],
            "observation": list(ZERO_OBS), "stopIndex": 0, "bestActIndex": 1, "bestActId": 10,
            "rawStopScore": matched, "matchedStopScore": matched, "bestActScore": 1.0,
            "gapRaw": 1.0, "gap": 1.0, "labelStop": False, "policyIndex": 1, "policyId": 10,
            "deployedIndex": 1, "deployedId": 10,
        })
    counters = {"positionsRequested": positions, "rowsWritten": positions, "noCaptureRetries": 7,
                "rejectedDeployedStopPositions": 0, "rejectedDeployedStopEvents": 0,
                "missingAfterChoiceErrors": 0, "invalidChoiceErrors": 0, "policyArgmaxMismatch": 0,
                "invalidRows": 0, "unscoredActMenus": 0}
    return {"type": "relabelvgap", "positions": positions, "threads": 14, "seed0": seed0,
            "minTurn": 1, "maxTurn": 20, "typeName": "STANDARD_ACTION", "forceId": 0,
            "rate": 1.0, "require": "any", "counters": counters, "rows": rows}


def write_json(path, doc):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(doc, handle)
    return path


def sha(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        h.update(handle.read())
    return h.hexdigest()


def make_flags(models="C:/ares/bundles/zero_world/models/policy"):
    return {
        "ares.agent.search": "oneply", "ares.agent.search.symmetric": "true",
        "ares.agent.search.pairs": "true", "ares.agent.search.phasePlayout": "true",
        "ares.agent.search.playout": "MULLIGAN", "ares.agent.search.junkGate": "MULLIGAN",
        "ares.agent.search.junkMargin": "117", "ares.agent.search.determinize": "true",
        "ares.agent.search.determinizeSamples": "1",
        "ares.agent.search.types": "BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,"
                                   "DISCARD_CARDS,SELL_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,"
                                   "PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,MULLIGAN",
        "ares.agent.models": models,
        "ares.agent.valueModel": "C:/ares/bundles/zero_world/models/value_1,"
                                 "C:/ares/bundles/zero_world/models/value_2,"
                                 "C:/ares/bundles/zero_world/models/value_3",
        "ares.agent.valueModel.phase": "C:/ares/bundles/zero_world/models/phase",
        "ares.agent.valueModel.mulligan": "C:/ares/bundles/zero_world/models/mulligan",
        "ares.obs.layout": "2026-12a", "ares.agent.sell": "false",
    }
