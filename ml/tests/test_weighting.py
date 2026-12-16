"""Row-distribution weighting (COPLAN round 11 / Review 42): training-only denominators, mean 1, equal group mass."""
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import train_value as tv  # noqa: E402
import weight_probe  # noqa: E402


class WeightingTest(unittest.TestCase):

    def setUp(self):
        # 6 rows: game 1 seat 0 rounds 0,0,0; game 1 seat 3 round 0; game 2 seat 0 rounds 1,1 -> one validation row excluded
        self.game = np.array([1, 1, 1, 1, 2, 2], dtype=np.uint64)
        self.seat = np.array([0, 0, 0, 3, 0, 0], dtype=np.int16)
        self.round = np.array([0, 0, 0, 0, 1, 1], dtype=np.int32)
        self.mask = np.array([True, True, True, True, True, False], dtype=bool)

    def test_game_weights_equalise_games_and_normalise_on_train_only(self):
        w, stats = tv.row_weights_for(self.game, self.seat, self.round, self.mask, "game")
        train = w[:5]
        self.assertAlmostEqual(float(train.mean()), 1.0, places=5)
        self.assertAlmostEqual(float(train[self.game[:5] == 1].sum()), 2.5, places=4)
        self.assertAlmostEqual(float(train[self.game[:5] == 2].sum()), 2.5, places=4)
        self.assertEqual(stats["mode"], "game")

    def test_round_weights_separate_game_round_cells(self):
        w, stats = tv.row_weights_for(self.game, self.seat, self.round, self.mask, "round")
        train = w[:5]
        self.assertAlmostEqual(float(train.mean()), 1.0, places=5)
        # train cells: (1,0) count4, (2,1) count1 -> equal total mass 2.5 each
        self.assertAlmostEqual(float(train[:4].sum()), 2.5, places=4)
        self.assertAlmostEqual(float(train[4:5].sum()), 2.5, places=4)
        self.assertEqual(stats["groups"], 2)

    def test_round_seat_weights_split_seats_inside_a_round(self):
        w, stats = tv.row_weights_for(self.game, self.seat, self.round, self.mask, "round_seat")
        train = w[:5]
        self.assertAlmostEqual(float(train.mean()), 1.0, places=5)
        # train cells: (1,0,0) count3, (1,3,0) count1, (2,0,1) count1 -> three equal cells of total 5/3
        self.assertAlmostEqual(float(train[:3].sum()), 5.0 / 3.0, places=4)
        self.assertAlmostEqual(float(train[3]), 5.0 / 3.0, places=4)
        self.assertEqual(stats["groups"], 3)
        # the validation row (index 5) is not part of the normalisation; its weight is untouched (1.0)
        self.assertAlmostEqual(float(w[5]), 1.0, places=5)

    def test_unknown_mode_is_refused(self):
        with self.assertRaises(SystemExit):
            tv.row_weights_for(self.game, self.seat, self.round, self.mask, "bogus")

    def test_permuted_control_preserves_train_weights_multiset_and_differs(self):
        w, _ = tv.row_weights_for(self.game, self.seat, self.round, self.mask, "round")
        perm = None
        for seed in range(20):
            try:
                perm = weight_probe.make_permuted_weights(w, np.flatnonzero(self.mask), seed=seed)
                break
            except SystemExit:
                continue
        self.assertIsNotNone(perm, "no seed produced a differing permutation")
        self.assertFalse(np.array_equal(perm[self.mask], w[self.mask]))
        self.assertAlmostEqual(float(perm[self.mask].mean()), 1.0, places=5)
        self.assertTrue(np.allclose(np.sort(perm[self.mask]), np.sort(w[self.mask])))


if __name__ == "__main__":
    unittest.main()
