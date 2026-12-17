"""Round 29 corrected standard-action validator tests (C.2/C.3)."""
import copy
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import blue_stop_fixtures as fx  # noqa: E402
import stop_outcome_validate_corrected as mod  # noqa: E402


def make_replay_pilot():
    replay = fx.make_replay_doc(positions=240)
    pilot_rows = []
    deltas = []
    for i, row in enumerate(replay["rows"]):
        turn = 5 if i % 2 == 0 else 10
        label = i < 120
        matched = 0.0
        best = -1.0 if label else 1.0
        row.update({"turn": turn, "seat": i % 2, "bestActScore": best, "gapRaw": best, "gap": best,
                    "gapRaw": best, "labelStop": label})
        row["gapRaw"] = best
        row["gap"] = best
        row["matchedStopScore"] = matched
        row["rawStopScore"] = matched
        if label:
            stop_worlds = [1.0] * 16
            act_worlds = [0.0] * 16
        else:
            stop_worlds = [-0.5] * 16
            act_worlds = [0.0] * 16
        delta = float(np.mean(np.asarray(stop_worlds) - np.asarray(act_worlds)))
        deltas.append(delta)
        pilot_rows.append({
            "positionKey": row["positionKey"], "type": "STANDARD_ACTION", "turn": turn, "seat": i % 2,
            "count": 2, "menuIds": [0, 10], "menuFeatures": row["menuFeatures"],
            "observation": row["observation"], "stopIndex": 0, "deployedChosenIndex": 1,
            "deployedChosenId": 10, "stopWorlds": stop_worlds, "actWorlds": act_worlds,
            "worldSeeds": [41101 * 1000 + i, 41101 * 1000 + i + 1, 41101 * 1000 + i + 2,
                           41101 * 1000 + i + 3, 41101 * 1000 + i + 4, 41101 * 1000 + i + 5,
                           41101 * 1000 + i + 6, 41101 * 1000 + i + 7, 41101 * 1000 + i + 8,
                           41101 * 1000 + i + 9, 41101 * 1000 + i + 10, 41101 * 1000 + i + 11,
                           41101 * 1000 + i + 12, 41101 * 1000 + i + 13, 41101 * 1000 + i + 14,
                           41101 * 1000 + i + 15],
        })
    arr = np.asarray(deltas, dtype=np.float64)
    meta = {"positions": 240, "worlds": 16, "minTurn": 1, "maxTurn": 20, "seed0": 4110000,
            "seed": 41101, "type": "STANDARD_ACTION", "forceId": 0, "rows": 240,
            "rejected": {"noCaptureRetries": 7, "rejectedDeployedStopPositions": 0,
                         "rejectedDeployedStopEvents": 0, "missingAfterChoiceErrors": 0,
                         "invalidChoiceErrors": 0}}
    stats = {"rows": 240, "diagnostics": {"delta_mean": float(np.mean(arr)),
                                          "delta_std_state": float(np.std(arr, ddof=1)),
                                          "delta_sd_state": float(np.std(arr, ddof=1))}}
    return replay, pilot_rows, meta, stats


class CorrectedValidatorTest(unittest.TestCase):
    def setUp(self):
        os.makedirs(mod.PREFIX, exist_ok=True)
        self.dir = tempfile.mkdtemp(dir=mod.PREFIX, prefix="test_stdvalid_")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_go_and_filter_reject_and_bootstrap_seed(self):
        replay, pilot, meta, stats = make_replay_pilot()
        report, code, early = mod.analyse(replay, pilot, meta, stats)
        self.assertIsNone(early)
        self.assertEqual(("GO", 0), (report["verdict"], code))
        self.assertTrue(all(report["bars"].values()))
        self.assertEqual(49120, report["outcome"]["bootstrap_diff"]["seed"])
        self.assertEqual(4000, report["outcome"]["bootstrap_diff"]["n_boot"])
        self.assertNotIn("auc", report["bars"])
        # small effect -> FILTER_REJECT with valid report (exit3).
        for i, row in enumerate(pilot):
            row["stopWorlds"] = [0.1] * 16 if i < 120 else [0.0] * 16
            row["actWorlds"] = [0.0] * 16
        deltas = np.asarray([0.1 if i < 120 else 0.0 for i in range(240)])
        stats["diagnostics"] = {"delta_mean": float(np.mean(deltas)),
                                "delta_std_state": float(np.std(deltas, ddof=1)),
                                "delta_sd_state": float(np.std(deltas, ddof=1))}
        report2, code2, early2 = mod.analyse(replay, pilot, meta, stats)
        self.assertIsNone(early2)
        self.assertEqual(("FILTER_REJECT", 3), (report2["verdict"], code2))
        self.assertFalse(report2["bars"]["mean_delta_stop_ge_0.5"])

    def test_drift_and_old_unit_and_counter_changes(self):
        replay, pilot, meta, stats = make_replay_pilot()
        pilot_bad = copy.deepcopy(pilot)
        pilot_bad[0]["turn"] = int(pilot_bad[0]["turn"]) + 1
        with self.assertRaises(mod.ValidationError):
            mod.analyse(replay, pilot_bad, meta, stats)
        # Changed noCaptureRetries is allowed when consistent/nonnegative (not the stale coplan24 7 lock).
        replay2 = copy.deepcopy(replay)
        replay2["counters"]["noCaptureRetries"] = 11
        report2, code2, early2 = mod.analyse(replay2, pilot, meta, stats)
        self.assertIsNone(early2)
        self.assertEqual("GO", report2["verdict"])
        # old-unit comparison raw != matched is invalid now.
        bad = copy.deepcopy(replay)
        bad["rows"][0]["rawStopScore"] = 999.0
        with self.assertRaises(mod.ValidationError):
            mod.validate_replay_doc(bad)
        bad = copy.deepcopy(replay)
        bad["counters"]["unscoredActMenus"] = 0
        bad["counters"]["extra"] = 0
        with self.assertRaises(mod.ValidationError):
            mod.validate_replay_doc(bad)

    def test_main_void_writes_nothing_and_refuses_existing(self):
        replay, pilot, meta, stats = make_replay_pilot()
        pilot[0]["turn"] = 99
        paths = {}
        for name, obj in (("replay", replay), ("pilot", pilot), ("pilot_stats", stats),
                          ("pilot_meta", meta)):
            paths[name] = os.path.join(self.dir, name + ".json")
            fx.write_json(paths[name], obj)
        out = os.path.join(self.dir, "validate.json")
        argv = ["x", "--replay", paths["replay"], "--pilot", paths["pilot"],
                "--pilot-stats", paths["pilot_stats"], "--pilot-meta", paths["pilot_meta"], "--out", out]
        with mock.patch.object(sys, "argv", argv):
            code = mod.main()
        self.assertEqual(1, code)
        self.assertFalse(os.path.exists(out))
        # output refusal on existing
        with open(out, "w", encoding="utf-8") as handle:
            handle.write("x")
        with mock.patch.object(sys, "argv", argv):
            self.assertEqual(1, mod.main())


if __name__ == "__main__":
    unittest.main()
