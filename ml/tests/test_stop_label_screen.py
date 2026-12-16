"""Round 21 held-out STOP/ACT policy screen tests (GO / NO_GO / VOID, manifest, bootstrap, refusals)."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import phase_model  # noqa: E402
import stop_label_common as common  # noqa: E402
import stop_label_screen as screen  # noqa: E402

BASE_DIR = "C:/ares/tmp/coplan21"


def keys_for_split(split, n, start=1):
    out = []
    k = start
    while len(out) < n:
        if common.split_name(k) == split:
            out.append(k)
        k += 1
    return out


def make_head(root, w_obs_feature):
    os.makedirs(root, exist_ok=True)
    params = {
        "mean": np.zeros(1282, dtype=np.float32), "std": np.ones(1282, dtype=np.float32),
        "w_obs": np.zeros((256, 1282), dtype=np.float32),
        "b_obs": np.zeros(256, dtype=np.float32),
        "w_cand": np.zeros((256, 269), dtype=np.float32),
        "w_mid": np.zeros((128, 256), dtype=np.float32),
        "b_mid": np.zeros(128, dtype=np.float32),
        "w_out": np.zeros(128, dtype=np.float32),
        "b_out": np.zeros(1, dtype=np.float32),
    }
    params["w_obs"][0, 0] = float(w_obs_feature)
    params["w_cand"][0, 0] = 1.0  # ACT feature0=1, STOP feature0=0
    params["w_mid"][0, 0] = 1.0
    params["w_out"][0] = 1.0
    phase_model.export_from_arrays(os.path.join(root, "BUILD_CARD"), "6c7f954ec4d05e94", 1282, 269,
                                   [256, 128], 5.0, params, {"dummy": True}, decision_type="BUILD_CARD",
                                   model_hash_value="2773f40e76a04475")


def make_labels(n_stop_test=20, n_test_total=130, n_val=100, n_train=400, stop_delta=4.0):
    rows = []
    test_keys = keys_for_split("test", n_test_total)
    val_keys = keys_for_split("val", n_val)
    train_keys = keys_for_split("train", n_train)
    all_keys = [("train", k) for k in train_keys] + [("val", k) for k in val_keys] + \
               [("test", k) for k in test_keys]
    for i, (split, key) in enumerate(all_keys):
        stop_state = split == "test" and i >= len(all_keys) - n_stop_test
        # candidate head predicts STOP iff observation[0] < -1; parent ignores observation -> always ACT.
        obs0 = -2.0 if stop_state else 1.0
        obs = [0.0] * 1282
        obs[0] = obs0
        feats = [[0.0] * 269, [0.0] * 269]
        feats[1][0] = 1.0  # ACT candidate feature0=1; STOP candidate index0 feature0=0
        delta = stop_delta if stop_state else -1.0
        stop = [1.0 + delta] * 8
        act = [1.0] * 8
        rows.append({
            "positionKey": int(key), "turn": 5, "seat": i % 2, "count": 2,
            "menuIds": [65535, 10], "menuFeatures": feats,
            "deployedChosenIndex": 1, "deployedChosenId": 10, "stopIndex": 0,
            "stopWorlds": stop, "actWorlds": act, "worldSeeds": list(range(8)),
            "observation": obs, "type": "BUILD_CARD",
        })
    return rows


class StopLabelScreenTest(unittest.TestCase):

    def setUp(self):
        os.makedirs(BASE_DIR, exist_ok=True)
        self.tmp = tempfile.mkdtemp(prefix="testscreen_", dir=BASE_DIR)
        self.parent = os.path.join(self.tmp, "parent_policy")
        self.candidate = os.path.join(self.tmp, "candidate_policy")
        make_head(self.parent, 0.0)
        make_head(self.candidate, 1.0)
        self.rows = make_labels()
        self.labels = os.path.join(self.tmp, "labels.json")
        with open(self.labels, "w", encoding="utf-8") as handle:
            json.dump(self.rows, handle)
        self._write_metrics(self.rows)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _write_metrics(self, rows, manifest=None, parent_val=1.2, candidate_val=0.8):
        if manifest is None:
            manifest = common.split_manifest(common.validate_rows(rows, expected_worlds=8))
        with open(os.path.join(self.candidate, "stopq_metrics.json"), "w", encoding="utf-8") as handle:
            json.dump({"drop_threshold": 1.0, "split_manifest": manifest, "parent_val_ce": parent_val,
                       "candidate_val_ce": candidate_val}, handle)

    def _args(self, labels=None):
        return SimpleNamespace(labels=labels or self.labels, parent_policy=self.parent,
                               candidate_policy=self.candidate, bootstrap=4000, seed=39102,
                               out=os.path.join(self.tmp, "out.json"))

    def test_go_with_precision_gain_and_bootstrap(self):
        report, code = screen.screen(self._args())
        self.assertEqual(code, 0)
        self.assertEqual(report["verdict"], "GO")
        self.assertTrue(all(report["checks"].values()), report["checks"])
        self.assertEqual(report["test_states"], 130)
        self.assertEqual(report["parent_stop_count"], 0)
        self.assertEqual(report["candidate_stop_count"], 20)
        self.assertAlmostEqual(report["stop_rate"], 20 / 130)
        self.assertAlmostEqual(report["bootstrap"]["precision_point"], 4.0)
        self.assertAlmostEqual(report["bootstrap"]["expected_gain_point"], 80 / 130)
        self.assertGreater(report["bootstrap"]["precision_ci95_low"], 0.0)
        self.assertGreater(report["bootstrap"]["expected_gain_ci95_low"], 0.0)
        self.assertGreaterEqual(report["bootstrap"]["valid_precision_resamples"], 3800)

    def test_negative_delta_or_val_ce_failure_is_no_go_exit3(self):
        rows = make_labels(stop_delta=-0.5)
        labels = os.path.join(self.tmp, "bad_delta.json")
        with open(labels, "w", encoding="utf-8") as handle:
            json.dump(rows, handle)
        self._write_metrics(rows)
        report, code = screen.screen(self._args(labels))
        self.assertEqual(code, 3)
        self.assertEqual(report["verdict"], "NO_GO")
        self.assertFalse(report["checks"]["precision_point_ge_3.0"])
        # good labels but candidate val CE not lower than parent
        self._write_metrics(self.rows, candidate_val=1.5, parent_val=1.2)
        report, code = screen.screen(self._args())
        self.assertEqual((report["verdict"], code), ("NO_GO", 3))
        self.assertFalse(report["checks"]["candidate_val_ce_lt_parent"])

    def test_parent_stop_or_manifest_mismatch_or_void_test_floor_exit1(self):
        # parent predicts STOP when its w_obs also uses obs feature
        parent2 = os.path.join(self.tmp, "parent2")
        make_head(parent2, 1.0)
        args = self._args()
        args.parent_policy = parent2
        with self.assertRaises(common.ValidationError):
            screen.screen(args)
        # manifest mismatch
        manifest = common.split_manifest(common.validate_rows(self.rows, expected_worlds=8))
        manifest["sha256"] = "0" * 64
        self._write_metrics(self.rows, manifest=manifest)
        with self.assertRaises(common.ValidationError):
            screen.screen(self._args())
        # too few TEST states <120
        rows = make_labels(n_stop_test=5, n_test_total=50, n_val=20, n_train=50)
        labels = os.path.join(self.tmp, "small.json")
        with open(labels, "w", encoding="utf-8") as handle:
            json.dump(rows, handle)
        self._write_metrics(rows)
        with self.assertRaises(common.ValidationError):
            screen.screen(self._args(labels))

    def test_out_refusal_and_c_path_guard(self):
        out = os.path.join(self.tmp, "exists.json")
        with open(out, "w", encoding="utf-8") as handle:
            handle.write("precious")
        argv = ["stop_label_screen.py", "--labels", self.labels, "--parent-policy", self.parent,
                "--candidate-policy", self.candidate, "--out", out]
        with mock.patch.object(sys, "argv", argv):
            with self.assertRaises(SystemExit):
                screen.main()
        with open(out, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "precious")
        with self.assertRaises(SystemExit):
            screen.check_c_out("relative.json")
        with self.assertRaises(SystemExit):
            screen.check_c_out("D:/ares/tmp/x.json")


if __name__ == "__main__":
    unittest.main()
