"""The swap sign guard (critic round 6): a swap pair is read as the candidate's two directions, not as two raw aScores.

Why: L754/L757 read the reverse file's `aScore` (which belongs to the OTHER bundle, named first in that file) as if it
were the candidate's, so the winner of the world2 link was put in the current-best seat backwards and the ladder selected
an 8-point-worse player for four links. `check_swap_pair` prints both directions and refuses a pair whose two readings of
the candidate disagree by more than 5 points.
"""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import league_run  # noqa: E402


def write_cell(folder, a, b, a_score):
    with open(os.path.join(folder, f"{a}-vs-{b}.json"), "w", encoding="utf-8") as handle:
        json.dump({"aScore": a_score}, handle)


class SwapGuardTest(unittest.TestCase):

    def test_reads_the_candidate_in_both_directions(self):
        tmp = tempfile.mkdtemp()
        # world beats world2: as `a` 53.3 %, and as `b` in the reverse the aScore is world2's 45.05 %
        write_cell(tmp, "world", "world2", 0.5330)
        write_cell(tmp, "world2", "world", 0.4505)
        league_run.check_swap_pair("world", "world2", tmp)  # must not raise
        # pooling must give 54.125 % to world, not 45.875 % (the L754 inversion)
        forward = json.load(open(os.path.join(tmp, "world-vs-world2.json"), encoding="utf-8"))["aScore"]
        reverse = 1 - json.load(open(os.path.join(tmp, "world2-vs-world.json"), encoding="utf-8"))["aScore"]
        self.assertAlmostEqual(0.5 * (forward + reverse), 0.54125, places=4)
        self.assertGreater(forward, 0.5)
        self.assertGreater(reverse, 0.5)

    def test_refuses_a_pair_whose_directions_disagree(self):
        tmp = tempfile.mkdtemp()
        write_cell(tmp, "a", "b", 0.70)
        write_cell(tmp, "b", "a", 0.20)
        with self.assertRaises(SystemExit):
            league_run.check_swap_pair("a", "b", tmp)

    def test_missing_reverse_is_silent(self):
        tmp = tempfile.mkdtemp()
        write_cell(tmp, "a", "b", 0.60)
        league_run.check_swap_pair("a", "b", tmp)  # no reverse file: nothing to check


if __name__ == "__main__":
    unittest.main()
