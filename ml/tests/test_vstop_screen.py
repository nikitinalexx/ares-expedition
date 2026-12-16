"""Round 23 V-STOP held-out screen tests."""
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
sys.path.insert(0, HERE)
import vstop_common as common  # noqa: E402
import vstop_fixtures as fx  # noqa: E402
import vstop_screen as screen  # noqa: E402
import phase_model  # noqa: E402

BASE_DIR = "C:/ares/tmp/coplan23"
DUMMY_HEADS = ("BUILD_CARD", "PICK_PHASE", "DRAFT_CARDS", "MULLIGAN", "STANDARD_ACTION_X",
               "PERFORM_BLUE_ACTION", "DISCARD_CARDS", "SELL_CARDS", "SELL_CARDS_LAST_ROUND",
               "BUILD_PAYMENT", "PICK_CORPORATION", "BLUE_INPUT", "BUILD_INPUT")


def make_head(root, obs_coef):
    params = {
        "mean": np.zeros(1282, dtype=np.float32), "std": np.ones(1282, dtype=np.float32),
        "w_obs": np.zeros((256, 1282), dtype=np.float32), "b_obs": np.zeros(256, dtype=np.float32),
        "w_cand": np.zeros((256, 20), dtype=np.float32), "w_mid": np.zeros((128, 256), dtype=np.float32),
        "b_mid": np.zeros(128, dtype=np.float32), "w_out": np.zeros(128, dtype=np.float32),
        "b_out": np.zeros(1, dtype=np.float32),
    }
    params["w_obs"][0, 0] = float(obs_coef)
    params["w_cand"][0, 0] = 1.0
    params["w_mid"][0, 0] = 1.0
    params["w_out"][0] = 1.0
    os.makedirs(root, exist_ok=True)
    meta = phase_model.export_from_arrays(os.path.join(root, "STANDARD_ACTION"), common.SCHEMA_HASH,
                                          1282, 20, [256, 128], 5.0, params, {"dummy": True},
                                          decision_type="STANDARD_ACTION", model_hash_value=common.MODEL_HASH)
    for name in DUMMY_HEADS:
        d = os.path.join(root, name)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "sentinel.bin"), "wb") as handle:
            handle.write(name.encode())
    return meta, params


def make_doc_with_obs(n_train=20, n_val=20, n_test=500, stop_frac=0.4, misalign=False):
    doc = fx.make_doc(n_train, n_val, n_test, stop_frac=stop_frac)
    doc["games"], doc["seed"], doc["threads"] = 200, 43100, 14
    for row in doc["rows"]:
        obs = [0.0] * 1282
        if misalign:
            obs[0] = -2.0 if row["labelStop"] else -2.0  # predicts STOP everywhere
        else:
            obs[0] = -2.0 if row["labelStop"] else 2.0
        row["observation"] = obs
    return doc


class VStopScreenTest(unittest.TestCase):

    def setUp(self):
        os.makedirs(BASE_DIR, exist_ok=True)
        self.tmp = tempfile.mkdtemp(prefix="testvss_", dir=BASE_DIR)
        self.parent = os.path.join(self.tmp, "parent")
        self.cand = os.path.join(self.tmp, "candidate")
        self.pmeta, self.pparams = make_head(self.parent, 0.0)
        self.cmeta, self.cparams = make_head(self.cand, 1.0)
        self.preflight = os.path.join(self.tmp, "preflight.json")
        with open(self.preflight, "w", encoding="utf-8") as handle:
            json.dump(fx.preflight_doc(0, 100), handle)
        self.doc = make_doc_with_obs()
        self.labels = os.path.join(self.tmp, "labels.json")
        with open(self.labels, "w", encoding="utf-8") as handle:
            json.dump(self.doc, handle)
        self._write_metrics()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _write_metrics(self, doc=None, cand_root=None, **overrides):
        doc = self.doc if doc is None else doc
        cand_root = self.cand if cand_root is None else cand_root
        rows = doc["rows"]
        manifest = common.split_manifest(rows)
        splits = common.split_indices(rows)
        cmeta, cparams = phase_model.load_exported(os.path.join(cand_root, "STANDARD_ACTION"))
        parent_val = screen.val_pair_loss(self.pmeta, self.pparams, rows, splits["val"])
        cand_val = screen.val_pair_loss(cmeta, cparams, rows, splits["val"])
        metrics = {
            "type": "vstop_policy_metrics", "schema": 1, "trainer": "train_vstop_policy",
            "objective": "binary_vstop_vs_best_act_logistic", "labels_path": self.labels,
            "label_sha256": common.file_sha256(self.labels), "gap_kind": "matched_symmetric_stop",
            "gap_threshold": 0.0,
            "hyperparams": {"seed": 1, "epochs": 10, "lr": 1e-3, "weight_decay": 1e-2, "batch": 64},
            "split_manifest": manifest,
            "model": {k: cmeta.get(k) for k in ("decisionType", "modelHash", "schemaHash", "obsSize",
                                                "candFeatures", "hidden", "clip", "weightsCount")},
            "parent_weightsSha256": self.pmeta["weightsSha256"],
            "candidate_weightsSha256": cmeta["weightsSha256"],
            "parent_heads_tree_sha256": screen.heads_tree_hash(self.parent),
            "candidate_heads_tree_sha256": screen.heads_tree_hash(cand_root),
            "parent_heads_tree_sha256_before": screen.heads_tree_hash(self.parent),
            "non_target_heads_byte_equal": True, "frozen_mean_std_equal": True,
            "parent_val_loss": parent_val, "candidate_val_loss": cand_val,
            "history": [{"epoch": i + 1, "train_loss": 0.1, "val_loss": 0.1} for i in range(10)],
            "best_epoch": 1, "teacher": {}, "forward_equivalence_max_abs_diff": 0.0,
        }
        metrics.update(overrides)
        with open(os.path.join(cand_root, "vstop_metrics.json"), "w", encoding="utf-8") as handle:
            json.dump(metrics, handle)
        info = {
            "trainer": "train_vstop_policy", "objective": "binary_vstop_vs_best_act_logistic",
            "type": "STANDARD_ACTION", "decision_type": "STANDARD_ACTION", "data": self.labels,
            "base": self.parent, "gap_kind": "matched_symmetric_stop", "gap_threshold": 0.0,
            "schemaHash": common.SCHEMA_HASH, "modelHash": common.MODEL_HASH,
            "seed": 1, "epochs": 10, "lr": 1e-3, "weight_decay": 1e-2, "batch": 64,
            "prev": "C:/ares/runs/zero_cycle8/policy", "best_epoch": 1,
        }
        with open(os.path.join(cand_root, "MODEL_INFO.json"), "w", encoding="utf-8") as handle:
            json.dump(info, handle)
        with open(os.path.join(cand_root, "DONE"), "w", encoding="utf-8") as handle:
            handle.write("done\n")

    def _args(self):
        return SimpleNamespace(labels=self.labels, parent_policy=self.parent, candidate_policy=self.cand,
                               preflight=self.preflight, out=os.path.join(self.tmp, "out.json"))

    def test_go_fidelity_screen(self):
        report, code = screen.screen(self._args())
        self.assertEqual((report["verdict"], code), ("GO", 0), report["checks"])
        self.assertTrue(all(report["checks"].values()), report["checks"])
        self.assertEqual(report["test_rows"], 500)
        self.assertGreaterEqual(report["candidate_stop_count"], 20)
        self.assertTrue(0.02 <= report["candidate_stop_rate"] <= 0.50)
        self.assertGreaterEqual(report["precision"], report["precision_floor"])
        self.assertGreaterEqual(report["recall"], 0.20)
        self.assertGreaterEqual(report["f1"], 0.25)
        self.assertGreaterEqual(report["flip_count_vs_parent"], 20)
        self.assertEqual(report["parent_stop_count"], 0)

    def test_no_go_low_recall_and_misaligned(self):
        # candidate identical to parent -> no STOP, low recall/flips -> NO_GO
        cand2 = os.path.join(self.tmp, "cand2")
        c2meta, c2params = make_head(cand2, 0.0)
        # metrics must be built for cand2 at same path? create labels path-independent metrics with candidate root cand2
        # _write_metrics uses self.labels path in metrics; labels_path is self.labels okay; model base is self.parent but metadata checks only schema/model/modelHash; fine
        self._write_metrics(cand_root=cand2)
        args = self._args()
        args.candidate_policy = cand2
        report, code = screen.screen(args)
        self.assertEqual((report["verdict"], code), ("NO_GO", 3))
        self.assertFalse(report["checks"]["n_predicted_stop_ge_20"])
        self.assertFalse(report["checks"]["recall_ge_0.20"])
        # misaligned candidate predicts STOP everywhere -> stop rate/precision fail NO_GO
        doc2 = make_doc_with_obs(misalign=True)
        with open(self.labels, "w", encoding="utf-8") as handle:
            json.dump(doc2, handle)
        self.doc = doc2
        self._write_metrics(doc=doc2)
        report, code = screen.screen(self._args())
        self.assertEqual((report["verdict"], code), ("NO_GO", 3))
        self.assertFalse(report["checks"]["candidate_stop_rate_0.02_0.50"])
        self.assertFalse(report["checks"]["precision_ge_floor"])

    def test_void_integrity_failures(self):
        # labels_path/hash mismatch
        self._write_metrics(label_sha256="0" * 64)
        with self.assertRaises(common.ValidationError):
            screen.screen(self._args())
        # wrong hyperparams
        self._write_metrics(hyperparams={"seed": 1, "epochs": 5, "lr": 1e-3, "weight_decay": 1e-2, "batch": 64})
        with self.assertRaises(common.ValidationError):
            screen.screen(self._args())
        # stale val loss
        self._write_metrics(parent_val_loss=0.0)
        with self.assertRaises(common.ValidationError):
            screen.screen(self._args())
        # wrong tree hash
        self._write_metrics(parent_heads_tree_sha256="0" * 64)
        with self.assertRaises(common.ValidationError):
            screen.screen(self._args())
        # ce_metrics stale
        self._write_metrics()
        with open(os.path.join(self.cand, "ce_metrics.json"), "w", encoding="utf-8") as handle:
            handle.write("{}")
        with self.assertRaises(common.ValidationError):
            screen.screen(self._args())
        os.remove(os.path.join(self.cand, "ce_metrics.json"))
        # parent STOP rate > tol: candidate root metadata parent_val_loss etc? use parent with obs_coef=1 as parent; must update metrics parent hashes/loss/tree
        parent2 = os.path.join(self.tmp, "parent2")
        p2meta, p2params = make_head(parent2, 1.0)
        self.pmeta, self.pparams = p2meta, p2params
        self.parent = parent2
        self._write_metrics()
        with self.assertRaises(common.ValidationError):
            screen.screen(self._args())
        # too few TEST rows
        self.parent = os.path.join(self.tmp, "parent")  # restore original parent? already mutated; redo clean by checking below
        # malformed labels -> main VOID 1
        bad = os.path.join(self.tmp, "bad.json")
        with open(bad, "w", encoding="utf-8") as handle:
            json.dump([{"x": 1}], handle)
        args = self._args()
        args.labels = bad
        out = os.path.join(self.tmp, "void_out.json")
        args.out = out
        argv = ["vstop_screen.py", "--labels", bad, "--parent-policy", self.parent,
                "--candidate-policy", self.cand, "--preflight", self.preflight, "--out", out]
        with mock.patch.object(sys, "argv", argv):
            self.assertEqual(screen.main(), 1)
        self.assertFalse(os.path.exists(out))

    def test_out_refusal_and_path_guard(self):
        out = os.path.join(self.tmp, "exists.json")
        with open(out, "w", encoding="utf-8") as handle:
            handle.write("precious")
        argv = ["vstop_screen.py", "--labels", self.labels, "--parent-policy", self.parent,
                "--candidate-policy", self.cand, "--preflight", self.preflight, "--out", out]
        with mock.patch.object(sys, "argv", argv):
            self.assertEqual(screen.main(), 1)
        with open(out, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "precious")
        with self.assertRaises(SystemExit):
            common.check_c_out("relative.json")
        with self.assertRaises(SystemExit):
            common.check_c_out("D:/ares/tmp/x.json")


if __name__ == "__main__":
    unittest.main()
