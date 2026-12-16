"""Round 28 shared residual constants/validators/loader-guard tests (no training/cells)."""
import copy
import json
import math
import os
import shutil
import sys
import tempfile
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ML = os.path.dirname(HERE)
sys.path.insert(0, ML)
sys.path.insert(0, HERE)
import decision_audit_common as audit  # noqa: E402
import residual_common as rc  # noqa: E402
import residual_fixtures as rfx  # noqa: E402
import train_phase  # noqa: E402
import train_policy_ce as tpc  # noqa: E402
import train_value as tv  # noqa: E402
import value_auc  # noqa: E402
import value_calibration  # noqa: E402
import value_oracle  # noqa: E402
import value_rows  # noqa: E402
import critic_probe  # noqa: E402

TMP_BASE = "C:/Users/user/AppData/Local/Temp/opencode"
os.makedirs(TMP_BASE, exist_ok=True)


class ResidualCommonTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="test_res_common_", dir=TMP_BASE)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_constants_paths_and_hashes(self):
        self.assertEqual(rc.OWN_COL, 727)
        self.assertEqual(rc.OP_COL, 728)
        self.assertEqual(rc.MARGIN_SCALE, 20.0)
        self.assertEqual(rc.VALUE_WEIGHTS_COUNT, 791045)
        self.assertEqual(len(rc.LIVENESS_IDS), 12)
        self.assertEqual(len(rc.CONDITION_IDS), 17)
        self.assertEqual(len(rc.RESIDUAL_SCORE_KEYS), 41)
        self.assertEqual(len(rc.TOP_LEVEL_METRICS_KEYS), 32)
        self.assertEqual(len(rc.CONFIG_KEYS), 23)
        self.assertEqual(len(rc.HISTORY_KEYS), 7)
        self.assertEqual(rc.ROUND26_CANDIDATE_SHA,
                         "4ccff5c8f770b5d0487080a09892c65bb8b69a09b101fc15eac75e969324615b")
        self.assertEqual(rc.ROUND27_CANDIDATE_SHA,
                         "5cbcd0539ee1c130391a3aac253b8121f09e85f81212ecb65eb46df375f00c19")
        self.assertIn(rc.ROUND26_CANDIDATE_SHA, rc.KNOWN_WEIGHTS_SHA)
        self.assertIn(rc.ROUND27_CANDIDATE_SHA, rc.KNOWN_WEIGHTS_SHA)
        self.assertIn(rc.PARENT_WEIGHTS["value_1"], rc.KNOWN_WEIGHTS_SHA)
        good = rc.check_coplan28_out("C:/ares/tmp/coplan28/report.json")
        self.assertEqual(good, "C:/ares/tmp/coplan28/report.json")
        for bad in ("relative.json", "D:/ares/tmp/coplan28/x.json", "C:/ares/tmp/coplan27/x.json",
                    "C:/ares/tmp/coplan28/../x.json"):
            with self.assertRaises(SystemExit):
                rc.check_coplan28_out(bad)

    def _base_meta(self, residual=True):
        meta = {"kind": rc.KIND if residual else rc.LEGACY_KIND, "version": 1,
                "observationHash": rc.OBS_HASH, "obsSize": rc.OBS_SIZE,
                "hidden": list(rc.VALUE_HIDDEN), "clip": rc.VALUE_CLIP,
                "weightsCount": rc.VALUE_WEIGHTS_COUNT, "weightsSha256": "a" * 64}
        if residual:
            meta["residual"] = dict(rc.RESIDUAL_META)
        return meta

    def test_residual_metadata_truth_table(self):
        meta = self._base_meta()
        self.assertTrue(rc.validate_residual_metadata(meta))
        legacy = self._base_meta(False)
        self.assertTrue(rc.validate_residual_metadata(legacy, require_kind=False))
        with self.assertRaises(rc.ValidationError):
            rc.validate_residual_metadata(legacy, require_kind=True)
        bad_cases = []
        m = copy.deepcopy(meta); m["kind"] = "value_mlp"; bad_cases.append(m)
        m = copy.deepcopy(legacy); m["residual"] = dict(rc.RESIDUAL_META); bad_cases.append(m)
        m = copy.deepcopy(meta); m.pop("residual"); bad_cases.append(m)
        m = copy.deepcopy(meta); m["residual"]["extra"] = 1; bad_cases.append(m)
        m = copy.deepcopy(meta); m["residual"]["ownColumn"] = 700; bad_cases.append(m)
        m = copy.deepcopy(meta); m["residual"]["oppColumn"] = 727; bad_cases.append(m)
        m = copy.deepcopy(meta); m["residual"]["ownColumn"] = True; bad_cases.append(m)
        m = copy.deepcopy(meta); m["residual"]["marginScale"] = 0.0; bad_cases.append(m)
        m = copy.deepcopy(meta); m["residual"]["marginScale"] = -20.0; bad_cases.append(m)
        m = copy.deepcopy(meta); m["residual"]["marginScale"] = float("nan"); bad_cases.append(m)
        m = copy.deepcopy(meta); m["version"] = 2; bad_cases.append(m)
        m = copy.deepcopy(meta); m["obsSize"] = 1280; bad_cases.append(m)
        m = copy.deepcopy(meta); m["hidden"] = [256, 128]; bad_cases.append(m)
        m = copy.deepcopy(meta); m["clip"] = 20.0; bad_cases.append(m)
        m = copy.deepcopy(meta); m["weightsCount"] = 1; bad_cases.append(m)
        m = copy.deepcopy(meta); m["observationHash"] = "x"; bad_cases.append(m)
        m = copy.deepcopy(meta); m["kind"] = "other"; bad_cases.append(m)
        for m in bad_cases:
            with self.assertRaises(rc.ValidationError):
                rc.validate_residual_metadata(m)

    def test_residual_params_contract(self):
        meta = self._base_meta()
        params = {"mean": np.zeros(rc.OBS_SIZE, dtype=np.float32),
                  "std": np.ones(rc.OBS_SIZE, dtype=np.float32),
                  "w1": np.zeros((4, rc.OBS_SIZE), dtype=np.float32),
                  "b1": np.zeros(4, dtype=np.float32), "w2": np.zeros((2, 4), dtype=np.float32),
                  "b2": np.zeros(2, dtype=np.float32), "w3": np.zeros(2, dtype=np.float32),
                  "b3": np.zeros(1, dtype=np.float32)}
        self.assertTrue(rc.validate_residual_params(meta, params))
        for name, mut in (
                ("w1", lambda p: p["w1"].__setitem__((0, 727), 1e-3)),
                ("mean", lambda p: p["mean"].__setitem__(727, 0.1)),
                ("std", lambda p: p["std"].__setitem__(728, 2.0)),
                ("nan", lambda p: p["b1"].__setitem__(0, float("nan"))),
                ("shape", lambda p: p.__setitem__("mean", np.zeros(10)))):
            p = {k: np.array(v, copy=True) for k, v in params.items()}
            mut(p)
            with self.assertRaises(rc.ValidationError):
                rc.validate_residual_params(meta, p)

    def test_absolute_from_raw_exact_derivative_and_nonfinite(self):
        meta = self._base_meta()
        obs = np.zeros((3, rc.OBS_SIZE), dtype=np.float32)
        obs[:, rc.OWN_COL] = [0.0, 2.0, 5.0]
        obs[:, rc.OP_COL] = [0.0, 1.0, 2.0]
        raw = np.array([0.1, 0.2, 0.3], dtype=np.float64)
        got = rc.absolute_from_raw(meta, raw, obs)
        np.testing.assert_allclose(got, raw + np.array([0.0, 0.05, 0.15]))
        pert = obs.copy(); pert[1, rc.OWN_COL] += 1.0
        self.assertAlmostEqual(rc.absolute_from_raw(meta, raw, pert)[1] - got[1], 1.0 / 20.0, places=12)
        pert = obs.copy(); pert[1, rc.OP_COL] += 1.0
        self.assertAlmostEqual(rc.absolute_from_raw(meta, raw, pert)[1] - got[1], -1.0 / 20.0, places=12)
        legacy = self._base_meta(False)
        only_legacy = np.zeros((3, rc.OBS_SIZE), dtype=np.float32)
        np.testing.assert_array_equal(rc.absolute_from_raw(legacy, raw, obs), raw)
        np.testing.assert_array_equal(rc.absolute_from_raw(legacy, raw, only_legacy), raw)
        bad = obs.copy(); bad[0, rc.OWN_COL] = float("nan")
        with self.assertRaises(rc.ValidationError):
            rc.absolute_from_raw(meta, raw, bad)
        with self.assertRaises(rc.ValidationError):
            rc.absolute_from_raw(meta, raw, np.zeros((3, 10), dtype=np.float32))

    def test_heldout_mask_equals_train_phase(self):
        games = np.array([0, 1, 2, 3, 21, 25, 33, 2 ** 32 + 1, 2 ** 63 + 7,
                          2 ** 64 - 1, 1234567890123456789], dtype=np.uint64)
        want = train_phase.is_validation_game(games, 0.1)
        got = rc.heldout_mask(games, 0.1)
        np.testing.assert_array_equal(got, want)

    def test_names_scales(self):
        names = ["x"] * rc.OBS_SIZE
        for idx, name in audit.REQUIRED_NAMES.items():
            names[idx] = name
        self.assertTrue(rc.validate_names_scales(names))
        bad = list(names); bad[727] = "wrong"
        with self.assertRaises(rc.ValidationError):
            rc.validate_names_scales(bad)
        scales = [1.0] * rc.OBS_SIZE
        for idx, val in rc.SCALES.items():
            scales[idx] = val
        self.assertTrue(rc.validate_names_scales(names, scales))
        scales[727] = 2.0
        with self.assertRaises(rc.ValidationError):
            rc.validate_names_scales(names, scales)

    def _valid_metrics(self):
        cfg = rc.CANONICAL_TRAINING["C:/ares/pack/world_ps0"]
        meta = self._base_meta()
        metrics, history = rfx.make_metrics(cfg, meta["weightsSha256"])
        return metrics, history, cfg, meta

    def test_metrics_schema_truth_table(self):
        metrics, history, cfg, meta = self._valid_metrics()
        self.assertTrue(rc.validate_metrics_doc(metrics, history, meta, cfg))
        bads = []
        m = copy.deepcopy(metrics); m["extra"] = 1; bads.append((m, history))
        m = copy.deepcopy(metrics); m["rows_train"] = 1; bads.append((m, history))
        m = copy.deepcopy(metrics); m["config"]["batch"] = 2048; bads.append((m, history))
        m = copy.deepcopy(metrics); m["config"].pop("residual_score"); bads.append((m, history))
        m = copy.deepcopy(metrics); m["residual_score"].pop("enabled"); bads.append((m, history))
        m = copy.deepcopy(metrics); m["residual_score"]["mode"] = "raw"; bads.append((m, history))
        m = copy.deepcopy(metrics); m["residual_score"]["train_score_diff_mean"] = float("nan"); bads.append((m, history))
        m = copy.deepcopy(metrics); m["dropped_columns"] = 268; bads.append((m, history))
        m = copy.deepcopy(metrics); m["masked_gain"] = 1e-3; bads.append((m, history))
        m = copy.deepcopy(metrics); m["brier"] = 0.2; bads.append((m, history))
        m = copy.deepcopy(metrics); m["val_r2"] = -0.1; bads.append((m, history))
        m = copy.deepcopy(metrics); m["best_epoch"] = 1; bads.append((m, history))
        m = copy.deepcopy(metrics); m["best_val_loss"] = 0.5; bads.append((m, history))
        m = copy.deepcopy(metrics); m["weight_by"] = "game"; bads.append((m, history))
        m = copy.deepcopy(metrics); m["weightsSha256"] = rc.PARENT_WEIGHTS["value_1"]; bads.append((m, history))
        m = copy.deepcopy(metrics); m["cue_twins"]["enabled"] = True; bads.append((m, history))
        m = copy.deepcopy(metrics); m["cue_twins"]["extra"] = 1; bads.append((m, history))
        m = copy.deepcopy(metrics); m["absolute_val_r2"] = 0.3; bads.append((m, history))
        h = copy.deepcopy(history); h = h[:3]; bads.append((metrics, h))
        h = copy.deepcopy(history); h[0]["extra"] = 1; bads.append((metrics, h))
        h = copy.deepcopy(history); h[0]["batches"] = 1; bads.append((metrics, h))
        h = copy.deepcopy(history); h[0]["auc"] = 2.0; bads.append((metrics, h))
        for i, (m, h) in enumerate(bads):
            with self.assertRaises(rc.ValidationError, msg="bad metrics case %d" % i):
                rc.validate_metrics_doc(m, h, meta, cfg)
        # legacy schema (22-key config, 268 drop) is refused
        legacy_cfg = copy.deepcopy(metrics["config"]); legacy_cfg.pop("residual_score")
        m = copy.deepcopy(metrics); m["config"] = legacy_cfg; m["dropped_columns"] = 268
        m.pop("residual_score"); m.pop("residual_val_r2"); m.pop("absolute_val_r2")
        with self.assertRaises(rc.ValidationError):
            rc.validate_metrics_doc(m, history, meta, cfg)

    def test_bundle_validator_rejects_invalid_residual_members(self):
        good_dir = os.path.join(self.tmp, "good_member")
        rfx.write_canonical_residual_member(good_dir)
        self.assertTrue(rc.validate_bundle_value_member(good_dir))
        # reject nonzero score weights
        d = os.path.join(self.tmp, "nonzero_w1")
        rfx.write_canonical_residual_member(d)
        rfx.write_model(d, residual=True, weights_mutator=lambda a: a[2][1].__setitem__((0, 727), 0.5),
                        write_reference=False)
        with self.assertRaises(rc.ValidationError):
            rc.validate_bundle_value_member(d)
        # reject 268 mask / masked_gain / missing residual_score key / legacy kind
        for name, mutator in (
                ("mask", lambda m, mt: m.__setitem__("dropped_columns", 268)),
                ("gain", lambda m, mt: m.__setitem__("masked_gain", 1e-3)),
                ("rs_key", lambda m, mt: m["residual_score"].pop("enabled")),
                ("config", lambda m, mt: m["config"].__setitem__("residual_score", False))):
            d = os.path.join(self.tmp, "bad_" + name)
            shutil.copytree(good_dir, d)
            mp = os.path.join(d, "train_metrics.json")
            m = json.load(open(mp, encoding="utf-8"))
            mutator(m, None)
            json.dump(m, open(mp, "w", encoding="utf-8"))
            with self.assertRaises(rc.ValidationError):
                rc.validate_bundle_value_member(d)
        d = os.path.join(self.tmp, "legacy_kind")
        shutil.copytree(good_dir, d)
        mp = os.path.join(d, "model.json")
        meta = json.load(open(mp, encoding="utf-8"))
        meta["kind"] = "value_mlp"; meta.pop("residual")
        json.dump(meta, open(mp, "w", encoding="utf-8"))
        with self.assertRaises(rc.ValidationError):
            rc.validate_bundle_value_member(d)

    def test_comparable_residual_mask_contract(self):
        import comparable
        self.assertTrue(comparable.value_mask_ok({"kind": "value_mlp_residual", "dropped": 270, "residual_ok": True}))
        self.assertFalse(comparable.value_mask_ok({"kind": "value_mlp_residual", "dropped": 270, "residual_ok": False}))
        self.assertFalse(comparable.value_mask_ok({"kind": "value_mlp_residual", "dropped": 268, "residual_ok": True}))
        self.assertFalse(comparable.value_mask_ok({"kind": "value_mlp_residual", "dropped": 270, "residual_ok": True},
                                                  allow_extra_mask=True) is False)
        self.assertTrue(comparable.value_mask_ok({"kind": "value_mlp", "dropped": 268, "residual_ok": False}))
        self.assertFalse(comparable.value_mask_ok({"kind": "value_mlp", "dropped": 270, "residual_ok": False},
                                                  allow_extra_mask=True))
        self.assertFalse(comparable.value_mask_ok({"kind": "value_mlp", "dropped": 536, "residual_ok": False}))
        self.assertTrue(comparable.value_mask_ok({"kind": "value_mlp", "dropped": 536, "residual_ok": False},
                                                 allow_extra_mask=True))
        self.assertFalse(comparable.value_mask_ok({"kind": "other", "dropped": 268, "residual_ok": False}))
        good = os.path.join(self.tmp, "cmp_residual")
        rfx.write_canonical_residual_member(good)
        found = comparable.metrics(good, "value")
        self.assertEqual(found["kind"], "value_mlp_residual")
        self.assertTrue(found["residual_ok"])
        self.assertTrue(comparable.value_mask_ok(found))
        bad = os.path.join(self.tmp, "cmp_legacy")
        shutil.copytree(good, bad)
        mp = os.path.join(bad, "model.json")
        meta = json.load(open(mp, encoding="utf-8"))
        meta["kind"] = "value_mlp"; meta.pop("residual")
        json.dump(meta, open(mp, "w", encoding="utf-8"))
        found2 = comparable.metrics(bad, "value")
        self.assertEqual(found2["kind"], "value_mlp")
        self.assertFalse(found2["residual_ok"])
        self.assertFalse(comparable.value_mask_ok(found2, allow_extra_mask=True))

    def test_report_schema_truth_table(self):
        for go in (True, False):
            rep = rfx.make_valid_report(go)
            self.assertEqual(len(rep["liveness"]), 12)
            self.assertEqual(len(rep["gates"]["conditions"]), 17)
            self.assertTrue(rc.validate_screen_report(rep))
        bads = []
        r = rfx.make_valid_report(True); r["type"] = "x"; bads.append(r)
        r = rfx.make_valid_report(True); r["schema"] = "residual_screen_v2"; bads.append(r)
        r = rfx.make_valid_report(True); r["verdict"] = "RESIDUAL_FILTER_REJECT"; r["code"] = 3; bads.append(r)
        r = rfx.make_valid_report(True); r["extra"] = 1; bads.append(r)
        r = rfx.make_valid_report(True); r.pop("hashes"); bads.append(r)
        r = rfx.make_valid_report(True); r["heldout_disclosure"] = "wrong"; bads.append(r)
        r = rfx.make_valid_report(True); r["liveness"]["V_extra"] = True; bads.append(r)
        r = rfx.make_valid_report(True); r["liveness"]["V_sampling"] = False; bads.append(r)
        r = rfx.make_valid_report(True); r["candidate"]["slots"][0]["kind"] = "value_mlp"; bads.append(r)
        r = rfx.make_valid_report(True); r["candidate"]["slots"][0]["residual"]["marginScale"] = 10.0; bads.append(r)
        r = rfx.make_valid_report(True); r["candidate"]["slots"][0]["weightsSha256"] = rc.PARENT_WEIGHTS["value_1"]; bads.append(r)
        r = rfx.make_valid_report(True); r["candidate"]["slots"][0]["metrics_valid"] = False; bads.append(r)
        r = rfx.make_valid_report(True); r["parent_models"]["value_1"]["weightsSha256"] = "0" * 64; bads.append(r)
        r = rfx.make_valid_report(True); r["sampling"]["seed"] = 1; bads.append(r)
        r = rfx.make_valid_report(True); r["sampling"]["per_type_heldout_counts"]["cycle8"]["BUILD_CARD"] = 1; bads.append(r)
        r = rfx.make_valid_report(True); r["sampling"]["per_type_heldout_counts"]["cycle8"]["PICK_PHASE"] += 1; bads.append(r)
        r = rfx.make_valid_report(True); r["cue_audit"]["cues"][rc.cue_table()[0]["id"]]["cycle8"]["status"] = "insufficient_rows"; bads.append(r)
        r = rfx.make_valid_report(True); r["cue_audit"]["cues"][rc.cue_table()[0]["id"]]["cycle8"]["n_rows"] = 10; bads.append(r)
        r = rfx.make_valid_report(True); r["fit"]["pooled"].pop("bootstrap_delta_trio_r2_ci"); bads.append(r)
        r = rfx.make_valid_report(True); r["fit"]["cycle8"]["rows"] = 1; bads.append(r)
        r = rfx.make_valid_report(True); r["fit"]["cycle8"]["parent_trio"]["r2"] = float("nan"); bads.append(r)
        r = rfx.make_valid_report(True); r["fit"]["pooled"]["saturated_split"]["residual"]["saturated"]["parent_trio_r2"] = None; bads.append(r)
        r = rfx.make_valid_report(True); r["a2_safety"]["parent_member_fires"]["value_1"] = ["not_a_cue"]; bads.append(r)
        r = rfx.make_valid_report(True); r["a2_safety"]["member_delta_vs_parent"]["cycle8"]["max_abs_delta_trio"]["argmax"] = "x"; bads.append(r)
        r = rfx.make_valid_report(True); r["gates"]["conditions"][0]["passed"] = False; bads.append(r)
        r = rfx.make_valid_report(True); r["gates"]["condition_order"] = list(reversed(rc.CONDITION_IDS)); bads.append(r)
        r = rfx.make_valid_report(True); r["bootstrap"]["cue_seed"] = 1; bads.append(r)
        r = rfx.make_valid_report(True); r["power_disclosure"]["sampling"] = "wrong"; bads.append(r)
        r = rfx.make_valid_report(True); r["hashes"]["names_sha256"] = "zz"; bads.append(r)
        r = rfx.make_valid_report(True); r["candidate"]["excluded_hashes"]["round26_candidate"] = "0" * 64; bads.append(r)
        for i, r in enumerate(bads):
            with self.assertRaises(rc.ValidationError, msg="bad report case %d" % i):
                rc.validate_screen_report(r)

    def test_python_loaders_residual_guard_and_legacy_scalar(self):
        legacy_dir = os.path.join(self.tmp, "legacy_model")
        residual_dir = os.path.join(self.tmp, "residual_model")
        rfx.write_model(legacy_dir, residual=False)
        rfx.write_model(residual_dir, residual=True)
        obs = np.zeros((2, rc.OBS_SIZE), dtype=np.float64)
        obs[0, rc.OWN_COL] = 4.0; obs[0, rc.OP_COL] = 1.0
        obs[1, rc.OWN_COL] = 2.0; obs[1, rc.OP_COL] = 3.0
        want = (obs[:, rc.OWN_COL] - obs[:, rc.OP_COL]) / 20.0

        # value_rows
        lp = value_rows.load_value_params(legacy_dir)
        rp = value_rows.load_value_params(residual_dir)
        np.testing.assert_allclose(value_rows.predict(lp, obs), np.zeros(2))
        with self.assertRaises(SystemExit):
            value_rows.predict(rp, obs)
        with self.assertRaises(SystemExit):
            # simulate meta dropped: params without meta should never silently raw-score
            value_rows.predict({"kind": rc.KIND, "mean": rp["mean"], "std": rp["std"], "w1": rp["w1"],
                                "b1": rp["b1"], "w2": rp["w2"], "b2": rp["b2"], "w3": rp["w3"],
                                "b3": rp["b3"], "clip": rp["clip"]}, obs)
        np.testing.assert_allclose(value_rows.predict(rp, obs, meta=rp["meta"]), want)
        np.testing.assert_allclose(value_rows.predict(lp, obs), np.zeros(2))
        self.assertEqual(lp["kind"], "value_mlp")

        # train_value
        lp2 = tv.load_value_params(legacy_dir)
        rp2 = tv.load_value_params(residual_dir)
        np.testing.assert_allclose(tv.predict(rp2, obs, squash=False, clip=40.0, meta=rp2["meta"]), want)
        with self.assertRaises(SystemExit):
            tv.predict(rp2, obs, squash=False, clip=40.0)
        np.testing.assert_allclose(tv.predict(lp2, obs, squash=False, clip=40.0), np.zeros(2))
        p_legacy, meta_legacy = tv.load_exported_value(legacy_dir)
        self.assertEqual(meta_legacy["kind"], "value_mlp")
        p_res, meta_res = tv.load_exported_value(residual_dir)
        self.assertEqual(meta_res["kind"], rc.KIND)
        self.assertAlmostEqual(float(tv.numpy_forward_absolute(meta_res, p_res, 40.0, obs[0])), 0.15, places=12)

        # critic_probe
        meta_c, params_c = critic_probe.load_model(residual_dir)
        with self.assertRaises(SystemExit):
            critic_probe.forward({"kind": rc.KIND, **{k: params_c[k] for k in ("mean", "std", "w1", "b1", "w2", "b2", "w3", "b3")}},
                                 obs, 40.0)
        np.testing.assert_allclose(critic_probe.forward_model(meta_c, params_c, obs), want)
        meta_l, params_l = critic_probe.load_model(legacy_dir)
        np.testing.assert_allclose(critic_probe.forward_model(meta_l, params_l, obs), np.zeros(2))

        # decision_audit_common
        meta_a, params_a = audit.load_value_model(residual_dir)
        self.assertEqual(params_a["kind"], rc.KIND)
        with self.assertRaises(audit.ValidationError):
            audit.forward_value(params_a, 40.0, obs)
        np.testing.assert_allclose(audit.forward_value_absolute(meta_a, params_a, 40.0, obs), want)
        meta_al, params_al = audit.load_value_model(legacy_dir)
        np.testing.assert_allclose(audit.forward_value(params_al, 40.0, obs), np.zeros(2))
        np.testing.assert_allclose(audit.forward_value_absolute(meta_al, params_al, 40.0, obs), np.zeros(2))

        # train_policy_ce value_of adds exact score difference
        import torch
        rp3 = tpc.load_value_params(residual_dir)
        obs_t = torch.zeros((2, rc.OBS_SIZE), dtype=torch.float32)
        obs_t[0, rc.OWN_COL] = 4.0; obs_t[0, rc.OP_COL] = 1.0
        obs_t[1, rc.OWN_COL] = 2.0; obs_t[1, rc.OP_COL] = 3.0
        np.testing.assert_allclose(tpc.value_of(obs_t, rp3, raw=True).numpy(), want, rtol=0, atol=1e-6)
        lp3 = tpc.load_value_params(legacy_dir)
        np.testing.assert_allclose(tpc.value_of(obs_t, lp3, raw=True).numpy(), np.zeros(2), atol=1e-7)

        # unsupported raw-only tools refuse loudly
        with self.assertRaises(SystemExit):
            value_oracle.load(residual_dir)
        with self.assertRaises(ValueError):
            value_calibration.load(residual_dir)
        with self.assertRaises(SystemExit):
            value_auc.load_value_params(residual_dir)

        # legacy kind carrying residual metadata is refused by loaders
        bad_legacy = os.path.join(self.tmp, "legacy_bad_meta")
        rfx.write_model(bad_legacy, residual=False, meta_mutator=lambda m: m.__setitem__("residual", dict(rc.RESIDUAL_META)))
        with self.assertRaises(rc.ValidationError):
            tv.load_exported_value(bad_legacy)
        with self.assertRaises(rc.ValidationError):
            value_rows.load_value_params(bad_legacy)

    def test_no_torch_import_in_common(self):
        import ast
        for name in ("residual_common.py", "residual_screen.py", "residual_liveness.py"):
            tree = ast.parse(open(os.path.join(ML, name), encoding="utf-8").read())
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    self.assertFalse(any(alias.name.split(".")[0] in ("torch", "train_value") for alias in node.names), name)
                if isinstance(node, ast.ImportFrom) and node.module:
                    self.assertNotIn(node.module.split(".")[0], ("torch", "train_value"), name)


if __name__ == "__main__":
    unittest.main()
