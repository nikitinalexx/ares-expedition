"""Round 24 Stage 1 outcome-validator tests."""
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
import vstop_outcome_fixtures as fx  # noqa: E402
import vstop_outcome_validate as val  # noqa: E402

BASE_DIR = "C:/ares/tmp/coplan24"


class VStopOutcomeValidateTest(unittest.TestCase):

    def setUp(self):
        os.makedirs(BASE_DIR, exist_ok=True)
        self.tmp = tempfile.mkdtemp(prefix="testvov_", dir=BASE_DIR)
        self.replay = fx.make_replay_doc()
        self.pilot = fx.make_pilot_rows()
        self.stats = fx.make_stats(self.pilot)
        self.meta = fx.make_meta()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_go_and_diagnostics(self):
        report, code, early = val.analyse(self.replay, self.pilot, self.meta, self.stats)
        self.assertIsNone(early)
        self.assertEqual((report["verdict"], code), ("GO", 0), (report["loss"] if False else report["bars"]))
        self.assertTrue(all(report["liveness_checks"].values()))
        self.assertTrue(all(report["contrast_checks"].values()))
        self.assertTrue(all(report["bars"].values()), report["bars"])
        self.assertAlmostEqual(report["outcome"]["mean_delta_stop"], 3.0, places=9)
        self.assertAlmostEqual(report["outcome"]["mean_delta_act"], -1.0, places=9)
        self.assertAlmostEqual(report["outcome"]["diff"], 4.0, places=9)
        self.assertAlmostEqual(report["outcome"]["overall_mean_delta"], 104.0 / 240.0, places=9)
        self.assertGreater(report["outcome"]["bootstrap_diff"]["ci_low"], 0.0)
        self.assertIsNotNone(report["gap_diagnostics"]["auc_neg_gap_for_delta_gt_0"])
        self.assertIn("power_disclosure", report)
        self.assertEqual(report["counts"]["n_stop"], 86)
        self.assertEqual(report["counts"]["n_act"], 154)

    def test_filter_reject_bars(self):
        # contrast floor
        fn10 = lambda i: i < 10
        replay = fx.make_replay_doc(label_stop_fn=fn10)
        pilot = fx.make_pilot_rows(label_stop_fn=fn10)
        report, code, early = val.analyse(replay, pilot, self.meta, fx.make_stats(pilot))
        self.assertIsNone(early)
        self.assertEqual((report["verdict"], code), ("FILTER_REJECT", 3))
        self.assertFalse(report["contrast_checks"]["n_stop_ge_20"])
        # mean_delta_stop fails while diff passes
        replay = fx.make_replay_doc()
        pilot = fx.make_pilot_rows(delta_stop=0.4, delta_act=-2.0)
        report, code, early = val.analyse(replay, pilot, self.meta, fx.make_stats(pilot))
        self.assertEqual((report["verdict"], code), ("FILTER_REJECT", 3))
        self.assertFalse(report["bars"]["mean_delta_stop_ge_0.5"])
        self.assertTrue(report["bars"]["diff_ge_1.0"])
        # diff fails
        pilot = fx.make_pilot_rows(delta_stop=0.8, delta_act=0.2)
        report, code, early = val.analyse(replay, pilot, self.meta, fx.make_stats(pilot))
        self.assertEqual((report["verdict"], code), ("FILTER_REJECT", 3))
        self.assertFalse(report["bars"]["diff_ge_1.0"])
        # CI low fails via mock bootstrap
        pilot = fx.make_pilot_rows()
        with mock.patch.object(val, "_bootstrap_diff", return_value={"mean": 4.0, "ci_low": -0.01,
                                                                    "ci_high": 8.0, "n_boot": 10, "seed": 1}):
            report, code, early = val.analyse(replay, pilot, self.meta, fx.make_stats(pilot))
        self.assertEqual((report["verdict"], code), ("FILTER_REJECT", 3))
        self.assertFalse(report["bars"]["bootstrap_ci_low_gt_0"])

    def test_void_liveness_and_drift_and_schema(self):
        # liveness fail (all seat 0)
        replay = fx.make_replay_doc()
        for r in replay["rows"]:
            r["seat"] = 0
        pilot = fx.make_pilot_rows()
        for r in pilot:
            r["seat"] = 0
        report, code, early = val.analyse(replay, pilot, self.meta, fx.make_stats(pilot))
        self.assertIsNone(report)
        self.assertEqual(code, 1)
        self.assertFalse(early["liveness_checks"]["seat1_ge_20"])
        # drift: observation changed
        replay = fx.make_replay_doc()
        pilot = fx.make_pilot_rows()
        bad = copy.deepcopy(pilot)
        bad[0]["observation"] = [1e-3] * 1282
        with self.assertRaises(val.ValidationError):
            val.analyse(replay, bad, self.meta, fx.make_stats(self.pilot))
        # drift turn/count
        bad = copy.deepcopy(pilot)
        bad[0]["turn"] = 5
        with self.assertRaises(val.ValidationError):
            val.analyse(replay, bad, self.meta, self.stats)
        # meta mismatch
        meta = dict(self.meta, rows=239)
        with self.assertRaises(val.ValidationError):
            val.analyse(self.replay, self.pilot, meta, self.stats)
        meta2 = copy.deepcopy(self.meta)
        meta2["rejected"]["noCaptureRetries"] = 6
        with self.assertRaises(val.ValidationError):
            val.analyse(self.replay, self.pilot, meta2, self.stats)
        # stats population sd false-void check
        deltas = np.asarray([float(np.mean(r["stopWorlds"]) - np.mean(r["actWorlds"])) for r in self.pilot])
        badstats = {"rows": 240, "diagnostics": {"delta_mean": float(np.mean(deltas)),
                                                 "delta_std_state": float(np.std(deltas, ddof=0)),
                                                 "delta_sd_state": float(np.std(deltas, ddof=0))}}
        with self.assertRaises(val.ValidationError):
            val.analyse(self.replay, self.pilot, self.meta, badstats)
        # replay counters mismatch / top-level
        badrep = copy.deepcopy(self.replay)
        badrep["counters"]["noCaptureRetries"] = 6
        with self.assertRaises(val.ValidationError):
            val.validate_replay_doc(badrep)
        badrep = copy.deepcopy(self.replay)
        badrep["threads"] = 12
        with self.assertRaises(val.ValidationError):
            val.validate_replay_doc(badrep)
        # arithmetic / label mismatch / nonfinite
        badrep = copy.deepcopy(self.replay)
        badrep["rows"][0]["gap"] += 1.0
        with self.assertRaises(val.ValidationError):
            val.validate_replay_doc(badrep)
        badrep = copy.deepcopy(self.replay)
        badrep["rows"][0]["labelStop"] = not badrep["rows"][0]["labelStop"]
        with self.assertRaises(val.ValidationError):
            val.validate_replay_doc(badrep)
        badrep = copy.deepcopy(self.replay)
        badrep["rows"][0]["rawStopScore"] = float("nan")
        with self.assertRaises(val.ValidationError):
            val.validate_replay_doc(badrep)
        # bad pilot structure
        with self.assertRaises(val.ValidationError):
            val.validate_pilot(self.pilot[:239], self.meta, self.stats)
        # keys mismatch
        bad = copy.deepcopy(self.pilot)
        bad[0]["positionKey"] = 4110241
        with self.assertRaises(val.ValidationError):
            val.analyse(self.replay, bad, self.meta, self.stats)

    def test_main_go_void_refusal_prefix_and_no_torch(self):
        self.assertNotIn("torch", sys.modules)
        def w(name, obj):
            p = os.path.join(self.tmp, name)
            with open(p, "w", encoding="utf-8") as handle:
                json.dump(obj, handle)
            return p
        rp = w("replay.json", self.replay)
        pp = w("pilot.json", self.pilot)
        sp = w("stats.json", self.stats)
        mp = w("meta.json", self.meta)
        out = os.path.join(self.tmp, "validate.json")
        argv = ["vstop_outcome_validate.py", "--replay", rp, "--pilot", pp, "--pilot-stats", sp,
                "--pilot-meta", mp, "--out", out]
        with mock.patch.object(sys, "argv", argv):
            self.assertEqual(val.main(), 0)
        report = json.load(open(out, encoding="utf-8"))
        self.assertEqual(report["verdict"], "GO")
        # existing out refusal
        argv2 = list(argv)
        with mock.patch.object(sys, "argv", argv2):
            self.assertEqual(val.main(), 1)
        # prefix guards
        for bad in ("relative.json", "D:/ares/tmp/x.json", "C:/ares/tmp/other/x.json",
                    "C:/ares/tmp/coplan24/../x.json"):
            with self.assertRaises(SystemExit):
                val.check_c_out(bad)
        # malformed -> void1 no output
        badp = os.path.join(self.tmp, "bad.json")
        with open(badp, "w", encoding="utf-8") as handle:
            handle.write("not json")
        out2 = os.path.join(self.tmp, "void.json")
        argv3 = ["vstop_outcome_validate.py", "--replay", badp, "--pilot", pp, "--pilot-stats", sp,
                 "--pilot-meta", mp, "--out", out2]
        with mock.patch.object(sys, "argv", argv3):
            self.assertEqual(val.main(), 1)
        self.assertFalse(os.path.exists(out2))
        self.assertNotIn("torch", sys.modules)


if __name__ == "__main__":
    unittest.main()
