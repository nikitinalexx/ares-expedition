"""Per-type critic pre-screen (COPLAN round 14 / Review 45): locks, gates, training semantics and loud refusals."""
import inspect
import os
import sys
import tempfile
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import type_probe  # noqa: E402


def synthetic_names():
    names = ["other:%d" % i for i in range(1282)]
    for k, i in enumerate(range(729, 997)):
        names[i] = "cards:in_my_hand_card%03d" % k
    return names


class TypeProbeTest(unittest.TestCase):

    def test_columns_are_the_masked_1014_slice_with_268_hand_columns(self):
        names = synthetic_names()
        hand, kept = type_probe.resolve_columns(names)
        self.assertEqual(len(hand), 268)
        self.assertEqual(int(hand[0]), 729)
        self.assertEqual(int(hand[-1]), 996)
        self.assertEqual(len(kept), 1014)
        self.assertFalse(set(int(i) for i in hand) & set(int(i) for i in kept))
        self.assertTrue(all(not names[int(i)].startswith("cards:in_my_hand_") for i in kept))
        with self.assertRaises(SystemExit):
            type_probe.resolve_columns(names[:-1])
        bad = list(names)
        bad[729] = "not_hand"
        with self.assertRaises(SystemExit):
            type_probe.resolve_columns(bad)

    def test_exact_parameter_counts(self):
        self.assertEqual(type_probe.mlp_params(1014, 512, 256), 651265)
        self.assertEqual(type_probe.mlp_params(1014, 1024, 256), 1302017)

    def test_matched_subset_is_train_only_exact_size_unique_and_deterministic(self):
        validation = np.ones(300, dtype=bool)
        validation[np.arange(100, 220)] = False
        all_train = np.arange(100, 220)
        rows = type_probe.matched_subset_rows(all_train, validation, 40, seed=34078)
        self.assertEqual(len(rows), 40)
        self.assertEqual(len(np.unique(rows)), 40)
        self.assertTrue(np.all(np.diff(rows) > 0))
        self.assertTrue(np.all(rows >= 100) and np.all(rows < 220))
        self.assertFalse(np.any(validation[rows]))
        again = type_probe.matched_subset_rows(all_train, validation, 40, seed=34078)
        self.assertTrue(np.array_equal(rows, again))
        other = type_probe.matched_subset_rows(all_train, validation, 40, seed=34079)
        self.assertFalse(np.array_equal(rows, other))
        with self.assertRaises(SystemExit):
            type_probe.matched_subset_rows(all_train, validation, 0, seed=1)
        with self.assertRaises(SystemExit):
            type_probe.matched_subset_rows(all_train, validation, 500, seed=1)
        # rows outside the train split (validation=True) must be refused
        with self.assertRaises(SystemExit):
            type_probe.matched_subset_rows(np.arange(0, 10), validation, 10, seed=1)

    def test_label_permutation_changes_train_only_and_is_deterministic(self):
        y = np.arange(20, dtype=np.float32)
        m_train = np.array([0, 2, 4, 6, 8, 10], dtype=np.int64)
        m_val = np.array([1, 3, 5, 7], dtype=np.int64)
        y_perm, perm = type_probe.permute_train_labels(y, m_train, m_val, seed=34778)
        self.assertFalse(np.array_equal(y_perm[m_train], y[m_train]))
        self.assertTrue(np.array_equal(y_perm[m_val], y[m_val]))
        self.assertTrue(np.array_equal(np.sort(y_perm[m_train]), np.sort(y[m_train])))
        y_perm2, perm2 = type_probe.permute_train_labels(y, m_train, m_val, seed=34778)
        self.assertTrue(np.array_equal(y_perm, y_perm2))
        self.assertTrue(np.array_equal(perm, perm2))

    def test_yperm_gate_is_relative_to_g_and_s(self):
        # A model fitted to shuffled labels can still read AUC 0.55-0.56 (it is a random smooth function of x) while
        # its R2 is ~0.001 and it is far below G and S; that is a VALID null run (not leakage).
        metric = {"val_r2": 0.0023, "val_auc": 0.5636}
        rel_g = {"r2_gain": -0.48, "auc_gain": -0.32}
        s_vs = {"r2_gain": 0.50, "auc_gain": 0.32, "r2_ci_low": 0.49, "auc_ci_low": 0.31}
        self.assertTrue(type_probe.yperm_valid_gate(metric, rel_g, s_vs))
        # absolute R2 too high (possible leakage) is invalid
        self.assertFalse(type_probe.yperm_valid_gate(dict(metric, val_r2=0.02), rel_g, s_vs))
        # near G (leakage would look like G) is invalid
        self.assertFalse(type_probe.yperm_valid_gate(metric, {"r2_gain": 0.0, "auc_gain": -0.32}, s_vs))
        self.assertFalse(type_probe.yperm_valid_gate(metric, {"r2_gain": -0.48, "auc_gain": 0.0}, s_vs))
        # S must be clearly better than S_yperm with both clustered CI lows > 0
        self.assertFalse(type_probe.yperm_valid_gate(metric, rel_g, dict(s_vs, r2_gain=0.005)))
        self.assertFalse(type_probe.yperm_valid_gate(metric, rel_g, dict(s_vs, auc_ci_low=-0.001)))

    def test_absolute_cluster_ci_resamples_games(self):
        rng = np.random.RandomState(0)
        val_games = np.repeat(np.arange(40, dtype=np.uint64), 5)
        y = rng.choice([-1.0, 1.0], size=200).astype(np.float32)
        pred = y + 0.1 * rng.randn(200).astype(np.float32)
        ci = type_probe.absolute_cluster_ci(val_games, y, pred, n_boot=40, seed=7)
        self.assertEqual(ci["n_boot"], 40)
        self.assertGreater(ci["auc_ci_low"], 0.5)
        self.assertGreaterEqual(ci["auc_ci_high"], ci["auc_ci_low"])
        self.assertEqual(ci["ci_level"], type_probe.YPERM_CI_LEVEL)

    def test_check_split_overlap_and_locked_counts_and_keys_refuse(self):
        game = np.array([1, 1, 2, 2], dtype=np.uint64)
        type_probe.check_split_overlap(game, np.array([0, 1]), np.array([2, 3]))
        with self.assertRaises(SystemExit):
            type_probe.check_split_overlap(game, np.array([0, 2]), np.array([1, 3]))
        with self.assertRaises(SystemExit):
            type_probe.validate_locked_counts(1, 1, 1, 1, games_limit=0)
        type_probe.validate_locked_counts(1, 1, 1, 1, games_limit=10)  # smoke skips full-count locks
        with self.assertRaises(SystemExit):
            type_probe.require_type_keys({"obs": 1}, "T")
        type_probe.require_type_keys({k: 1 for k in ("obs", "keep", "game", "seat", "round", "step", "margin")}, "T")

    def test_scale_vector_is_train_only_and_rejects_non_finite(self):
        masked = np.ones((12, 4), dtype=np.float16)
        masked[10:, :] = 1000.0  # validation rows must not affect the train-only max99 vector
        masked[:, 3] = 0.0     # all-zero column maps to 1.0
        train_idx = np.arange(10, dtype=np.int64)
        std = type_probe.scale_vector(masked, train_idx, seed=34001)
        self.assertTrue(np.isfinite(std).all())
        self.assertTrue(np.all(std > 0))
        self.assertTrue(np.all(std[:3] < 10.0), "val rows leaked into max99 scaling")
        self.assertEqual(float(std[3]), 1.0)
        std2 = type_probe.scale_vector(masked, train_idx, seed=34001)
        self.assertTrue(np.array_equal(std, std2))
        bad = masked.copy()
        bad[0, 0] = np.nan
        with self.assertRaises(SystemExit):
            type_probe.scale_vector(bad, train_idx, seed=34001)

    def test_output_overwrite_refusal(self):
        folder = tempfile.mkdtemp()
        path = os.path.join(folder, "out.json")
        type_probe.ensure_output_available(path, overwrite=False)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("{}")
        with self.assertRaises(SystemExit):
            type_probe.ensure_output_available(path, overwrite=False)
        type_probe.ensure_output_available(path, overwrite=True)

    def test_training_is_final_epoch_deterministic_and_max_steps_exact(self):
        # Structural guarantee: train_arm has no validation input, so no validation-based epoch selection is possible.
        self.assertNotIn("val", " ".join(inspect.signature(type_probe.train_arm).parameters))
        rng = np.random.RandomState(0)
        masked = rng.randn(8, 1014).astype(np.float16)
        y = rng.randn(8).astype(np.float32)
        train_idx = np.arange(6, dtype=np.int64)
        model1, state1, npar, steps1, _ = type_probe.train_arm(
            masked, y, train_idx, (512, 256), 34001, "cpu", batch=3, epochs=1)
        self.assertEqual(npar, 651265)
        self.assertEqual(steps1, 2)
        model1b, state1b, _, _, _ = type_probe.train_arm(
            masked, y, train_idx, (512, 256), 34001, "cpu", batch=3, epochs=1)
        for key in state1:
            self.assertTrue(np.array_equal(state1[key].numpy(), state1b[key].numpy()),
                            "same seed/order must reproduce the same final-epoch state")
        model2, state2, _, steps2, _ = type_probe.train_arm(
            masked, y, train_idx, (512, 256), 34001, "cpu", batch=3, epochs=2)
        self.assertEqual(steps2, 4)
        self.assertFalse(np.array_equal(state1["w1.weight"].numpy(), state2["w1.weight"].numpy()),
                         "final-epoch weights must differ after a further epoch")
        # max_steps counts exact optimizer steps (3 spans two epochs of 2 steps)
        _, state3, _, steps3, _ = type_probe.train_arm(
            masked, y, train_idx, (512, 256), 34001, "cpu", batch=3, epochs=1, max_steps=3)
        self.assertEqual(steps3, 3)
        self.assertTrue(np.isfinite(state3["w1.weight"].numpy()).all())

    def test_warm_start_preserves_generalist_state_and_uses_epoch_one_order(self):
        rng = np.random.RandomState(1)
        masked = rng.randn(8, 1014).astype(np.float16)
        y = rng.randn(8).astype(np.float32)
        g_train = np.arange(6, dtype=np.int64)
        m_train = np.array([2, 4, 5], dtype=np.int64)
        _, g_state, _, _, _ = type_probe.train_arm(
            masked, y, g_train, (512, 256), 34001, "cpu", batch=3, epochs=1)
        g_copy = {k: v.clone() for k, v in g_state.items()}
        _, ft_state, _, steps_ft, _ = type_probe.train_arm(
            masked, y, m_train, (512, 256), 34001, "cpu", batch=3, epochs=1, init_state=g_copy)
        self.assertEqual(steps_ft, 1)
        for key in g_state:
            self.assertTrue(np.array_equal(g_state[key].numpy(), g_copy[key].numpy()),
                            "warm start must not mutate the saved G final-epoch state")
        self.assertTrue(np.isfinite(ft_state["w1.weight"].numpy()).all())
        # S and S_ft share the exact deterministic epoch-1 order
        first = type_probe.initial_epoch_permutation(m_train, 34001)
        expected = np.random.RandomState(34001).permutation(m_train)
        self.assertTrue(np.array_equal(first, expected))


if __name__ == "__main__":
    unittest.main()
