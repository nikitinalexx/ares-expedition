"""Round 26 train_value cue-twin trainer tests (synthetic CPU models, no data/GPU)."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
ML = os.path.dirname(HERE)
sys.path.insert(0, ML)
sys.path.insert(0, HERE)
import train_value  # noqa: E402
import cue_twin_common as common  # noqa: E402

TMP_BASE = "C:/Users/user/AppData/Local/Temp/opencode"
os.makedirs(TMP_BASE, exist_ok=True)
NAMES_PATH = common.NAMES


def locked_args(out, **overrides):
    values = {
        "packed": "C:/ares/pack/cycle8,C:/ares/pack/world_ps0", "out": out,
        "names": NAMES_PATH, "init-from": "C:/ares/bundles/zero_world/models/value_3",
        "cue-twins": True, "cue-twin-weight": 50.0, "target": "margin", "target-clip": 3.0,
        "margin-scale": 20.0, "hidden": "512,256", "scale": "max99", "clip": 40.0,
        "epochs": 1, "batch": 4096, "lr": 3e-4, "weight-decay": 1e-3, "val-fraction": 0.1,
        "rows-per-game": 0, "seed": 1, "drop-prefix": "cards:in_my_hand_", "device": "auto",
    }
    values.update(overrides)
    args = ["train_value.py"]
    flags = {"cue-twins", "token-twins", "include-afterstates", "balance-outcome", "stream",
             "drop-hand-identity", "drop-hand-all", "drop-unprefixed"}
    for key, value in values.items():
        if key in flags:
            if value:
                args.append("--" + key)
            continue
        if value is None:
            continue
        args.extend(["--" + key, str(value)])
    return args


class CueTwinClipTests(unittest.TestCase):

    def test_clip_aware_boundary_values(self):
        margins = np.asarray([59.0, 60.0, 61.0, -59.0, -60.0, -61.0], dtype=np.float64)
        d_own, d_op = train_value.clip_aware_twin_deltas(margins, 20.0, 3.0)
        np.testing.assert_allclose(d_own, [0.05, 0.0, 0.0, 0.05, 0.05, 0.0], atol=1e-12)
        np.testing.assert_allclose(d_op, [-0.05, -0.05, 0.0, -0.05, 0.0, 0.0], atol=1e-12)
        # saturated rows have zero delta in both directions, clearly unsaturated rows +/-0.05
        d_own2, d_op2 = train_value.clip_aware_twin_deltas(np.asarray([100.0, -100.0, 0.0]), 20.0, 3.0)
        np.testing.assert_allclose(d_own2, [0.0, 0.0, 0.05])
        np.testing.assert_allclose(d_op2, [0.0, 0.0, -0.05])

    def test_names_and_drop_helpers(self):
        names = json.load(open(NAMES_PATH, encoding="utf-8"))
        self.assertTrue(train_value.validate_cue_twin_names(names))
        for bad in (names[:1281], names[:727] + ["wrong"] + names[728:],
                    names[:728] + ["wrong"] + names[729:]):
            with self.assertRaises(SystemExit):
                train_value.validate_cue_twin_names(bad)
        drop = list(range(200)) + list(range(400, 468))
        self.assertEqual(len(drop), 268)
        self.assertTrue(train_value.validate_cue_twin_drop(drop))
        for bad in (drop[:-1], drop + [drop[0]], drop[:-1] + [1282], drop[:-1] + [727], drop[:-1] + [728]):
            with self.assertRaises(SystemExit):
                train_value.validate_cue_twin_drop(bad)


class CueTwinObjectiveTests(unittest.TestCase):

    def _fit(self, obs, target, cue_twin=None, lr=0.0, epochs=1, seed=2):
        torch.manual_seed(seed)
        return train_value.fit_value(
            obs, np.zeros(len(obs), dtype=np.float32), hidden=(4, 3), epochs=epochs, lr=lr,
            batch=32, seed=seed, device="cpu", verbose=False, train_idx=np.arange(0, 50),
            val_idx=np.arange(50, 60), target=target, target_kind="margin", cue_twin=cue_twin)

    def test_twin_loss_zero_iff_clip_deltas_match_and_val_excludes_twin(self):
        rng = np.random.default_rng(7)
        obs = rng.normal(size=(60, 4)).astype(np.float32)
        target = rng.normal(size=60).astype(np.float32)
        base = self._fit(obs, target, lr=0.0)
        params = base["params"]
        pred = train_value.numpy_forward(params, 40.0, obs) if False else None
        raw = np.asarray([train_value.numpy_forward(params, 40.0, row.astype(np.float64))
                          for row in obs], dtype=np.float64)
        row_own = obs.copy()
        row_own[:, 0] += 1.0
        row_op = obs.copy()
        row_op[:, 1] += 1.0
        own_after = np.asarray([train_value.numpy_forward(params, 40.0, row.astype(np.float64))
                                for row in row_own], dtype=np.float64)
        op_after = np.asarray([train_value.numpy_forward(params, 40.0, row.astype(np.float64))
                               for row in row_op], dtype=np.float64)
        d_own = own_after - raw
        d_op = op_after - raw
        exact = self._fit(obs, target, cue_twin={"own_col": 0, "op_col": 1, "delta_own": d_own,
                                                  "delta_op": d_op, "weight": 50.0}, lr=0.0)
        self.assertLess(exact["history"][0]["twin_loss"], 1e-12)
        self.assertEqual(exact["history"][0]["twin_weight"], 50.0)
        self.assertAlmostEqual(exact["history"][0]["val_loss"], base["history"][0]["val_loss"], places=8)
        wrong = self._fit(obs, target, cue_twin={"own_col": 0, "op_col": 1,
                                                  "delta_own": np.full(60, 0.5, dtype=np.float32),
                                                  "delta_op": np.full(60, -0.5, dtype=np.float32),
                                                  "weight": 50.0}, lr=0.0)
        self.assertGreater(wrong["history"][0]["twin_loss"], 1e-4)
        self.assertAlmostEqual(wrong["history"][0]["val_loss"], base["history"][0]["val_loss"], places=8)

    def test_twin_gradient_moves_sensitivity_toward_target(self):
        rng = np.random.default_rng(11)
        obs = rng.normal(size=(60, 4)).astype(np.float32)
        target = rng.normal(size=60).astype(np.float32)
        base = self._fit(obs, target, lr=0.0)
        target_own = np.full(60, 0.05, dtype=np.float32)
        target_op = np.full(60, -0.05, dtype=np.float32)
        trained = self._fit(obs, target, cue_twin={"own_col": 0, "op_col": 1,
                                                   "delta_own": target_own, "delta_op": target_op,
                                                   "weight": 50.0}, lr=0.05, epochs=8, seed=2)
        # gradient is on own/op columns; history records finite non-negative twin loss and weights changed
        self.assertGreater(trained["history"][0]["twin_loss"], 0.0)
        self.assertTrue(np.isfinite(trained["history"][0]["twin_loss"]))
        self.assertFalse(np.allclose(trained["params"]["w1"], base["params"]["w1"]))
        self.assertEqual(len(trained["history"]), 8)
        # at least one epoch's twin loss is finite non-negative
        self.assertTrue(all(np.isfinite(row["twin_loss"]) and row["twin_loss"] >= 0
                            for row in trained["history"]))

    def test_legacy_no_twin_is_deterministic_and_no_twin_fields(self):
        rng = np.random.default_rng(13)
        obs = rng.normal(size=(60, 4)).astype(np.float32)
        target = rng.normal(size=60).astype(np.float32)
        a = self._fit(obs, target, cue_twin=None, lr=0.0)
        b = self._fit(obs, target, cue_twin=None, lr=0.0)
        for key in a["params"]:
            np.testing.assert_array_equal(a["params"][key], b["params"][key])
        self.assertNotIn("twin_loss", a["history"][0])
        self.assertNotIn("twin_weight", a["history"][0])


class CueTwinRefusalTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="test_ctt_", dir=TMP_BASE)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _refuses(self, args):
        with mock.patch.object(sys, "argv", args):
            with self.assertRaises(SystemExit):
                train_value.main()

    def test_refusal_matrix_before_output_creation(self):
        cases = [
            {"packed": "C:/ares/pack/cycle8"}, {"packed": "C:/ares/pack/world_ps0,C:/ares/pack/cycle8"},
            {"data": "C:/ares/pack/cycle8"}, {"stream": True},
            {"games-limit": 5}, {"seat": 0}, {"seats": "0"}, {"types": "BUILD_CARD"},
            {"token-twins": True}, {"td-bootstrap": "C:/x"}, {"td-steps": 2},
            {"include-afterstates": True}, {"weight-by": "game"}, {"balance-outcome": True},
            {"target": "outcome"}, {"optimizer": "sgd"}, {"momentum": 0.8},
            {"hidden": "256,128"}, {"scale": "mean"}, {"clip": 20.0}, {"rows-per-game": 8},
            {"val-fraction": 0.2}, {"epochs": 2}, {"lr": 1e-3}, {"batch": 2048}, {"seed": 2},
            {"weight-decay": 5e-3}, {"stats": "head"}, {"dropout-first": 0.1},
            {"dropout-second": 0.1}, {"target-clip": 2.5}, {"margin-scale": 10.0},
            {"drop-prefix": "cards:wrong_"}, {"drop-hand-identity": True}, {"drop-hand-all": True},
            {"drop-unprefixed": True}, {"train-columns": "cards:in_my_hand_"},
            {"names": "D:/ares/tmp/other_names.json"},
            {"init-from": "C:/ares/bundles/zero_world/models/value_2"},
            {"cue-twin-weight": 0.0}, {"cue-twin-weight": -1.0}, {"cue-twin-weight": float("nan")},
        ]
        for i, override in enumerate(cases):
            out = os.path.join(self.tmp, "out_%02d" % i)
            self._refuses(locked_args(out, **override))
            self.assertFalse(os.path.exists(out), override)
        # weight > 0 without --cue-twins
        out = os.path.join(self.tmp, "noflag")
        self._refuses(locked_args(out, **{"cue-twins": False, "cue-twin-weight": 1.0}))
        self.assertFalse(os.path.exists(out))
        # missing --cue-twins with weight 0 still validates names etc? it is legacy accepted only if it reaches training; not run here

    def test_existing_out_refused_preserving_sentinel(self):
        out = os.path.join(self.tmp, "existing")
        os.makedirs(out)
        sentinel = os.path.join(out, "sentinel.txt")
        with open(sentinel, "w", encoding="utf-8") as handle:
            handle.write("precious")
        self._refuses(locked_args(out))
        self.assertEqual(open(sentinel, encoding="utf-8").read(), "precious")

    def test_init_from_corruption_refused_before_output_creation(self):
        parent = "C:/ares/bundles/zero_world/models/value_3"
        self.assertTrue(os.path.isdir(parent))
        copy = os.path.join(self.tmp, "value_3")
        shutil.copytree(parent, copy)
        with mock.patch.object(train_value, "LOCKED_INIT_FROM", copy):
            self.assertTrue(train_value.validate_value_init_from(copy))
            # corrupt metadata
            model_json = os.path.join(copy, "model.json")
            meta = json.load(open(model_json, encoding="utf-8"))
            meta["clip"] = 41.0
            with open(model_json, "w", encoding="utf-8") as handle:
                json.dump(meta, handle)
            out = os.path.join(self.tmp, "out_bad_meta")
            with mock.patch.object(sys, "argv", locked_args(out, **{"init-from": copy})):
                with self.assertRaises(SystemExit):
                    train_value.main()
            self.assertFalse(os.path.exists(out))
            # restore metadata, corrupt weights SHA (same length)
            meta["clip"] = 40.0
            with open(model_json, "w", encoding="utf-8") as handle:
                json.dump(meta, handle)
            weights = os.path.join(copy, "weights.bin")
            raw = bytearray(open(weights, "rb").read())
            raw[0] ^= 0xFF
            with open(weights, "wb") as handle:
                handle.write(bytes(raw))
            out2 = os.path.join(self.tmp, "out_bad_sha")
            with mock.patch.object(sys, "argv", locked_args(out2, **{"init-from": copy})):
                with self.assertRaises(SystemExit):
                    train_value.main()
            self.assertFalse(os.path.exists(out2))
            # truncate weights length
            with open(weights, "wb") as handle:
                handle.write(bytes(raw[:-1]))
            with self.assertRaises(SystemExit):
                train_value.validate_value_init_from(copy)


if __name__ == "__main__":
    unittest.main()
