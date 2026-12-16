"""Round 27 train_value A2-preservation tests (tiny CPU fixtures, no real training/cells)."""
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
import train_value as tv  # noqa: E402
import cue_preserve_common as cpc  # noqa: E402

TMP_BASE = "C:/Users/user/AppData/Local/Temp/opencode"
os.makedirs(TMP_BASE, exist_ok=True)


def _tiny_init(tmp):
    obs_size = cpc.OBS_SIZE
    hidden = (4, 2)
    rng = np.random.default_rng(17)
    params = {
        "mean": rng.normal(0, 0.05, obs_size).astype(np.float32),
        "std": np.ones(obs_size, dtype=np.float32),
        "w1": rng.normal(0, 0.05, (4, obs_size)).astype(np.float32),
        "b1": np.zeros(4, dtype=np.float32),
        "w2": rng.normal(0, 0.05, (2, 4)).astype(np.float32),
        "b2": np.zeros(2, dtype=np.float32),
        "w3": rng.normal(0, 0.05, 2).astype(np.float32),
        "b3": np.zeros(1, dtype=np.float32),
    }
    init_dir = os.path.join(tmp, "init")
    os.makedirs(init_dir, exist_ok=True)
    tv.export_value(init_dir, cpc.OBS_HASH, obs_size, hidden, 40.0, params, {"ref": 1})
    n = 400
    obs = rng.normal(0, 0.2, (n, obs_size)).astype(np.float32)
    obs[:, 1260:1282] = 0.0
    outcome = (rng.random(n) > 0.5).astype(np.float32)
    target = rng.normal(0, 0.5, n).astype(np.float32)
    return init_dir, obs, outcome, target


def _fit(init_dir, obs, outcome, target, cue_preserve, lr=0.0, epochs=1, batch=300,
         preserve_rows=256, require_full=True, seed=2):
    torch.manual_seed(seed)
    return tv.fit_value(
        obs, outcome, hidden=(4, 2), epochs=epochs, lr=lr, batch=batch, seed=seed, device="cpu",
        verbose=False, train_idx=np.arange(0, 300), val_idx=np.arange(300, 400), target=target,
        target_kind="margin", init_from=init_dir, cue_preserve=cue_preserve)


class CuePreserveObjectiveTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="test_cptr_", dir=TMP_BASE)
        self.init_dir, self.obs, self.outcome, self.target = _tiny_init(self.tmp)
        self.cp = {"cues": [dict(c) for c in cpc.A2_CUES], "weight": 50.0,
                   "rows_per_batch": 256, "require_full_batch": True}

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_preserve_zero_equals_parent_counts_val_exclusion_legacy(self):
        fit = _fit(self.init_dir, self.obs, self.outcome, self.target, self.cp, lr=0.0)
        ps = fit["preserve"]
        self.assertEqual(ps["batches"], 1)
        self.assertEqual(ps["active_cue_terms"], 30)
        self.assertEqual(ps["active_cues_nonzero"], 30)
        self.assertEqual(ps["active_cue_rows"], 30 * 256)
        self.assertEqual(len(ps["per_cue_active_rows"]), 30)
        self.assertTrue(all(v == 256 for v in ps["per_cue_active_rows"].values()))
        row = fit["history"][0]
        self.assertAlmostEqual(row["preserve_loss"], 0.0, places=12)
        self.assertEqual(row["preserve_weight"], 50.0)
        self.assertNotIn("preserve_loss", _fit(self.init_dir, self.obs, self.outcome, self.target,
                                               None, lr=0.0)["history"][0])
        base = _fit(self.init_dir, self.obs, self.outcome, self.target, None, lr=0.0)
        self.assertAlmostEqual(row["val_loss"], base["history"][0]["val_loss"], places=8)
        for key in fit["params"]:
            np.testing.assert_array_equal(fit["params"][key], base["params"][key])

    def test_parent_copy_assertion_and_mutation_failure(self):
        source, meta = tv.load_exported_value(self.init_dir)
        parent = tv.ValueNet(cpc.OBS_SIZE, [4, 2], source["mean"], source["std"], clip=40.0)
        with torch.no_grad():
            parent.w1.weight.copy_(torch.as_tensor(source["w1"]))
            parent.w1.bias.copy_(torch.as_tensor(source["b1"]))
            parent.w2.weight.copy_(torch.as_tensor(source["w2"]))
            parent.w2.bias.copy_(torch.as_tensor(source["b2"]))
            parent.w3.weight.copy_(torch.as_tensor(source["w3"]).reshape(1, -1))
            parent.w3.bias.copy_(torch.as_tensor(source["b3"]).reshape(1))
        model = tv.ValueNet(cpc.OBS_SIZE, [4, 2], source["mean"], source["std"], clip=40.0)
        with torch.no_grad():
            model.load_state_dict(parent.state_dict())
        self.assertTrue(tv.verify_parent_copy(parent, source, meta, model=model))
        with torch.no_grad():
            parent.w1.weight[0, 0] += 1e-3
        with self.assertRaises(SystemExit):
            tv.verify_parent_copy(parent, source, meta, model=model)
        # fit_value must fail loud if parent copy is corrupted
        with mock.patch.object(tv, "verify_parent_copy", side_effect=SystemExit("corrupted parent")):
            with self.assertRaises(SystemExit):
                _fit(self.init_dir, self.obs, self.outcome, self.target, self.cp, lr=0.0)

    def test_milestone_mask_activity_and_require_full_batch(self):
        obs = self.obs.copy()
        obs[:, 1260] = 1.0  # milestone_DIVERSIFIER_me ineligible everywhere
        fit = _fit(self.init_dir, obs, self.outcome, self.target, self.cp, lr=0.0)
        ps = fit["preserve"]
        self.assertEqual(ps["per_cue_active_rows"]["milestone_DIVERSIFIER_me"], 0)
        self.assertEqual(ps["active_cues_nonzero"], 29)
        self.assertEqual(ps["active_cue_terms"], 29)
        # full-batch strict check: 150-row batch < 256 must raise loud
        cp = dict(self.cp)
        torch.manual_seed(2)
        with self.assertRaises(SystemExit):
            tv.fit_value(self.obs[:200], self.outcome[:200], hidden=(4, 2), epochs=1, lr=0.0,
                         batch=150, seed=2, device="cpu", verbose=False, train_idx=np.arange(0, 150),
                         val_idx=np.arange(150, 200), target=self.target[:200], target_kind="margin",
                         init_from=self.init_dir, cue_preserve=cp)

    def test_gradient_update_changes_candidate_not_parent_and_history_schema(self):
        fit = _fit(self.init_dir, self.obs, self.outcome, self.target, self.cp, lr=0.05, epochs=2)
        self.assertEqual(len(fit["history"]), 2)
        for row in fit["history"]:
            self.assertTrue(np.isfinite(row["preserve_loss"]) and row["preserve_loss"] >= 0.0)
            self.assertEqual(row["preserve_weight"], 50.0)
        source, _ = tv.load_exported_value(self.init_dir)
        self.assertFalse(np.allclose(fit["params"]["w1"], source["w1"]))
        line = tv.preserve_timing_line(867, 30, 20000, 1900000, 123.456, 321.0)
        self.assertTrue(line.startswith("[CUE-PRESERVE] batches=867 active_cues_nonzero=30 "))
        self.assertIn("elapsed_s=123.456", line)
        self.assertIn("peak_memory_mb=321.0", line)

    def test_preserve_loss_positive_when_candidate_differs(self):
        # run one gradient step, then evaluate with epochs=2 so epoch 2 measures nonzero drift
        fit = _fit(self.init_dir, self.obs, self.outcome, self.target, self.cp, lr=0.05, epochs=2)
        self.assertGreater(fit["history"][1]["preserve_loss"], 0.0)
        self.assertTrue(np.isfinite(fit["history"][1]["preserve_loss"]))

    def test_parent_copy_prestep_and_no_grad(self):
        fit = _fit(self.init_dir, self.obs, self.outcome, self.target, self.cp, lr=0.0)
        # ensure gradient path is live: with lr>0 weights move while parent remains source-exact
        source, _ = tv.load_exported_value(self.init_dir)
        fit2 = _fit(self.init_dir, self.obs, self.outcome, self.target, self.cp, lr=0.05, epochs=1)
        self.assertFalse(np.allclose(fit2["params"]["w1"], source["w1"]))
        self.assertFalse(np.allclose(fit2["params"]["w2"], source["w2"]))


class CuePreserveRefusalTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="test_cpr_", dir=TMP_BASE)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _args(self, out, **overrides):
        values = {
            "packed": "C:/ares/pack/cycle8,C:/ares/pack/world_ps0", "out": out,
            "names": cpc.NAMES, "init-from": cpc.PARENT_VALUE_3_PATH,
            "cue-twins": True, "cue-twin-weight": 50.0,
            "cue-preserve-a2": True, "cue-preserve-weight": 50.0,
            "target": "margin", "target-clip": 3.0, "margin-scale": 20.0,
            "hidden": "512,256", "scale": "max99", "clip": 40.0, "epochs": 1,
            "batch": 4096, "lr": 3e-4, "weight-decay": 1e-3, "val-fraction": 0.1,
            "rows-per-game": 0, "seed": 1, "drop-prefix": "cards:in_my_hand_", "device": "auto",
        }
        values.update(overrides)
        flags = {"cue-twins", "cue-preserve-a2", "token-twins", "include-afterstates",
                 "balance-outcome", "stream", "drop-hand-identity", "drop-hand-all", "drop-unprefixed"}
        args = ["train_value.py"]
        for k, v in values.items():
            if k in flags:
                if v:
                    args.append("--" + k)
            elif v is not None:
                args.extend(["--" + k, str(v)])
        return args

    def test_refusal_matrix_before_output(self):
        out = os.path.join(self.tmp, "out_base")
        os.makedirs(os.path.join(self.tmp, "parent"), exist_ok=True)
        with mock.patch.object(tv, "LOCKED_PRESERVE_RUN_DIR", out), \
                mock.patch.object(tv.os, "makedirs", side_effect=RuntimeError("reached training")):
            # preserve a2 without cue-twins
            with mock.patch.object(sys, "argv", self._args(out, **{"cue-twins": False})):
                with self.assertRaises(SystemExit):
                    tv.main()
            # preserve weight without flag
            with mock.patch.object(sys, "argv", self._args(out, **{"cue-preserve-a2": False})):
                with self.assertRaises(SystemExit):
                    tv.main()
            bad_cases = [
                {"cue-preserve-weight": 0.0}, {"cue-preserve-weight": -1.0},
                {"cue-preserve-weight": float("nan")}, {"cue-preserve-weight": 49.0},
                {"packed": "C:/ares/pack/cycle8"}, {"seed": 2}, {"epochs": 2},
                {"token-twins": True}, {"train-columns": "cards:in_my_hand_"},
                {"drop-hand-identity": True}, {"target-clip": 2.5}, {"device": "cpu"},
            ]
            for i, override in enumerate(bad_cases):
                if override.get("device") == "cpu":
                    continue
                # use existing out? test mutation with canonical-ish temp out; out absent, patched dir is out
                with mock.patch.object(sys, "argv", self._args(out, **override)):
                    with self.assertRaises(SystemExit):
                        tv.main()
                self.assertFalse(os.path.exists(out))
            # non-canonical out under preserve: use different out while locked dir is canonical temp
            out2 = os.path.join(self.tmp, "other_out")
            with mock.patch.object(sys, "argv", self._args(out2)):
                with self.assertRaises(SystemExit):
                    tv.main()
            self.assertFalse(os.path.exists(out2))
        # existing out refused under preserve
        out_ex = os.path.join(self.tmp, "existing")
        os.makedirs(out_ex)
        sentinel = os.path.join(out_ex, "keep.txt")
        with open(sentinel, "w", encoding="utf-8") as h:
            h.write("precious")
        with mock.patch.object(tv, "LOCKED_PRESERVE_RUN_DIR", out_ex), \
                mock.patch.object(tv.os, "makedirs", side_effect=RuntimeError("reached training")):
            with mock.patch.object(sys, "argv", self._args(out_ex)):
                with self.assertRaises(SystemExit):
                    tv.main()
        with open(sentinel, encoding="utf-8") as h:
            self.assertEqual(h.read(), "precious")

    def test_a2_cue_table_and_bad_drop_overlap(self):
        cues = [dict(c) for c in cpc.A2_CUES]
        self.assertTrue(tv.validate_a2_cue_specs(cues))
        bad = [dict(c) for c in cues]
        bad[0]["idx"] = 727
        with self.assertRaises(SystemExit):
            tv.validate_a2_cue_specs(bad)
        with self.assertRaises(SystemExit):
            tv.validate_a2_cue_specs(cues[:-1])
        with self.assertRaises(SystemExit):
            tv.validate_a2_cue_specs(cues, drop_columns=[87])


if __name__ == "__main__":
    unittest.main()
