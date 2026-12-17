"""Round 29 blue STOP fidelity screen tests (C.4/C.7)."""
import argparse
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
import blue_stop_common as common  # noqa: E402
import blue_stop_fixtures as fx  # noqa: E402
import blue_stop_screen as mod  # noqa: E402
import phase_model  # noqa: E402

PARENT_POLICY = "C:/ares/bundles/zero_world/models/policy"


def make_screen_labels():
    doc = fx.make_label_doc(n_train=3, n_val=3, n_test=600, stop_every=2)
    for row in doc["rows"]:
        obs = [0.0] * common.OBS_SIZE
        if row["labelStop"]:
            obs[0] = 1.0
        row["observation"] = obs
        feats = [[0.0] * common.CAND_FEATURES, [0.0] * common.CAND_FEATURES]
        feats[0][1] = 1.0
        feats[1][0] = 1.0
        row["menuFeatures"] = feats
    return doc


def make_candidate(root_dir, mode="good"):
    parent_meta, parent_params = phase_model.load_exported(os.path.join(PARENT_POLICY, common.TYPE))
    sub = tempfile.mkdtemp(dir=root_dir, prefix="cand_%s_" % mode)
    candidate = os.path.join(sub, "candidate")
    shutil.copytree(PARENT_POLICY, candidate)
    for f in ("ce_metrics.json",):
        p = os.path.join(candidate, f)
        if os.path.exists(p):
            os.remove(p)
    head = os.path.join(candidate, common.TYPE)
    if os.path.isdir(head):
        shutil.rmtree(head)
    params = {k: np.array(v, dtype=np.float64, copy=True) for k, v in parent_params.items()}
    for key in ("w_obs", "b_obs", "w_cand", "w_mid", "b_mid", "w_out", "b_out"):
        params[key][...] = 0.0
    if mode == "good":
        params["w_obs"][1, 0] = 1.0
        params["w_cand"][0, 0] = 1.0
        params["w_mid"][0, 0] = 1.0
        params["w_mid"][0, 1] = 1.0
        params["b_mid"][0] = -1.5
        params["w_out"][0] = 10.0
    meta = phase_model.export_from_arrays(head, common.BLUE_SCHEMA_HASH, common.OBS_SIZE,
                                          common.CAND_FEATURES, common.BLUE_HIDDEN, common.BLUE_CLIP,
                                          params, reference=None, decision_type=common.TYPE,
                                          model_hash_value=common.BLUE_MODEL_HASH)
    return candidate, meta, parent_meta, parent_params, params


class ScreenTest(unittest.TestCase):
    def setUp(self):
        os.makedirs(common.PREFIX, exist_ok=True)
        self.dir = tempfile.mkdtemp(dir=common.PREFIX, prefix="test_screen_")
        self.orig_outcome_path = mod.OUTCOME_PATH
        self.args, self.labels_doc, self.candidate = self.make_case()

    def tearDown(self):
        mod.OUTCOME_PATH = self.orig_outcome_path
        shutil.rmtree(self.dir, ignore_errors=True)

    def make_case(self, mode="good"):
        labels_doc = make_screen_labels()
        labels = os.path.join(self.dir, "labels.json")
        fx.write_json(labels, labels_doc)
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
                       "threads": 14}, "outcome_sha256": fx.sha(outcome), "bars": {"all": True}})
        preflight = os.path.join(self.dir, "preflight.json")
        fx.write_json(preflight, fx.make_prevalence_doc())
        candidate, cmeta, pmeta, pparams, cparams = make_candidate(self.dir, mode=mode)
        rows = labels_doc["rows"]
        manifest = common.split_manifest(rows)
        splits = common.split_indices(rows)
        val_idx = splits["val"]
        pmeta_loaded, pparams_loaded = phase_model.load_exported(os.path.join(PARENT_POLICY, common.TYPE))
        cmeta_loaded, cparams_loaded = phase_model.load_exported(os.path.join(candidate, common.TYPE))
        pval = mod.val_pair_loss(pmeta_loaded, pparams_loaded, rows, val_idx)
        cval = mod.val_pair_loss(cmeta_loaded, cparams_loaded, rows, val_idx)
        metrics = {
            "type": "blue_stop_policy_metrics", "schema": 1, "trainer": "train_blue_stop_policy",
            "objective": "binary_blue_stop_vs_best_act_logistic", "labels_path": labels,
            "label_sha256": lsha, "probe_path": probe, "probe_sha256": fx.sha(probe),
            "probe_verdict": "GO", "probe_code": 0, "outcome_report_path": outcome_report,
            "outcome_report_sha256": fx.sha(outcome_report), "outcome_path": outcome,
            "outcome_sha256": fx.sha(outcome), "outcome_verdict": "TEACHER_GO", "outcome_code": 0,
            "preflight_path": preflight, "gap_kind": "matched_symmetric_stop", "gap_threshold": 0.0,
            "hyperparams": mod.LOCKED_HYPER, "split_manifest": manifest,
            "model": {"decisionType": cmeta_loaded["decisionType"], "modelHash": cmeta_loaded["modelHash"],
                      "schemaHash": cmeta_loaded["schemaHash"], "obsSize": cmeta_loaded["obsSize"],
                      "candFeatures": cmeta_loaded["candFeatures"], "hidden": cmeta_loaded["hidden"],
                      "clip": cmeta_loaded["clip"], "weightsCount": cmeta_loaded["weightsCount"],
                      "weightsSha256": cmeta_loaded["weightsSha256"]},
            "parent_weightsSha256": pmeta_loaded["weightsSha256"],
            "candidate_weightsSha256": cmeta_loaded["weightsSha256"],
            "parent_heads_tree_sha256": mod.heads_tree_hash(PARENT_POLICY),
            "parent_heads_tree_sha256_before": mod.heads_tree_hash(PARENT_POLICY),
            "candidate_heads_tree_sha256": mod.heads_tree_hash(candidate),
            "non_target_heads_byte_equal": True, "frozen_mean_std_equal": True,
            "parent_val_loss": pval, "candidate_val_loss": cval,
            "history": [{"epoch": e, "train_loss": 0.5, "val_loss": 0.5} for e in range(1, 11)],
            "best_epoch": 1, "forward_equivalence_max_abs_diff": 0.0,
        }
        fx.write_json(os.path.join(candidate, "blue_stop_metrics.json"), metrics)
        fx.write_json(os.path.join(candidate, "MODEL_INFO.json"), {
            "trainer": "train_blue_stop_policy", "objective": "binary_blue_stop_vs_best_act_logistic",
            "type": common.TYPE, "decision_type": common.TYPE, "data": labels, "base": PARENT_POLICY,
            "schemaHash": common.BLUE_SCHEMA_HASH, "modelHash": common.BLUE_MODEL_HASH,
            "gap_kind": "matched_symmetric_stop", "gap_threshold": 0.0, "prev": common.PARENT_PREV,
            "probe_path": probe, "probe_sha256": fx.sha(probe),
            "outcome_report_path": outcome_report, "outcome_report_sha256": fx.sha(outcome_report),
            "outcome_sha256": fx.sha(outcome), "preflight_path": preflight,
            "seed": 1, "epochs": 10, "lr": 1e-3, "weight_decay": 1e-2, "batch": 64, "best_epoch": 1,
            "c4_disclosure": "under fixed gate",
        })
        with open(os.path.join(candidate, "DONE"), "w", encoding="utf-8") as handle:
            handle.write("done\n")
        args = argparse.Namespace(labels=labels, probe=probe, outcome_report=outcome_report,
                                  parent_policy=PARENT_POLICY, candidate_policy=candidate,
                                  preflight=preflight, out=os.path.join(self.dir, "screen.json"))
        return args, labels_doc, candidate

    def test_go_report_and_nonstop_bars(self):
        report, code = mod.screen(self.args)
        self.assertEqual(("GO", 0), (report["verdict"], code))
        self.assertEqual(
            {"type", "schema", "verdict", "code", "labels_path", "label_sha256", "probe_path",
             "probe_sha256", "outcome_report_path", "outcome_report_sha256", "test_rows",
             "test_stop_count", "teacher_stop_share_test", "teacher_stop_share_overall", "precision",
             "precision_floor", "recall", "f1", "candidate_stop_count", "candidate_stop_rate", "flips",
             "confusion", "val_pair_loss", "nonstop", "checks", "split_manifest", "hashes"},
            set(report.keys()))
        self.assertEqual(1.0, report["precision"])
        self.assertEqual(1.0, report["recall"])
        self.assertEqual(1.0, report["nonstop"]["nonstop_parent_top1_agreement"])
        self.assertEqual(0.0, report["nonstop"]["extra_stop_rate_on_teacher_act"])
        self.assertTrue(all(report["checks"].values()))
        self.assertEqual({"tp", "fp", "fn", "tn"}, set(report["confusion"].keys()))
        # output refusal
        with mock.patch.object(sys, "argv", [
                "x", "--labels", self.args.labels, "--probe", self.args.probe,
                "--outcome-report", self.args.outcome_report, "--parent-policy", self.args.parent_policy,
                "--candidate-policy", self.args.candidate_policy, "--preflight", self.args.preflight,
                "--out", self.args.out]):
            self.assertEqual(0, mod.main())
            self.assertEqual(1, mod.main())

    def test_no_go_and_void_paths(self):
        args, _, _ = self.make_case(mode="no_stop")
        report, code = mod.screen(args)
        self.assertEqual(("NO_GO", 3), (report["verdict"], code))
        self.assertFalse(report["checks"]["candidate_test_stop_count_ge_20"])
        # VOID on probe hash mismatch, no output
        with open(args.probe, encoding="utf-8") as handle:
            probe = json.load(handle)
        probe["file_sha256"] = "deadbeef"
        fx.write_json(args.probe, probe)
        out = os.path.join(self.dir, "void.json")
        argv = ["x", "--labels", args.labels, "--probe", args.probe, "--outcome-report", args.outcome_report,
                "--parent-policy", args.parent_policy, "--candidate-policy", args.candidate_policy,
                "--preflight", args.preflight, "--out", out]
        with mock.patch.object(sys, "argv", argv):
            self.assertEqual(1, mod.main())
        self.assertFalse(os.path.exists(out))
        with self.assertRaises(SystemExit):
            mod.check_c_out("C:/tmp/outside.json")


if __name__ == "__main__":
    unittest.main()
