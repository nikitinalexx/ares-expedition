"""Round 23 V-STOP policy trainer tests."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import vstop_common as common  # noqa: E402
import vstop_fixtures as fx  # noqa: E402
import brick_gate  # noqa: E402
import phase_model  # noqa: E402
import train_vstop_policy as trainer  # noqa: E402
from test_train_adv_policy import make_parent  # noqa: E402

BASE_DIR = "C:/ares/tmp/coplan23"


def args_for(labels, parent, out, preflight, **overrides):
    data = dict(labels=labels, parent=parent, out=out, preflight=preflight, seed=1, epochs=10,
                lr=1e-3, weight_decay=1e-2, batch=64)
    data.update(overrides)
    return SimpleNamespace(**data)


class TrainVStopPolicyTest(unittest.TestCase):

    def setUp(self):
        os.makedirs(BASE_DIR, exist_ok=True)
        self.tmp = tempfile.mkdtemp(prefix="testvst_", dir=BASE_DIR)
        self.parent = os.path.join(self.tmp, "parent_policy")
        self.chain_base = os.path.join(self.tmp, "chain")
        self.meta, self.params = make_parent(self.parent, self.chain_base)
        self.doc = fx.make_doc(8, 4, 4, stop_frac=0.5)
        self.labels = os.path.join(self.tmp, "labels.json")
        with open(self.labels, "w", encoding="utf-8") as handle:
            json.dump(self.doc, handle)
        self.preflight = os.path.join(self.tmp, "preflight.json")
        with open(self.preflight, "w", encoding="utf-8") as handle:
            json.dump(fx.preflight_doc(0, 100), handle)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_train_export_contract_and_determinism(self):
        out = os.path.join(self.tmp, "out_policy")
        self.assertEqual(trainer.train_and_export(args_for(self.labels, self.parent, out, self.preflight)), 0)
        self.assertTrue(os.path.isdir(os.path.join(out, "STANDARD_ACTION")))
        self.assertFalse(os.path.exists(os.path.join(out, "ce_metrics.json")))
        self.assertTrue(os.path.exists(os.path.join(out, "MODEL_INFO.json")))
        self.assertTrue(os.path.exists(os.path.join(out, "vstop_metrics.json")))
        self.assertTrue(os.path.exists(os.path.join(out, "DONE")))
        self.assertFalse(os.path.exists(out + ".tmp"))
        cmeta, cparams = phase_model.load_exported(os.path.join(out, "STANDARD_ACTION"))
        for key in ("decisionType", "schemaHash", "modelHash", "obsSize", "candFeatures", "hidden", "clip", "weightsCount"):
            self.assertEqual(cmeta[key], self.meta[key], key)
        self.assertNotEqual(cmeta["weightsSha256"], self.meta["weightsSha256"])
        self.assertEqual(brick_gate.laps(out), 9)
        with open(os.path.join(out, "vstop_metrics.json"), encoding="utf-8") as handle:
            metrics = json.load(handle)
        for key in ("label_sha256", "label_sha256", "gap_kind", "gap_threshold", "hyperparams", "split_manifest",
                    "model", "parent_weightsSha256", "candidate_weightsSha256", "parent_heads_tree_sha256",
                    "candidate_heads_tree_sha256", "non_target_heads_byte_equal", "frozen_mean_std_equal",
                    "parent_val_loss", "candidate_val_loss", "history", "best_epoch", "teacher",
                    "forward_equivalence_max_abs_diff"):
            self.assertIn(key, metrics)
        self.assertEqual(metrics["label_sha256"], common.file_sha256(self.labels))
        self.assertEqual(metrics["hyperparams"], {"seed": 1, "epochs": 10, "lr": 1e-3, "weight_decay": 1e-2, "batch": 64})
        self.assertEqual(len(metrics["history"]), 10)
        self.assertLessEqual(metrics["forward_equivalence_max_abs_diff"], 1e-4)
        with open(os.path.join(out, "MODEL_INFO.json"), encoding="utf-8") as handle:
            info = json.load(handle)
        self.assertEqual(info["prev"], json.load(open(os.path.join(self.parent, "MODEL_INFO.json"),
                                                      encoding="utf-8"))["prev"])
        self.assertEqual(info["trainer"], "train_vstop_policy")
        self.assertEqual(info["gap_kind"], "matched_symmetric_stop")
        self.assertTrue(np.array_equal(cparams["mean"].astype(np.float32), self.params["mean"]))
        self.assertTrue(np.array_equal(cparams["std"].astype(np.float32), self.params["std"]))
        # 13 non-target heads byte-identical
        for base, dirs, files in os.walk(self.parent):
            dirs.sort()
            for fn in sorted(files):
                src = os.path.join(base, fn)
                rel = os.path.relpath(src, self.parent).replace("\\", "/")
                if rel.startswith("STANDARD_ACTION/") or rel in ("MODEL_INFO.json", "ce_metrics.json", "DONE"):
                    continue
                with open(src, "rb") as h1, open(os.path.join(out, rel), "rb") as h2:
                    self.assertEqual(h1.read(), h2.read())
        out2 = os.path.join(self.tmp, "out_policy2")
        self.assertEqual(trainer.train_and_export(args_for(self.labels, self.parent, out2, self.preflight)), 0)
        m2, _ = phase_model.load_exported(os.path.join(out2, "STANDARD_ACTION"))
        self.assertEqual(m2["weightsSha256"], cmeta["weightsSha256"])

    def test_loss_tie_sign_and_padding(self):
        torch.manual_seed(1)
        model = trainer.StopHead(1282, 20, [4, 3], np.zeros(1282, dtype=np.float32),
                                 np.ones(1282, dtype=np.float32)).cpu()
        obs = torch.from_numpy(np.random.RandomState(1).randn(1, 1282).astype(np.float32))
        real = torch.from_numpy(np.random.RandomState(2).randn(1, 2, 20).astype(np.float32))
        padded = torch.zeros(1, 4, 20)
        padded[:, :2] = real
        stop = np.asarray([0], dtype=np.int64)
        best = np.asarray([1], dtype=np.int64)
        for yv in (0.0, 1.0):
            y = np.asarray([yv], dtype=np.float32)
            l1 = trainer.pair_loss(model, obs, real, stop, best, y)
            l2 = trainer.pair_loss(model, obs, padded, stop, best, y)
            self.assertAlmostEqual(float(l1), float(l2), places=5)
        # sign: y=1 wants z>0 -> lower loss when stop logit larger
        with torch.no_grad():
            logits = model(obs, real)[0]
            z = logits[0] - logits[1]
            expected0 = float(torch.nn.functional.softplus(z))
            expected1 = float(torch.nn.functional.softplus(z) - z)
        self.assertAlmostEqual(float(trainer.pair_loss(model, obs, real, stop, best, np.asarray([0.0], dtype=np.float32))),
                               expected0, places=5)
        self.assertAlmostEqual(float(trainer.pair_loss(model, obs, real, stop, best, np.asarray([1.0], dtype=np.float32))),
                               expected1, places=5)

    def test_refusals_void_and_staging(self):
        bad = os.path.join(self.tmp, "bad.json")
        with open(bad, "w", encoding="utf-8") as handle:
            json.dump([{"x": 1}], handle)
        out = os.path.join(self.tmp, "out_bad")
        self.assertEqual(trainer.train_and_export(args_for(bad, self.parent, out, self.preflight)), 1)
        self.assertFalse(os.path.exists(out))
        for overrides in ({"seed": 2}, {"epochs": 5}, {"lr": 2e-3}, {"weight_decay": 2e-2}, {"batch": 32}):
            with self.assertRaises(SystemExit):
                trainer.train_and_export(args_for(self.labels, self.parent, os.path.join(self.tmp, "o"), self.preflight, **overrides))
        with self.assertRaises(SystemExit):
            trainer.train_and_export(args_for(self.labels, self.parent, "relative", self.preflight))
        with self.assertRaises(SystemExit):
            trainer.train_and_export(args_for(self.labels, self.parent, "D:/x", self.preflight))
        out_ex = os.path.join(self.tmp, "exists")
        os.makedirs(out_ex)
        with open(os.path.join(out_ex, "keep.txt"), "w", encoding="utf-8") as handle:
            handle.write("precious")
        with self.assertRaises(SystemExit):
            trainer.train_and_export(args_for(self.labels, self.parent, out_ex, self.preflight))
        self.assertTrue(os.path.exists(os.path.join(out_ex, "keep.txt")))
        out_late = os.path.join(self.tmp, "late")
        with mock.patch.object(trainer.phase_model, "export_from_arrays", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError):
                trainer.train_and_export(args_for(self.labels, self.parent, out_late, self.preflight))
        self.assertFalse(os.path.exists(out_late))
        self.assertFalse(os.path.exists(out_late + ".tmp"))

    def test_parent_val_stop_rate_tolerance(self):
        parent2 = os.path.join(self.tmp, "parent_stop")
        make_parent(parent2, self.chain_base + "_b", favor_stop=True)
        out = os.path.join(self.tmp, "out_stop")
        self.assertEqual(trainer.train_and_export(args_for(self.labels, parent2, out, self.preflight)), 1)
        self.assertFalse(os.path.exists(out))
        # tolerated nonzero branch: preflight tol 0.10 can allow some parent STOP in VAL? VAL has 4 rows; favor_stop -> rate 1.0 > 0.10 still VOID.
        pre2 = os.path.join(self.tmp, "pre2.json")
        with open(pre2, "w", encoding="utf-8") as handle:
            json.dump(fx.preflight_doc(7, 100), handle)  # p_hat .07 -> tol .10
        with self.assertRaises(SystemExit):
            trainer.train_and_export(args_for(self.labels, parent2, out, os.path.join(self.tmp, "missing.json")))


if __name__ == "__main__":
    unittest.main()
