"""Round 26 cue_twin_screen tests: torch-free, synthetic tiny fixtures, frozen-dir safe."""
import copy
import json
import math
import os
import shutil
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ML = os.path.dirname(HERE)
sys.path.insert(0, ML)
sys.path.insert(0, HERE)
import cue_twin_common as common  # noqa: E402
import cue_twin_screen as screen  # noqa: E402

TMP_BASE = "C:/Users/user/AppData/Local/Temp/opencode"
os.makedirs(TMP_BASE, exist_ok=True)
ACTIVE_TMP = "C:/ares/tmp/coplan26"


def _heldout_keys(n):
    out = []
    k = 1
    while len(out) < n:
        if bool(common.heldout_mask(np.asarray([k], dtype=np.uint64), 0.1)[0]):
            out.append(k)
        k += 1
    return out


def _nonheldout_keys(n):
    out = []
    k = 1
    while len(out) < n:
        if not bool(common.heldout_mask(np.asarray([k], dtype=np.uint64), 0.1)[0]):
            out.append(k)
        k += 1
    return out


def _write_synthetic_pack(root, heldout_n=410, nonheldout_n=20, with_obs=True, base_key=0):
    os.makedirs(root, exist_ok=True)
    held = _heldout_keys(heldout_n)
    non = _nonheldout_keys(nonheldout_n)
    if base_key:
        held = [k for k in range(base_key, base_key + 20000)
                if bool(common.heldout_mask(np.asarray([k], dtype=np.uint64), 0.1)[0])][:heldout_n]
    games = np.asarray(held + non, dtype=np.uint64)
    rows = len(games)
    types = {}
    for ti, t in enumerate(common.CUE_TYPES):
        types[t] = {"rows": rows, "chunks": 1, "obsSize": common.OBS_SIZE, "hash": "test"}
    manifest = {
        "out": root, "source": "C:/ares/spl/test_synthetic", "obsSize": common.OBS_SIZE,
        "observationLayout": "ObservationBuilder synthetic 2026-12a",
        "observationHash": common.OBS_HASH, "types": types,
        "recipe": {"generator": "C:/ares/bundles/zero_test", "opponent_bundle": "",
                   "set": ["ares.agent.sell=false"]},
    }
    with open(os.path.join(root, "manifest.json"), "w", encoding="utf-8") as handle:
        json.dump(manifest, handle)
    for ti, t in enumerate(common.CUE_TYPES):
        margin = (np.arange(rows, dtype=np.float64) - rows / 2.0) / 10.0 + ti
        outcome = ((np.arange(rows) + ti) % 2).astype(np.float64)
        np.savez(os.path.join(root, t + ".lab.npz"), keep=np.ones(rows, dtype=bool),
                 margin=margin, outcome=outcome, game=games, round=np.ones(rows, dtype=np.int64),
                 seat=(np.arange(rows) % 2).astype(np.int64))
        if with_obs:
            obs = np.zeros((rows, common.OBS_SIZE), dtype="<f2")
            obs[:, 0] = np.arange(rows, dtype=np.float32)
            obs[:, 7] = ti
            with open(os.path.join(root, t + ".obs.f16"), "wb") as handle:
                obs.tofile(handle)
    return root


class CueTwinScreenTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="test_cts_", dir=TMP_BASE)
        cls.pack = _write_synthetic_pack(os.path.join(cls.tmp, "pack_mix"), 410, 20, with_obs=True)
        cls.tiny = _write_synthetic_pack(os.path.join(cls.tmp, "pack_tiny"), 10, 0, with_obs=False)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_no_torch_or_trainer_imports(self):
        self.assertNotIn("torch", sys.modules)
        self.assertNotIn("train_value", sys.modules)
        self.assertNotIn("train_phase", sys.modules)
        self.assertNotIn("critic_probe", sys.modules)

    def test_deterministic_heldout_sampling_and_per_type_counts(self):
        rng1 = np.random.default_rng(46110)
        p1 = screen.sample_pack_data(self.pack, "cycle8", rng1, expected_per_type_heldout=None)
        rng2 = np.random.default_rng(46110)
        p2 = screen.sample_pack_data(self.pack, "cycle8", rng2, expected_per_type_heldout=None)
        self.assertEqual(p1["rows"], 4000)
        self.assertEqual(p1["heldout_rows"], 4100)
        for t in common.CUE_TYPES:
            self.assertEqual(len(p1["types"][t]["obs"]), 400)
            self.assertEqual(int(p1["per_type_heldout_counts"][t]), 410)
            self.assertTrue(np.all(common.heldout_mask(p1["types"][t]["game"], 0.1)))
            self.assertTrue(np.all(p1["types"][t]["game"] > 0))
            np.testing.assert_array_equal(p1["types"][t]["obs"], p2["types"][t]["obs"])
            np.testing.assert_array_equal(p1["types"][t]["margin"], p2["types"][t]["margin"])
            np.testing.assert_array_equal(p1["types"][t]["game"], p2["types"][t]["game"])
        # different seed consumes same seed for first type? first type has >400 eligible, so differs
        rng3 = np.random.default_rng(46111)
        p3 = screen.sample_pack_data(self.pack, "cycle8", rng3, expected_per_type_heldout=None)
        self.assertFalse(np.array_equal(p1["types"][common.CUE_TYPES[0]]["game"],
                                        p3["types"][common.CUE_TYPES[0]]["game"]))
        # too few heldout rows -> VOID V_sampling
        with self.assertRaises(screen.ScreenVoid) as ctx:
            screen.sample_pack_data(self.tiny, "cycle8", np.random.default_rng(46110),
                                    expected_per_type_heldout=None)
        self.assertEqual(ctx.exception.condition, "V_sampling")
        # wrong expected total -> VOID V_heldout_split_proof
        with self.assertRaises(screen.ScreenVoid) as ctx:
            screen.sample_pack_data(self.pack, "cycle8", np.random.default_rng(46110),
                                    expected_per_type_heldout=123)
        self.assertEqual(ctx.exception.condition, "V_heldout_split_proof")

    def _linear_params(self, scale=0.05):
        obs = common.OBS_SIZE
        params = {
            "mean": np.zeros(obs, dtype=np.float32), "std": np.ones(obs, dtype=np.float32),
            "w1": np.zeros((4, obs), dtype=np.float32), "b1": np.zeros(4, dtype=np.float32),
            "w2": np.zeros((2, 4), dtype=np.float32), "b2": np.zeros(2, dtype=np.float32),
            "w3": np.asarray([scale, -scale], dtype=np.float32), "b3": np.zeros(1, dtype=np.float32),
        }
        params["w1"][0, common.OWN_COL] = 1.0
        params["w1"][1, common.OP_COL] = 1.0
        params["w2"][0, 0] = 1.0
        params["w2"][1, 1] = 1.0
        return params

    def _cue_bases(self):
        models = {name: {"params": self._linear_params()} for name in
                  ("parent_value_1", "parent_value_2", "parent_value_3", "candidate_value_3")}
        bases = {}
        for pn in common.PACK_NAMES:
            rng = np.random.default_rng(100 if pn == "cycle8" else 200)
            n = 120
            obs = np.zeros((n, common.OBS_SIZE), dtype=np.float32)
            obs[:, common.OWN_COL] = rng.integers(0, 10, size=n)
            obs[:, common.OP_COL] = rng.integers(0, 10, size=n)
            obs[100:, 1260] = 1.0  # milestone eligible mask first 100 rows only
            margin = np.asarray([0.0, 59.0, 60.0, 61.0, -59.0, -60.0, -61.0, 100.0] * 15, dtype=np.float64)
            game = np.arange(1, n + 1, dtype=np.uint64) * 3 + (0 if pn == "cycle8" else 1000)
            preds = screen.base_predictions(models, obs)
            bases[pn] = {"obs": obs, "margin": margin, "outcome": (np.arange(n) % 2).astype(np.float64),
                         "game": game, "preds": preds}
        return bases, models

    def test_cue_audit_exact_arithmetic_expected_derivative_and_skip_rng(self):
        bases, models = self._cue_bases()
        calls = {"n": 0}
        real_default_rng = np.random.default_rng

        class CountingRng:
            def __init__(self, seed):
                self.inner = real_default_rng(seed)

            def integers(self, *args, **kwargs):
                calls["n"] += 1
                return self.inner.integers(*args, **kwargs)

        with mock.patch.object(screen.np.random, "default_rng",
                               side_effect=lambda seed: CountingRng(seed)):
            res = screen.cue_audit(bases, models)
        # all cues except milestone rows with base>=0.5 (we set one milestone all ones: DIVERSIFIER me,
        # and also milestones after first rows? only index 1260 is set all ones for rows>=100 but first100 base0)
        # no: first 100 rows base 0 for 1260 so eligible 100 ok; set another column all ones to test skip
        insufficient = [cid for cid, v in res["cues"].items()
                        if any(v[pn]["status"] == "insufficient_rows" for pn in common.PACK_NAMES)]
        ok_pairs = sum(1 for cid, v in res["cues"].items() for pn in common.PACK_NAMES
                       if v[pn]["status"] == "ok")
        self.assertEqual(calls["n"], ok_pairs)
        own = res["cues"]["score_my_points"]["cycle8"]
        op = res["cues"]["score_op_points"]["cycle8"]
        self.assertEqual(own["status"], "ok")
        self.assertEqual(op["status"], "ok")
        for name in screen.SERIES_NAMES:
            self.assertAlmostEqual(own["series"][name]["mean"], 1.0, places=6)
            self.assertAlmostEqual(op["series"][name]["mean"], -1.0, places=6)
            self.assertAlmostEqual(own["series"][name]["ci_low"], 1.0, places=6)
            self.assertAlmostEqual(op["series"][name]["ci_high"], -1.0, places=6)
        mc = res["cues"]["mc_own"]["cycle8"]
        self.assertEqual(mc["status"], "ok")
        self.assertAlmostEqual(mc["series"]["candidate_trio"]["mean"], 0.0, places=6)
        # milestone 1260 eligible first 100 rows: delta 0 because linear model ignores it; n_rows 100
        ms = res["cues"]["milestone_DIVERSIFIER_me"]["cycle8"]
        self.assertEqual(ms["status"], "ok")
        self.assertEqual(ms["n_rows"], 100)
        # expected clipped derivative exact: margins repeated pattern
        m = bases["cycle8"]["margin"]
        exp_own = float(np.mean(np.clip(m + 1, -60, 60) - np.clip(m, -60, 60)))
        exp_op = float(np.mean(np.clip(m - 1, -60, 60) - np.clip(m, -60, 60)))
        self.assertAlmostEqual(res["expected_clipped_target_derivative"]["cycle8"]["own_mean"], exp_own, places=10)
        self.assertAlmostEqual(res["expected_clipped_target_derivative"]["cycle8"]["op_mean"], exp_op, places=10)
        self.assertAlmostEqual(res["expected_clipped_target_derivative"]["cycle8"]["saturated_fraction"],
                               float(np.mean(np.abs(m) >= 60)), places=10)
        # deterministic same output twice
        res2 = screen.cue_audit(bases, models)
        self.assertEqual(json.dumps(res, sort_keys=True), json.dumps(res2, sort_keys=True))

    def test_insufficient_rows_skipped_no_rng_draw(self):
        bases, models = self._cue_bases()
        # make milestone DIVERSIFIER_me ineligible everywhere in both packs
        for pn in common.PACK_NAMES:
            bases[pn]["obs"][:, 1260] = 1.0
        calls = {"n": 0}
        real = np.random.default_rng

        class CountingRng:
            def __init__(self, seed):
                self.inner = real(seed)

            def integers(self, *args, **kwargs):
                calls["n"] += 1
                return self.inner.integers(*args, **kwargs)

        with mock.patch.object(screen.np.random, "default_rng",
                               side_effect=lambda seed: CountingRng(seed)):
            res = screen.cue_audit(bases, models)
        self.assertEqual(res["cues"]["milestone_DIVERSIFIER_me"]["cycle8"]["status"], "insufficient_rows")
        self.assertIsNone(res["cues"]["milestone_DIVERSIFIER_me"]["cycle8"]["series"])
        self.assertEqual(res["cues"]["milestone_DIVERSIFIER_me"]["world_ps0"]["status"], "insufficient_rows")
        ok_pairs = sum(1 for cid, v in res["cues"].items() for pn in common.PACK_NAMES
                       if v[pn]["status"] == "ok")
        self.assertEqual(calls["n"], ok_pairs)

    def test_ratio_bootstrap_and_fit_calibration_and_delta_suffstats(self):
        sums = [np.asarray([1.0, 2.0, 3.0]), np.asarray([-1.0, 0.0, 1.0])]
        counts = np.asarray([1.0, 2.0, 1.0])
        idx = np.asarray([[0, 1, 1], [2, 0, 0]], dtype=np.int64)
        stats = screen._ratio_bootstrap_from_idx(sums, counts, idx)
        self.assertEqual(len(stats), 2)
        self.assertAlmostEqual(stats[0][0], 6.0 / 4.0)
        self.assertEqual(stats[1][0], 0.0)
        for mean, lo, hi in stats:
            self.assertLessEqual(lo, hi)
        # calibration exact
        cal = screen._calibration(np.asarray([1.0, 2.0, 3.0, 4.0]),
                                  np.asarray([1.0, 2.0, 3.0, 4.0]),
                                  np.asarray([0.0, 0.0, 1.0, 1.0]))
        self.assertAlmostEqual(cal["r2"], 1.0)
        self.assertAlmostEqual(cal["auc"], 1.0)
        self.assertAlmostEqual(cal["slope"], 1.0)
        self.assertAlmostEqual(cal["rmse"], 0.0)
        tie = screen._calibration(np.asarray([1.0, 1.0, 2.0, 2.0]),
                                  np.asarray([1.0, 2.0, 3.0, 4.0]),
                                  np.asarray([0.0, 1.0, 0.0, 1.0]))
        self.assertAlmostEqual(tie["auc"], 0.5)
        # cluster sufficient stats + bootstrap exact vs manual resample
        games = np.asarray([1, 1, 2, 2, 3], dtype=np.uint64)
        y = np.asarray([1.0, 2.0, 3.0, 4.0, 5.0])
        pp = np.asarray([1.0, 1.0, 2.0, 2.0, 3.0])
        pc = np.asarray([1.5, 1.5, 2.0, 3.0, 4.0])
        suff = screen._cluster_suff(games, y, pp, pc)
        idx2 = np.asarray([[0, 0, 1], [1, 2, 2], [2, 0, 1]], dtype=np.int64)
        got = screen._bootstrap_delta_r2(suff, idx2)
        uniq = np.asarray([1, 2, 3], dtype=np.uint64)
        for row, draw in enumerate(idx2):
            clusters = uniq[draw]
            mask = np.isin(games, clusters)
            # duplicate clusters in draw must be weighted by occurrence in draw
            ys, yps, ycs = [], [], []
            for c in draw:
                m = games == uniq[c]
                ys.append(y[m]); yps.append(pp[m]); ycs.append(pc[m])
            ys = np.concatenate(ys); yps = np.concatenate(yps); ycs = np.concatenate(ycs)
            sst = np.sum((ys - ys.mean()) ** 2)
            r2p = 1.0 - np.sum((ys - yps) ** 2) / sst
            r2c = 1.0 - np.sum((ys - ycs) ** 2) / sst
            self.assertAlmostEqual(got[row], r2c - r2p, places=12)

    def test_fit_evaluation_synthetic_and_bootstrap_shared_idx(self):
        bases, models = self._cue_bases()
        # fit needs both classes per pack and enough rows; bases already 120 rows with alternating outcome
        out = screen.fit_evaluation(bases, models)
        for pn in ("cycle8", "world_ps0", "pooled"):
            self.assertIn(pn, out)
            for name in screen.FIT_SERIES:
                self.assertIn(name, out[pn])
            self.assertIn("bootstrap_delta_member_r2_ci", out[pn])
            self.assertIn("bootstrap_delta_trio_r2_ci", out[pn])
        self.assertEqual(out["pooled"]["n"], 240)
        self.assertEqual(out["pooled"]["delta_member"]["dR2"], 0.0)
        self.assertEqual(out["pooled"]["delta_trio"]["dR2"], 0.0)
        # same seed deterministic
        out2 = screen.fit_evaluation(bases, models)
        self.assertEqual(json.dumps(out, sort_keys=True), json.dumps(out2, sort_keys=True))

    def test_a2_violation_and_series_firing(self):
        pos = {"expected_sign": 1}
        neg = {"expected_sign": -1}
        self.assertTrue(screen._a2_violates(pos, {"mean": -0.25, "ci_high": -0.01, "ci_low": -0.5}))
        self.assertFalse(screen._a2_violates(pos, {"mean": -0.25, "ci_high": 0.0, "ci_low": -0.5}))
        self.assertFalse(screen._a2_violates(pos, {"mean": -0.24, "ci_high": -0.01, "ci_low": -0.5}))
        self.assertTrue(screen._a2_violates(neg, {"mean": 0.25, "ci_low": 0.01, "ci_high": 0.5}))
        self.assertFalse(screen._a2_violates(neg, {"mean": 0.25, "ci_low": 0.0, "ci_high": 0.5}))
        self.assertFalse(screen._a2_violates(neg, {"mean": 0.24, "ci_low": 0.01, "ci_high": 0.5}))
        self.assertFalse(screen._a2_violates(pos, None))
        cues = common.cue_table()
        cue_res = {"cues": {}}
        for cue in cues:
            cue_res["cues"][cue["id"]] = {}
            for pn in common.PACK_NAMES:
                series = {}
                for name in ("parent_value_1", "parent_value_2", "parent_value_3", "candidate_value_3",
                             "parent_trio", "candidate_trio"):
                    series[name] = {"mean": 0.0, "ci_low": -0.1, "ci_high": 0.1}
                cue_res["cues"][cue["id"]][pn] = {"status": "ok", "series": series}
        # parent_member violates both packs on mc_own; candidate_member does not; parent_trio violates one pack only;
        # candidate_trio violates both packs but not subset -> separate sets
        for pn in common.PACK_NAMES:
            cue_res["cues"]["mc_own"][pn]["series"]["parent_value_3"] = {
                "mean": -0.5, "ci_low": -0.7, "ci_high": -0.1}
            cue_res["cues"]["mc_own"][pn]["series"]["candidate_trio"] = {
                "mean": -0.6, "ci_low": -0.8, "ci_high": -0.2}
        cue_res["cues"]["mc_own"]["cycle8"]["series"]["parent_trio"] = {
            "mean": -0.6, "ci_low": -0.8, "ci_high": -0.2}
        cue_res["cues"]["mc_op"]["cycle8"]["status"] = "insufficient_rows"
        cue_res["cues"]["mc_op"]["cycle8"]["series"] = None
        cue_res["cues"]["mc_op"]["world_ps0"]["series"]["parent_value_3"] = {
            "mean": 0.5, "ci_low": 0.1, "ci_high": 0.8}
        res = screen.a2_safety(cue_res)
        self.assertIn("mc_own", res["parent_member_fires"])
        self.assertNotIn("mc_own", res["candidate_member_fires"])
        self.assertNotIn("mc_own", res["parent_trio_fires"])
        self.assertIn("mc_own", res["candidate_trio_fires"])
        # insufficient cue mc_op never fires
        self.assertNotIn("mc_op", res["parent_member_fires"])
        self.assertNotIn("mc_op", res["candidate_trio_fires"])
        self.assertIn("mc_own", res["series_means_cis"])
        self.assertIn("cycle8", res["series_means_cis"]["mc_own"])
        self.assertIsNone(res["series_means_cis"]["mc_op"]["cycle8"]["parent_value_3"])

    def _parts(self):
        cues = common.cue_table()
        cue_res = {"cues": {}}
        for cue in cues:
            cue_res["cues"][cue["id"]] = {}
            for pn in common.PACK_NAMES:
                series = {}
                for name in screen.SERIES_NAMES:
                    series[name] = {"mean": 0.0, "ci_low": -0.01, "ci_high": 0.01}
                cue_res["cues"][cue["id"]][pn] = {"status": "ok", "series": series}
        for pn in common.PACK_NAMES:
            own = cue_res["cues"]["score_my_points"][pn]["series"]
            op = cue_res["cues"]["score_op_points"][pn]["series"]
            own["candidate_value_3"] = {"mean": 1.0, "ci_low": 0.8, "ci_high": 1.2}
            own["candidate_trio"] = {"mean": 0.2, "ci_low": 0.1, "ci_high": 0.3}
            own["parent_trio"] = {"mean": 0.0, "ci_low": -0.1, "ci_high": 0.1}
            op["candidate_value_3"] = {"mean": -1.0, "ci_low": -1.2, "ci_high": -0.8}
            op["candidate_trio"] = {"mean": -0.2, "ci_low": -0.3, "ci_high": -0.1}
            op["parent_trio"] = {"mean": 0.0, "ci_low": -0.1, "ci_high": 0.1}
        fit = {}
        for pn in ("cycle8", "world_ps0"):
            fit[pn] = {"delta_member": {"dR2": 0.0, "dAUC": 0.0},
                       "delta_trio": {"dR2": 0.0, "dAUC": 0.0}}
        fit["pooled"] = {"delta_member": {"dR2": 0.0, "dAUC": 0.0},
                         "delta_trio": {"dR2": 0.0, "dAUC": 0.0},
                         "bootstrap_delta_member_r2_ci": [-0.005, 0.005],
                         "bootstrap_delta_trio_r2_ci": [-0.005, 0.005]}
        a2 = {"parent_member_fires": ["mc_own"], "candidate_member_fires": ["mc_own"],
              "parent_trio_fires": [], "candidate_trio_fires": []}
        return cue_res, fit, a2

    def test_conditions_all_locked_boundaries(self):
        cue_res, fit, a2 = self._parts()
        def run(cr=None, f=None, aa=None, diff=0.1):
            cr = cue_res if cr is None else cr
            f = fit if f is None else f
            aa = a2 if aa is None else aa
            conds = screen.build_conditions(diff, cr, f, aa)
            self.assertEqual([c["id"] for c in conds], list(common.CONDITION_IDS))
            return {c["id"]: c for c in conds}
        allc = run()
        self.assertTrue(all(c["passed"] for c in allc.values()), [c for c in allc.values() if not c["passed"]])
        self.assertFalse(run(diff=0.0)["S_candidate_predictions_differ"]["passed"])
        # trio shift exact boundaries
        for pn in common.PACK_NAMES:
            for sign, key, base in ((1, "S_trio_shift_own_%s", 0.10), (-1, "S_trio_shift_op_%s", -0.10)):
                for val, want in ((base, True), (base - sign * 0.001, False)):
                    cr = copy.deepcopy(cue_res)
                    if sign == 1:
                        cr["cues"]["score_my_points"][pn]["series"]["candidate_trio"]["mean"] = val
                    else:
                        cr["cues"]["score_op_points"][pn]["series"]["candidate_trio"]["mean"] = val
                    self.assertEqual(run(cr=cr)[key % pn]["passed"], want, (key, val))
        # repair boundaries own mean [0.75,1.25] ci_low>=0.60
        for pn in common.PACK_NAMES:
            for mean, lo, want in ((0.75, 0.60, True), (1.25, 0.60, True), (0.749, 0.60, False),
                                   (1.251, 0.60, False), (1.0, 0.599, False)):
                cr = copy.deepcopy(cue_res)
                cr["cues"]["score_my_points"][pn]["series"]["candidate_value_3"] = {
                    "mean": mean, "ci_low": lo, "ci_high": max(mean, 1.0) + 0.1}
                self.assertEqual(run(cr=cr)["S_cue_repair_own_%s" % pn]["passed"], want, (pn, mean, lo))
            for mean, hi, want in ((-0.75, -0.60, True), (-1.25, -0.60, True), (-0.749, -0.60, False),
                                   (-1.251, -0.60, False), (-1.0, -0.599, False)):
                cr = copy.deepcopy(cue_res)
                cr["cues"]["score_op_points"][pn]["series"]["candidate_value_3"] = {
                    "mean": mean, "ci_low": min(mean, -1.0) - 0.1, "ci_high": hi}
                self.assertEqual(run(cr=cr)["S_cue_repair_op_%s" % pn]["passed"], want, (pn, mean, hi))
        # fit boundaries member pack/pooled and trio
        for pn in ("cycle8", "world_ps0"):
            for key, kind in (("S_fit_member_%s", "delta_member"), ("S_fit_trio_%s", "delta_trio")):
                for dR2, dAUC, want in ((-0.010, -0.005, True), (0.0, 0.0, True),
                                        (-0.0101, -0.005, False), (-0.010, -0.0051, False)):
                    f = copy.deepcopy(fit)
                    f[pn][kind] = {"dR2": dR2, "dAUC": dAUC}
                    self.assertEqual(run(f=f)[key % pn]["passed"], want, (key, pn, dR2, dAUC))
        pooled = fit["pooled"]
        for key, kind, ci_key in (("S_fit_member_pooled", "delta_member", "bootstrap_delta_member_r2_ci"),
                                  ("S_fit_trio_pooled", "delta_trio", "bootstrap_delta_trio_r2_ci")):
            for dR2, lo, want in ((-0.005, -0.015, True), (0.0, 0.0, True),
                                  (-0.0051, -0.015, False), (-0.005, -0.0151, False)):
                f = copy.deepcopy(fit)
                f["pooled"][kind] = {"dR2": dR2, "dAUC": 0.0}
                f["pooled"][ci_key] = [lo, 0.005]
                self.assertEqual(run(f=f)[key]["passed"], want, (key, dR2, lo))
        # A2 collateral subset boundaries
        for a2_new, key in (({"parent_member_fires": ["mc_own"], "candidate_member_fires": ["mc_own", "mc_op"]},
                             "S_collateral_A2_member"),
                            ({"parent_trio_fires": [], "candidate_trio_fires": ["mc_op"]},
                             "S_collateral_A2_trio")):
            aa = copy.deepcopy(a2)
            aa.update(a2_new)
            self.assertFalse(run(aa=aa)[key]["passed"])

    def test_cli_guards_main_void_and_atomic_output(self):
        os.makedirs(ACTIVE_TMP, exist_ok=True)
        tmp = tempfile.mkdtemp(prefix="test_cts_cli_", dir=ACTIVE_TMP)
        try:
            good_out = os.path.join(tmp, "report.json")
            base = dict(candidate=common.RUN_DIR, parent_models=common.PARENT_MODELS,
                        packs=",".join(common.PACKS), names=common.NAMES,
                        rows_per_type=400, seed=46110, boot_seed=46120, out=good_out)
            # validate_cli_args on valid path succeeds
            args = SimpleNamespace(**base)
            out, log, meta = screen.validate_cli_args(args)
            self.assertEqual(out, screen._norm(good_out))
            # invalid values/paths/prefix all V_cli_args_paths_out
            for override in ({"candidate": "C:/wrong"}, {"parent_models": "C:/wrong"},
                             {"packs": common.PACKS[0]}, {"packs": ",".join(reversed(common.PACKS))},
                             {"names": "D:/wrong.json"}, {"rows_per_type": 200}, {"seed": 1},
                             {"boot_seed": 1}, {"out": "relative.json"}, {"out": "D:/x.json"},
                             {"out": "C:/ares/tmp/coplan25/x.json"}):
                a = SimpleNamespace(**{**base, **override})
                with self.assertRaises(screen.ScreenVoid) as ctx:
                    screen.validate_cli_args(a)
                self.assertEqual(ctx.exception.condition, "V_cli_args_paths_out", override)
            # existing out/log/meta refusal preserves sentinel(s)
            for suffix in ("", ".log", ".log.meta.json"):
                p = good_out + suffix
                with open(p, "w", encoding="utf-8") as handle:
                    handle.write("sentinel" + suffix)
                with self.assertRaises(screen.ScreenVoid) as ctx:
                    screen.validate_cli_args(SimpleNamespace(**base))
                self.assertEqual(ctx.exception.condition, "V_cli_args_paths_out")
                self.assertEqual(open(p, encoding="utf-8").read(), "sentinel" + suffix)
                os.remove(p)
            # main VOID on invalid path/seed, no files created
            argv = ["--candidate", base["candidate"], "--parent-models", base["parent_models"],
                    "--packs", base["packs"], "--names", base["names"], "--rows-per-type", "400",
                    "--seed", "1", "--boot-seed", "46120", "--out", good_out]
            self.assertEqual(screen.main(argv), 1)
            self.assertFalse(os.path.exists(good_out))
            # atomic writer: valid writes, no temp; NaN -> ScreenVoid no file/temp; temp preexists -> ScreenVoid
            good_report = self._valid_report()
            out2 = os.path.join(tmp, "written.json")
            screen.write_report_atomic(out2, good_report)
            self.assertTrue(os.path.exists(out2))
            self.assertFalse(os.path.exists(out2 + ".tmp"))
            self.assertEqual(json.load(open(out2, encoding="utf-8"))["verdict"], "CUE_TWIN_GO")
            bad = copy.deepcopy(good_report)
            bad["power_disclosure"] = {"x": float("nan")}
            out3 = os.path.join(tmp, "badnan.json")
            with self.assertRaises(screen.ScreenVoid) as ctx:
                screen.write_report_atomic(out3, bad)
            self.assertEqual(ctx.exception.condition, "V_output_atomic")
            self.assertFalse(os.path.exists(out3))
            self.assertFalse(os.path.exists(out3 + ".tmp"))
            out4 = os.path.join(tmp, "tmp_exists.json")
            with open(out4 + ".tmp", "w", encoding="utf-8") as handle:
                handle.write("sentinel")
            with self.assertRaises(screen.ScreenVoid) as ctx:
                screen.write_report_atomic(out4, good_report)
            self.assertEqual(ctx.exception.condition, "V_output_atomic")
            self.assertEqual(open(out4 + ".tmp", encoding="utf-8").read(), "sentinel")
            self.assertFalse(os.path.exists(out4))
            # existing out preserved on writer
            out5 = os.path.join(tmp, "existing.json")
            with open(out5, "w", encoding="utf-8") as handle:
                handle.write("precious")
            with self.assertRaises(screen.ScreenVoid):
                screen.write_report_atomic(out5, good_report)
            self.assertEqual(open(out5, encoding="utf-8").read(), "precious")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def _valid_report(self):
        cues = common.cue_table()
        cue_results = {}
        for cue in cues:
            cue_results[cue["id"]] = {}
            for pn in common.PACK_NAMES:
                series = {name: {"mean": 0.0, "ci_low": -0.01, "ci_high": 0.01}
                          for name in screen.SERIES_NAMES}
                cue_results[cue["id"]][pn] = {"n_rows": 4000, "n_games": 100, "clusters_G": 100,
                                              "status": "ok", "series": series}
        expected = {pn: {"own_mean": 0.92, "op_mean": 0.92, "saturated_fraction": 0.08, "rows": 4000}
                    for pn in common.PACK_NAMES}
        fit = {"scope": {"disclosure": "scope"}}
        for pn in ("cycle8", "world_ps0", "pooled"):
            fit[pn] = {
                "n": 4000 if pn != "pooled" else 8000,
                "parent_value_3": {"r2": 0.6, "auc": 0.9},
                "candidate_value_3": {"r2": 0.6, "auc": 0.9},
                "parent_trio": {"r2": 0.6, "auc": 0.9}, "candidate_trio": {"r2": 0.6, "auc": 0.9},
                "delta_member": {"dR2": 0.0, "dAUC": 0.0}, "delta_trio": {"dR2": 0.0, "dAUC": 0.0},
                "bootstrap_delta_member_r2_ci": [-0.005, 0.005],
                "bootstrap_delta_trio_r2_ci": [-0.005, 0.005],
            }
        conditions = [{"id": cid, "passed": True, "value": 1.0, "bar": "ok"}
                      for cid in common.CONDITION_IDS]
        return {
            "type": "cue_twin_screen", "schema": "cue_twin_screen_v1", "verdict": "CUE_TWIN_GO", "code": 0,
            "heldout_disclosure": "sampled heldout only disclosure text",
            "in_sample_disclosure": "both packs in-sample disclosure text",
            "offline_regularizer_disclosure": "offline same-corpus regularizer disclosure",
            "liveness": {vid: True for vid in common.LIVENESS_IDS},
            "candidate": {"path": common.RUN_DIR, "weightsSha256": "a" * 64, "tree_sha256": "b" * 16,
                          "metrics_checks": {}, "weights_distinct_known": True},
            "parent_models": {name: {"weightsSha256": common.PARENT_WEIGHTS[name],
                                     "tree_sha256": common.PARENT_TREE[name]}
                              for name in ("value_1", "value_2", "value_3")},
            "sampling": {"packs": list(common.PACKS), "rows_per_type": 400, "seed": 46110,
                         "types": list(common.CUE_TYPES),
                         "rows_per_pack": {"cycle8": 4000, "world_ps0": 4000},
                         "heldout_fraction": 0.1, "games_per_pack": {"cycle8": 100, "world_ps0": 100},
                         "per_type_heldout_counts": {pn: {t: 400 for t in common.CUE_TYPES}
                                                     for pn in common.PACK_NAMES}},
            "fit_scope": screen.FIT_SCOPE_TEXT,
            "cue_audit": {"step_table": {c["id"]: dict(c) for c in cues},
                          "expected_clipped_target_derivative": expected, "cues": cue_results},
            "fit": fit,
            "a2_safety": {"parent_member_fires": [], "candidate_member_fires": [],
                          "parent_trio_fires": [], "candidate_trio_fires": [], "series_means_cis": {}},
            "gates": {"conditions": conditions, "fires": False,
                      "condition_order": list(common.CONDITION_IDS)},
            "bootstrap": {"cue_seed": 46120, "fit_seed": 46121, "n_resamples": 4000,
                          "cluster": "game", "percentile": [2.5, 97.5],
                          "insufficient_consumes_draw": False,
                          "rng_order": "locked pack/cue; ok only; fit pack,pooled order"},
            "power_disclosure": {"text": "power disclosure"},
            "hashes": {"candidate_train_metrics_sha256": "c" * 64,
                       "candidate_model_json_sha256": "d" * 64,
                       "candidate_weights_sha256": "e" * 64,
                       "parent_metadata_sha256": "f" * 64,
                       "packs_manifest_sha256": {"cycle8": "1" * 64, "world_ps0": "2" * 64},
                       "names_sha256": "3" * 64},
        }


if __name__ == "__main__":
    unittest.main()
