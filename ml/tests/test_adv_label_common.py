"""Round 22 shared STANDARD_ACTION label/preflight contract tests."""
import json
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import adv_label_common as common  # noqa: E402


def make_row(key, stop_worlds, act_worlds, seat=0, turn=5, stop_index=1, deployed_index=0, count=2):
    if count == 2:
        menu_ids = [2, 0]
    elif count == 3:
        menu_ids = [2, 5, 0]
        stop_index = 2
        deployed_index = 0
    else:
        menu_ids = list(range(2, 2 + count - 1)) + [0]
        stop_index = count - 1
        deployed_index = 0
    feats = [[0.0] * 20 for _ in range(count)]
    for i, mid in enumerate(menu_ids):
        feats[i][0] = float(mid)
    return {
        "positionKey": int(key), "turn": int(turn), "seat": int(seat), "count": count,
        "menuIds": menu_ids, "menuFeatures": feats,
        "deployedChosenIndex": deployed_index, "deployedChosenId": menu_ids[deployed_index],
        "stopIndex": stop_index, "stopWorlds": list(stop_worlds), "actWorlds": list(act_worlds),
        "worldSeeds": list(range(7, 7 + len(stop_worlds))), "observation": [0.0] * 1282,
        "type": "STANDARD_ACTION",
    }


def keys_for_split(split, n, start=1):
    out = []
    k = start
    while len(out) < n:
        if common.split_name(k) == split:
            out.append(k)
        k += 1
    return out


def parentstop_doc(k=0, n=100, deployed=0):
    rate = k / float(n) if n > 0 else 0.0
    upper = (1.0 - 0.05 ** (1.0 / n)) if (k == 0 and n > 0) else 1.0
    by_type = {}
    for t in common.STOP_TYPES:
        menus = n if t == "STANDARD_ACTION" else 0
        count1 = 0
        count2 = n if t == "STANDARD_ACTION" else 0
        by_type[t] = {"menus": menus, "count1Menus": count1, "countGe2Menus": count2,
                      "parentStopArgmaxMenus": k if t == "STANDARD_ACTION" else 0,
                      "deployedStopChosenMenus": deployed if t == "STANDARD_ACTION" else 0}
    return {"type": "parentstop", "games": 500, "seed": 42000, "threads": 14,
            "eligibleMenus": n, "count1StopOnlyMenus": 0, "parentStop0Menus": k,
            "deployedStop0Menus": deployed, "parentStopRate": rate, "parentStop0Upper95": upper,
            "baseline_mode": "preflight_zero_consistency" if k == 0 else "shared_parity_baseline_change",
            "byType": by_type}


class AdvLabelCommonTest(unittest.TestCase):

    def test_validation_accepts_valid_and_rejects_bad_contract(self):
        row = make_row(4120001, [2.0, 2.0], [1.0, 1.0])
        rows = common.validate_rows([row], expected_worlds=2)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["stopIndex"], 1)
        self.assertAlmostEqual(float(common.deltas(rows)[0]), 1.0)

        def bad(mutator):
            r = make_row(4120002, [2.0, 2.0], [1.0, 1.0])
            mutator(r)
            with self.assertRaises(common.ValidationError):
                common.validate_rows([r], expected_worlds=2)

        bad(lambda r: r["observation"].__setitem__(0, float("nan")))
        bad(lambda r: r.__setitem__("observation", [0.0] * 1281))
        bad(lambda r: r.__setitem__("count", 1))
        bad(lambda r: r.__setitem__("menuIds", [2, 3]))
        bad(lambda r: r.__setitem__("menuIds", [0, 0]))
        bad(lambda r: r.__setitem__("stopIndex", 0))
        bad(lambda r: r["menuFeatures"].__setitem__(0, [0.0] * 19))
        bad(lambda r: r.__setitem__("stopWorlds", [1.0]))
        bad(lambda r: r["stopWorlds"].__setitem__(0, float("inf")))
        bad(lambda r: r.__setitem__("seat", 2))
        bad(lambda r: r.__setitem__("turn", -1))
        bad(lambda r: r.__setitem__("type", "BUILD_CARD"))
        bad(lambda r: r.__setitem__("deployedChosenId", 0))
        bad(lambda r: r.__setitem__("deployedChosenIndex", 2))
        bad(lambda r: r.__setitem__("positionKey", 0))
        bad(lambda r: r.__setitem__("worldSeeds", [1, 2, 3]))
        r1 = make_row(4120003, [2.0, 2.0], [1.0, 1.0])
        r2 = make_row(4120003, [2.0, 2.0], [1.0, 1.0])
        with self.assertRaises(common.ValidationError):
            common.validate_rows([r1, r2], expected_worlds=2)
        with self.assertRaises(common.ValidationError):
            common.validate_rows([make_row(4120004, [2.0, 2.0], [1.0, 1.0])], expected_worlds=16)
        with self.assertRaises(common.ValidationError):
            common.validate_rows([], expected_worlds=2)

    def test_continuous_target_saturation_and_thresholds(self):
        t, p = common.continuous_target(6.0)
        self.assertAlmostEqual(t, 3.0)
        self.assertAlmostEqual(p, 0.9525741268224334, places=12)
        t, p = common.continuous_target(-6.0)
        self.assertAlmostEqual(t, -3.0)
        self.assertAlmostEqual(p, 0.04742587317756678, places=12)
        t, p = common.continuous_target(100.0)
        self.assertAlmostEqual(t, 3.0)
        self.assertAlmostEqual(p, 0.9525741268224334, places=12)
        t, p = common.continuous_target(2.0)
        self.assertAlmostEqual(t, 1.0)
        self.assertAlmostEqual(p, 0.7310585786300049, places=12)
        t, p = common.continuous_target(0.0)
        self.assertEqual((t, p), (0.0, 0.5))
        with self.assertRaises(ValueError):
            common.continuous_target(1.0, tau=1.0)
        with self.assertRaises(ValueError):
            common.continuous_target(1.0, clip_t=2.0)
        with self.assertRaises(ValueError):
            common.check_tau_clip(float("nan"), 3.0)

    def test_positive_stop_and_saturation_masks(self):
        rows = common.validate_rows([
            make_row(1, [10.0, 10.0], [1.0, 1.0]),   # delta 9 > 6 saturated, >2
            make_row(2, [3.0, 3.0], [1.0, 1.0]),     # delta 2 not strictly >2
            make_row(3, [2.0, 2.0], [1.0, 1.0]),     # delta 1
        ], expected_worlds=2)
        self.assertEqual(common.quality_positive_stop(rows).tolist(), [True, False, False])
        self.assertEqual(common.saturation_mask(rows).tolist(), [True, False, False])

    def test_split_by_recorded_key_manifest_and_disjointness(self):
        keys = keys_for_split("train", 2) + keys_for_split("val", 2) + keys_for_split("test", 2)
        self.assertEqual([common.split_name(k) for k in keys], ["train"] * 2 + ["val"] * 2 + ["test"] * 2)
        rows = common.validate_rows([make_row(k, [2.0, 2.0], [1.0, 1.0]) for k in keys], expected_worlds=2)
        splits = common.split_indices(rows)
        self.assertEqual((len(splits["train"]), len(splits["val"]), len(splits["test"])), (2, 2, 2))
        self.assertEqual(set(splits["train"]) & set(splits["val"]), set())
        m1 = common.split_manifest(rows)
        self.assertEqual(m1, common.split_manifest(rows))
        self.assertEqual(m1["counts"], {"train": 2, "val": 2, "test": 2})
        self.assertEqual(len(m1["sha256"]), 64)
        rows2 = list(rows)
        rows2[0] = dict(rows[0], positionKey=keys[0] + 999999)
        self.assertNotEqual(common.split_manifest(rows2)["sha256"], m1["sha256"])
        common.check_manifest_equal(m1, m1)
        with self.assertRaises(common.ValidationError):
            common.check_manifest_equal(m1, dict(m1, sha256="0" * 64))

    def test_two_level_bootstrap_known_values_and_zero_stop_handling(self):
        keys = keys_for_split("test", 6)
        rows = common.validate_rows([make_row(k, [3.0, 3.0], [1.0, 1.0]) for k in keys], expected_worlds=2)
        pred = np.array([True, True, True, False, False, False])
        out = common.two_level_bootstrap(rows, np.arange(6), pred, n_boot=200, seed=7)
        self.assertAlmostEqual(out["precision_point"], 2.0)
        self.assertAlmostEqual(out["precision_ci95_low"], 2.0)
        self.assertAlmostEqual(out["expected_gain_point"], 1.0)
        self.assertGreater(out["expected_gain_ci95_low"], 0.0)
        self.assertEqual(out["n_predicted_stop"], 3)
        self.assertEqual(out["valid_precision_resamples"] + out["zero_predicted_stop_resamples"], 200)
        self.assertGreater(out["valid_precision_resamples"], 150)
        self.assertEqual(out, common.two_level_bootstrap(rows, np.arange(6), pred, n_boot=200, seed=7))
        none = common.two_level_bootstrap(rows, np.arange(6), np.zeros(6, dtype=bool), n_boot=50, seed=7)
        self.assertEqual(none["valid_precision_resamples"], 0)
        self.assertEqual(none["zero_predicted_stop_resamples"], 50)
        self.assertIsNone(none["precision_ci95_low"])
        self.assertEqual(none["expected_gain_point"], 0.0)

    def test_state_bootstrap_noise_diagnostics_saturation_and_kinds(self):
        vals = np.array([0.0, 1.0, 2.0, 3.0])
        ci = common.state_bootstrap_ci(vals, 100, 5)
        self.assertEqual(ci["n_boot"], 100)
        self.assertTrue(ci["ci_low"] <= ci["mean"] <= ci["ci_high"])
        self.assertEqual(ci, common.state_bootstrap_ci(vals, 100, 5))
        keys = keys_for_split("train", 8)
        rows = common.validate_rows([
            make_row(k, [12.0 + i * 0.5, 8.0, 10.0, 6.0], [1.0, 1.0, 1.0, 1.0], count=2 + (i % 2))
            for i, k in enumerate(keys)
        ], expected_worlds=4)
        diag = common.noise_diagnostics(rows)
        self.assertEqual(diag["states"], 8)
        self.assertEqual(diag["K"], 4)
        self.assertEqual(diag["split_half_sign_agreement"], 1.0)
        self.assertAlmostEqual(diag["positive_stop_share_delta_gt_2_both_halves"], 1.0)
        self.assertAlmostEqual(diag["arrays_differ_fraction"], 1.0)
        self.assertAlmostEqual(diag["saturation_share_abs_delta_gt_6"], 1.0)
        self.assertTrue(np.isfinite(diag["mde_at_160_test_states"]))
        self.assertTrue(diag["mde_at_160_test_states"] > 0)
        self.assertTrue(np.isfinite(diag["p_mean"]) and 0.0 < diag["p_mean"] < 1.0)
        self.assertEqual(diag, common.noise_diagnostics(rows))
        kinds = common.deployed_kind_counts(rows)
        self.assertEqual(kinds.get("2", 0) + kinds.get("5", 0), 8)

    def test_parentstop_validation_and_tolerance_branches(self):
        zero = parentstop_doc(0, 100, 0)
        common.validate_parentstop(zero)
        pol = common.preflight_policy(zero)
        self.assertEqual(pol["baseline_mode"], "preflight_zero_consistency")
        self.assertEqual(pol["tolerance"], 0.01)
        self.assertAlmostEqual(pol["parentStop0Upper95"], 1.0 - 0.05 ** (1.0 / 100))
        ok, info = common.check_tolerance(240, 2, zero)
        self.assertTrue(ok)
        self.assertAlmostEqual(info["r_rej"], 2 / 242.0)
        ok, info = common.check_tolerance(240, 3, zero)
        self.assertFalse(ok)
        nonzero = parentstop_doc(2, 100, 1)
        common.validate_parentstop(nonzero)
        pol2 = common.preflight_policy(nonzero)
        self.assertEqual(pol2["baseline_mode"], "shared_parity_baseline_change")
        self.assertAlmostEqual(pol2["tolerance"], 0.04)
        small = parentstop_doc(1, 100, 0)
        self.assertAlmostEqual(common.preflight_policy(small)["tolerance"], 0.02)
        big = parentstop_doc(7, 100, 0)
        self.assertAlmostEqual(common.preflight_policy(big)["tolerance"], 0.10)
        bad = dict(zero, parentStopRate=0.5)
        with self.assertRaises(common.ValidationError):
            common.validate_parentstop(bad)
        bad = dict(zero, baseline_mode="shared_parity_baseline_change")
        with self.assertRaises(common.ValidationError):
            common.validate_parentstop(bad)
        bad = dict(zero, type="other")
        with self.assertRaises(common.ValidationError):
            common.validate_parentstop(bad)
        bad = json.loads(json.dumps(zero))
        bad["byType"]["STANDARD_ACTION"]["countGe2Menus"] = 99
        with self.assertRaises(common.ValidationError):
            common.validate_parentstop(bad)


if __name__ == "__main__":
    unittest.main()
