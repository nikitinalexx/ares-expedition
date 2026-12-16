"""Synthetic fixtures shared by round-23 V-STOP tests (not a test module)."""
import numpy as np

import vstop_common as common

ZERO_OBS = [0.0] * 1282
ZERO_FEATS = [[0.0] * 19 + [1.0], [1.0] + [0.0] * 19]


def valid_names():
    names = ["x"] * 1282
    names[87] = "mc"
    names[1236] = "hand:cards/10"
    names[1255] = "hand:affordable_cards/10"
    names[997] = "extra:round/40"
    return names


def preflight_doc(k=0, n=100):
    rate = k / float(n) if n > 0 else 0.0
    upper = (1.0 - 0.05 ** (1.0 / n)) if (k == 0 and n > 0) else 1.0
    by_type = {}
    for t in common.STOP_TYPES:
        by_type[t] = {"menus": n if t == "STANDARD_ACTION" else 0, "count1Menus": 0,
                      "countGe2Menus": n if t == "STANDARD_ACTION" else 0,
                      "parentStopArgmaxMenus": k if t == "STANDARD_ACTION" else 0,
                      "deployedStopChosenMenus": 0}
    return {"type": "parentstop", "games": 500, "seed": 42000, "threads": 14,
            "eligibleMenus": n, "count1StopOnlyMenus": 0, "parentStop0Menus": k,
            "deployedStop0Menus": 0, "parentStopRate": rate, "parentStop0Upper95": upper,
            "baseline_mode": "preflight_zero_consistency" if k == 0 else "shared_parity_baseline_change",
            "byType": by_type}


def keys_for_split(split, n, start=43100001):
    out = []
    k = start
    while len(out) < n:
        if common.split_name(k) == split:
            out.append(k)
        k += 1
    return out


def make_row(position_key, game_key, label_stop, turn=5, seat=0, obs=None, feats=None):
    obs = ZERO_OBS if obs is None else obs
    feats = ZERO_FEATS if feats is None else feats
    matched = 0.0
    act = -1.0 if label_stop else 1.0
    raw = 1000.0 + float(position_key % 100000) * 0.001
    return {
        "positionKey": int(position_key), "gameKey": int(game_key), "type": "STANDARD_ACTION",
        "turn": int(turn), "seat": int(seat), "count": 2,
        "menuIds": [0, 10], "menuFeatures": feats, "observation": obs,
        "stopIndex": 0, "bestActIndex": 1, "bestActId": 10,
        "rawStopScore": raw, "matchedStopScore": matched, "bestActScore": act,
        "gapRaw": act - raw, "gap": act - matched, "labelStop": bool(label_stop),
        "policyIndex": 1, "policyId": 10, "deployedIndex": 1, "deployedId": 10,
    }


def make_doc(n_train=3, n_val=3, n_test=3, stop_frac=0.5, game_key_base=43100001, split=True):
    rows = []
    pos = 1
    if split:
        specs = (("train", n_train), ("val", n_val), ("test", n_test))
    else:
        specs = (("train", n_train + n_val + n_test),)
    for split_name, count in specs:
        if count <= 0:
            continue
        # one game may carry multiple rows; choose game keys in this split and cycle them
        n_games = max(1, (count + 3) // 4)
        gkeys = keys_for_split(split_name, n_games, game_key_base if split_name == "train" else
                               (game_key_base + (100000 if split_name == "val" else 200000)))
        for i in range(count):
            label = (i % max(1, int(round(1.0 / max(stop_frac, 1e-9))))) == 0 if stop_frac < 1 else True
            if stop_frac <= 0:
                label = False
            gk = gkeys[i % len(gkeys)]
            rows.append(make_row(pos, gk, label, turn=4 if i % 2 == 0 else 10, seat=i % 2))
            pos += 1
    n_stop = sum(1 for r in rows if r["labelStop"])
    n_act = len(rows) - n_stop
    return {
        "type": "vstop", "games": 200, "seed": 43100, "threads": 14,
        "counters": {
            "count1StopOnlyMenus": 5, "eligibleMenus": len(rows), "rowsWritten": len(rows),
            "unscoredActMenus": 0, "deployedStop0Menus": 0, "excludedDeployedStop0Menus": 0,
            "stopLabels": n_stop, "actLabels": n_act, "missingScores": 0, "invalidRows": 0,
            "policyArgmaxMismatch": 0, "blueMenus": 2, "blueRankedMenus": 2, "blueStopGapMenus": 1,
            "blueScoresMissing": 0,
        },
        "blueGap": {
            "available": True, "rankedMenus": 2, "rawStopGapMenus": 1, "matchedStopGapMenus": 1,
            "raw": {"mean": 1.0, "min": -1.0, "max": 3.0},
            "matched": {"mean": 0.0, "min": -2.0, "max": 2.0},
        },
        "rows": rows,
    }
