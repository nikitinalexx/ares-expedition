"""Shared synthetic replay/pilot fixtures for round-24 Stage 1 tests."""
import numpy as np

OBS = [0.0] * 1282
FEATS = [[1.0] + [0.0] * 19, [0.0] * 19 + [1.0]]


def replay_row(key, label_stop, turn=4, seat=0):
    matched = 1.0 if label_stop else -1.0
    best = 0.0
    raw = 5.0
    return {
        "positionKey": int(key), "type": "STANDARD_ACTION", "turn": int(turn), "seat": int(seat), "count": 2,
        "menuIds": [0, 10], "menuFeatures": FEATS, "observation": OBS,
        "stopIndex": 0, "bestActIndex": 1, "bestActId": 10,
        "rawStopScore": raw, "matchedStopScore": matched, "bestActScore": best,
        "gapRaw": best - raw, "gap": best - matched, "labelStop": bool(label_stop),
        "policyIndex": 1, "policyId": 10, "deployedIndex": 1, "deployedId": 10,
    }


def pilot_row(key, delta, turn=4, seat=0, label_stop=False):
    return {
        "positionKey": int(key), "type": "STANDARD_ACTION", "turn": int(turn), "seat": int(seat), "count": 2,
        "menuIds": [0, 10], "menuFeatures": FEATS, "observation": OBS,
        "stopIndex": 0, "deployedChosenIndex": 1, "deployedChosenId": 10,
        "stopWorlds": [float(delta)] * 16, "actWorlds": [0.0] * 16,
        "worldSeeds": list(range(16)),
    }


def make_replay_doc(n_stop=86, label_stop_fn=None):
    rows = []
    for i in range(240):
        key = 4110001 + i
        label = label_stop_fn(i) if label_stop_fn is not None else (i < n_stop)
        turn = 4 if i % 2 == 0 else 10
        seat = i % 2
        rows.append(replay_row(key, label, turn, seat))
    counters = {
        "positionsRequested": 240, "rowsWritten": 240, "noCaptureRetries": 7,
        "rejectedDeployedStopPositions": 0, "rejectedDeployedStopEvents": 0,
        "missingAfterChoiceErrors": 0, "invalidChoiceErrors": 0,
        "policyArgmaxMismatch": 0, "invalidRows": 0, "unscoredActMenus": 0,
    }
    return {"type": "relabelvgap", "positions": 240, "threads": 14, "seed0": 4110000,
            "minTurn": 1, "maxTurn": 20, "typeName": "STANDARD_ACTION", "require": "any",
            "rate": 1.0, "forceId": 0, "counters": counters, "rows": rows}


def make_pilot_rows(delta_stop=3.0, delta_act=-1.0, label_stop_fn=None):
    rows = []
    for i in range(240):
        key = 4110001 + i
        label = label_stop_fn(i) if label_stop_fn is not None else (i < 86)
        turn = 4 if i % 2 == 0 else 10
        seat = i % 2
        delta = delta_stop if label else delta_act
        rows.append(pilot_row(key, delta, turn, seat, label))
    return rows


def make_stats(rows):
    deltas = np.asarray([float(np.mean(r["stopWorlds"]) - np.mean(r["actWorlds"])) for r in rows], dtype=np.float64)
    return {"rows": len(rows),
            "diagnostics": {"delta_mean": float(np.mean(deltas)),
                            "delta_std_state": float(np.std(deltas, ddof=1)),
                            "delta_sd_state": float(np.std(deltas, ddof=1))}}


def make_meta():
    return {"positions": 240, "worlds": 16, "minTurn": 1, "maxTurn": 20, "seed0": 4110000,
            "seed": 41101, "type": "STANDARD_ACTION", "forceId": 0, "rows": 240,
            "rejected": {"noCaptureRetries": 7, "rejectedDeployedStopPositions": 0,
                         "rejectedDeployedStopEvents": 0, "missingAfterChoiceErrors": 0,
                         "invalidChoiceErrors": 0}}
