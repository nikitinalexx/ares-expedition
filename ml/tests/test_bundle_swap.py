"""The A/B swap must cancel the seat effect without borrowing a bias, and the interval must include both cells.

Why: on 01/12 the first CE fine-tune read "49.7 % raw, mirror -3.1 -> corrected 52.8 % [50.6, 55.0] ACCEPT". The mirror
was 500 games (standard error 2.2 points) and subtracting its point estimate hid that uncertainty: propagating it gives
[47.9, 57.7] - no evidence. The swap makes the verdict independent of how well the seat bias is known, because both
directions are measured and averaged.
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bundle_accept  # noqa: E402


def cell(score, low, high, games=2500):
    return {"aScore": score, "aScoreCi95Low": low, "aScoreCi95High": high, "games": games}


class SwappedTest(unittest.TestCase):

    def test_the_candidate_plays_both_seats(self):
        # as A it scores 55 %; when the incumbent sits in A (backward 48 %) the candidate scores 52 % as B
        reading = bundle_accept.swapped(cell(0.55, 0.53, 0.57), cell(0.48, 0.46, 0.50))
        self.assertAlmostEqual(reading["as_a"], 0.55, places=9)
        self.assertAlmostEqual(reading["as_b"], 0.52, places=9)
        self.assertAlmostEqual(reading["score"], 0.535, places=9)
        self.assertEqual(reading["verdict"], "ACCEPT")

    def test_a_seat_effect_cancels(self):
        # the incumbent's seat is worth +3: as A the candidate loses 2 points, as B it wins 4 - the average is +1
        reading = bundle_accept.swapped(cell(0.48, 0.46, 0.50), cell(0.47, 0.45, 0.49))
        self.assertAlmostEqual(reading["as_a"], 0.48, places=9)
        self.assertAlmostEqual(reading["as_b"], 0.53, places=9)
        self.assertAlmostEqual(reading["score"], 0.505, places=9)
        self.assertIn("REJECT", reading["verdict"], "1 point on 5 000 games is inside the interval")

    def test_the_interval_combines_both_cells(self):
        reading = bundle_accept.swapped(cell(0.60, 0.58, 0.62), cell(0.40, 0.38, 0.42))
        self.assertAlmostEqual(reading["se"], 0.0072, places=3,
                               msg="half of the root-sum-square of the two cells' errors, not one cell's")
        self.assertEqual(reading["verdict"], "ACCEPT")

    def test_exactly_fifty_is_not_evidence(self):
        # as A 52 %, and the incumbent scores 52 % as A too, so the candidate scores 48 % as B: the average is 50
        reading = bundle_accept.swapped(cell(0.52, 0.51, 0.53), cell(0.52, 0.51, 0.53))
        self.assertAlmostEqual(reading["score"], 0.50, places=9)
        self.assertLess(reading["ci"][0], 0.5)
        self.assertIn("REJECT", reading["verdict"])


if __name__ == "__main__":
    unittest.main()
