"""The probe must SEE a real column and must NOT see a noise column - otherwise it is a ruler that always says yes."""
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import column_probe  # noqa: E402


class ColumnProbeTest(unittest.TestCase):
    def _data(self, informative):
        rng = np.random.default_rng(7)
        games, base_rows, add_rows, labels = [], [], [], []
        for game in range(30):
            for _ in range(80):
                base = rng.normal(size=4)
                hidden = rng.normal()
                scores = base @ np.array([1.2, -0.8, 0.5, 0.3]) + 2.5 * hidden
                if informative:
                    scores = scores + 2.0 * hidden
                    add = np.array([hidden])
                else:
                    add = rng.normal(size=1)
                labels.append(1.0 if scores > 0 else 0.0)
                games.append(game)
                base_rows.append(base)
                add_rows.append(add)
        return np.array(base_rows), np.array(add_rows), np.array(labels), np.array(games)

    def test_an_informative_column_is_seen(self):
        base, add, labels, games = self._data(informative=True)
        result = column_probe.evaluate(base, add, labels, games, bootstrap=60)
        self.assertGreater(result["delta_auc"], 0.02, result)
        self.assertTrue(column_probe.adds_evidence(result), result)

    def test_a_noise_column_is_not(self):
        base, add, labels, games = self._data(informative=False)
        result = column_probe.evaluate(base, add, labels, games, bootstrap=60)
        # A bootstrap interval can sit a hair above 0 by chance on small samples; the pre-registered rule needs +0.005.
        self.assertFalse(column_probe.adds_evidence(result), result)


if __name__ == "__main__":
    unittest.main()
