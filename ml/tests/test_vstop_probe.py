"""Round 23 V-STOP label probe tests."""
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
import vstop_common as common  # noqa: E402
import vstop_fixtures as fx  # noqa: E402
import vstop_probe as probe  # noqa: E402

BASE_DIR = "C:/ares/tmp/coplan23"


class VStopProbeTest(unittest.TestCase):

    def setUp(self):
        os.makedirs(BASE_DIR, exist_ok=True)
        self.tmp = tempfile.mkdtemp(prefix="testvsp_", dir=BASE_DIR)
        self.names = fx.valid_names()
        self.pre = fx.preflight_doc(0, 100)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_go_contrast_and_verdict_truth_table(self):
        doc = fx.make_doc(2000, 2000, 2000, stop_frac=0.5)
        doc["games"], doc["seed"], doc["threads"] = 200, 43100, 14
        rep, code = probe.analyse(doc, self.names, self.pre)
        self.assertEqual((rep["verdict"], code), ("GO", 0), (rep["liveness_checks"], rep["contrast_checks"]))
        self.assertTrue(all(rep["liveness_checks"].values()), rep["liveness_checks"])
        self.assertTrue(all(rep["contrast_checks"].values()), rep["contrast_checks"])
        self.assertEqual(rep["rows"], 6000)
        self.assertIn("matched_gap", rep["metrics"]["all"])
        self.assertIn("raw_gap", rep["metrics"]["all"])
        self.assertEqual(rep["blueGap"]["available"], True)
        # all-ACT -> contrast FILTER_REJECT, liveness passes
        doc2 = fx.make_doc(2000, 2000, 2000, stop_frac=0.0)
        doc2["counters"]["stopLabels"] = 0
        doc2["counters"]["actLabels"] = len(doc2["rows"])
        rep, code = probe.analyse(doc2, self.names, self.pre)
        self.assertEqual((rep["verdict"], code), ("FILTER_REJECT", 3))
        self.assertTrue(all(rep["liveness_checks"].values()), rep["liveness_checks"])
        self.assertFalse(rep["contrast_checks"]["total_n_stop_ge_100"])
        # liveness fail -> VOID; stats_only ignores contrast
        small = fx.make_doc(10, 10, 10)
        small["games"], small["seed"], small["threads"] = 200, 43100, 14
        rep, code = probe.analyse(small, self.names, self.pre)
        self.assertEqual((rep["verdict"], code), ("VOID", 1))
        rep, code = probe.analyse(doc2, self.names, self.pre, stats_only=True)
        self.assertEqual((rep["verdict"], code), ("PASS_STATS", 0))
        # deploy STOP rate over tolerance -> VOID
        doc3 = fx.make_doc(2000, 2000, 2000, stop_frac=0.5)
        doc3["counters"]["eligibleMenus"] += 100
        doc3["counters"]["deployedStop0Menus"] = 100
        doc3["counters"]["excludedDeployedStop0Menus"] = 100
        rep, code = probe.analyse(doc3, self.names, self.pre)
        self.assertEqual((rep["verdict"], code), ("VOID", 1))
        self.assertFalse(rep["liveness_checks"]["deployed_stop_rate_le_tol"])
        # names/preflight validation and verdict helper
        bad = list(self.names)
        bad[87] = "wrong"
        with self.assertRaises(common.ValidationError):
            probe.validate_names(bad)
        self.assertEqual(probe.verdict_from_checks({"a": False}, {"b": True}), ("VOID", 1))
        self.assertEqual(probe.verdict_from_checks({"a": True}, {"b": False}), ("FILTER_REJECT", 3))
        self.assertEqual(probe.verdict_from_checks({"a": True}, {"b": True}, stats_only=True), ("PASS_STATS", 0))

    def test_path_guard_out_refusal_and_main_void(self):
        self.assertNotIn("torch", sys.modules)
        out = os.path.join(self.tmp, "exists.json")
        with open(out, "w", encoding="utf-8") as handle:
            handle.write("precious")
        with self.assertRaises(SystemExit):
            common.check_c_out("relative.json")
        with self.assertRaises(SystemExit):
            common.check_c_out("D:/ares/tmp/x.json")
        labels = os.path.join(self.tmp, "bad.json")
        with open(labels, "w", encoding="utf-8") as handle:
            json.dump([{"x": 1}], handle)
        names = os.path.join(self.tmp, "names.json")
        with open(names, "w", encoding="utf-8") as handle:
            json.dump(self.names, handle)
        pre = os.path.join(self.tmp, "pre.json")
        with open(pre, "w", encoding="utf-8") as handle:
            json.dump(self.pre, handle)
        argv = ["vstop_probe.py", "--labels", labels, "--names", names, "--preflight", pre, "--out", out]
        with mock.patch.object(sys, "argv", argv):
            self.assertEqual(probe.main(), 1)
        with open(out, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "precious")
        out2 = os.path.join(self.tmp, "new.json")
        argv[argv.index("--out") + 1] = out2
        with mock.patch.object(sys, "argv", argv):
            self.assertEqual(probe.main(), 1)
        self.assertFalse(os.path.exists(out2))
        self.assertNotIn("torch", sys.modules)


if __name__ == "__main__":
    unittest.main()
