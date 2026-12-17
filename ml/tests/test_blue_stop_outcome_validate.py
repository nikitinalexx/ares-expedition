"""Round 29 blue paired outcome validator tests (C.6)."""
import copy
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
import blue_stop_fixtures as fx  # noqa: E402
import blue_stop_outcome_validate as mod  # noqa: E402


class OutcomeValidatorTest(unittest.TestCase):
    def setUp(self):
        os.makedirs(mod.PREFIX, exist_ok=True)
        self.dir = tempfile.mkdtemp(dir=mod.PREFIX, prefix="test_outcome_valid_")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_teacher_go_report_schema_bars_seeds(self):
        doc = fx.make_outcome_doc()
        report, code, early = mod.analyse(doc, "outcome.json", "sha")
        self.assertIsNone(early)
        self.assertEqual(("TEACHER_GO", 0), (report["verdict"], code))
        self.assertEqual(
            {"type", "schema", "verdict", "code", "outcome_path", "outcome_sha256", "config",
             "liveness", "liveness_checks", "contrast", "bars", "outcome", "deployed_stop",
             "gap_diagnostics", "power_disclosure", "hashes"}, set(report.keys()))
        self.assertEqual(["mean_delta_stop_ge_0.5", "diff_ge_1.0", "diff_bootstrap_ci_low_gt_0",
                          "auc_neg_gap_ge_0.55", "deployed_stop_bootstrap_ci_low_gt_0"],
                         list(report["bars"].keys()))
        self.assertTrue(all(report["bars"].values()))
        self.assertEqual(49120, report["outcome"]["bootstrap_diff"]["seed"])
        self.assertEqual(49121, report["deployed_stop"]["bootstrap"]["seed"])
        for key in ("observed_se_diff", "welch_normal_ci95", "mde80_diff"):
            self.assertIn(key, report["power_disclosure"])
        self.assertEqual(mod.BAR_AUC, 0.55)
        self.assertEqual(mod.BAR_MEAN_STOP, 0.5)
        self.assertEqual(mod.BAR_DIFF, 1.0)

    def test_filter_reject_and_auc_degenerate_case(self):
        doc = fx.make_outcome_doc(delta_mode="small")
        report, code, early = mod.analyse(doc)
        self.assertIsNone(early)
        self.assertEqual(("FILTER_REJECT", 3), (report["verdict"], code))
        self.assertFalse(report["bars"]["mean_delta_stop_ge_0.5"])
        self.assertFalse(report["bars"]["diff_ge_1.0"])
        # Inverted delta signs: contrast classes present, AUC = 0 -> FILTER_REJECT with AUC bar false.
        doc2 = fx.make_outcome_doc()
        for row in doc2["rows"]:
            row["stopWorlds"], row["actWorlds"] = row["actWorlds"], row["stopWorlds"]
        report2, code2, early2 = mod.analyse(doc2)
        self.assertIsNone(early2)
        self.assertEqual(("FILTER_REJECT", 3), (report2["verdict"], code2))
        self.assertEqual(0.0, report2["gap_diagnostics"]["auc_neg_gap_for_delta_gt_0"])
        self.assertFalse(report2["bars"]["auc_neg_gap_ge_0.55"])

    def test_void_liveness_contrast_and_policy_stop(self):
        all_pos = fx.make_outcome_doc(delta_mode="all_positive")
        report, code, early = mod.analyse(all_pos)
        self.assertEqual((None, 1), (report, code))
        self.assertFalse(early["contrast_checks"]["n_nonpos_delta_ge_20"])
        seats = fx.make_outcome_doc()
        for row in seats["rows"]:
            row["seat"] = 0
        report, code, early = mod.analyse(seats)
        self.assertEqual((None, 1), (report, code))
        self.assertFalse(early["liveness_checks"]["seat1_ge_20"])
        bad = fx.make_outcome_doc()
        bad["counters"]["policyStopMenus"] = 1
        with self.assertRaises(mod.ValidationError):
            mod.analyse(bad)
        bad = fx.make_outcome_doc()
        bad["counters"]["forceUseFailures"] = 1
        with self.assertRaises(mod.ValidationError):
            mod.analyse(bad)
        small = fx.make_outcome_doc(positions=240, n_stop=10)
        # small n_act=230, n_stop=10 -> contrast n_stop_ge_20 fails -> VOID
        report, code, early = mod.analyse(small)
        self.assertEqual((None, 1), (report, code))

    def test_main_void_no_output_existing_refusal_and_prefix(self):
        doc = fx.make_outcome_doc(delta_mode="small")
        outcome = os.path.join(self.dir, "outcome.json")
        fx.write_json(outcome, doc)
        out = os.path.join(self.dir, "validate.json")
        argv = ["x", "--outcome", outcome, "--out", out]
        with mock.patch.object(sys, "argv", argv):
            code = mod.main()
        self.assertEqual(3, code)
        self.assertTrue(os.path.exists(out))
        with mock.patch.object(sys, "argv", argv):
            self.assertEqual(1, mod.main())
        void_out = os.path.join(self.dir, "void.json")
        bad = os.path.join(self.dir, "bad.json")
        fx.write_json(bad, fx.make_outcome_doc(delta_mode="all_positive"))
        with mock.patch.object(sys, "argv", ["x", "--outcome", bad, "--out", void_out]):
            self.assertEqual(1, mod.main())
        self.assertFalse(os.path.exists(void_out))
        with self.assertRaises(SystemExit):
            mod.check_c_out("C:/tmp/outside.json")


if __name__ == "__main__":
    unittest.main()
