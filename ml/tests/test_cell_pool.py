"""A pooled cell must count both seats, and must refuse counts that do not add up (04/12).

The bug it exists for: the second plan-world sample averaged the two cells' scores but summed only the FORWARD wins, so it
printed 26.1 % [25.2, 27.0] over 10 000 games whose win+loss+draw count was 5 102 - and a real +1.2 would have been closed as
a null. The pool now refuses that input instead of printing it.
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bundle_accept  # noqa: E402


def cell(games, a_wins, b_wins, draws):
    score = (a_wins + 0.5 * draws) / games
    return {"games": games, "aWins": a_wins, "bWins": b_wins, "draws": draws, "aScore": score,
            "aScoreCi95Low": score, "aScoreCi95High": score, "failedGames": 0}


class PoolTest(unittest.TestCase):

    def test_one_pair_matches_the_swap(self):
        forward = cell(2500, 1267, 1208, 25)
        backward = cell(2500, 1214, 1266, 20)
        reading = bundle_accept.swapped(forward, backward)
        pool = bundle_accept.pooled([(forward, backward)])
        self.assertAlmostEqual(pool["score"], reading["score"], places=9)
        self.assertAlmostEqual(pool["as_a"], reading["as_a"], places=9)
        self.assertAlmostEqual(pool["as_b"], reading["as_b"], places=9)
        self.assertEqual(pool["games"], 5000)

    def test_two_pairs_use_all_games_and_both_seats(self):
        pairs = [(cell(2500, 1267, 1208, 25), cell(2500, 1214, 1266, 20)),
                 (cell(2500, 1303, 1183, 14), cell(2500, 1237, 1241, 22))]
        pool = bundle_accept.pooled(pairs)
        self.assertEqual(pool["games"], 10000)
        self.assertEqual(pool["wins"] + pool["losses"] + pool["draws"], 10000)
        self.assertAlmostEqual(pool["score"], 0.51175, places=5)

    def test_a_forward_only_count_is_refused(self):
        forward = cell(2500, 1267, 1208, 25)
        backward = cell(2500, 1214, 1266, 20)
        broken = dict(forward)
        broken["bWins"] = 0          # the 04/12 bug: the reverse seat's wins never reach the pool
        with self.assertRaises(SystemExit):
            bundle_accept.pooled([(broken, backward)])

    def test_failed_games_are_refused(self):
        forward = cell(2500, 1267, 1208, 25)
        forward["failedGames"] = 3
        with self.assertRaises(SystemExit):
            bundle_accept.pooled([(forward, cell(2500, 1214, 1266, 20))])


if __name__ == "__main__":
    unittest.main()
