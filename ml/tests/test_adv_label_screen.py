"""Round 22 STANDARD_ACTION held-out TEST screen tests."""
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
import adv_label_common as common  # noqa: E402
import adv_label_screen as screen  # noqa: E402
import phase_model  # noqa: E402

BASE_DIR = "C:/ares/tmp/coplan22"


def keys_for_split(split, n, start=1):
    out = []
    k = start
    while len(out) < n:
        if common.split_name(k) == split:
            out.append(k)
        k += 1
    return out


def preflight_doc(k=0, n=100):
    rate = k / float(n) if n > 0 else 0.0
    upper = (1.0 - 0.05 ** (1.0 / n)) if (k == 0 and n > 0) else 1.0
    by_type = {}
    for t in common.STOP_TYPES:
        by_type[t] = {"menus": n if t == "STANDARD_ACTION" else 0, "count1Menus": 0,
                      "countGe2Menus": n if t == "STANDARD_ACTION" else 0,
                      "parentStopArgmaxMenus": k if t == "STANDARD_ACTION" else 0,
                      "deployedStopChosenMenus": 0}
    return {"type": "parentstop", "games": 500, "seed": 42000, "threads": 14,
            "eligibleMenus": n, "count1StopOnlyMenus": 0, "parentStop0Menus": k,
            "deployedStop0Menus": 0, "parentStopRate": rate, "parentStop0Upper95": upper,
            "baseline_mode": "preflight_zero_consistency" if k == 0 else "shared_parity_baseline_change",
            "byType": by_type}


def make_head(root, obs_coef):
    params = {
        "mean": np.zeros(1282, dtype=np.float32), "std": np.ones(1282, dtype=np.float32),
        "w_obs": np.zeros((256, 1282), dtype=np.float32),
        "b_obs": np.zeros(256, dtype=np.float32),
        "w_cand": np.zeros((256, 20), dtype=np.float32),
        "w_mid": np.zeros((128, 256), dtype=np.float32),
        "b_mid": np.zeros(128, dtype=np.float32),
        "w_out": np.zeros(128, dtype=np.float32),
        "b_out": np.zeros(1, dtype=np.float32),
    }
    params["w_obs"][0, 0] = float(obs_coef)
    params["w_cand"][0, 0] = 1.0
    params["w_mid"][0, 0] = 1.0
    params["w_out"][0] = 1.0
    os.makedirs(root, exist_ok=True)
    meta = phase_model.export_from_arrays(os.path.join(root, "STANDARD_ACTION"), "0d05f00f83333ee9",
                                          1282, 20, [256, 128], 5.0, params, {"dummy": True},
                                          decision_type="STANDARD_ACTION", model_hash_value="cb4435f2c565373b")
    return meta, params


def make_row(key, obs0, delta, seat=0, turn=5):
    feats = [[0.0] * 20, [0.0] * 20]
    feats[1][0] = 1.0  # ACT candidate marker; STOP (id 0, index 0) features zero
    obs = [0.0] * 1282
    obs[0] = float(obs0)
    return {
        "positionKey": int(key), "turn": int(turn), "seat": int(seat), "count": 2,
        "menuIds": [0, 10], "menuFeatures": feats,
        "deployedChosenIndex": 1, "deployedChosenId": 10, "stopIndex": 0,
        "stopWorlds": [1.0 + float(delta)] * 16, "actWorlds": [1.0] * 16,
        "worldSeeds": list(range(16)), "observation": obs, "type": "STANDARD_ACTION",
    }


def make_labels(n_test_stop=20, n_test_total=130, n_val=20, n_train=50, stop_delta=4.0):
    rows = []
    for i, key in enumerate(keys_for_split("train", n_train)):
        rows.append(make_row(key, 2.0, -1.0, seat=i % 2, turn=4 if i % 2 == 0 else 10))
    for i, key in enumerate(keys_for_split("val", n_val)):
        rows.append(make_row(key, -2.0, stop_delta, seat=i % 2))
    for i, key in enumerate(keys_for_split("test", n_test_total)):
        if i < n_test_stop:
            rows.append(make_row(key, -2.0, stop_delta, seat=i % 2, turn=4 if i % 2 == 0 else 10))
        else:
            rows.append(make_row(key, 2.0, 0.0, seat=i % 2, turn=4 if i % 2 == 0 else 10))
    return rows


class AdvLabelScreenTest(unittest.TestCase):

    def setUp(self):
        os.makedirs(BASE_DIR, exist_ok=True)
        self.tmp = tempfile.mkdtemp(prefix="testadvs_", dir=BASE_DIR)
        self.parent = os.path.join(self.tmp, "parent_policy")
        self.candidate = os.path.join(self.tmp, "candidate_policy")
        self.pmeta, self.pparams = make_head(self.parent, 0.0)
        self.cmeta, self.cparams = make_head(self.candidate, 1.0)
        self.rows = make_labels()
        self.labels = os.path.join(self.tmp, "labels.json")
        with open(self.labels, "w", encoding="utf-8") as handle:
            json.dump(self.rows, handle)
        self.preflight = os.path.join(self.tmp, "preflight.json")
        with open(self.preflight, "w", encoding="utf-8") as handle:
            json.dump(preflight_doc(0), handle)
        self._write_metrics(self.rows)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _val_losses(self, rows):
        norm = common.validate_rows(rows, expected_worlds=16)
        val_idx = common.split_indices(norm)["val"]
        pv = screen.continuous_val_loss(self.pmeta, self.pparams, norm, val_idx)
        cv = screen.continuous_val_loss(self.cmeta, self.cparams, norm, val_idx)
        return pv, cv

    def _write_metrics(self, rows, manifest=None, metrics_dir=None, **overrides):
        pm, cp = self._val_losses(rows)
        if manifest is None:
            manifest = common.split_manifest(common.validate_rows(rows, expected_worlds=16))
        metrics = {
            "tau": 2.0, "clip_t": 3.0, "split_manifest": manifest,
            "parent_weightsSha256": self.pmeta["weightsSha256"],
            "candidate_weightsSha256": self.cmeta["weightsSha256"],
            "parent_heads_tree_sha256": screen.heads_tree_hash(self.parent),
            "candidate_heads_tree_sha256": screen.heads_tree_hash(self.candidate),
            "modelHash": "cb4435f2c565373b", "schemaHash": "0d05f00f83333ee9", "weightsCount": 369157,
            "parent_val_loss": pm, "candidate_val_loss": cp,
        }
        metrics.update(overrides)
        target_dir = metrics_dir or self.candidate
        with open(os.path.join(target_dir, "adv_metrics.json"), "w", encoding="utf-8") as handle:
            json.dump(metrics, handle)

    def _args(self, labels=None):
        return SimpleNamespace(labels=labels or self.labels, parent_policy=self.parent,
                               candidate_policy=self.candidate, preflight=self.preflight,
                               bootstrap=4000, seed=41102, out=os.path.join(self.tmp, "out.json"))

    def test_go_with_precision_gain_bootstrap_and_first_max_tie_break(self):
        report, code = screen.screen(self._args())
        self.assertEqual((report["verdict"], code), ("GO", 0), report["checks"])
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
        self.assertLess(report["candidate_val_loss"], report["parent_val_loss"])
        self.assertEqual(report["baseline_mode"], "preflight_zero_consistency")

    def test_no_go_negative_delta_and_worse_val_loss(self):
        rows = make_labels(stop_delta=-1.5)
        labels = os.path.join(self.tmp, "neg.json")
        with open(labels, "w", encoding="utf-8") as handle:
            json.dump(rows, handle)
        self._write_metrics(rows)
        report, code = screen.screen(self._args(labels))
        self.assertEqual((report["verdict"], code), ("NO_GO", 3))
        self.assertFalse(report["checks"]["precision_point_ge_3.0"])
        self.assertFalse(report["checks"]["expected_gain_point_ge_0.5"])
        # healthy deltas but parent predicts STOP on TEST -> VOID (metrics updated so we reach the check)
        parent2 = os.path.join(self.tmp, "parent2")
        p2meta, p2params = make_head(parent2, 1.0)
        norm = common.validate_rows(self.rows, expected_worlds=16)
        val_idx = common.split_indices(norm)["val"]
        pv2 = screen.continuous_val_loss(p2meta, p2params, norm, val_idx)
        self._write_metrics(self.rows, parent_weightsSha256=p2meta["weightsSha256"],
                            parent_heads_tree_sha256=screen.heads_tree_hash(parent2),
                            parent_val_loss=pv2)
        args = self._args()
        args.parent_policy = parent2
        with self.assertRaises(common.ValidationError):
            screen.screen(args)
        # no-stop candidate -> stop rate fails NO_GO (not VOID)
        cand2 = os.path.join(self.tmp, "candidate2")
        c2meta, c2params = make_head(cand2, 0.0)
        cv2 = screen.continuous_val_loss(c2meta, c2params, norm, val_idx)
        self._write_metrics(self.rows, metrics_dir=cand2, candidate_weightsSha256=c2meta["weightsSha256"],
                            candidate_heads_tree_sha256=screen.heads_tree_hash(cand2),
                            candidate_val_loss=cv2)
        args2 = self._args()
        args2.candidate_policy = cand2
        report, code = screen.screen(args2)
        self.assertEqual((report["verdict"], code), ("NO_GO", 3))
        self.assertFalse(report["checks"]["n_predicted_stop_ge_10"])
        self.assertTrue(report["checks"]["candidate_val_loss_lt_parent"] is False)

    def test_void_integrity_failures(self):
        # manifest mismatch
        manifest = common.split_manifest(common.validate_rows(self.rows, expected_worlds=16))
        manifest["sha256"] = "0" * 64
        self._write_metrics(self.rows, manifest=manifest)
        with self.assertRaises(common.ValidationError):
            screen.screen(self._args())
        # stale/wrong weights hash
        self._write_metrics(self.rows, parent_weightsSha256="0" * 64)
        with self.assertRaises(common.ValidationError):
            screen.screen(self._args())
        # stale recorded val loss mismatch
        self._write_metrics(self.rows, parent_val_loss=0.0)
        with self.assertRaises(common.ValidationError):
            screen.screen(self._args())
        # wrong tree hash
        self._write_metrics(self.rows, candidate_heads_tree_sha256="0" * 64)
        with self.assertRaises(common.ValidationError):
            screen.screen(self._args())
        # too few TEST states
        self._write_metrics(self.rows, parent_val_loss=self._val_losses(self.rows)[0])
        rows = make_labels(n_test_total=50, n_val=10, n_train=10)
        labels = os.path.join(self.tmp, "small.json")
        with open(labels, "w", encoding="utf-8") as handle:
            json.dump(rows, handle)
        self._write_metrics(self.rows)
        with self.assertRaises(common.ValidationError):
            screen.screen(self._args(labels))
        # malformed labels -> main returns VOID 1
        bad = os.path.join(self.tmp, "bad.json")
        with open(bad, "w", encoding="utf-8") as handle:
            json.dump([{"positionKey": 1}], handle)
        out = os.path.join(self.tmp, "void_out.json")
        argv = ["adv_label_screen.py", "--labels", bad, "--parent-policy", self.parent,
                "--candidate-policy", self.candidate, "--preflight", self.preflight, "--out", out]
        with mock.patch.object(sys, "argv", argv):
            self.assertEqual(screen.main(), 1)
        self.assertFalse(os.path.exists(out))

    def test_out_refusal_and_c_path_guard(self):
        self._write_metrics(self.rows)
        out = os.path.join(self.tmp, "exists.json")
        with open(out, "w", encoding="utf-8") as handle:
            handle.write("precious")
        argv = ["adv_label_screen.py", "--labels", self.labels, "--parent-policy", self.parent,
                "--candidate-policy", self.candidate, "--preflight", self.preflight, "--out", out]
        with mock.patch.object(sys, "argv", argv):
            self.assertEqual(screen.main(), 1)
        with open(out, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "precious")
        with self.assertRaises(SystemExit):
            screen.check_c_out("relative.json")
        with self.assertRaises(SystemExit):
            screen.check_c_out("D:/ares/tmp/x.json")


if __name__ == "__main__":
    unittest.main()
