"""Round 29 C.8 build_bundle.py contract tests."""
import copy
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ML = os.path.dirname(HERE)
sys.path.insert(0, ML)
sys.path.insert(0, HERE)
import blue_stop_common as common  # noqa: E402
import blue_stop_fixtures as fx  # noqa: E402
import phase_model  # noqa: E402
import numpy as np  # noqa: E402

BUILD_PATH = "C:/ares/tmp/coplan29/build_bundle.py"
spec = importlib.util.spec_from_file_location("build_bundle_bluestop_mod", BUILD_PATH)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

PARENT_BUNDLE = "C:/ares/bundles/zero_world"
PARENT_POLICY = PARENT_BUNDLE + "/models/policy"


def make_reports(root):
    labels = os.path.join(root, "labels.json")
    outcome = os.path.join(root, "outcome.json")
    probe = os.path.join(root, "probe.json")
    outcome_report = os.path.join(root, "outcome_report.json")
    screen = os.path.join(root, "screen.json")
    fx.write_json(labels, {"dummy": 1})
    fx.write_json(outcome, {"dummy": 2})
    fx.write_json(probe, {"type": "blue_stop_probe", "schema": "blue_stop_probe_v1", "verdict": "GO",
                          "code": 0, "file_sha256": fx.sha(labels)})
    fx.write_json(outcome_report, {"type": "blue_stop_outcome_validate",
                                   "schema": "blue_stop_outcome_validate_v1",
                                   "verdict": "TEACHER_GO", "code": 0,
                                   "outcome_sha256": fx.sha(outcome)})
    screen_doc = {
        "type": "blue_stop_screen", "schema": "blue_stop_screen_v1", "verdict": "GO", "code": 0,
        "labels_path": labels, "probe_path": probe, "outcome_report_path": outcome_report,
        "hashes": {"label_sha256": fx.sha(labels), "probe_sha256": fx.sha(probe),
                   "outcome_report_sha256": fx.sha(outcome_report), "outcome_sha256": fx.sha(outcome)},
        "checks": {"ok": True},
    }
    fx.write_json(screen, screen_doc)
    return {"labels_path": labels, "outcome_path": outcome, "probe_path": probe,
            "outcome_report_path": outcome_report, "screen_path": screen}


def make_candidate(root):
    candidate = os.path.join(root, "candidate_policy")
    shutil.copytree(PARENT_POLICY, candidate)
    meta, params = phase_model.load_exported(os.path.join(candidate, common.TYPE))
    params = {k: np.array(v, dtype=np.float64, copy=True) for k, v in params.items()}
    params["b_out"][0] += 1.25
    head = os.path.join(candidate, common.TYPE)
    shutil.rmtree(head)
    phase_model.export_from_arrays(head, common.BLUE_SCHEMA_HASH, common.OBS_SIZE, common.CAND_FEATURES,
                                   common.BLUE_HIDDEN, common.BLUE_CLIP, params, reference=None,
                                   decision_type=common.TYPE, model_hash_value=common.BLUE_MODEL_HASH)
    return candidate


class BuildBundleTest(unittest.TestCase):
    def setUp(self):
        os.makedirs(common.PREFIX, exist_ok=True)
        self.dir = tempfile.mkdtemp(dir=common.PREFIX, prefix="test_build_")
        self.paths = make_reports(self.dir)
        self.candidate = make_candidate(self.dir)
        self.out = os.path.join(self.dir, "out_bundle")
        self.report = os.path.join(self.dir, "bundle_build.json")
        self.tmp = os.path.join(self.dir, "tmp")
        self.classes = os.path.join(self.dir, "classes")
        os.makedirs(self.classes)
        with open(os.path.join(self.classes, "A.class"), "wb") as handle:
            handle.write(b"x")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def call(self, **overrides):
        kwargs = dict(parent_bundle=PARENT_BUNDLE, candidate_policy=self.candidate,
                      out_bundle=self.out, report_path=self.report, tmp_dir=self.tmp,
                      cp="cp", engine_base_commit="deadbeef", classes_root=self.classes)
        kwargs.update(self.paths)
        kwargs.update(overrides)
        return mod.build_bundle(**kwargs)

    def test_full_build_and_refusals(self):
        parent_tree = mod.tree_hash(PARENT_BUNDLE)
        report = self.call()
        self.assertEqual(parent_tree, report["parent_tree_sha256_after"])
        self.assertTrue(os.path.isdir(self.out))
        self.assertTrue(os.path.exists(self.report))
        self.assertEqual("deadbeef", report["engine_base_commit"])
        self.assertEqual(16, len(report["flags"]))
        for key in mod.MODEL_FLAG_KEYS:
            self.assertTrue(report["flags"][key].startswith("C:/ares/bundles/zero_world_bluestop/models/"))
        self.assertEqual(self.candidate, report["built_from"]["policy"])
        self.assertEqual("zero", report["lineage"]["name"])
        self.assertEqual(9, report["lineage"]["cycle"])
        self.assertEqual(9, report["laps"])
        with open(os.path.join(self.out, "RUN.json"), encoding="utf-8") as handle:
            run = json.load(handle)
        self.assertEqual("fb944acb", run["zero_world_stored_commit"])
        self.assertEqual(self.candidate, run["built_from"]["policy"])
        self.assertTrue(report["non_target_heads_byte_equal"])
        self.assertTrue(report["value_phase_mulligan_byte_equal"])
        # refusal existing bundle / report
        with self.assertRaises(SystemExit):
            self.call()
        # refuse non-GO screen before creating anything
        bad_screen = os.path.join(self.dir, "bad_screen.json")
        with open(self.paths["screen_path"], encoding="utf-8") as handle:
            sd = json.load(handle)
        sd2 = copy.deepcopy(sd)
        sd2["verdict"] = "NO_GO"
        sd2["code"] = 3
        fx.write_json(bad_screen, sd2)
        out2 = os.path.join(self.dir, "out2")
        with self.assertRaises(SystemExit):
            self.call(out_bundle=out2, report_path=os.path.join(self.dir, "r2.json"),
                      screen_path=bad_screen)
        self.assertFalse(os.path.exists(out2))
        # refuse probe hash mismatch
        bad_probe = os.path.join(self.dir, "bad_probe.json")
        fx.write_json(bad_probe, {"type": "blue_stop_probe", "schema": "blue_stop_probe_v1",
                                  "verdict": "GO", "code": 0, "file_sha256": "deadbeef"})
        with self.assertRaises(SystemExit):
            self.call(out_bundle=out2, report_path=os.path.join(self.dir, "r3.json"),
                      probe_path=bad_probe)

    def test_failure_archives_partial_and_leaves_zero_world_intact(self):
        parent_tree = mod.tree_hash(PARENT_BUNDLE)
        with mock.patch.object(mod, "dirs_byte_equal", return_value=False):
            with self.assertRaises(SystemExit):
                self.call()
        self.assertFalse(os.path.exists(self.out))
        partial = os.path.join(self.tmp, "out_bundle_partial_attempt1")
        self.assertTrue(os.path.exists(partial))
        self.assertFalse(os.path.exists(self.report))
        self.assertEqual(parent_tree, mod.tree_hash(PARENT_BUNDLE))


if __name__ == "__main__":
    unittest.main()
