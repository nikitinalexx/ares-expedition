"""Round 29 blue policy head trainer refusal/linkage tests."""
import argparse
import copy
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import blue_stop_common as common  # noqa: E402
import blue_stop_fixtures as fx  # noqa: E402
import train_blue_stop_policy as mod  # noqa: E402

PARENT_POLICY = "C:/ares/bundles/zero_world/models/policy"


class TrainerTest(unittest.TestCase):
    def setUp(self):
        os.makedirs(common.PREFIX, exist_ok=True)
        self.dir = tempfile.mkdtemp(dir=common.PREFIX, prefix="test_train_")
        self.orig_outcome_path = mod.OUTCOME_PATH
        self.flags = fx.make_flags()

    def tearDown(self):
        mod.OUTCOME_PATH = self.orig_outcome_path
        shutil.rmtree(self.dir, ignore_errors=True)

    def make_args(self, doc=None):
        doc = doc or fx.make_label_doc(n_train=3, n_val=3, n_test=3)
        # make both candidates featureless so the parent never predicts STOP on VAL/TEST (tie picks index0)
        for row in doc["rows"]:
            for f in row["menuFeatures"]:
                for i in range(len(f)):
                    f[i] = 0.0
        labels = os.path.join(self.dir, "labels.json")
        fx.write_json(labels, doc)
        lsha = fx.sha(labels)
        probe = os.path.join(self.dir, "probe.json")
        fx.write_json(probe, {"type": "blue_stop_probe", "schema": "blue_stop_probe_v1", "verdict": "GO",
                              "code": 0, "labels_path": labels, "file_sha256": lsha,
                              "liveness_checks": {"rows_ge_6000": True},
                              "contrast_checks": {"total_n_stop_ge_100": True}})
        outcome = os.path.join(self.dir, "outcome.json")
        fx.write_json(outcome, {"dummy": 1})
        mod.OUTCOME_PATH = outcome
        outcome_report = os.path.join(self.dir, "outcome_report.json")
        fx.write_json(outcome_report, {
            "type": "blue_stop_outcome_validate", "schema": "blue_stop_outcome_validate_v1",
            "verdict": "TEACHER_GO", "code": 0,
            "config": {"positions": 240, "worlds": 16, "seed0": 4910000, "minTurn": 1, "maxTurn": 20,
                       "threads": 14},
            "outcome_sha256": fx.sha(outcome), "bars": {"all": True}})
        preflight = os.path.join(self.dir, "preflight.json")
        fx.write_json(preflight, fx.make_prevalence_doc())
        out = os.path.join(self.dir, "candidate")
        return argparse.Namespace(
            labels=labels, probe=probe, outcome_report=outcome_report, parent_policy=PARENT_POLICY,
            out=out, preflight=preflight, seed=1, epochs=10, lr=1e-3, weight_decay=1e-2, batch=64)

    def test_refusal_matrix_leaves_no_output(self):
        base = self.make_args()
        cases = []
        a = copy.copy(base)
        a.epochs = 9
        cases.append(a)
        a = copy.copy(base)
        a.labels = os.path.join(self.dir, "missing.json")
        cases.append(a)
        # probe verdict NO_GO
        with open(base.probe, encoding="utf-8") as handle:
            probe = json.load(handle)
        bad_probe = os.path.join(self.dir, "bad_probe.json")
        bp = copy.deepcopy(probe)
        bp["verdict"] = "FILTER_REJECT"
        fx.write_json(bad_probe, bp)
        a = copy.copy(base)
        a.probe = bad_probe
        cases.append(a)
        # probe hash mismatch
        bp2 = copy.deepcopy(probe)
        bp2["file_sha256"] = "deadbeef"
        bad_probe2 = os.path.join(self.dir, "bad_probe2.json")
        fx.write_json(bad_probe2, bp2)
        a = copy.copy(base)
        a.probe = bad_probe2
        cases.append(a)
        # outcome verdict FILTER_REJECT
        with open(base.outcome_report, encoding="utf-8") as handle:
            rep = json.load(handle)
        bad_rep = os.path.join(self.dir, "bad_rep.json")
        br = copy.deepcopy(rep)
        br["verdict"] = "FILTER_REJECT"
        fx.write_json(bad_rep, br)
        a = copy.copy(base)
        a.outcome_report = bad_rep
        cases.append(a)
        # outcome hash mismatch
        br2 = copy.deepcopy(rep)
        br2["outcome_sha256"] = "deadbeef"
        bad_rep2 = os.path.join(self.dir, "bad_rep2.json")
        fx.write_json(bad_rep2, br2)
        a = copy.copy(base)
        a.outcome_report = bad_rep2
        cases.append(a)
        # preflight premise nonzero
        bad_pf = os.path.join(self.dir, "bad_pf.json")
        fx.write_json(bad_pf, fx.make_prevalence_doc(parent_stop=1))
        a = copy.copy(base)
        a.preflight = bad_pf
        cases.append(a)
        for case in cases:
            with self.assertRaises(SystemExit):
                mod.train_and_export(case)
            self.assertFalse(os.path.exists(case.out))
            self.assertFalse(os.path.exists(case.out + ".tmp"))
        # existing output refusal
        os.makedirs(base.out)
        with self.assertRaises(SystemExit):
            mod.train_and_export(base)
        shutil.rmtree(base.out, ignore_errors=True)

    def test_success_export_structure_and_lineage(self):
        args = self.make_args()
        self.assertEqual(0, mod.train_and_export(args))
        self.assertTrue(os.path.isdir(args.out))
        self.assertTrue(os.path.exists(os.path.join(args.out, "DONE")))
        self.assertTrue(os.path.exists(os.path.join(args.out, "blue_stop_metrics.json")))
        self.assertFalse(os.path.exists(os.path.join(args.out, "ce_metrics.json")))
        heads = sorted(d for d in os.listdir(args.out) if os.path.isdir(os.path.join(args.out, d)))
        self.assertEqual(14, len(heads))
        self.assertEqual(sorted(mod.POLICY_DIRS if hasattr(mod, "POLICY_DIRS") else heads), sorted(heads))
        with open(os.path.join(args.out, "MODEL_INFO.json"), encoding="utf-8") as handle:
            info = json.load(handle)
        self.assertEqual("train_blue_stop_policy", info["trainer"])
        self.assertEqual(common.PARENT_PREV, info["prev"])
        self.assertEqual(args.labels, info["data"])
        with open(os.path.join(args.out, "blue_stop_metrics.json"), encoding="utf-8") as handle:
            metrics = json.load(handle)
        self.assertEqual("blue_stop_policy_metrics", metrics["type"])
        self.assertEqual(10, len(metrics["history"]))
        self.assertEqual(1, metrics["schema"])
        self.assertLessEqual(metrics["forward_equivalence_max_abs_diff"], 1e-4)
        self.assertTrue(metrics["non_target_heads_byte_equal"])
        self.assertTrue(metrics["frozen_mean_std_equal"])
        self.assertNotEqual(metrics["parent_weightsSha256"], metrics["candidate_weightsSha256"])
        self.assertEqual(args.labels, metrics["labels_path"])
        self.assertEqual(fx.sha(args.probe), metrics["probe_sha256"])
        self.assertEqual(fx.sha(args.outcome_report), metrics["outcome_report_sha256"])


if __name__ == "__main__":
    unittest.main()
