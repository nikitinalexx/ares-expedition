"""Round 21 shared STOP/ACT label contract tests (Review 52 §E)."""
import json
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import stop_label_common as common  # noqa: E402


def make_row(key, stop_worlds, act_worlds, seat=0, turn=5, stop_index=1, deployed_index=0):
    count = 2
    menu_ids = [10, 65535]
    feats = [[0.0] * 269 for _ in range(count)]
    return {
        "positionKey": int(key), "turn": int(turn), "seat": int(seat), "count": count,
        "menuIds": menu_ids, "menuFeatures": feats,
        "deployedChosenIndex": deployed_index, "deployedChosenId": menu_ids[deployed_index],
        "stopIndex": stop_index, "stopWorlds": list(stop_worlds), "actWorlds": list(act_worlds),
        "worldSeeds": list(range(7, 7 + len(stop_worlds))), "observation": [0.0] * 1282,
        "type": "BUILD_CARD",
    }


def keys_for_split(split, n, start=1):
    out = []
    k = start
    while len(out) < n:
        if common.split_name(k) == split:
            out.append(k)
        k += 1
    return out


class StopLabelCommonTest(unittest.TestCase):

    def test_validation_accepts_valid_and_rejects_bad_contract(self):
        row = make_row(3910001, [2.0, 2.0], [1.0, 1.0])
        rows = common.validate_rows([row], expected_worlds=2)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["stopIndex"], 1)
        self.assertAlmostEqual(float(common.deltas(rows)[0]), 1.0)

        def bad(mutator):
            r = make_row(3910002, [2.0, 2.0], [1.0, 1.0])
            mutator(r)
            with self.assertRaises(common.ValidationError):
                common.validate_rows([r], expected_worlds=2)

        bad(lambda r: r["observation"].__setitem__(0, float("nan")))
        bad(lambda r: r.__setitem__("observation", [0.0] * 1281))
        bad(lambda r: r.__setitem__("count", 1))
        bad(lambda r: r.__setitem__("menuIds", [10, 11]))
        bad(lambda r: r.__setitem__("menuIds", [65535, 65535]))
        bad(lambda r: r.__setitem__("stopIndex", 0))
        bad(lambda r: r["menuFeatures"].__setitem__(0, [0.0] * 268))
        bad(lambda r: r.__setitem__("stopWorlds", [1.0]))
        bad(lambda r: r["stopWorlds"].__setitem__(0, float("inf")))
        bad(lambda r: r.__setitem__("seat", 2))
        bad(lambda r: r.__setitem__("turn", -1))
        bad(lambda r: r.__setitem__("type", "PICK_PHASE"))
        bad(lambda r: r.__setitem__("deployedChosenId", 65535))
        bad(lambda r: r.__setitem__("deployedChosenIndex", 2))
        bad(lambda r: r.__setitem__("positionKey", 0))
        # duplicate positionKey
        r1 = make_row(3910003, [2.0, 2.0], [1.0, 1.0])
        r2 = make_row(3910003, [2.0, 2.0], [1.0, 1.0])
        with self.assertRaises(common.ValidationError):
            common.validate_rows([r1, r2], expected_worlds=2)
        # K mismatch
        with self.assertRaises(common.ValidationError):
            common.validate_rows([make_row(3910004, [2.0, 2.0], [1.0, 1.0])], expected_worlds=8)
        # empty/non-list
        with self.assertRaises(common.ValidationError):
            common.validate_rows([], expected_worlds=2)

    def test_deltas_world_diffs_quality_and_threshold_lock(self):
        rows = common.validate_rows([
            make_row(1, [3.0, 2.0, 1.0, 2.0], [1.0, 1.0, 1.0, 1.0]),
            make_row(2, [0.0, 1.0, 0.0, 1.0], [1.0, 1.0, 1.0, 1.0]),
        ], expected_worlds=4)
        d = common.deltas(rows)
        self.assertAlmostEqual(d[0], 1.0)
        self.assertAlmostEqual(d[1], -0.5)
        q = common.quality_stop(rows)
        self.assertEqual(q.tolist(), [False, False])  # strict delta > 1.0
        self.assertEqual(common.quality_stop(rows, 1.0).tolist(), [False, False])
        with self.assertRaises(ValueError):
            common.quality_stop(rows, 0.5)
        with self.assertRaises(ValueError):
            common.check_threshold(float("nan"))
        wd = common.per_world_diffs(rows)
        self.assertEqual(wd.shape, (2, 4))
        self.assertTrue(np.allclose(wd[0], [2.0, 1.0, 0.0, 1.0]))
        self.assertTrue(np.allclose(common.world_sd_diff(rows), np.std(wd, axis=1, ddof=0)))

    def test_split_by_recorded_key_manifest_and_disjointness(self):
        keys = keys_for_split("train", 2) + keys_for_split("val", 2) + keys_for_split("test", 2)
        self.assertEqual([common.split_name(k) for k in keys], ["train"] * 2 + ["val"] * 2 + ["test"] * 2)
        rows = common.validate_rows([make_row(k, [2.0, 2.0], [1.0, 1.0]) for k in keys], expected_worlds=2)
        splits = common.split_indices(rows)
        self.assertEqual(len(splits["train"]), 2)
        self.assertEqual(len(splits["val"]), 2)
        self.assertEqual(len(splits["test"]), 2)
        self.assertEqual(set(splits["train"]) & set(splits["val"]), set())
        m1 = common.split_manifest(rows)
        m2 = common.split_manifest(rows)
        self.assertEqual(m1, m2)
        self.assertEqual(m1["counts"], {"train": 2, "val": 2, "test": 2})
        self.assertEqual(len(m1["sha256"]), 64)
        # changing a key changes the digest
        rows2 = list(rows)
        rows2[0] = dict(rows[0], positionKey=keys[0] + 999999)
        self.assertNotEqual(common.split_manifest(rows2)["sha256"], m1["sha256"])
        common.check_manifest_equal(m1, m2)
        with self.assertRaises(common.ValidationError):
            common.check_manifest_equal(m1, dict(m2, sha256="0" * 64))

    def test_two_level_bootstrap_known_values_and_zero_stop_handling(self):
        keys = keys_for_split("test", 6)
        # Every state has constant paired diff 2.0 when predicted STOP -> precision 2, gain mean 0.5*n/6.
        rows = common.validate_rows([make_row(k, [3.0, 3.0], [1.0, 1.0]) for k in keys], expected_worlds=2)
        pred = np.array([True, True, True, False, False, False])
        out = common.two_level_bootstrap(rows, np.arange(6), pred, n_boot=200, seed=7)
        self.assertAlmostEqual(out["precision_point"], 2.0)
        self.assertAlmostEqual(out["precision_ci95_low"], 2.0)
        self.assertAlmostEqual(out["expected_gain_point"], 1.0)
        self.assertGreater(out["expected_gain_ci95_low"], 0.0)
        self.assertLessEqual(out["expected_gain_ci95_low"], out["expected_gain_point"])
        self.assertEqual(out["n_predicted_stop"], 3)
        self.assertEqual(out["valid_precision_resamples"] + out["zero_predicted_stop_resamples"], 200)
        self.assertGreater(out["valid_precision_resamples"], 150)
        out2 = common.two_level_bootstrap(rows, np.arange(6), pred, n_boot=200, seed=7)
        self.assertEqual(out, out2)
        # no predicted stop: all precision resamples zero; expected gain 0
        none = common.two_level_bootstrap(rows, np.arange(6), np.zeros(6, dtype=bool), n_boot=50, seed=7)
        self.assertEqual(none["valid_precision_resamples"], 0)
        self.assertEqual(none["zero_predicted_stop_resamples"], 50)
        self.assertIsNone(none["precision_ci95_low"])
        self.assertEqual(none["expected_gain_point"], 0.0)

    def test_state_bootstrap_and_noise_diagnostics(self):
        vals = np.array([0.0, 1.0, 2.0, 3.0])
        ci = common.state_bootstrap_ci(vals, 100, 5)
        self.assertEqual(ci["n_boot"], 100)
        self.assertTrue(ci["ci_low"] <= ci["mean"] <= ci["ci_high"])
        self.assertEqual(ci, common.state_bootstrap_ci(vals, 100, 5))
        # rows with positive delta; split-half agreement/positive share/MDE deterministic
        keys = keys_for_split("train", 8)
        rows = common.validate_rows([
            make_row(k, [8.0 + i * 0.5, 4.0, 6.0, 2.0], [1.0, 1.0, 1.0, 1.0])
            for i, k in enumerate(keys)
        ], expected_worlds=4)
        diag = common.noise_diagnostics(rows)
        self.assertEqual(diag["states"], 8)
        self.assertEqual(diag["K"], 4)
        self.assertEqual(diag["split_half_sign_agreement"], 1.0)
        self.assertAlmostEqual(diag["positive_stop_share_delta_gt_2_both_halves"], 1.0)
        self.assertAlmostEqual(diag["arrays_differ_fraction"], 1.0)
        self.assertTrue(np.isfinite(diag["mde_at_160_test_states"]))
        self.assertTrue(diag["mde_at_160_test_states"] > 0)
        self.assertEqual(diag, common.noise_diagnostics(rows))


if __name__ == "__main__":
    unittest.main()
