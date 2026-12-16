"""Round 26 cue_twin_common tests (torch-free; synthetic validators; no frozen-dir writes)."""
import copy
import json
import math
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ML = os.path.dirname(HERE)
sys.path.insert(0, ML)
sys.path.insert(0, HERE)
import cue_twin_common as common  # noqa: E402

TMP_BASE = "C:/Users/user/AppData/Local/Temp/opencode"
os.makedirs(TMP_BASE, exist_ok=True)


def _valid_cue_twins():
    train_rows = 3548053
    val_rows = 394870
    sat = 1000
    nonlin = 1500
    return {
        "enabled": True, "mode": "clip_aware_paired_score_vp_consistency",
        "target_policy": "per_row_clipped_target_derivative", "own_column": 727, "op_column": 728,
        "delta_obs": 1.0, "margin_scale": 20.0, "target_clip": 3.0,
        "clip_bounds_margin": 60.0, "delta_formula": common.DELTA_FORMULA,
        "delta_scaled_linear_own": 0.05, "delta_scaled_linear_op": -0.05,
        "weight": 50.0, "train_rows": train_rows, "val_rows": val_rows,
        "saturated_abs_margin_ge": 60.0, "saturated_train_rows": sat,
        "saturated_train_fraction": sat / float(train_rows),
        "nonlinear_target_train_rows": nonlin,
        "nonlinear_target_train_fraction": nonlin / float(train_rows),
    }


def _valid_metrics(candidate_sha="a" * 64):
    return {
        "rows_train": 3548053, "rows_val": 394870, "games": 54000, "label_mean": 0.5,
        "target": "margin", "config": dict(common.LOCKED_TRAIN_CONFIG),
        "constant_val_loss": 1.0, "best_epoch": 1, "best_val_loss": 0.5,
        "val_r2": 0.5, "auc": 0.8, "brier": None, "export_check": 1e-6,
        "calibration": [], "rows_per_game_cap": 0, "batch_probe": [],
        "data": "C:/ares/pack/cycle8,C:/ares/pack/world_ps0",
        "observation_hash": common.OBS_HASH, "dropped_columns": 268, "masked_gain": 0.0,
        "token_twins": 0, "drop_hand_identity": False, "drop_hand_all": False,
        "weight_by": "off", "weight_stats": None, "device": "cpu",
        "seconds": 1.0, "weightsSha256": candidate_sha,
        "init_from": {"path": common.PARENT_VALUE_3_PATH, "weights_sha256": common.PARENT_WEIGHTS["value_3"]},
        "cue_twins": _valid_cue_twins(),
        "history": [{"epoch": 1, "train_loss": 0.2, "val_loss": 0.5, "auc": 0.8,
                     "brier": 0.2, "twin_loss": 0.01, "twin_weight": 50.0}],
    }


def _valid_report():
    cues = common.cue_table()
    cue_results = {}
    for cue in cues:
        cid = cue["id"]
        cue_results[cid] = {}
        for pn in common.PACK_NAMES:
            series = {}
            for name in ("parent_value_1", "parent_value_2", "parent_value_3", "candidate_value_3",
                         "parent_trio", "candidate_trio"):
                if name == "candidate_value_3":
                    mean = 1.0 if cid == "score_my_points" else (-1.0 if cid == "score_op_points" else 0.0)
                else:
                    mean = 0.0
                series[name] = {"mean": mean, "ci_low": mean - 0.01, "ci_high": mean + 0.01}
            cue_results[cid][pn] = {"n_rows": 4000, "n_games": 100, "clusters_G": 100,
                                    "status": "ok", "series": series}
    expected = {pn: {"own_mean": 0.92, "op_mean": 0.92, "saturated_fraction": 0.08, "rows": 4000}
                for pn in common.PACK_NAMES}
    step_table = {cue["id"]: dict(cue) for cue in cues}
    fit = {
        "scope": {"disclosure": "scope"},
        "cycle8": {"n": 4000, "parent_value_3": {"r2": 0.6, "auc": 0.9},
                   "candidate_value_3": {"r2": 0.6, "auc": 0.9},
                   "parent_trio": {"r2": 0.6, "auc": 0.9}, "candidate_trio": {"r2": 0.6, "auc": 0.9},
                   "delta_member": {"dR2": 0.0, "dAUC": 0.0},
                   "delta_trio": {"dR2": 0.0, "dAUC": 0.0},
                   "bootstrap_delta_member_r2_ci": [-0.005, 0.005],
                   "bootstrap_delta_trio_r2_ci": [-0.005, 0.005]},
        "world_ps0": {"n": 4000, "parent_value_3": {"r2": 0.6, "auc": 0.9},
                      "candidate_value_3": {"r2": 0.6, "auc": 0.9},
                      "parent_trio": {"r2": 0.6, "auc": 0.9},
                      "candidate_trio": {"r2": 0.6, "auc": 0.9},
                      "delta_member": {"dR2": 0.0, "dAUC": 0.0},
                      "delta_trio": {"dR2": 0.0, "dAUC": 0.0},
                      "bootstrap_delta_member_r2_ci": [-0.005, 0.005],
                      "bootstrap_delta_trio_r2_ci": [-0.005, 0.005]},
        "pooled": {"n": 8000, "parent_value_3": {"r2": 0.6, "auc": 0.9},
                   "candidate_value_3": {"r2": 0.6, "auc": 0.9},
                   "parent_trio": {"r2": 0.6, "auc": 0.9}, "candidate_trio": {"r2": 0.6, "auc": 0.9},
                   "delta_member": {"dR2": 0.0, "dAUC": 0.0},
                   "delta_trio": {"dR2": 0.0, "dAUC": 0.0},
                   "bootstrap_delta_member_r2_ci": [-0.005, 0.005],
                   "bootstrap_delta_trio_r2_ci": [-0.005, 0.005]},
    }
    conditions = [{"id": cid, "passed": True, "value": 1.0, "bar": "ok"} for cid in common.CONDITION_IDS]
    return {
        "type": "cue_twin_screen", "schema": "cue_twin_screen_v1",
        "verdict": "CUE_TWIN_GO", "code": 0,
        "heldout_disclosure": "sampled heldout only disclosure text",
        "in_sample_disclosure": "both packs in-sample at least one parent member disclosure",
        "offline_regularizer_disclosure": "offline same-corpus regularizer no new data disclosure",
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
        "fit_scope": ("10 cue types (%s); PICK_PHASE/MULLIGAN excluded dedicated critics; "
                      "SELL_CARDS absent under sell=false; 400 rows/type = 4000 rows/pack, 8000 rows pooled"
                      % ",".join(common.CUE_TYPES)),
        "cue_audit": {"step_table": step_table,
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


class CueTwinCommonTests(unittest.TestCase):

    def test_constants_paths_and_prefix_guard(self):
        self.assertEqual(common.OWN_COL, 727)
        self.assertEqual(common.OP_COL, 728)
        self.assertEqual(common.MARGIN_SCALE, 20.0)
        self.assertEqual(common.TARGET_CLIP, 3.0)
        self.assertEqual(common.CLIP_BOUNDS, 60.0)
        self.assertEqual(common.WEIGHT, 50.0)
        self.assertEqual(len(common.CUE_TYPES), 10)
        self.assertEqual(len(common.cue_table()), 32)
        self.assertEqual(common.cue_table()[0]["delta_obs"], 1.0)
        self.assertEqual(common.cue_table()[0]["idx"], 727)
        self.assertEqual(common.cue_table()[1]["idx"], 728)
        self.assertEqual(common.cue_table()[2]["delta_obs"], 1.0 / 393.0)
        self.assertEqual(common.PARENT_TREE["value_3"], "a84efd15882153b1")
        self.assertEqual(len(common.KNOWN_WEIGHTS_SHA), 5)
        for bad in ("relative.json", "D:/x.json", "C:/ares/tmp/other/x.json",
                    "C:/ares/tmp/coplan26/../x.json", "C:/ares/tmp/coplan25/x.json"):
            with self.assertRaises(SystemExit):
                common.check_coplan26_out(bad)
        self.assertTrue(common.check_coplan26_out("C:/ares/tmp/coplan26/x.json").endswith("x.json"))
        # names/scales
        with open(common.NAMES, encoding="utf-8") as handle:
            names = json.load(handle)
        self.assertTrue(common.validate_names_scales(names))
        bad = list(names)
        bad[727] = "wrong"
        with self.assertRaises(common.ValidationError):
            common.validate_names_scales(bad)
        scales = [1.0] * common.OBS_SIZE
        for idx, val in common.SCALES.items():
            scales[idx] = val
        self.assertTrue(common.validate_names_scales(names, scales))
        scales[87] = 1.0
        with self.assertRaises(common.ValidationError):
            common.validate_names_scales(names, scales)

    def test_no_torch_import(self):
        self.assertNotIn("torch", sys.modules)

    def test_heldout_mask_exact_against_train_phase_and_boundaries(self):
        import train_phase
        ids = np.asarray([0x8000000000000000, 0xFFFFFFFFFFFFFFFF, 1, 4110001, 4110240,
                          7280031259630239744, 816141642774872064], dtype=np.uint64)
        np.testing.assert_array_equal(common.heldout_mask(ids, 0.1), train_phase.is_validation_game(ids, 0.1))
        # boundary mixed%1000 == 99 vs 100; find deterministic keys
        found = {}
        for k in range(1, 300000):
            arr = np.asarray([k], dtype=np.uint64)
            mixed = (arr * np.uint64(0x9E3779B97F4A7C15)) >> np.uint64(40)
            bucket = int(mixed[0] % np.uint64(1000))
            if bucket in (99, 100) and bucket not in found:
                found[bucket] = k
                if len(found) == 2:
                    break
        self.assertEqual(set(found), {99, 100})
        probe = np.asarray([found[99], found[100]], dtype=np.uint64)
        self.assertEqual(list(common.heldout_mask(probe, 0.1)), [True, False])
        np.testing.assert_array_equal(common.heldout_mask(probe, 0.1),
                                      train_phase.is_validation_game(probe, 0.1))
        # integer fraction validation
        self.assertEqual(common.heldout_mask(np.asarray([found[99]], dtype=np.uint64), 0.2).tolist(), [True])

    def test_pack_manifest_and_heldout_counts_real_read_only(self):
        for path, pn in zip(common.PACKS, common.PACK_NAMES):
            manifest = common.validate_pack_manifest(path)
            self.assertEqual(manifest["observationHash"], common.OBS_HASH)
            self.assertEqual(list(common.CUE_TYPES)[0], "BUILD_CARD")
        counts_c8 = common.heldout_counts_from_pack(common.PACKS[0], include_games=False)
        counts_w = common.heldout_counts_from_pack(common.PACKS[1], include_games=False)
        self.assertEqual(counts_c8["heldout_rows"], 262427)
        self.assertEqual(counts_w["heldout_rows"], 132443)
        self.assertEqual(counts_c8["kept_rows"], 2619207)
        self.assertEqual(counts_w["kept_rows"], 1323716)
        for t in common.CUE_TYPES:
            self.assertGreaterEqual(counts_c8["per_type"][t], 3600)
            self.assertGreaterEqual(counts_w["per_type"][t], 1801)
        # synthetic invalid manifest missing recipe/SELL_CARDS presence
        tmp = tempfile.mkdtemp(prefix="test_ctc_", dir=TMP_BASE)
        try:
            os.makedirs(os.path.join(tmp, "pack"))
            manifest = json.load(open(os.path.join(common.PACKS[0], "manifest.json"), encoding="utf-8"))
            manifest["types"] = dict(manifest["types"], SELL_CARDS={"rows": 1})
            with open(os.path.join(tmp, "pack", "manifest.json"), "w", encoding="utf-8") as h:
                json.dump(manifest, h)
            with self.assertRaises(common.ValidationError):
                common.validate_pack_manifest(os.path.join(tmp, "pack"))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_parent_model_validator_real_and_mismatch(self):
        parents = common.load_parent_models(common.PARENT_MODELS)
        self.assertEqual(set(parents.keys()), {"value_1", "value_2", "value_3"})
        for name in ("value_1", "value_2", "value_3"):
            self.assertEqual(parents[name]["meta"]["weightsSha256"], common.PARENT_WEIGHTS[name])
            self.assertEqual(str(parents[name]["meta"]["tree_sha256"])[:16], common.PARENT_TREE[name])
        with self.assertRaises(common.ValidationError):
            common.load_parent_models("C:/ares/bundles/zero_world_vstop/models")
        with mock.patch.dict(common.PARENT_WEIGHTS, {"value_1": "0" * 64}):
            with self.assertRaises(common.ValidationError):
                common.load_parent_models(common.PARENT_MODELS)
        with mock.patch.dict(common.PARENT_TREE, {"value_2": "0" * 16}):
            with self.assertRaises(common.ValidationError):
                common.load_parent_models(common.PARENT_MODELS)
        # candidate model equal to parent value_3 must fail known distinctness / weights
        with self.assertRaises(common.ValidationError):
            common.validate_candidate_model(common.PARENT_VALUE_3_PATH)

    def test_candidate_metrics_truth_table(self):
        tmp = tempfile.mkdtemp(prefix="test_ctm_", dir=TMP_BASE)
        try:
            meta = {"weightsSha256": "a" * 64}
            path = os.path.join(tmp, "train_metrics.json")

            def write(doc):
                with open(path, "w", encoding="utf-8") as handle:
                    json.dump(doc, handle)

            doc = _valid_metrics()
            write(doc)
            self.assertEqual(common.validate_candidate_metrics(tmp, meta)["rows_train"], 3548053)

            def check_bad(mutator):
                d = _valid_metrics()
                mutator(d)
                write(d)
                with self.assertRaises(common.ValidationError):
                    common.validate_candidate_metrics(tmp, meta)

            # top-level numeric/locked fields
            for key, val in (("rows_train", 1), ("rows_val", 1), ("games", 1), ("target", "outcome"),
                             ("dropped_columns", 1), ("masked_gain", 1e-6), ("token_twins", 1),
                             ("data", "C:/wrong"), ("observation_hash", "0" * 16),
                             ("export_check", 6e-3), ("export_check", float("nan")),
                             ("val_r2", 0.0), ("val_r2", float("nan")), ("drop_hand_identity", True),
                             ("drop_hand_all", True), ("best_epoch", 2)):
                check_bad(lambda d, k=key, v=val: d.__setitem__(k, v))
            check_bad(lambda d: d.pop("device"))
            check_bad(lambda d: d["init_from"].__setitem__("path", "C:/wrong"))
            check_bad(lambda d: d["init_from"].__setitem__("weights_sha256", "0" * 64))
            check_bad(lambda d: d.__setitem__("weightsSha256", common.PARENT_WEIGHTS["value_3"]))
            check_bad(lambda d: d.__setitem__("weightsSha256", "0" * 64))
            check_bad(lambda d: d.__setitem__("weightsSha256", "b" * 64))  # != candidate_meta sha
            check_bad(lambda d: d.__setitem__("cue_twins", None))
            # every config field mismatch
            def check_cfg(key, val):
                check_bad(lambda d: d["config"].__setitem__(key, val))
            for key, val in common.LOCKED_TRAIN_CONFIG.items():
                if isinstance(val, bool):
                    bad = not val
                elif isinstance(val, int):
                    bad = val + 1
                elif isinstance(val, float):
                    bad = val + 0.5
                elif isinstance(val, list):
                    bad = [256, 128]
                else:
                    bad = "wrong"
                check_cfg(key, bad)
            check_bad(lambda d: d["config"].pop("target_clip"))
            check_bad(lambda d: d["config"].__setitem__("extra_key", 1))
            # cue_twins all fields
            def check_cue(key, val):
                check_bad(lambda d: d["cue_twins"].__setitem__(key, val))
            exact = _valid_cue_twins()
            for key, val in exact.items():
                if key == "enabled":
                    bad = False
                elif isinstance(val, bool):
                    bad = not val
                elif isinstance(val, int):
                    bad = val + 1
                elif isinstance(val, float):
                    bad = val + 1.0
                else:
                    bad = "wrong"
                check_cue(key, bad)
            check_bad(lambda d: d["cue_twins"].__setitem__("saturated_train_rows", 0))
            check_bad(lambda d: d["cue_twins"].__setitem__("saturated_train_fraction", 2.0))
            check_bad(lambda d: d["cue_twins"].__setitem__("nonlinear_target_train_rows", 10))
            check_bad(lambda d: d["cue_twins"].pop("mode"))
            check_bad(lambda d: d["history"][0].__setitem__("twin_loss", -0.1))
            check_bad(lambda d: d["history"][0].__setitem__("twin_loss", float("nan")))
            check_bad(lambda d: d["history"][0].__setitem__("twin_weight", 0.0))
            check_bad(lambda d: d["history"].append(dict(d["history"][0])))
            check_bad(lambda d: d.__setitem__("history", []))
            # missing/malformed JSON
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("not json")
            with self.assertRaises(common.ValidationError):
                common.validate_candidate_metrics(tmp, meta)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_screen_report_validator_truth_table(self):
        report = _valid_report()
        self.assertIs(common.validate_screen_report(report), report)
        bad_cases = [
            lambda r: r.__setitem__("verdict", "CUE_TWIN_FILTER_REJECT"),
            lambda r: r.__setitem__("code", 3),
            lambda r: r["gates"].__setitem__("fires", True),
            lambda r: r["gates"]["conditions"][0].__setitem__("passed", False),
            lambda r: r["gates"]["conditions"].pop(),
            lambda r: r["gates"]["conditions"][0].__setitem__("id", "S_wrong"),
            lambda r: r["liveness"].__setitem__("V_sampling", False),
            lambda r: r.pop("fit_scope"),
            lambda r: r.__setitem__("fit_scope", "short"),
            lambda r: r["sampling"].__setitem__("seed", 1),
            lambda r: r["sampling"]["per_type_heldout_counts"]["cycle8"].__setitem__("BUILD_CARD", 10),
            lambda r: r["bootstrap"].__setitem__("cue_seed", 1),
            lambda r: r["hashes"].__setitem__("names_sha256", "short"),
            lambda r: r["candidate"].__setitem__("weightsSha256", common.PARENT_WEIGHTS["value_3"]),
            lambda r: r["parent_models"]["value_1"].__setitem__("weightsSha256", "0" * 64),
            lambda r: r["fit"]["pooled"].__setitem__("bootstrap_delta_member_r2_ci", [1.0, 0.0]),
            lambda r: r["cue_audit"].__setitem__("step_table", {}),
            lambda r: r["cue_audit"]["cues"].pop("score_my_points"),
            lambda r: r.__setitem__("power_disclosure", {"x": float("nan")}),
            lambda r: r["a2_safety"].pop("parent_trio_fires"),
        ]
        for mut in bad_cases:
            r = copy.deepcopy(report)
            mut(r)
            with self.assertRaises(common.ValidationError):
                common.validate_screen_report(r)


if __name__ == "__main__":
    unittest.main()
