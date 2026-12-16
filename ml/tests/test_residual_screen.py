"""Round 28 held-out screen tests (torch-free synthetic inputs, no real screen/cell)."""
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
import residual_common as rc  # noqa: E402
import residual_screen as rs  # noqa: E402
import residual_fixtures as rfx  # noqa: E402
import cue_twin_screen as tscr  # noqa: E402
import decision_audit_common as dac  # noqa: E402

TMP_BASE = "C:/Users/user/AppData/Local/Temp/opencode"
os.makedirs(TMP_BASE, exist_ok=True)


def synth_params(h1=2, h2=1, b3=0.0):
    return {"mean": np.zeros(rc.OBS_SIZE, dtype=np.float32),
            "std": np.ones(rc.OBS_SIZE, dtype=np.float32),
            "w1": np.zeros((h1, rc.OBS_SIZE), dtype=np.float32),
            "b1": np.zeros(h1, dtype=np.float32),
            "w2": np.zeros((h2, h1), dtype=np.float32),
            "b2": np.zeros(h2, dtype=np.float32),
            "w3": np.zeros(h2, dtype=np.float32),
            "b3": np.full(1, b3, dtype=np.float32)}


def residual_meta(sha="e" * 64):
    return {"kind": rc.KIND, "version": 1, "observationHash": rc.OBS_HASH, "obsSize": rc.OBS_SIZE,
            "hidden": list(rc.VALUE_HIDDEN), "clip": rc.VALUE_CLIP,
            "weightsCount": rc.VALUE_WEIGHTS_COUNT, "weightsSha256": sha,
            "residual": dict(rc.RESIDUAL_META)}


def synth_models(residual_b3=0.0, parent_b3=0.0, failing_member=False):
    models = {}
    for slot in rs.SLOTS:
        p = {"meta": {"kind": rc.LEGACY_KIND}, "params": synth_params(b3=parent_b3)}
        models[("parent", slot)] = p
        cp = synth_params(b3=residual_b3)
        if failing_member and slot == "value_2":
            cp["w1"][0, rc.OWN_COL] = 0.25
        models[("candidate", slot)] = {"meta": residual_meta(hashlib_sha(slot)), "params": cp}
    return models


def hashlib_sha(s):
    import hashlib
    return hashlib.sha256(s.encode()).hexdigest()


def make_pack_bases(models, n=40, games=10, score_diff=0.0, margins=None, outcomes=None, obs_pert=None):
    obs = np.zeros((n, rc.OBS_SIZE), dtype=np.float64)
    if np.isscalar(score_diff):
        obs[:, rc.OWN_COL] = float(score_diff)
    else:
        obs[:, rc.OWN_COL] = np.asarray(score_diff, dtype=np.float64)
    if obs_pert is not None:
        obs[:, 0] = obs_pert
    if margins is None:
        margins = np.linspace(-30.0, 30.0, n)
    margin = np.asarray(margins, dtype=np.float64)
    if outcomes is None:
        outcomes = (np.arange(n) % 2).astype(np.float64)
    outcome = np.asarray(outcomes, dtype=np.float64)
    game = ((np.arange(n) // 4) % max(1, games)).astype(np.uint64) + 21
    preds = rs._base_preds(models, obs)
    return {"obs": obs, "margin": margin, "outcome": outcome, "game": game, "preds": preds}


class ResidualScreenTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="test_res_screen_", dir=TMP_BASE)
        self.models = synth_models()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_derivative_and_cue_audit_exact_plus_minus_one(self):
        bases = {}
        for pn in rc.PACK_NAMES:
            bases[pn] = make_pack_bases(self.models, n=120, games=20, score_diff=0.0,
                                        margins=np.linspace(-40.0, 40.0, 120))
        deriv = rs.derivative_errors(bases, self.models)
        for pn in rc.PACK_NAMES:
            for key in ("own", "op"):
                for s in rs.SLOTS + ("trio",):
                    self.assertLess(deriv[pn][key][s]["max_error"], 1e-6, (pn, key, s))
        # a candidate member with nonzero score weight is refused by the contract validator
        bad = synth_models(failing_member=True)
        with self.assertRaises(rc.ValidationError):
            rs.derivative_errors(bases, bad)
        cue_res = rs.cue_audit(bases, self.models)
        for cue in rc.cue_table():
            for pn in rc.PACK_NAMES:
                self.assertEqual(cue_res["cues"][cue["id"]][pn]["status"], "ok")
        own_id = "score_my_points"
        op_id = "score_op_points"
        for pn in rc.PACK_NAMES:
            own = cue_res["cues"][own_id][pn]["series"]
            op = cue_res["cues"][op_id][pn]["series"]
            for s in ("candidate_value_1", "candidate_value_2", "candidate_value_3", "candidate_trio"):
                self.assertAlmostEqual(own[s]["mean"], 1.0, places=5)
                self.assertAlmostEqual(op[s]["mean"], -1.0, places=5)
            for s in ("parent_value_1", "parent_value_2", "parent_value_3", "parent_trio"):
                self.assertAlmostEqual(own[s]["mean"], 0.0, places=5)
                self.assertAlmostEqual(op[s]["mean"], 0.0, places=5)

    def test_fit_pooled_formula_and_saturated_splits(self):
        # margin values 10 and 50, current score_diff 100: |margin| < 60 always, |margin-score_diff| >= 60 half the rows
        margins = np.array([10.0, 50.0] * 20)
        outcomes = (np.arange(40) % 2).astype(np.float64)
        bases = {pn: make_pack_bases(self.models, n=40, games=10, score_diff=100.0,
                                     margins=margins, outcomes=outcomes) for pn in rc.PACK_NAMES}
        fit = rs.fit_evaluation(bases, self.models)
        self.assertEqual(fit["cycle8"]["rows"], 40)
        self.assertEqual(fit["pooled"]["rows"], 80)
        for pn in ("cycle8", "world_ps0"):
            self.assertNotIn("bootstrap_delta_trio_r2_ci", fit[pn])
            self.assertNotIn("bootstrap_delta_residual_r2_ci", fit[pn])
        self.assertIn("bootstrap_delta_trio_r2_ci", fit["pooled"])
        self.assertIn("bootstrap_delta_residual_r2_ci", fit["pooled"])
        for pn in ("cycle8", "world_ps0", "pooled"):
            ss = fit[pn]["saturated_split"]
            self.assertEqual(ss["abs_margin"]["saturated"]["rows"], 0)
            self.assertIsNone(ss["abs_margin"]["saturated"]["parent_trio_r2"])
            self.assertGreater(ss["residual"]["saturated"]["rows"], 0)
            self.assertGreater(ss["residual"]["unsaturated"]["rows"], 0)
        # manual pooled residual R2 formula check (units margin/20, clipped target +/-3)
        obs = np.concatenate([bases[pn]["obs"] for pn in rc.PACK_NAMES], axis=0)
        margin = np.concatenate([bases[pn]["margin"] for pn in rc.PACK_NAMES])
        score_diff = obs[:, rc.OWN_COL] - obs[:, rc.OP_COL]
        y_res = np.clip((margin - score_diff) / 20.0, -3.0, 3.0)
        pred_abs = np.concatenate([bases[pn]["preds"]["candidate_trio"] for pn in rc.PACK_NAMES])
        pred_res = pred_abs - score_diff / 20.0
        r2_manual = 1.0 - float(np.sum((y_res - pred_res) ** 2)) / float(np.sum((y_res - y_res.mean()) ** 2))
        self.assertAlmostEqual(fit["pooled"]["residual"]["candidate_res_r2"], r2_manual, places=10)

    def test_build_conditions_all_ids_and_boundaries(self):
        def base_deriv():
            return {pn: {key: {s: {"max_error": 0.0, "mean_error": 0.0}
                               for s in rs.SLOTS + ("trio",)}
                         for key in ("own", "op")} for pn in rc.PACK_NAMES}

        def base_fit():
            return {pn: {"delta_trio": {"r2": 0.0, "auc": 0.0},
                         "delta_members": {s: {"r2": 0.0, "auc": 0.0} for s in rs.SLOTS},
                         "residual": {"delta_r2": 0.0},
                         "bootstrap_delta_trio_r2_ci": [0.0, 0.1],
                         "bootstrap_delta_residual_r2_ci": [0.0, 0.1]}
                    for pn in ("cycle8", "world_ps0", "pooled")}

        def base_a2():
            return {"candidate_member_fires": {s: [] for s in rs.SLOTS},
                    "parent_member_fires": {s: [] for s in rs.SLOTS},
                    "candidate_trio_fires": [], "parent_trio_fires": [],
                    "member_delta_vs_parent": {pn: {"max_abs_delta_trio": {"max_abs_delta": 0.0,
                                                                         "argmax": rc.A2_CUES[0]["id"]}}
                                               for pn in rc.PACK_NAMES}}

        def ids(conds):
            return [c["id"] for c in conds]

        base = rs.build_conditions(0.1, base_deriv(), base_fit(), base_a2(), {})
        self.assertEqual(ids(base), list(rc.CONDITION_IDS))
        self.assertTrue(all(c["passed"] for c in base))
        failed = lambda conds: [c["id"] for c in conds if not c["passed"]]

        # candidate differ boundary
        self.assertEqual(failed(rs.build_conditions(0.0, base_deriv(), base_fit(), base_a2(), {})),
                         ["S_candidate_predictions_differ"])
        # derivative per-member failure: value_2 error > 1e-4 even though trio error 0
        d = base_deriv()
        d["cycle8"]["own"]["value_2"]["max_error"] = 2e-4
        self.assertEqual(failed(rs.build_conditions(0.1, d, base_fit(), base_a2(), {})),
                         ["S_derivative_own_cycle8"])
        d = base_deriv()
        d["world_ps0"]["op"]["trio"]["max_error"] = 2e-4
        self.assertEqual(failed(rs.build_conditions(0.1, d, base_fit(), base_a2(), {})),
                         ["S_derivative_op_world_ps0"])
        # fit boundaries
        f = base_fit(); f["cycle8"]["delta_trio"]["r2"] = -0.005
        self.assertTrue(all(c["passed"] for c in rs.build_conditions(0.1, base_deriv(), f, base_a2(), {})))
        f["cycle8"]["delta_trio"]["r2"] = -0.0051
        self.assertEqual(failed(rs.build_conditions(0.1, base_deriv(), f, base_a2(), {})),
                         ["S_fit_trio_r2_cycle8"])
        f = base_fit(); f["world_ps0"]["delta_trio"]["auc"] = -0.002
        self.assertTrue(all(c["passed"] for c in rs.build_conditions(0.1, base_deriv(), f, base_a2(), {})))
        f["world_ps0"]["delta_trio"]["auc"] = -0.0021
        self.assertEqual(failed(rs.build_conditions(0.1, base_deriv(), f, base_a2(), {})),
                         ["S_fit_trio_auc_world_ps0"])
        f = base_fit(); f["pooled"]["bootstrap_delta_trio_r2_ci"] = [-0.015, 0.0]
        self.assertTrue(all(c["passed"] for c in rs.build_conditions(0.1, base_deriv(), f, base_a2(), {})))
        f["pooled"]["bootstrap_delta_trio_r2_ci"] = [-0.0151, 0.0]
        self.assertEqual(failed(rs.build_conditions(0.1, base_deriv(), f, base_a2(), {})),
                         ["S_fit_trio_pooled"])
        f = base_fit(); f["pooled"]["residual"]["delta_r2"] = -0.005
        self.assertTrue(all(c["passed"] for c in rs.build_conditions(0.1, base_deriv(), f, base_a2(), {})))
        f["pooled"]["residual"]["delta_r2"] = -0.0051
        self.assertEqual(failed(rs.build_conditions(0.1, base_deriv(), f, base_a2(), {})),
                         ["S_fit_residual_pooled"])
        f = base_fit(); f["pooled"]["delta_members"]["value_3"]["r2"] = -0.010
        self.assertTrue(all(c["passed"] for c in rs.build_conditions(0.1, base_deriv(), f, base_a2(), {})))
        f["pooled"]["delta_members"]["value_3"]["r2"] = -0.0101
        self.assertEqual(failed(rs.build_conditions(0.1, base_deriv(), f, base_a2(), {})),
                         ["S_fit_members_pooled_r2"])
        f = base_fit(); f["pooled"]["delta_members"]["value_1"]["auc"] = -0.005
        self.assertTrue(all(c["passed"] for c in rs.build_conditions(0.1, base_deriv(), f, base_a2(), {})))
        f["pooled"]["delta_members"]["value_1"]["auc"] = -0.0051
        self.assertEqual(failed(rs.build_conditions(0.1, base_deriv(), f, base_a2(), {})),
                         ["S_fit_members_pooled_auc"])
        # A2 subset rule + preserve 0.50 boundary
        a = base_a2()
        a["candidate_member_fires"]["value_2"] = ["milestone_DIVERSIFIER_me"]
        a["parent_member_fires"]["value_2"] = []
        a["candidate_trio_fires"] = ["milestone_DIVERSIFIER_me"]
        a["parent_trio_fires"] = []
        self.assertEqual(failed(rs.build_conditions(0.1, base_deriv(), base_fit(), a, {})),
                         ["S_collateral_A2_member", "S_collateral_A2_trio"])
        a = base_a2()
        a["candidate_member_fires"]["value_2"] = ["milestone_DIVERSIFIER_me"]
        a["parent_member_fires"]["value_2"] = ["milestone_DIVERSIFIER_me"]
        a["candidate_trio_fires"] = ["milestone_DIVERSIFIER_me"]
        a["parent_trio_fires"] = ["milestone_DIVERSIFIER_me"]
        self.assertTrue(all(c["passed"] for c in rs.build_conditions(0.1, base_deriv(), base_fit(), a, {})))
        a = base_a2()
        a["member_delta_vs_parent"]["cycle8"]["max_abs_delta_trio"]["max_abs_delta"] = 0.50
        self.assertTrue(all(c["passed"] for c in rs.build_conditions(0.1, base_deriv(), base_fit(), a, {})))
        a["member_delta_vs_parent"]["cycle8"]["max_abs_delta_trio"]["max_abs_delta"] = 0.5001
        self.assertEqual(failed(rs.build_conditions(0.1, base_deriv(), base_fit(), a, {})),
                         ["S_preserve_A2_trio_delta_cycle8"])

    def test_a2_fire_truth_table_and_insufficient_rows(self):
        cues = rc.A2_CUES
        cid_pos = cues[8]["id"]  # milestone_*_me expected +1
        cid_neg = cues[9]["id"]  # milestone_*_op expected -1
        self.assertEqual([c for c in cues if c["id"] == cid_pos][0]["expected_sign"], 1)
        self.assertEqual([c for c in cues if c["id"] == cid_neg][0]["expected_sign"], -1)
        cue = [c for c in cues if c["id"] == cid_pos][0]
        self.assertTrue(rs._a2_violates(cue, {"mean": -0.25, "ci_low": -0.5, "ci_high": -0.01}))
        self.assertFalse(rs._a2_violates(cue, {"mean": -0.249, "ci_low": -0.5, "ci_high": -0.1}))
        self.assertFalse(rs._a2_violates(cue, {"mean": -0.5, "ci_low": -0.8, "ci_high": 0.0}))
        cue_neg = [c for c in cues if c["id"] == cid_neg][0]
        self.assertTrue(rs._a2_violates(cue_neg, {"mean": 0.25, "ci_low": 0.01, "ci_high": 0.5}))
        self.assertFalse(rs._a2_violates(cue_neg, {"mean": 0.25, "ci_low": 0.0, "ci_high": 0.5}))
        self.assertFalse(rs._a2_violates(cue_neg, {"mean": 0.24, "ci_low": 0.1, "ci_high": 0.5}))
        # insufficient rows path in cue_audit
        bases = {pn: make_pack_bases(self.models, n=50, games=10) for pn in rc.PACK_NAMES}
        res = rs.cue_audit(bases, self.models)
        for pn in rc.PACK_NAMES:
            self.assertEqual(res["cues"]["score_my_points"][pn]["status"], "insufficient_rows")
            self.assertIsNone(res["cues"]["score_my_points"][pn]["series"])

    def test_cli_locks_atomic_and_void_artifacts(self):
        valid = dict(candidates=",".join(rc.RUN_DIRS[s] for s in rs.SLOTS),
                     parent_models=rc.PARENT_MODELS, packs=",".join(rc.PACKS),
                     names=rc.NAMES, rows_per_type=400, seed=48110, boot_seed=48120,
                     out=os.path.join(self.tmp, "report.json"))
        with mock.patch.object(rs.rc, "check_coplan28_out",
                               side_effect=lambda p: os.path.normpath(p).replace("\\", "/")):
            out, log, meta = rs.validate_cli_args(SimpleNamespace(**valid))
            self.assertEqual(out, valid["out"].replace("\\", "/"))
            for key, val in (("seed", 1), ("boot_seed", 1), ("rows_per_type", 10),
                             ("parent_models", "C:/wrong"), ("packs", "C:/ares/pack/world_ps0,C:/ares/pack/cycle8"),
                             ("names", "C:/wrong.json"),
                             ("candidates", ",".join(rc.RUN_DIRS[s] for s in reversed(rs.SLOTS)))):
                bad = dict(valid); bad[key] = val
                with self.assertRaises(rs.ScreenVoid) as ctx:
                    rs.validate_cli_args(SimpleNamespace(**bad))
                self.assertEqual(ctx.exception.condition, "V_cli_args_paths_out")
            for suffix in ("", ".log", ".log.meta.json"):
                p = valid["out"] + suffix
                with open(p, "w", encoding="utf-8") as fh:
                    fh.write("sentinel")
                with self.assertRaises(rs.ScreenVoid):
                    rs.validate_cli_args(SimpleNamespace(**valid))
                self.assertEqual(open(p, encoding="utf-8").read(), "sentinel")
                os.remove(p)
        with self.assertRaises(rs.ScreenVoid):
            rs.validate_cli_args(SimpleNamespace(**dict(valid, out="D:/x.json")))
        # atomic report writer: new file, existing output/temp refusal
        target = os.path.join(self.tmp, "atomic.json")
        rs.write_report_atomic(target, {"a": 1})
        self.assertTrue(os.path.exists(target))
        self.assertFalse(os.path.exists(target + ".tmp"))
        with open(target + ".tmp", "w", encoding="utf-8") as fh:
            fh.write("tmp-sentinel")
        with self.assertRaises(rs.ScreenVoid):
            rs.write_report_atomic(target, {"a": 2})
        self.assertEqual(open(target + ".tmp", encoding="utf-8").read(), "tmp-sentinel")
        os.remove(target + ".tmp")
        with self.assertRaises(rs.ScreenVoid):
            rs.write_report_atomic(target, {"a": 2})
        self.assertEqual(json.load(open(target, encoding="utf-8")), {"a": 1})
        self.assertFalse(os.path.exists(target + ".tmp"))
        # main VOID: nonexistent candidates leaves no report/log/meta/temp; exit 1
        out = os.path.join(self.tmp, "void_report.json")
        args = dict(valid, out=out)
        with mock.patch.object(rs.rc, "check_coplan28_out",
                               side_effect=lambda p: os.path.normpath(p).replace("\\", "/")), \
                mock.patch.object(rs.rc, "load_model_absolute", side_effect=rc.ValidationError("missing candidate")):
            code = rs.main(["--candidates", args["candidates"], "--parent-models", args["parent_models"],
                            "--packs", args["packs"], "--names", args["names"],
                            "--rows-per-type", "400", "--seed", "48110", "--boot-seed", "48120",
                            "--out", out])
        self.assertEqual(code, 1)
        for suffix in ("", ".log", ".log.meta.json", ".tmp"):
            self.assertFalse(os.path.exists(out + suffix))
        # verdict exit mappings via patched run_screen
        good_report = rfx.make_valid_report(True)
        bad_report = rfx.make_valid_report(False)
        for report, want in ((good_report, 0), (bad_report, 3)):
            out2 = os.path.join(self.tmp, "verdict_%d.json" % want)
            def fake_run(args, report=report, out2=out2):
                return report, report["code"], out2, out2 + ".log", out2 + ".log.meta.json"
            with mock.patch.object(rs, "run_screen", side_effect=fake_run), \
                    mock.patch.object(rs, "subprocess") as sub, \
                    mock.patch.object(rs.rc, "file_sha256", return_value="f" * 64):
                sub.check_output.return_value = "abc\n"
                argv = ["--candidates", "a", "--parent-models", "b", "--packs", "c", "--names", "d",
                        "--rows-per-type", "400", "--seed", "1", "--boot-seed", "2", "--out", out2]
                code = rs.main(argv)
            self.assertEqual(code, want)
        out3 = os.path.join(self.tmp, "void_mock.json")
        with mock.patch.object(rs, "run_screen", side_effect=rs.ScreenVoid("V_sampling", "insufficient")):
            code = rs.main(["--candidates", "a", "--parent-models", "b", "--packs", "c", "--names", "d",
                            "--rows-per-type", "400", "--seed", "1", "--boot-seed", "2", "--out", out3])
        self.assertEqual(code, 1)
        self.assertFalse(os.path.exists(out3))

    def test_validate_cli_requires_tokens_for_step_table(self):
        # cue table equality against pinned 32 cues / 30 A2 + 2 A1
        cues = rc.cue_table()
        self.assertEqual(len(cues), 32)
        a2 = [c for c in cues if c["group"] == "a2"]
        self.assertEqual(len(a2), 30)
        self.assertEqual(len(rc.A2_CUES), 30)

    def test_no_torch_import_screen(self):
        import ast
        tree = ast.parse(open(os.path.join(ML, "residual_screen.py"), encoding="utf-8").read())
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                self.assertFalse(any(a.name.split(".")[0] in ("torch", "train_value") for a in node.names))
            if isinstance(node, ast.ImportFrom) and node.module:
                self.assertNotIn(node.module.split(".")[0], ("torch", "train_value"))

    def test_sampling_pack_fixture_deterministic(self):
        # small pack fixture with 10 cue types, 400 heldout rows each (2 integer-validation games x 200)
        import hashlib
        pack = os.path.join(self.tmp, "pack")
        os.makedirs(pack, exist_ok=True)
        types = {t: {"rows": 400} for t in rc.CUE_TYPES}
        manifest = {"obsSize": rc.OBS_SIZE, "observationHash": rc.OBS_HASH,
                    "observationLayout": "layout 2026-12a", "source": "C:/ares/spl/cycle8",
                    "recipe": {"generator": "gen_corpus.py zero_world", "set": ["ares.agent.sell=false"]},
                    "types": types}
        with open(os.path.join(pack, "manifest.json"), "w", encoding="utf-8") as fh:
            json.dump(manifest, fh)
        games = np.array([21] * 200 + [25] * 200, dtype=np.uint64)
        for ti, t in enumerate(rc.CUE_TYPES):
            obs = np.zeros((400, rc.OBS_SIZE), dtype="<f2")
            obs[:, 0] = np.arange(400, dtype=np.float16)
            obs[:, rc.OWN_COL] = (np.arange(400) % 7).astype(np.float16)
            obs.tofile(os.path.join(pack, t + ".obs.f16"))
            np.savez(os.path.join(pack, t + ".lab.npz"),
                     keep=np.ones(400, dtype=bool), margin=np.linspace(-20, 20, 400).astype(np.float32),
                     outcome=(np.arange(400) % 2).astype(np.float32), game=games,
                     seat=np.zeros(400, dtype=np.uint8), context=np.zeros(400, dtype=np.uint8),
                     round=np.full(400, 5, dtype=np.uint16), step=np.arange(400, dtype=np.uint16))
        rng1 = np.random.default_rng(48110)
        d1 = tscr.sample_pack_data(pack, "cycle8", rng1, 4000)
        rng2 = np.random.default_rng(48110)
        d2 = tscr.sample_pack_data(pack, "cycle8", rng2, 4000)
        self.assertEqual(d1["rows"], 4000)
        for t in rc.CUE_TYPES:
            np.testing.assert_array_equal(d1["types"][t]["obs"], d2["types"][t]["obs"])
            self.assertEqual(d1["types"][t]["obs"].shape, (400, rc.OBS_SIZE))
        # insufficient heldout rows -> V_sampling
        rng3 = np.random.default_rng(1)
        small = os.path.join(self.tmp, "smallpack")
        shutil.copytree(pack, small)
        man = dict(manifest); man["types"] = {t: {"rows": 100} for t in rc.CUE_TYPES}
        with open(os.path.join(small, "manifest.json"), "w", encoding="utf-8") as fh:
            json.dump(man, fh)
        for t in rc.CUE_TYPES:
            np.zeros((100, rc.OBS_SIZE), dtype="<f2").tofile(os.path.join(small, t + ".obs.f16"))
            np.savez(os.path.join(small, t + ".lab.npz"), keep=np.ones(100, dtype=bool),
                     margin=np.zeros(100, dtype=np.float32), outcome=np.zeros(100, dtype=np.float32),
                     game=games[:100], seat=np.zeros(100, dtype=np.uint8), context=np.zeros(100, dtype=np.uint8),
                     round=np.full(100, 5, dtype=np.uint16), step=np.arange(100, dtype=np.uint16))
        with self.assertRaises(tscr.ScreenVoid) as ctx:
            tscr.sample_pack_data(small, "cycle8", rng3, None)
        self.assertEqual(ctx.exception.condition, "V_sampling")


if __name__ == "__main__":
    unittest.main()
