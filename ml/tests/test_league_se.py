"""The league's standard errors must be the errors of the CELLS, not of the ridge (found 02/12).

Before this test, `league.py` built its information matrix from `weight` with POSITIVE off-diagonals, so the matrix was
invertible for the wrong reason and every member reported +/-3171 - "we know nothing" - on cells of 2 500 games that
resolve +-2.5. The numbers it printed for ratings were fine; the interval around them was noise. A fit that cannot say how
sure it is cannot close a direction (METHOD 27), so this is pinned.
"""
import json
import os
import sys
import tempfile
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import league  # noqa: E402


def cell(directory, a, b, a_wins, b_wins, draws=0):
    games = a_wins + b_wins + draws
    score = (a_wins + 0.5 * draws) / games
    payload = {"a": "AGENT", "b": "AGENT_V2", "games": games, "failedGames": 0,
               "aWins": a_wins, "bWins": b_wins, "draws": draws, "aScore": score,
               "aScoreCi95Low": max(0.0, score - 0.02), "aScoreCi95High": min(1.0, score + 0.02),
               "aAvgWinPoints": 85.0, "bAvgWinPoints": 84.0}
    with open(os.path.join(directory, f"{a}-vs-{b}.json"), "w", encoding="utf-8") as handle:
        json.dump(payload, handle)


class LeagueStandardErrorTest(unittest.TestCase):
    def test_standard_errors_are_the_cells_own(self):
        directory = tempfile.mkdtemp()
        # a chain of three: strong beats middle, middle beats weak, both by the same margin
        cell(directory, "strong", "middle", 1350, 1150)
        cell(directory, "middle", "strong", 1150, 1350)
        cell(directory, "middle", "weak", 1350, 1150)
        cell(directory, "weak", "middle", 1150, 1350)
        members, theta, se = league.fit(league.read_cells(directory))
        order = dict(zip(members, theta))
        self.assertGreater(order["strong"], order["middle"])
        self.assertGreater(order["middle"], order["weak"])
        scale = 400.0 / np.log(10)
        # 2 500 games per pair resolves a few points, not thousands
        for member, error in zip(members, se):
            self.assertLess(error * scale, 15.0, f"{member}: SE {error * scale:.1f} points is not the cells' own")
            self.assertGreater(error * scale, 0.5, f"{member}: SE {error * scale:.2f} is suspiciously tight")

    def test_a_gap_has_its_own_error_not_a_members_error(self):
        # 02/12: the members read +-2.3/+3.7 but the two-generation GAP read +-7.0. Quoting a member's SE as the gap's
        # precision is the mistake this test pins.
        directory = tempfile.mkdtemp()
        cell(directory, "strong", "middle", 1350, 1150)
        cell(directory, "middle", "strong", 1150, 1350)
        cell(directory, "middle", "weak", 1350, 1150)
        cell(directory, "weak", "middle", 1150, 1350)
        members, theta, cov = league.fit_full(league.read_cells(directory))
        i, j = members.index("strong"), members.index("weak")
        gap = theta[i] - theta[j]
        gap_error = (cov[i, i] + cov[j, j] - 2 * cov[i, j]) ** 0.5
        member_error = max(cov[i, i], cov[j, j]) ** 0.5
        self.assertGreater(gap, 0)
        self.assertGreater(gap_error, member_error * 1.2)

    def test_the_ratings_reproduce_the_observed_gap(self):
        directory = tempfile.mkdtemp()
        cell(directory, "A", "B", 1400, 1100)     # A wins 56 %
        cell(directory, "B", "A", 1100, 1400)
        members, theta, se = league.fit(league.read_cells(directory))
        gap = abs(theta[members.index("A")] - theta[members.index("B")])
        predicted = 1.0 / (1.0 + np.exp(-gap))
        self.assertAlmostEqual(predicted, 0.56, places=2)


if __name__ == "__main__":
    unittest.main()
