"""Draw-aware, tie-aware rank AUC shared by train_value and value_rows (audit L903/L911)."""
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import rank_metrics  # noqa: E402
import train_value  # noqa: E402
import value_rows  # noqa: E402


class DrawAwareAucTest(unittest.TestCase):
    def test_binary_auc_and_ties(self):
        self.assertAlmostEqual(1.0, rank_metrics.auc([3, 2, 1, 0], [1, 1, 0, 0]), places=12)
        self.assertAlmostEqual(0.0, rank_metrics.auc([0, 1, 2, 3], [1, 1, 0, 0]), places=12)
        # one positive tied with one negative and above the other: 0.5 + 1 over two pairs = 0.75
        self.assertAlmostEqual(0.75, rank_metrics.auc([1, 1, 0], [1, 0, 0]), places=12)

    def test_draws_are_ordinal_not_negatives(self):
        # perfect ordering win > draw > loss is 1.0, where the old positive=label>0.5 counted the draw as a loss
        self.assertAlmostEqual(1.0, rank_metrics.auc([3, 2, 1], [1, 0.5, 0]), places=12)
        self.assertAlmostEqual(0.0, rank_metrics.auc([1, 2, 3], [1, 0.5, 0]), places=12)
        lucky_draw = rank_metrics.auc([3, 2, 1], [1, 0, 0.5])
        self.assertLess(lucky_draw, 1.0)
        self.assertGreater(lucky_draw, 0.5)

    def test_train_value_and_value_rows_use_the_same_metric(self):
        scores = np.array([0.4, 0.4, 0.1, 0.9, 0.5])
        labels = np.array([1.0, 0.5, 0.0, 1.0, 0.5])
        want = rank_metrics.auc(scores, labels)
        self.assertAlmostEqual(want, train_value.auc(scores, labels), places=12)
        self.assertAlmostEqual(want, value_rows.auc_of(scores, labels), places=12)


if __name__ == "__main__":
    unittest.main()
