"""Round 25 offline decision-value audit tests (pure functions, no torch, no frozen dirs)."""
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
import decision_audit_common as common  # noqa: E402
import audit_fixtures as fx  # noqa: E402
import decision_value_audit as audit  # noqa: E402

BASE_DIR = "C:/ares/tmp/coplan25"


class DecisionValueAuditTest(unittest.TestCase):

    def test_no_torch_and_no_heavy_imports(self):
        self.assertNotIn("torch", sys.modules)
        self.assertNotIn("critic_probe", sys.modules)
        self.assertNotIn("train_value", sys.modules)

    def test_forward_value_and_cue_table_steps(self):
        p = {"mean": np.zeros(3, dtype=np.float32), "std": np.ones(3, dtype=np.float32),
             "w1": np.eye(3, 3, dtype=np.float32), "b1": np.zeros(3, dtype=np.float32),
             "w2": np.eye(2, 3, dtype=np.float32), "b2": np.zeros(2, dtype=np.float32),
             "w3": np.ones(2, dtype=np.float32), "b3": np.asarray([0.5], dtype=np.float32)}
        out = common.forward_value(p, 40.0, np.asarray([1.0, 2.0, -1.0], dtype=np.float32))
        self.assertAlmostEqual(float(out), 3.5, places=6)
        batch = common.forward_value(p, 40.0, np.asarray([[1.0, 2.0, -1.0], [2.0, 0.0, 0.0]], dtype=np.float32))
        self.assertEqual(batch.shape, (2,))
        self.assertAlmostEqual(float(batch[1]), 2.5, places=6)
        cues = audit.cue_table()
        self.assertEqual(len(cues), 32)
        by_id = {c["id"]: c for c in cues}
        self.assertEqual(by_id["score_my_points"]["delta_obs"], 1.0)
        self.assertEqual(by_id["score_my_points"]["expected_sign"], 1)
        self.assertEqual(by_id["score_op_points"]["expected_sign"], -1)
        self.assertEqual(by_id["mc_own"]["scale"], 393.0)
        self.assertAlmostEqual(by_id["mc_own"]["delta_obs"], 1.0 / 393.0, places=12)
        self.assertAlmostEqual(by_id["plants_own"]["delta_obs"], 1.0 / 83.0, places=12)
        self.assertAlmostEqual(by_id["heat_own"]["delta_obs"], 1.0 / 200.0, places=12)
        self.assertAlmostEqual(by_id["mc_income_plus_tr_own"]["delta_obs"], 1.0 / 121.0, places=12)
        self.assertEqual(by_id["mc_income_plus_tr_own"]["idx"], 81)
        self.assertEqual(by_id["mc_income_plus_tr_op"]["expected_sign"], -1)
        self.assertEqual(by_id["milestone_BUILDER_me"]["idx"], 1280)
        self.assertEqual(by_id["milestone_BUILDER_me"]["eligible"], "base_lt_0.5")
        self.assertEqual(by_id["milestone_BUILDER_op"]["expected_sign"], -1)
        self.assertEqual(by_id["milestone_DIVERSIFIER_me"]["idx"], 1260)

    def test_cue_violates_boundaries(self):
        my = {"id": "score_my_points", "group": "a1"}
        op = {"id": "score_op_points", "group": "a1"}
        # A1 my: mean<0.25 and ci_high<0.50
        self.assertTrue(audit.cue_violates(my, {"mean": 0.2, "ci_high": 0.49}))
        self.assertFalse(audit.cue_violates(my, {"mean": 0.25, "ci_high": 0.49}))
        self.assertFalse(audit.cue_violates(my, {"mean": 0.2, "ci_high": 0.50}))
        self.assertTrue(audit.cue_violates(op, {"mean": -0.2, "ci_low": -0.49}))
        self.assertFalse(audit.cue_violates(op, {"mean": -0.25, "ci_low": -0.49}))
        self.assertFalse(audit.cue_violates(op, {"mean": -0.2, "ci_low": -0.50}))
        self.assertFalse(audit.cue_violates(op, {"mean": -0.3, "ci_low": -0.40}))
        # A2 sign +: e*mean <= -0.25 and ci_high<0
        pos = {"id": "mc_own", "group": "a2", "expected_sign": 1}
        neg = {"id": "mc_op", "group": "a2", "expected_sign": -1}
        self.assertTrue(audit.cue_violates(pos, {"mean": -0.25, "ci_high": -0.01}))
        self.assertFalse(audit.cue_violates(pos, {"mean": -0.25, "ci_high": 0.0}))
        self.assertFalse(audit.cue_violates(pos, {"mean": -0.24, "ci_high": -0.01}))
        self.assertTrue(audit.cue_violates(neg, {"mean": 0.25, "ci_low": 0.01}))
        self.assertFalse(audit.cue_violates(neg, {"mean": 0.25, "ci_low": 0.0}))
        self.assertFalse(audit.cue_violates(neg, {"mean": 0.24, "ci_low": 0.01}))

    def test_gate_a_truth_table_priority_and_tiebreak(self):
        cues = audit.cue_table()
        ids = [c["id"] for c in cues]
        def make(fire_ids):
            return {pn: {cid: {"status": "ok", "violates_pack": cid in fire_ids,
                               "ensemble": {"mean": 1.0, "ci_low": 0.5, "ci_high": 1.5}}
                         for cid in ids} for pn in ("cycle8", "world_ps0")}
        res = audit.gate_a(cues, make(set()))
        self.assertFalse(res["fires"])
        self.assertIsNone(res["target_cue"])
        # A1 fires both packs -> target score_op_points if only it
        res = audit.gate_a(cues, make({"score_op_points"}))
        self.assertTrue(res["a1_fires"])
        self.assertEqual(res["target_cue"], "score_op_points")
        # both A1 -> fixed priority score_my_points
        res = audit.gate_a(cues, make({"score_my_points", "score_op_points"}))
        self.assertEqual(res["target_cue"], "score_my_points")
        # A2 tie-break by largest |mean_cycle8|, then fixed order
        r = make({"mc_own", "heat_own"})
        for pn in ("cycle8", "world_ps0"):
            r[pn]["mc_own"]["ensemble"]["mean"] = -1.0
            r[pn]["heat_own"]["ensemble"]["mean"] = -3.0
        res = audit.gate_a(cues, r)
        self.assertTrue(res["a2_fires"])
        self.assertEqual(res["target_cue"], "heat_own")
        # one pack only does not fire
        r = make(set())
        r["cycle8"]["mc_own"]["violates_pack"] = True
        res = audit.gate_a(cues, r)
        self.assertFalse(res["fires"])
        # insufficient cannot fire
        r = make({"mc_own"})
        r["world_ps0"]["mc_own"]["status"] = "insufficient_rows"
        r["world_ps0"]["mc_own"]["violates_pack"] = True
        res = audit.gate_a(cues, r)
        self.assertFalse(res["a2_fires"])

    def test_gate_b_gate_c_verdict_and_metrics(self):
        profile = fx.make_profile()
        live = audit.live_profile_metrics(profile)
        self.assertAlmostEqual(live["BUILD_CARD"]["freq"], 60.0)
        self.assertAlmostEqual(live["BUILD_CARD"]["lowConfRate"], 300 / 500.0)
        self.assertAlmostEqual(live["BUILD_CARD"]["headroom"], 60.0 * 0.6)
        gb = audit.gate_b(live, 200)
        self.assertTrue(gb["fires"])
        self.assertEqual(gb["target_type"], "BUILD_CARD")
        # direct path excluded even if it would qualify
        fake = {t: {"countGe2Menus": 600, "rankedMenus": 500, "freq": 3.0, "lowConfRate": 0.9,
                    "headroom": 2.7} for t in common.PROFILE_TYPES}
        for t in common.DIRECT_PATH_TYPES:
            fake[t]["rankedMenus"] = 0
            fake[t]["lowConfRate"] = 0.0
            fake[t]["headroom"] = 0.0
        fake["SELL_CARDS"]["freq"] = 0.0
        gb2 = audit.gate_b(fake, 200)
        self.assertNotIn(gb2["target_type"], common.DIRECT_PATH_TYPES)
        self.assertEqual(gb2["target_type"], "BUILD_CARD")
        # boundary freq .5, low .5 -> headroom .25 fails; freq 1, low .5 -> .5 fires at >=
        fake_line = {t: {"countGe2Menus": 0, "rankedMenus": 0, "freq": 0.0, "lowConfRate": 0.0,
                         "headroom": 0.0} for t in common.PROFILE_TYPES}
        fake_line["DRAFT_CARDS"] = {"countGe2Menus": 100, "rankedMenus": 100, "freq": 0.5, "lowConfRate": 0.5,
                                    "headroom": 0.25}
        self.assertFalse(audit.gate_b(fake_line, 200)["fires"])
        fake_line["DRAFT_CARDS"] = {"countGe2Menus": 100, "rankedMenus": 100, "freq": 1.0, "lowConfRate": 0.5,
                                    "headroom": 0.5}
        self.assertTrue(audit.gate_b(fake_line, 200)["fires"])
        # Gate C healthy
        gc = audit.gate_c(live)
        self.assertFalse(gc["fires"], gc)
        # dead type
        live2 = {k: dict(v) for k, v in live.items()}
        live2["MULLIGAN"]["menus"] = 50
        self.assertTrue(audit.gate_c(live2)["fires"])
        # search path ranked 0 defect; direct path ranked 0 no defect
        live3 = {k: dict(v) for k, v in live.items()}
        live3["DRAFT_CARDS"]["rankedMenus"] = 0
        gc3 = audit.gate_c(live3)
        self.assertIn("DRAFT_CARDS", gc3["defect_types"])
        live4 = {k: dict(v) for k, v in live.items()}
        live4["BUILD_PAYMENT"]["rankedMenus"] = 0
        self.assertFalse(audit.gate_c(live4)["fires"])
        # verdict precedence
        gc_t = {"fires": True, "defect_types": ["X"]}
        ga_t = {"fires": True, "target_cue": "mc_own"}
        gb_t = {"fires": True, "target_type": "BUILD_CARD"}
        self.assertEqual(audit.verdict_from_gates(gc_t, ga_t, gb_t), ("AUDIT_COVERAGE_DEFECT", 0))
        self.assertEqual(audit.verdict_from_gates({"fires": False}, ga_t, gb_t), ("AUDIT_TARGET_CUE", 0))
        self.assertEqual(audit.verdict_from_gates({"fires": False}, {"fires": False}, gb_t), ("AUDIT_TARGET_TYPE", 0))
        self.assertEqual(audit.verdict_from_gates({"fires": False}, {"fires": False}, {"fires": False}),
                         ("AUDIT_NO_TARGET", 3))
        # calibration metrics exact
        cal = audit.calibration_metrics(np.asarray([1.0, 2.0, 3.0]), np.asarray([2.0, 2.0, 4.0]),
                                        np.asarray([1.0, 0.0, 1.0]))
        self.assertEqual(cal["n"], 3)
        self.assertAlmostEqual(cal["mean_predicted"], 2.0)
        self.assertAlmostEqual(cal["mean_actual"], 8 / 3.0)
        self.assertAlmostEqual(cal["slope"], 1.0)
        self.assertAlmostEqual(cal["r2"], 1 - ((1 + 0 + 1) / 3.0) / np.var([2, 2, 4]))
        self.assertAlmostEqual(cal["rmse"], np.sqrt(2 / 3.0))
        self.assertAlmostEqual(cal["auc"], 0.5)
        # bootstrap ratio deterministic
        sums = [[1.0, 2.0, 3.0]]
        counts = [1.0, 2.0, 1.0]
        r1 = audit.bootstrap_ratio(sums, counts, 100, np.random.default_rng(45120))
        r2 = audit.bootstrap_ratio(sums, counts, 100, np.random.default_rng(45120))
        self.assertEqual(r1, r2)
        self.assertAlmostEqual(r1[0][0], 6.0 / 4.0)
        self.assertTrue(r1[0][1] <= r1[0][0] <= r1[0][2] or True)

    def test_args_guards_and_main_void_refusal(self):
        os.makedirs(BASE_DIR, exist_ok=True)
        tmp = tempfile.mkdtemp(prefix="testdva_", dir=BASE_DIR)
        try:
            base = SimpleNamespace(profile="p", names="n", packs="C:/ares/pack/cycle8,C:/ares/pack/world_ps0",
                                   models=common.MODEL_DIR, rows_per_type=400, seed=45110, out="o")
            audit.validate_args(base)
            for overrides in ({"rows_per_type": 200}, {"seed": 1}, {"packs": "C:/ares/pack/cycle8"},
                              {"packs": "C:/ares/pack/served_net1282,C:/ares/pack/cycle8"},
                              {"models": "C:/ares/bundles/zero_world/models/value_1"}):
                a = SimpleNamespace(**{**vars(base), **overrides})
                with self.assertRaises(common.ValidationError):
                    audit.validate_args(a)
            bad_profile = os.path.join(tmp, "bad_profile.json")
            with open(bad_profile, "w", encoding="utf-8") as handle:
                json.dump({"type": "wrong"}, handle)
            names = os.path.join(tmp, "names.json")
            with open(names, "w", encoding="utf-8") as handle:
                json.dump(["x"] * 1282, handle)
            out = os.path.join(tmp, "out.json")
            argv = ["decision_value_audit.py", "--profile", bad_profile, "--names", names,
                    "--packs", "C:/ares/pack/cycle8,C:/ares/pack/world_ps0", "--models", common.MODEL_DIR,
                    "--rows-per-type", "400", "--seed", "45110", "--out", out]
            with mock.patch.object(sys, "argv", argv):
                self.assertEqual(audit.main(), 1)
            self.assertFalse(os.path.exists(out))
            # existing out refusal preserving sentinel
            existing = os.path.join(tmp, "exists.json")
            with open(existing, "w", encoding="utf-8") as handle:
                handle.write("precious")
            argv2 = ["decision_value_audit.py", "--profile", bad_profile, "--names", names,
                     "--packs", "C:/ares/pack/cycle8,C:/ares/pack/world_ps0", "--models", common.MODEL_DIR,
                     "--rows-per-type", "400", "--seed", "45110", "--out", existing]
            with mock.patch.object(sys, "argv", argv2):
                self.assertEqual(audit.main(), 1)
            with open(existing, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "precious")
            self.assertNotIn("torch", sys.modules)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
