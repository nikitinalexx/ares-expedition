"""Round 21 stop-policy trainer tests: synthetic parent, balance guard, export contract, refusals."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from types import SimpleNamespace

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import brick_gate  # noqa: E402
import phase_model  # noqa: E402
import stop_label_common as common  # noqa: E402
import train_stop_policy as trainer  # noqa: E402

BASE_DIR = "C:/ares/tmp/coplan21"


def keys_for_split(split, n, start=1):
    out = []
    k = start
    while len(out) < n:
        if common.split_name(k) == split:
            out.append(k)
        k += 1
    return out


def make_parent(root, tmp):
    chain = [os.path.join(tmp, "chain%d" % i) for i in range(8)]
    for i, folder in enumerate(chain):
        os.makedirs(folder, exist_ok=True)
        nxt = chain[i + 1] if i + 1 < len(chain) else None
        with open(os.path.join(folder, "MODEL_INFO.json"), "w", encoding="utf-8") as h:
            json.dump({"prev": nxt} if nxt else {}, h)
    rng = np.random.RandomState(3)
    params = {
        "mean": np.zeros(1282, dtype=np.float32), "std": np.ones(1282, dtype=np.float32),
        "w_obs": (rng.randn(256, 1282) * 1e-3).astype(np.float32),
        "b_obs": np.zeros(256, dtype=np.float32),
        "w_cand": (rng.randn(256, 269) * 1e-3).astype(np.float32),
        "w_mid": (rng.randn(128, 256) * 1e-3).astype(np.float32),
        "b_mid": np.zeros(128, dtype=np.float32),
        "w_out": (rng.randn(128) * 1e-3).astype(np.float32),
        "b_out": np.zeros(1, dtype=np.float32),
    }
    # Make card candidates score above STOP deterministically: feature 0 drives logit.
    params["w_cand"][0, :] = 0.0
    params["w_cand"][0, 0] = 1.0
    params["w_mid"][0, :] = 0.0
    params["w_mid"][0, 0] = 1.0
    params["w_out"][:] = 0.0
    params["w_out"][0] = 1.0
    os.makedirs(root, exist_ok=True)
    meta = phase_model.export_from_arrays(os.path.join(root, "BUILD_CARD"), "6c7f954ec4d05e94", 1282, 269,
                                          [256, 128], 5.0, params, {"dummy": True},
                                          decision_type="BUILD_CARD", model_hash_value="2773f40e76a04475")
    for name in ("PICK_PHASE", "DRAFT_CARDS", "MULLIGAN", "STANDARD_ACTION", "PERFORM_BLUE_ACTION",
                 "DISCARD_CARDS", "SELL_CARDS", "SELL_CARDS_LAST_ROUND", "BUILD_PAYMENT", "PICK_CORPORATION",
                 "BLUE_INPUT", "BUILD_INPUT", "UNMI_RT"):
        folder = os.path.join(root, name)
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "sentinel.bin"), "wb") as h:
            h.write(name.encode())
    with open(os.path.join(root, "MODEL_INFO.json"), "w", encoding="utf-8") as h:
        json.dump({"trainer": "test_parent", "prev": chain[0]}, h)
    with open(os.path.join(root, "ce_metrics.json"), "w", encoding="utf-8") as h:
        json.dump({"stale": True}, h)
    with open(os.path.join(root, "DONE"), "w", encoding="utf-8") as h:
        h.write("parent\n")
    return meta, params


def make_labels(n_train=18, n_val=6, n_test=6):
    keys = keys_for_split("train", n_train) + keys_for_split("val", n_val) + keys_for_split("test", n_test)
    rows = []
    for i, key in enumerate(keys):
        positive = (i % 2 == 0)
        # STOP at index 2; cards feature0=2,1; STOP feature0=0; obs random
        feats = [[0.0] * 269 for _ in range(3)]
        feats[0][0] = 2.0
        feats[1][0] = 1.0
        feats[2][0] = 0.0
        obs = np.zeros(1282, dtype=np.float32)
        obs[i % 1282] = 1.0 if positive else -1.0
        stop = [5.0] * 8 if positive else [1.0] * 8
        act = [1.0] * 8 if positive else [2.0] * 8
        rows.append({
            "positionKey": int(key), "turn": 5, "seat": i % 2, "count": 3,
            "menuIds": [10, 11, 65535], "menuFeatures": feats,
            "deployedChosenIndex": 0, "deployedChosenId": 10, "stopIndex": 2,
            "stopWorlds": stop, "actWorlds": act, "worldSeeds": list(range(8)),
            "observation": obs.tolist(), "type": "BUILD_CARD",
        })
    return rows


def args_for(labels, parent, out, **overrides):
    data = dict(labels=labels, parent=parent, out=out, seed=1, epochs=1, lr=1e-4, weight_decay=1e-2,
                batch=64, drop_threshold=1.0, stop_fraction_min=0.10, stop_fraction_max=0.60)
    data.update(overrides)
    return SimpleNamespace(**data)


class TrainStopPolicyTest(unittest.TestCase):

    def setUp(self):
        os.makedirs(BASE_DIR, exist_ok=True)
        self.tmp = tempfile.mkdtemp(prefix="testtrain_", dir=BASE_DIR)
        self.parent = os.path.join(self.tmp, "parent_policy")
        self.meta, self.params = make_parent(self.parent, self.tmp)
        self.labels = os.path.join(self.tmp, "labels.json")
        with open(self.labels, "w", encoding="utf-8") as handle:
            json.dump(make_labels(), handle)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_successful_train_export_contract_and_determinism(self):
        out = os.path.join(self.tmp, "out_policy")
        self.assertEqual(trainer.train_and_export(args_for(self.labels, self.parent, out)), 0)
        self.assertTrue(os.path.isdir(os.path.join(out, "BUILD_CARD")))
        self.assertFalse(os.path.exists(os.path.join(out, "ce_metrics.json")))
        self.assertTrue(os.path.exists(os.path.join(out, "MODEL_INFO.json")))
        self.assertTrue(os.path.exists(os.path.join(out, "stopq_metrics.json")))
        self.assertTrue(os.path.exists(os.path.join(out, "DONE")))
        cmeta, cparams = phase_model.load_exported(os.path.join(out, "BUILD_CARD"))
        for key in ("decisionType", "schemaHash", "modelHash", "obsSize", "candFeatures", "hidden", "clip"):
            self.assertEqual(cmeta[key], self.meta[key], key)
        self.assertEqual(cmeta["modelHash"], "2773f40e76a04475")
        self.assertEqual(cmeta["schemaHash"], "6c7f954ec4d05e94")
        self.assertEqual(cmeta["hidden"], [256, 128])
        self.assertNotEqual(cmeta["weightsSha256"], self.meta["weightsSha256"])
        self.assertTrue(np.array_equal(cparams["mean"], self.params["mean"]))
        self.assertTrue(np.array_equal(cparams["std"], self.params["std"]))
        # reference forward matches exported numpy forward
        with open(os.path.join(out, "BUILD_CARD", "reference.json"), encoding="utf-8") as h:
            ref = json.load(h)
        for obs, cands, want in zip(ref["inputs"], ref["candidates"], ref["logits"]):
            got = phase_model.numpy_forward(cparams, cmeta["clip"], np.asarray(obs), np.asarray(cands))
            self.assertLess(float(np.max(np.abs(got - np.asarray(want)))), 1e-4)
        info = json.load(open(os.path.join(out, "MODEL_INFO.json"), encoding="utf-8"))
        self.assertEqual(info["trainer"], "train_stop_policy")
        self.assertEqual(info["prev"], json.load(open(os.path.join(self.parent, "MODEL_INFO.json"),
                                                       encoding="utf-8"))["prev"])
        self.assertEqual(brick_gate.laps(out), 9)
        metrics = json.load(open(os.path.join(out, "stopq_metrics.json"), encoding="utf-8"))
        self.assertEqual(metrics["drop_threshold"], 1.0)
        self.assertIn("split_manifest", metrics)
        self.assertEqual(len(metrics["history"]), 1)
        # 13 non-target heads byte-identical
        for name in ("PICK_PHASE", "DRAFT_CARDS", "MULLIGAN", "STANDARD_ACTION", "PERFORM_BLUE_ACTION",
                     "DISCARD_CARDS", "SELL_CARDS", "SELL_CARDS_LAST_ROUND", "BUILD_PAYMENT", "PICK_CORPORATION",
                     "BLUE_INPUT", "BUILD_INPUT", "UNMI_RT"):
            with open(os.path.join(self.parent, name, "sentinel.bin"), "rb") as h:
                a = h.read()
            with open(os.path.join(out, name, "sentinel.bin"), "rb") as h:
                b = h.read()
            self.assertEqual(a, b)
        # deterministic same-seed rerun
        out2 = os.path.join(self.tmp, "out_policy2")
        self.assertEqual(trainer.train_and_export(args_for(self.labels, self.parent, out2)), 0)
        m2, _ = phase_model.load_exported(os.path.join(out2, "BUILD_CARD"))
        self.assertEqual(m2["weightsSha256"], cmeta["weightsSha256"])

    def test_balance_guard_no_go_exit3_and_no_output(self):
        rows = make_labels()
        for r in rows:
            r["stopWorlds"] = [1.0] * 8
            r["actWorlds"] = [2.0] * 8
        labels = os.path.join(self.tmp, "neg_labels.json")
        with open(labels, "w", encoding="utf-8") as handle:
            json.dump(rows, handle)
        out = os.path.join(self.tmp, "out_guard")
        self.assertEqual(trainer.train_and_export(args_for(labels, self.parent, out)), 3)
        self.assertFalse(os.path.exists(out))

    def test_invalid_labels_void_exit1_and_threshold_refused(self):
        bad = os.path.join(self.tmp, "bad_labels.json")
        with open(bad, "w", encoding="utf-8") as handle:
            json.dump([{"positionKey": 1}], handle)
        out = os.path.join(self.tmp, "out_bad")
        self.assertEqual(trainer.train_and_export(args_for(bad, self.parent, out)), 1)
        self.assertFalse(os.path.exists(out))
        with self.assertRaises(SystemExit):
            trainer.train_and_export(args_for(self.labels, self.parent, os.path.join(self.tmp, "out_thr"),
                                              drop_threshold=0.5))
        with self.assertRaises(SystemExit):
            trainer.train_and_export(args_for(self.labels, self.parent, "relative_out"))
        with self.assertRaises(SystemExit):
            trainer.train_and_export(args_for(self.labels, self.parent, "D:/ares/tmp/x"))

    def test_existing_output_refused_preserving_sentinel(self):
        out = os.path.join(self.tmp, "exists_out")
        os.makedirs(out)
        marker = os.path.join(out, "keep.txt")
        with open(marker, "w", encoding="utf-8") as h:
            h.write("precious")
        with self.assertRaises(SystemExit):
            trainer.train_and_export(args_for(self.labels, self.parent, out))
        self.assertTrue(os.path.exists(marker))


if __name__ == "__main__":
    unittest.main()
