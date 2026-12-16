"""Round 27 cue_preserve_common tests (torch-free; synthetic validators; frozen-dir safe)."""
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
import cue_preserve_common as common  # noqa: E402
import cue_twin_common as ct  # noqa: E402
import test_cue_twin_common as tctc  # noqa: E402

TMP_BASE = "C:/Users/user/AppData/Local/Temp/opencode"
os.makedirs(TMP_BASE, exist_ok=True)


def _cue_preserve_obj():
    per = {}
    for c in common.A2_CUES:
        per[c["id"]] = 100000 if c.get("kind") == "resource_income" else 50000
    return {
        "enabled": True, "mode": "parent_a2_cue_jacobian_preservation",
        "target_policy": "frozen_parent_per_row_a2_cue_derivative", "cue_count": 30,
        "resource_income_cues": 8, "milestone_cues": 22, "rows_per_batch": 256,
        "row_selection": "first_min_256_rows_of_seeded_batch",
        "delta_policy": "cue_table_real_unit_step_before_model_normalization",
        "eligibility": "resources_all_rows; milestones_base_lt_0.5", "weight": 50.0,
        "parent_path": common.PARENT_VALUE_3_PATH,
        "parent_weights_sha256": common.PARENT_VALUE_3_SHA, "train_rows": 3548053,
        "val_rows": 394870, "batches": 867, "active_cue_terms": 20000,
        "active_cue_rows": sum(per.values()), "active_cues_nonzero": 30,
        "per_cue_active_rows": per,
    }


def _metrics(candidate_sha="a" * 64):
    m = tctc._valid_metrics(candidate_sha)
    m.pop("history", None)
    cfg = dict(m["config"])
    cfg.update({"cue_preserve_a2": True, "cue_preserve_weight": 50.0})
    m["config"] = cfg
    m["cue_preserve"] = _cue_preserve_obj()
    return m


def _history():
    return [{"epoch": 1, "train_loss": 0.7, "val_loss": 0.85, "constant_val_loss": 2.9,
             "auc": 0.92, "brier": 0.12, "batches": 867, "twin_loss": 0.001,
             "twin_weight": 50.0, "preserve_loss": 0.0005, "preserve_weight": 50.0,
             "seen_loss": 0.6, "seen_auc": 0.95}]


def _member_delta():
    out = {}
    for pn in common.PACK_NAMES:
        per = {}
        max_abs, argmax = -1.0, None
        for i, c in enumerate(common.A2_CUES):
            delta = 0.05 if i % 2 == 0 else -0.05
            if i == 0:
                delta = 0.10
            per[c["id"]] = {
                "parent_mean": 1.0, "candidate_mean": 1.0 + delta, "delta": delta,
                "abs_delta": abs(delta), "n_rows": 4000, "n_games": 2000,
                "parent_ci": [0.9, 1.1], "candidate_ci": [0.9 + delta, 1.1 + delta],
            }
            if abs(delta) > max_abs:
                max_abs, argmax = abs(delta), c["id"]
        out[pn] = {"per_cue": per, "max_abs_delta": max_abs, "argmax": argmax}
    return out


def _valid_report():
    cues = common.cue_table()
    cue_results = {}
    for cue in cues:
        cue_results[cue["id"]] = {}
        for pn in common.PACK_NAMES:
            series = {}
            for name in ("parent_value_1", "parent_value_2", "parent_value_3",
                         "candidate_value_3", "parent_trio", "candidate_trio"):
                mean = 1.0 if (name == "candidate_value_3" and cue["id"] == "score_my_points") else (
                    -1.0 if (name == "candidate_value_3" and cue["id"] == "score_op_points") else 0.0)
                series[name] = {"mean": mean, "ci_low": mean - 0.01, "ci_high": mean + 0.01}
            cue_results[cue["id"]][pn] = {"n_rows": 4000, "n_games": 100, "clusters_G": 100,
                                          "status": "ok", "series": series}
    expected = {pn: {"own_mean": 0.92, "op_mean": 0.92, "saturated_fraction": 0.08, "rows": 4000}
                for pn in common.PACK_NAMES}
    fit = {"scope": {"disclosure": common.FIT_SCOPE_TEXT}}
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
    conds = [{"id": cid, "passed": True, "value": 1.0, "bar": "ok"} for cid in common.CONDITION_IDS]
    return {
        "type": "cue_preserve_screen", "schema": "cue_preserve_screen_v1",
        "verdict": "CUE_PRESERVE_GO", "code": 0,
        "heldout_disclosure": common.HELDOUT_DISCLOSURE,
        "in_sample_disclosure": common.IN_SAMPLE_DISCLOSURE,
        "offline_regularizer_disclosure": common.OFFLINE_DISCLOSURE,
        "liveness": {vid: True for vid in common.LIVENESS_IDS},
        "candidate": {"path": common.RUN_DIR, "weightsSha256": "a" * 64, "tree_sha256": "b" * 16,
                      "metrics_checks": {"train_metrics_valid": True, "rows_train": 3548053,
                                         "rows_val": 394870, "cue_twins_enabled": True,
                                         "cue_preserve_a2_enabled": True, "init_from_verified": True},
                      "weights_distinct_known": True},
        "parent_models": {name: {"weightsSha256": common.PARENT_WEIGHTS[name],
                                 "tree_sha256": common.PARENT_TREE[name]}
                          for name in ("value_1", "value_2", "value_3")},
        "sampling": {"packs": list(common.PACKS), "rows_per_type": 400, "seed": 47110,
                     "types": list(common.CUE_TYPES),
                     "rows_per_pack": {"cycle8": 4000, "world_ps0": 4000},
                     "heldout_fraction": 0.1, "games_per_pack": {"cycle8": 100, "world_ps0": 100},
                     "per_type_heldout_counts": {pn: {t: 400 for t in common.CUE_TYPES}
                                                 for pn in common.PACK_NAMES}},
        "fit_scope": common.FIT_SCOPE_TEXT,
        "cue_audit": {"step_table": {c["id"]: dict(c) for c in cues},
                      "expected_clipped_target_derivative": expected, "cues": cue_results},
        "fit": fit,
        "a2_safety": {"parent_member_fires": [], "candidate_member_fires": [],
                      "parent_trio_fires": [], "candidate_trio_fires": [],
                      "series_means_cis": {}, "member_delta_vs_parent": _member_delta()},
        "gates": {"conditions": conds, "fires": False,
                  "condition_order": list(common.CONDITION_IDS)},
        "bootstrap": {"cue_seed": 47120, "fit_seed": 47121, "n_resamples": 4000,
                      "cluster": "game", "percentile": [2.5, 97.5],
                      "insufficient_consumes_draw": False,
                      "rng_order": "locked pack/cue; ok only; fit pack,pooled order"},
        "power_disclosure": dict(common.POWER_DISCLOSURE),
        "hashes": {"candidate_train_metrics_sha256": "c" * 64,
                   "candidate_model_json_sha256": "d" * 64,
                   "candidate_weights_sha256": "e" * 64,
                   "parent_metadata_sha256": "f" * 64,
                   "packs_manifest_sha256": {"cycle8": "1" * 64, "world_ps0": "2" * 64},
                   "names_sha256": "3" * 64},
    }


class CuePreserveCommonTests(unittest.TestCase):

    def test_no_torch_and_constants_and_a2_table_exact(self):
        self.assertNotIn("torch", sys.modules)
        self.assertEqual(common.RUN_DIR, "C:/ares/runs/coplan27/v_cue_preserve")
        self.assertEqual(common.BUNDLE, "C:/ares/bundles/zero_world_cue_preserve")
        self.assertEqual(common.SEED, 47110)
        self.assertEqual(common.CUE_BOOT_SEED, 47120)
        self.assertEqual(common.FIT_BOOT_SEED, 47121)
        self.assertEqual(len(common.A2_CUES), 30)
        self.assertEqual([dict(c) for c in common.A2_CUES],
                         [dict(c) for c in ct.cue_table() if c["group"] == "a2"])
        self.assertEqual(len(common.CONDITION_IDS), 19)
        self.assertEqual(common.CONDITION_IDS[-2:],
                         ("S_preserve_A2_member_delta_cycle8", "S_preserve_A2_member_delta_world_ps0"))
        self.assertEqual(len(common.CUE_PRESERVE_KEYS), 20)
        self.assertEqual(len(common.LOCKED_TRAIN_CONFIG), 24)
        self.assertEqual(len(common.LEGACY_CONFIG_KEYS), 22)
        self.assertIn(common.ROUND26_CANDIDATE_SHA, common.KNOWN_WEIGHTS_SHA)
        self.assertEqual(len(common.KNOWN_WEIGHTS_SHA), 6)
        with self.assertRaises(SystemExit):
            common.check_coplan27_out("C:/ares/tmp/coplan26/x.json")
        with self.assertRaises(SystemExit):
            common.check_coplan27_out("C:/ares/tmp/coplan27/../x.json")
        self.assertTrue(common.check_coplan27_out("C:/ares/tmp/coplan27/x.json").endswith("x.json"))

    def test_heldout_mask_and_names_scales(self):
        import train_phase
        ids = np.asarray([0x8000000000000000, 0xFFFFFFFFFFFFFFFF, 1, 4110001], dtype=np.uint64)
        np.testing.assert_array_equal(common.heldout_mask(ids, 0.1), train_phase.is_validation_game(ids, 0.1))
        with open(common.NAMES, encoding="utf-8") as handle:
            self.assertTrue(common.validate_names_scales(json.load(handle)))
        counts_c8 = common.heldout_counts_from_pack(common.PACKS[0], include_games=False)
        counts_w = common.heldout_counts_from_pack(common.PACKS[1], include_games=False)
        self.assertEqual(counts_c8["heldout_rows"], 262427)
        self.assertEqual(counts_w["heldout_rows"], 132443)

    def test_candidate_metrics_validator_truth_table_and_legacy_reject(self):
        tmp = tempfile.mkdtemp(prefix="test_cpc_", dir=TMP_BASE)
        try:
            meta = {"weightsSha256": "a" * 64}
            tp = os.path.join(tmp, "train_metrics.json")
            hp = os.path.join(tmp, "history.json")

            def write(doc, hist=None):
                with open(tp, "w", encoding="utf-8") as handle:
                    json.dump(doc, handle)
                with open(hp, "w", encoding="utf-8") as handle:
                    json.dump(_history() if hist is None else hist, handle)

            doc = _metrics()
            write(doc)
            self.assertEqual(common.validate_candidate_metrics(tmp, meta)["rows_train"], 3548053)

            def bad(mut, hist=None):
                d = _metrics()
                mut(d)
                write(d, hist)
                with self.assertRaises(common.ValidationError):
                    common.validate_candidate_metrics(tmp, meta)

            # legacy round-26 metrics shape rejected (drop cue_preserve, 22-key config)
            bad(lambda d: d.pop("cue_preserve"))
            bad(lambda d: d.__setitem__("extra", 1))
            bad(lambda d: d.__setitem__("rows_train", 1))
            bad(lambda d: d.__setitem__("masked_gain", 1e-6))
            bad(lambda d: d.__setitem__("export_check", 6e-3))
            bad(lambda d: d.__setitem__("val_r2", 0.0))
            bad(lambda d: d.__setitem__("weightsSha256", common.PARENT_WEIGHTS["value_3"]))
            bad(lambda d: d.__setitem__("weightsSha256", common.ROUND26_CANDIDATE_SHA))
            bad(lambda d: d.__setitem__("weightsSha256", "b" * 64))
            bad(lambda d: d["config"].pop("cue_preserve_a2"))
            bad(lambda d: d["config"].__setitem__("cue_preserve_weight", 49.0))
            bad(lambda d: d["config"].__setitem__("epochs", 2))
            for key, val in list(_cue_preserve_obj().items()):
                if key in ("per_cue_active_rows",):
                    continue
                if key == "enabled":
                    b = False
                elif isinstance(val, bool):
                    b = not val
                elif isinstance(val, int):
                    b = 1 if key == "active_cue_terms" else val + 1
                elif isinstance(val, float):
                    b = val + 1.0
                else:
                    b = "wrong"
                bad(lambda d, k=key, v=b: d["cue_preserve"].__setitem__(k, v))
            bad(lambda d: d["cue_preserve"].pop("per_cue_active_rows"))
            bad(lambda d: d["cue_preserve"]["per_cue_active_rows"].pop(common.A2_CUES[0]["id"]))
            bad(lambda d: d["cue_preserve"]["per_cue_active_rows"].__setitem__(
                common.A2_CUES[0]["id"], 0))
            bad(lambda d: d["cue_preserve"].__setitem__("active_cue_rows", 1))
            bad(lambda d: d["cue_preserve"].__setitem__("active_cue_terms", 1))
            bad(lambda d: d["cue_twins"].__setitem__("weight", 0.0))
            bad(lambda d: None, hist=[])
            bad(lambda d: None, hist=[dict(_history()[0], preserve_loss=-1.0)])
            bad(lambda d: None, hist=[dict(_history()[0], preserve_loss=float("nan"))])
            bad(lambda d: None, hist=[dict(_history()[0], preserve_weight=0.0)])
            bad(lambda d: None, hist=[dict(_history()[0], twin_loss=None)])
            # missing history.json
            write(_metrics())
            os.remove(hp)
            with self.assertRaises(common.ValidationError):
                common.validate_candidate_metrics(tmp, meta)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        # actual round-26 candidate (legacy schema) must be rejected by strict round-27 validator
        with self.assertRaises(common.ValidationError):
            common.validate_candidate_metrics("C:/ares/runs/coplan26/v_cue_twin", None)

    def test_parent_validator_and_screen_report_validator_truth_table(self):
        parents = common.validate_parent_models(common.PARENT_MODELS)
        self.assertEqual(set(parents.keys()), {"value_1", "value_2", "value_3"})
        with mock.patch.dict(common.PARENT_TREE, {"value_1": "0" * 16}):
            with self.assertRaises(common.ValidationError):
                common.validate_parent_models(common.PARENT_MODELS)
        with self.assertRaises(common.ValidationError):
            common.validate_candidate_model(common.PARENT_VALUE_3_PATH)
        report = _valid_report()
        self.assertIs(common.validate_screen_report(report), report)
        muts = [
            lambda r: r.pop("power_disclosure"),
            lambda r: r.__setitem__("extra", 1),
            lambda r: r.__setitem__("hidden_disclosure", "x"),
            lambda r: r.__setitem__("type", "wrong"),
            lambda r: r.__setitem__("schema", "wrong"),
            lambda r: r.__setitem__("verdict", "CUE_PRESERVE_FILTER_REJECT"),
            lambda r: r.__setitem__("code", 3),
            lambda r: r["gates"].__setitem__("fires", True),
            lambda r: r["gates"]["conditions"][0].__setitem__("passed", False),
            lambda r: r["gates"]["conditions"].pop(),
            lambda r: r["gates"]["conditions"][0].__setitem__("id", "S_wrong"),
            lambda r: r["liveness"].__setitem__("V_sampling", False),
            lambda r: r.__setitem__("heldout_disclosure", "wrong"),
            lambda r: r.__setitem__("in_sample_disclosure", "wrong"),
            lambda r: r.__setitem__("offline_regularizer_disclosure", "wrong"),
            lambda r: r.__setitem__("fit_scope", "wrong"),
            lambda r: r["sampling"].__setitem__("seed", 46110),
            lambda r: r["sampling"]["per_type_heldout_counts"]["cycle8"].__setitem__("BUILD_CARD", 10),
            lambda r: r["candidate"].__setitem__("weightsSha256", common.ROUND26_CANDIDATE_SHA),
            lambda r: r["candidate"].pop("metrics_checks"),
            lambda r: r["parent_models"]["value_1"].__setitem__("weightsSha256", "0" * 64),
            lambda r: r["cue_audit"]["cues"]["score_my_points"]["cycle8"].__setitem__("status", "insufficient_rows"),
            lambda r: r["cue_audit"]["cues"].pop("mc_own"),
            lambda r: r["fit"]["pooled"].__setitem__("bootstrap_delta_member_r2_ci", [1.0, 0.0]),
            lambda r: r["a2_safety"].pop("member_delta_vs_parent"),
            lambda r: r["a2_safety"]["member_delta_vs_parent"]["cycle8"].__setitem__("per_cue", {}),
            lambda r: r["a2_safety"]["member_delta_vs_parent"]["cycle8"].__setitem__("max_abs_delta", 9.9),
            lambda r: r["a2_safety"]["member_delta_vs_parent"]["cycle8"].__setitem__("argmax", "wrong"),
            lambda r: r["a2_safety"]["member_delta_vs_parent"]["world_ps0"]["per_cue"]["mc_own"].__setitem__(
                "delta", 0.99),
            lambda r: r["a2_safety"]["member_delta_vs_parent"]["world_ps0"]["per_cue"]["mc_own"].__setitem__(
                "abs_delta", -1.0),
            lambda r: r["bootstrap"].__setitem__("cue_seed", 46120),
            lambda r: r["power_disclosure"].pop("preserve_bar"),
            lambda r: r["hashes"].__setitem__("names_sha256", "short"),
            lambda r: r["hashes"]["packs_manifest_sha256"].pop("cycle8"),
            lambda r: r.__setitem__("power_disclosure", dict(common.POWER_DISCLOSURE, cell_prior=float("nan"))),
        ]
        for mut in muts:
            r = copy.deepcopy(report)
            mut(r)
            with self.assertRaises(common.ValidationError):
                common.validate_screen_report(r)


if __name__ == "__main__":
    unittest.main()
