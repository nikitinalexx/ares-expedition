"""Round 30 blue_stop_outcome2_common tests."""
import copy
import json
import os
import shutil
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import blue_stop_outcome2_common as common  # noqa: E402
import blue_stop_outcome2_fixtures as fx  # noqa: E402


class Outcome2CommonTest(unittest.TestCase):
    def setUp(self):
        self.base = "C:/ares/tmp/coplan30/tests/blue_stop_outcome2_common"
        if os.path.exists(self.base):
            shutil.rmtree(self.base)
        os.makedirs(self.base, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.base, ignore_errors=True)
        parent = os.path.dirname(self.base)
        if os.path.isdir(parent) and not os.listdir(parent):
            os.rmdir(parent)

    def test_valid_small_and_identity_mutations(self):
        cfg, doc = fx.make_small()
        common.validate_outcome2(doc, config=cfg)
        bad = copy.deepcopy(doc)
        bad["rows"][0]["matchedStopScore"] = 1.0
        with self.assertRaises(common.ValidationError):
            common.validate_outcome2(bad, config=cfg)
        bad = copy.deepcopy(doc)
        bad["rows"][0]["gapRaw"] = 5.0
        with self.assertRaises(common.ValidationError):
            common.validate_outcome2(bad, config=cfg)
        bad = copy.deepcopy(doc)
        bad["rows"][0]["gameKey"] += 1
        with self.assertRaises(common.ValidationError):
            common.validate_outcome2(bad, config=cfg)
        bad = copy.deepcopy(doc)
        bad["rows"][0]["worldSeeds"][0] += 1
        with self.assertRaises(common.ValidationError):
            common.validate_outcome2(bad, config=cfg)
        bad = copy.deepcopy(doc)
        bad["rows"][0]["deployedIndex"] = 0
        with self.assertRaises(common.ValidationError):
            common.validate_outcome2(bad, config=cfg)
        bad = copy.deepcopy(doc)
        bad["rows"][0]["policyIndex"] = 1
        bad["rows"][0]["policyId"] = common.STOP_ID
        with self.assertRaises(common.ValidationError):
            common.validate_outcome2(bad, config=cfg)
        bad = copy.deepcopy(doc)
        bad["rows"][0]["labelStop"] = not bad["rows"][0]["labelStop"]
        with self.assertRaises(common.ValidationError):
            common.validate_outcome2(bad, config=cfg)
        bad = copy.deepcopy(doc)
        bad["rows"].reverse()
        with self.assertRaises(common.ValidationError):
            common.validate_outcome2(bad, config=cfg)
        bad = copy.deepcopy(doc)
        bad["counters"]["captureAttemptsNoMatch"] += 1
        with self.assertRaises(common.ValidationError):
            common.validate_outcome2(bad, config=cfg)
        bad = copy.deepcopy(doc)
        bad["counters"]["policyStopMenus"] = 1
        with self.assertRaises(common.ValidationError):
            common.validate_outcome2(bad, config=cfg)

    def test_rejected_captures_schema_and_counters(self):
        cfg, doc = fx.make_small()
        doc["counters"]["captureAttemptsFreeBlueUnsafe"] = 1
        doc["counters"]["captureAttemptsFailed"] += 1
        doc["counters"]["attemptsTotal"] += 1
        doc["counters"]["byStratum"]["STOP"]["captureAttemptsFreeBlueUnsafe"] = 1
        doc["counters"]["byStratum"]["STOP"]["captureAttemptsFailed"] += 1
        doc["counters"]["byStratum"]["STOP"]["attemptsTotal"] += 1
        pos = int(doc["rows"][0]["positionKey"])
        doc["rejectedCaptures"] = [{
            "positionKey": pos, "gameKey": pos * 1_000_003 + 9, "attempt": 9, "stratum": "STOP",
            "turn": 5, "seat": 0, "count": 2, "stopIndex": 1, "bestActIndex": 0, "gap": -1.0,
            "labelStop": True, "reason": "free_blue_unsafe", "failingWorld": 3,
        }]
        common.validate_outcome2(doc, config=cfg)
        bad = copy.deepcopy(doc)
        bad["rejectedCaptures"][0]["reason"] = "other"
        with self.assertRaises(common.ValidationError):
            common.validate_outcome2(bad, config=cfg)
        bad = copy.deepcopy(doc)
        bad["rejectedCaptures"] = []
        with self.assertRaises(common.ValidationError):
            common.validate_outcome2(bad, config=cfg)

    def test_weighted_auc_exact_ties_weights_and_power_table(self):
        rows = [
            {"gap": -2.0, "labelStop": True},
            {"gap": 1.0, "labelStop": False},
        ]
        deltas = np.asarray([1.0, -1.0])
        self.assertEqual(1.0, common.prevalence_weighted_auc(rows, deltas))
        self.assertEqual(1.0, common.auc_tie_ranked([2.0, -1.0], deltas > 0))
        # tie between one positive and one negative row -> half credit
        rows_tie = [{"gap": -1.0, "labelStop": True}, {"gap": -1.0, "labelStop": False}]
        self.assertEqual(0.5, common.prevalence_weighted_auc(rows_tie, deltas))
        self.assertEqual(0.5, common.auc_tie_ranked([1.0, 1.0], deltas > 0))
        # weight ratio and constants
        self.assertAlmostEqual(0.319209752, common.W_STOP, places=7)
        self.assertAlmostEqual(3.042370744, common.W_ACT, places=7)
        self.assertAlmostEqual(9.530945, common.W_ACT / common.W_STOP, places=4)
        table = common.power_table()
        row6 = [r for r in table["rows"] if r["sd"] == 6.0][0]
        self.assertAlmostEqual(0.6458, row6["stop_conjunctive_mde80"], places=3)
        self.assertAlmostEqual(1.2915, row6["diff_conjunctive_mde80"], places=3)
        self.assertAlmostEqual(0.50, row6["diff_joint_power_at_point1"], places=6)
        self.assertAlmostEqual(0.50, row6["stop_joint_power_at_point5"], places=6)
        self.assertEqual("not_closed_form_not_claimed", table["all_five_bars_power"])

    def test_path_guard_and_strict_json(self):
        bad = os.path.join(self.base, "nan.json")
        with open(bad, "w", encoding="utf-8") as handle:
            handle.write('{"x": NaN}')
        with self.assertRaises(ValueError):
            common.load_json_strict(bad)
        good = os.path.join(self.base, "good.json")
        with open(good, "w", encoding="utf-8") as handle:
            json.dump({"x": 1}, handle)
        self.assertEqual({"x": 1}, common.load_json_strict(good))
        with self.assertRaises(SystemExit):
            common.check_coplan30_path("C:/ares/tmp/coplan29/out.json")
        with self.assertRaises(SystemExit):
            common.check_coplan30_path("C:/ares/tmp/coplan30/../coplan29/out.json")


if __name__ == "__main__":
    unittest.main()
