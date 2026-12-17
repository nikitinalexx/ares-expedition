"""Round 30 blue_stop_outcome2_validate tests (locked schema/weighted AUC/power/verdicts)."""
import copy
import json
import os
import shutil
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import blue_stop_outcome2_common as common  # noqa: E402
import blue_stop_outcome2_fixtures as fx  # noqa: E402
import blue_stop_outcome2_validate as mod  # noqa: E402


class Outcome2ValidateTest(unittest.TestCase):
    def setUp(self):
        self.base = "C:/ares/tmp/coplan30/tests/blue_stop_outcome2_validate"
        if os.path.exists(self.base):
            shutil.rmtree(self.base)
        os.makedirs(self.base, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.base, ignore_errors=True)
        parent = os.path.dirname(self.base)
        if os.path.isdir(parent) and not os.listdir(parent):
            os.rmdir(parent)

    def test_go_report_schema_bars_weighted_auc_power(self):
        doc = fx.make_locked("go")
        report, code, early = mod.analyse(doc, "outcome.json", "sha")
        self.assertIsNone(early)
        self.assertEqual(("TEACHER_GO", 0), (report["verdict"], code))
        self.assertEqual(
            {"type", "schema", "verdict", "code", "outcome_path", "outcome_sha256", "estimand", "config",
             "capture_diagnostics", "stratum_liveness", "liveness", "liveness_checks", "contrast",
             "bars", "outcome", "deployed_stop", "gap_diagnostics", "power_disclosure", "hashes"},
            set(report.keys()))
        self.assertEqual(1600, report["outcome"]["n_stop"] + report["outcome"]["n_act"])
        self.assertEqual(1200, report["outcome"]["n_stop"])
        self.assertEqual(400, report["outcome"]["n_act"])
        self.assertAlmostEqual(1.0, report["outcome"]["mean_delta_stop"])
        self.assertAlmostEqual(-1.0, report["outcome"]["mean_delta_act"])
        self.assertAlmostEqual(2.0, report["outcome"]["diff"])
        self.assertEqual(49220, report["outcome"]["bootstrap_diff"]["seed"])
        self.assertEqual(49221, report["deployed_stop"]["bootstrap"]["seed"])
        self.assertAlmostEqual(1.0, report["gap_diagnostics"]["auc_prevalence_weighted_neg_gap"])
        self.assertAlmostEqual(common.W_STOP, report["gap_diagnostics"]["auc_weights"]["stop_row_weight"])
        self.assertEqual(list(report["bars"].keys()), [
            "mean_delta_stop_ge_0.5", "diff_ge_1.0", "diff_bootstrap_ci_low_gt_0",
            "auc_prevalence_weighted_neg_gap_ge_0.55", "deployed_stop_bootstrap_ci_low_gt_0"])
        self.assertTrue(all(report["bars"].values()))
        self.assertEqual(list(report["liveness_checks"].keys()), [
            "rows_eq_1600", "stop_rows_eq_1200", "act_rows_eq_400", "stop_seat0_ge_20",
            "stop_seat1_ge_20", "stop_turn_le_8_ge_20", "stop_turn_ge_9_ge_20", "act_seat0_ge_20",
            "act_seat1_ge_20", "act_turn_le_8_ge_20", "act_turn_ge_9_ge_20", "global_seat0_ge_20",
            "global_seat1_ge_20", "global_turn_le_8_ge_20", "global_turn_ge_9_ge_20"])
        self.assertEqual(report["contrast"]["tautology_ids"],
                         ["n_stop_ge_20", "n_act_ge_20", "n_deployed_stop_ge_20"])
        pre = report["power_disclosure"]["pre_registered"]
        self.assertEqual(3, len(pre["rows"]))
        self.assertEqual("not_closed_form_not_claimed", pre["all_five_bars_power"])
        self.assertEqual("post_result_diagnostic_not_used_for_verdict",
                         report["power_disclosure"]["observed_post_result"]["label"])

    def test_filter_reject_and_voids(self):
        filter_doc = fx.make_locked("filter")
        report, code, early = mod.analyse(filter_doc)
        self.assertIsNone(early)
        self.assertEqual(("FILTER_REJECT", 3), (report["verdict"], code))
        self.assertFalse(report["bars"]["mean_delta_stop_ge_0.5"])
        self.assertFalse(report["bars"]["diff_ge_1.0"])
        self.assertTrue(report["bars"]["auc_prevalence_weighted_neg_gap_ge_0.55"])
        # liveness VOID
        seats = fx.make_locked("all_seat0")
        report, code, early = mod.analyse(seats)
        self.assertEqual((None, 1), (report, code))
        self.assertEqual("liveness", early["stage"])
        # contrast / weighted class degeneracy VOID
        all_pos = fx.make_locked("all_positive")
        report, code, early = mod.analyse(all_pos)
        self.assertEqual((None, 1), (report, code))
        self.assertEqual("contrast", early["stage"])
        # schema/config VOID: smoke and old coplan29 rejected
        smoke = fx.make_smoke()
        with self.assertRaises(common.ValidationError):
            mod.analyse(smoke)
        with self.assertRaises(common.ValidationError):
            mod.analyse({"type": "vstop"})
        # mutation of formula/identity rejected
        bad = copy.deepcopy(fx.make_locked("go"))
        bad["rows"][0]["worldSeeds"][0] += 1
        with self.assertRaises(common.ValidationError):
            mod.analyse(bad)

    def test_main_void_no_output_and_refusal(self):
        smoke_path = os.path.join(self.base, "smoke.json")
        with open(smoke_path, "w", encoding="utf-8") as handle:
            json.dump(fx.make_smoke(), handle)
        out = os.path.join(self.base, "void.json")
        argv = ["x", "--outcome", smoke_path, "--out", out]
        with mock.patch.object(sys, "argv", argv):
            self.assertEqual(1, mod.main())
        self.assertFalse(os.path.exists(out))
        self.assertFalse(os.path.exists(out + ".tmp"))
        # existing output/tmp refusal
        with open(out, "w", encoding="utf-8") as handle:
            handle.write("x")
        with mock.patch.object(sys, "argv", argv):
            self.assertEqual(1, mod.main())
        with self.assertRaises(SystemExit):
            mod.check_c_out("C:/ares/tmp/coplan29/out.json")


if __name__ == "__main__":
    unittest.main()
