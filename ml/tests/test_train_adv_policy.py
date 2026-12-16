"""Round 22 STANDARD_ACTION policy trainer tests (synthetic parent, loss/export/staging/refusals)."""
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
import adv_label_common as common  # noqa: E402
import brick_gate  # noqa: E402
import phase_model  # noqa: E402
import train_adv_policy as trainer  # noqa: E402

BASE_DIR = "C:/ares/tmp/coplan22"


def keys_for_split(split, n, start=1):
    out = []
    k = start
    while len(out) < n:
        if common.split_name(k) == split:
            out.append(k)
        k += 1
    return out


def make_parent(root, chain_base, favor_stop=False):
    chain = [f"{chain_base}_{i}" for i in range(8)]
    for i, folder in enumerate(chain):
        os.makedirs(folder, exist_ok=True)
        nxt = chain[i + 1] if i + 1 < len(chain) else None
        with open(os.path.join(folder, "MODEL_INFO.json"), "w", encoding="utf-8") as handle:
            json.dump({"prev": nxt} if nxt else {}, handle)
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
    # Deterministic parent: hidden unit 0 is driven by its bias and the STOP marker (last candidate feature).
    # Non-STOP candidates (marker=0) have logit 1; normal parent gives STOP marker a huge negative weight (logit 0,
    # non-STOP wins by first-max index 0); favor_stop gives the STOP marker +100 so the parent predicts STOP.
    params["b_obs"][0] = 1.0
    params["w_mid"][0, 0] = 1.0
    params["w_out"][0] = 1.0
    params["w_cand"][0, -1] = 100.0 if favor_stop else -100.0
    rng = np.random.RandomState(3)
    os.makedirs(root, exist_ok=True)
    meta = phase_model.export_from_arrays(os.path.join(root, "STANDARD_ACTION"), "0d05f00f83333ee9",
                                          1282, 20, [256, 128], 5.0, params, {"dummy": True},
                                          decision_type="STANDARD_ACTION", model_hash_value="cb4435f2c565373b")
    for name in ("BUILD_CARD", "PICK_PHASE", "DRAFT_CARDS", "MULLIGAN", "STANDARD_ACTION_X", "PERFORM_BLUE_ACTION",
                 "DISCARD_CARDS", "SELL_CARDS", "SELL_CARDS_LAST_ROUND", "BUILD_PAYMENT", "PICK_CORPORATION",
                 "BLUE_INPUT", "BUILD_INPUT"):
        folder = os.path.join(root, name)
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "sentinel.bin"), "wb") as handle:
            handle.write(name.encode())
    with open(os.path.join(root, "MODEL_INFO.json"), "w", encoding="utf-8") as handle:
        json.dump({"trainer": "test_parent", "prev": chain[0]}, handle)
    with open(os.path.join(root, "ce_metrics.json"), "w", encoding="utf-8") as handle:
        json.dump({"stale": True}, handle)
    with open(os.path.join(root, "DONE"), "w", encoding="utf-8") as handle:
        handle.write("parent\n")
    return meta, params


def make_labels(n_train=12, n_val=6, n_test=6):
    keys = keys_for_split("train", n_train) + keys_for_split("val", n_val) + keys_for_split("test", n_test)
    rows = []
    for i, key in enumerate(keys):
        feats = [[0.0] * 20 for _ in range(3)]
        feats[0][0] = 2.0
        feats[1][0] = 1.0
        feats[2][-1] = 1.0  # STOP marker
        obs = np.zeros(1282, dtype=np.float32)
        obs[i % 1282] = 1.0 if i % 2 == 0 else -1.0
        delta = 4.0 + (i % 3) if i % 2 == 0 else -3.0 - (i % 2)
        rows.append({
            "positionKey": int(key), "turn": 5, "seat": i % 2, "count": 3,
            "menuIds": [10, 11, 0], "menuFeatures": feats,
            "deployedChosenIndex": 0, "deployedChosenId": 10, "stopIndex": 2,
            "stopWorlds": [1.0 + delta] * 16, "actWorlds": [1.0] * 16,
            "worldSeeds": list(range(16)), "observation": obs.tolist(), "type": "STANDARD_ACTION",
        })
    return rows


def args_for(labels, parent, out, **overrides):
    data = dict(labels=labels, parent=parent, out=out, seed=1, epochs=1, lr=1e-4, weight_decay=1e-2,
                batch=64, tau=2.0, clip_t=3.0)
    data.update(overrides)
    return SimpleNamespace(**data)


class TrainAdvPolicyTest(unittest.TestCase):

    def setUp(self):
        os.makedirs(BASE_DIR, exist_ok=True)
        self.tmp = tempfile.mkdtemp(prefix="testadvt_", dir=BASE_DIR)
        self.chain_base = os.path.join(self.tmp, "chain")
        self.parent = os.path.join(self.tmp, "parent_policy")
        self.meta, self.params = make_parent(self.parent, self.chain_base)
        self.labels = os.path.join(self.tmp, "labels.json")
        self.rows = make_labels()
        with open(self.labels, "w", encoding="utf-8") as handle:
            json.dump(self.rows, handle)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_successful_train_export_contract_and_determinism(self):
        out = os.path.join(self.tmp, "out_policy")
        self.assertEqual(trainer.train_and_export(args_for(self.labels, self.parent, out)), 0)
        self.assertTrue(os.path.isdir(os.path.join(out, "STANDARD_ACTION")))
        self.assertFalse(os.path.exists(os.path.join(out, "ce_metrics.json")))
        self.assertTrue(os.path.exists(os.path.join(out, "MODEL_INFO.json")))
        self.assertTrue(os.path.exists(os.path.join(out, "adv_metrics.json")))
        self.assertTrue(os.path.exists(os.path.join(out, "DONE")))
        self.assertFalse(os.path.exists(out + ".tmp"))
        cmeta, cparams = phase_model.load_exported(os.path.join(out, "STANDARD_ACTION"))
        for key in ("decisionType", "schemaHash", "modelHash", "obsSize", "candFeatures", "hidden", "clip",
                    "weightsCount"):
            self.assertEqual(cmeta[key], self.meta[key], key)
        self.assertEqual(cmeta["modelHash"], "cb4435f2c565373b")
        self.assertEqual(cmeta["schemaHash"], "0d05f00f83333ee9")
        self.assertEqual(cmeta["weightsCount"], 369157)
        self.assertNotEqual(cmeta["weightsSha256"], self.meta["weightsSha256"])
        self.assertTrue(np.array_equal(cparams["mean"].astype(np.float32), self.params["mean"]))
        self.assertTrue(np.array_equal(cparams["std"].astype(np.float32), self.params["std"]))
        with open(os.path.join(out, "STANDARD_ACTION", "reference.json"), encoding="utf-8") as h:
            ref = json.load(h)
        for obs, cands, want in zip(ref["inputs"], ref["candidates"], ref["logits"]):
            got = phase_model.numpy_forward(cparams, cmeta["clip"], np.asarray(obs), np.asarray(cands))
            self.assertLess(float(np.max(np.abs(got - np.asarray(want)))), 1e-4)
        with open(os.path.join(out, "MODEL_INFO.json"), encoding="utf-8") as h:
            info = json.load(h)
        self.assertEqual(info["trainer"], "train_adv_policy")
        self.assertEqual(info["prev"], json.load(open(os.path.join(self.parent, "MODEL_INFO.json"),
                                                      encoding="utf-8"))["prev"])
        self.assertEqual(info["decision_type"], "STANDARD_ACTION")
        self.assertEqual(info["modelHash"], "cb4435f2c565373b")
        self.assertEqual(info["schemaHash"], "0d05f00f83333ee9")
        self.assertIn("split_manifest", info)
        self.assertEqual(brick_gate.laps(out), 9)
        with open(os.path.join(out, "adv_metrics.json"), encoding="utf-8") as h:
            metrics = json.load(h)
        self.assertEqual(metrics["tau"], 2.0)
        self.assertEqual(metrics["clip_t"], 3.0)
        self.assertEqual(len(metrics["history"]), 1)
        self.assertEqual(metrics["parent_heads_tree_sha256"], trainer.heads_tree_hash(self.parent))
        self.assertEqual(metrics["candidate_heads_tree_sha256"], trainer.heads_tree_hash(out))
        # 13 non-target head dirs byte-identical
        for base, dirs, files in os.walk(self.parent):
            dirs.sort()
            for fn in sorted(files):
                src = os.path.join(base, fn)
                rel = os.path.relpath(src, self.parent).replace("\\", "/")
                if rel.startswith("STANDARD_ACTION/") or rel in ("MODEL_INFO.json", "ce_metrics.json", "DONE"):
                    continue
                with open(src, "rb") as h1, open(os.path.join(out, rel), "rb") as h2:
                    self.assertEqual(h1.read(), h2.read())
        # deterministic same-seed rerun
        out2 = os.path.join(self.tmp, "out_policy2")
        self.assertEqual(trainer.train_and_export(args_for(self.labels, self.parent, out2)), 0)
        m2, _ = phase_model.load_exported(os.path.join(out2, "STANDARD_ACTION"))
        self.assertEqual(m2["weightsSha256"], cmeta["weightsSha256"])

    def test_padded_candidates_do_not_change_loss(self):
        torch.manual_seed(1)
        model = trainer.StopHead(1282, 20, [4, 3], np.zeros(1282, dtype=np.float32),
                                 np.ones(1282, dtype=np.float32)).cpu()
        obs = torch.from_numpy(np.random.RandomState(1).randn(1, 1282).astype(np.float32))
        real = torch.from_numpy(np.random.RandomState(2).randn(1, 2, 20).astype(np.float32))
        padded = torch.zeros(1, 4, 20)
        padded[:, :2] = real
        stop_idx = np.asarray([1], dtype=np.int64)
        dep_idx = np.asarray([0], dtype=np.int64)
        p = np.asarray([0.7], dtype=np.float32)
        l1 = trainer.ce_loss(model, obs, real, stop_idx, dep_idx, p)
        l2 = trainer.ce_loss(model, obs, padded, stop_idx, dep_idx, p)
        self.assertTrue(torch.isfinite(l1))
        self.assertAlmostEqual(float(l1), float(l2), places=5)
        # manual formula over only the two real indices
        with torch.no_grad():
            logits = model(obs, real)[0]
            z = logits[1] - logits[0]
            want = torch.nn.functional.softplus(z) - torch.tensor(p[0]) * z
        self.assertAlmostEqual(float(l1), float(want), places=6)

    def test_invalid_labels_and_tau_clip_refused(self):
        bad = os.path.join(self.tmp, "bad_labels.json")
        with open(bad, "w", encoding="utf-8") as handle:
            json.dump([{"positionKey": 1}], handle)
        out = os.path.join(self.tmp, "out_bad")
        self.assertEqual(trainer.train_and_export(args_for(bad, self.parent, out)), 1)
        self.assertFalse(os.path.exists(out))
        with self.assertRaises(SystemExit):
            trainer.train_and_export(args_for(self.labels, self.parent, os.path.join(self.tmp, "out_tau"), tau=1.0))
        with self.assertRaises(SystemExit):
            trainer.train_and_export(args_for(self.labels, self.parent, os.path.join(self.tmp, "out_clip"), clip_t=2.0))
        with self.assertRaises(SystemExit):
            trainer.train_and_export(args_for(self.labels, self.parent, "relative_out"))
        with self.assertRaises(SystemExit):
            trainer.train_and_export(args_for(self.labels, self.parent, "D:/ares/tmp/x"))
        with self.assertRaises(SystemExit):
            trainer.train_and_export(args_for(self.labels, self.parent, os.path.join(self.tmp, "out_ep"), epochs=0))

    def test_parent_stop_on_test_is_void_no_output(self):
        parent2 = os.path.join(self.tmp, "parent_stop")
        make_parent(parent2, self.chain_base + "_b", favor_stop=True)
        out = os.path.join(self.tmp, "out_stop")
        self.assertEqual(trainer.train_and_export(args_for(self.labels, parent2, out)), 1)
        self.assertFalse(os.path.exists(out))
        self.assertFalse(os.path.exists(out + ".tmp"))

    def test_existing_out_refused_and_late_failure_cleans_staging(self):
        out = os.path.join(self.tmp, "exists_out")
        os.makedirs(out)
        marker = os.path.join(out, "keep.txt")
        with open(marker, "w", encoding="utf-8") as h:
            h.write("precious")
        with self.assertRaises(SystemExit):
            trainer.train_and_export(args_for(self.labels, self.parent, out))
        self.assertTrue(os.path.exists(marker))
        out2 = os.path.join(self.tmp, "late_fail")
        with mock.patch.object(trainer.phase_model, "export_from_arrays", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError):
                trainer.train_and_export(args_for(self.labels, self.parent, out2))
        self.assertFalse(os.path.exists(out2))
        self.assertFalse(os.path.exists(out2 + ".tmp"))


if __name__ == "__main__":
    unittest.main()
