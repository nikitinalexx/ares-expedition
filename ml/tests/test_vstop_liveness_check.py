"""Round 23 V-STOP liveness check tests."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import vstop_fixtures as fx  # noqa: E402
import vstop_liveness_check as liveness  # noqa: E402

BASE_DIR = "C:/ares/tmp/coplan23"


class VStopLivenessCheckTest(unittest.TestCase):

    def setUp(self):
        os.makedirs(BASE_DIR, exist_ok=True)
        self.tmp = tempfile.mkdtemp(prefix="testvsl_", dir=BASE_DIR)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_pass_and_fail_checks(self):
        doc = fx.preflight_doc(2, 100)
        doc["deployedStop0Menus"] = 2
        checks, info = liveness.evaluate(doc)
        self.assertTrue(all(checks.values()), checks)
        for key in ("eligibleMenus_gt_0", "parentStop0Menus_gt_0", "deployedStop0Menus_gt_0",
                    "standard_action_countGe2_gt_0"):
            self.assertIn(key, checks)
        doc2 = json.loads(json.dumps(doc))
        doc2["parentStop0Menus"] = 0
        doc2["deployedStop0Menus"] = 0
        doc2["parentStopRate"] = 0.0
        doc2["parentStop0Upper95"] = 1.0 - 0.05 ** (1.0 / 100)
        doc2["baseline_mode"] = "preflight_zero_consistency"
        checks, _ = liveness.evaluate(doc2)
        self.assertFalse(checks["parentStop0Menus_gt_0"])
        self.assertFalse(checks["deployedStop0Menus_gt_0"])
        doc3 = json.loads(json.dumps(doc))
        doc3["byType"]["STANDARD_ACTION"]["countGe2Menus"] = 0
        with self.assertRaises(Exception):
            liveness.evaluate(doc3)  # schema consistency fails (eligible vs byType)

    def test_main_pass_fail_and_refusals(self):
        good = os.path.join(self.tmp, "good.json")
        doc = fx.preflight_doc(2, 100)
        doc["deployedStop0Menus"] = 2
        with open(good, "w", encoding="utf-8") as handle:
            json.dump(doc, handle)
        out = os.path.join(self.tmp, "out.json")
        argv = ["vstop_liveness_check.py", "--json", good, "--out", out]
        with mock.patch.object(sys, "argv", argv):
            self.assertEqual(liveness.main(), 0)
        report = json.load(open(out, encoding="utf-8"))
        self.assertEqual(report["verdict"], "PASS")
        argv2 = ["vstop_liveness_check.py", "--json", good, "--out", out]
        with mock.patch.object(sys, "argv", argv2):
            self.assertEqual(liveness.main(), 1)
        bad = os.path.join(self.tmp, "bad.json")
        with open(bad, "w", encoding="utf-8") as handle:
            json.dump([1, 2], handle)
        out2 = os.path.join(self.tmp, "out2.json")
        argv3 = ["vstop_liveness_check.py", "--json", bad, "--out", out2]
        with mock.patch.object(sys, "argv", argv3):
            self.assertEqual(liveness.main(), 1)
        self.assertFalse(os.path.exists(out2))
        argv4 = ["vstop_liveness_check.py", "--json", os.path.join(self.tmp, "missing.json"), "--out", out2]
        with mock.patch.object(sys, "argv", argv4):
            self.assertEqual(liveness.main(), 1)
        argv5 = ["vstop_liveness_check.py", "--json", good, "--out", "D:/x.json"]
        with mock.patch.object(sys, "argv", argv5):
            self.assertEqual(liveness.main(), 1)


if __name__ == "__main__":
    unittest.main()
