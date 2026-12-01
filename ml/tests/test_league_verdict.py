"""The league verdict's arithmetic: the pair's own mirror, subtracted, and the LOWER bound decides.

Why: on 30/11 a borrowed seat bias flipped three verdicts, so acceptance now measures the bias for the exact pair being
compared and reads the corrected lower bound. This test pins the arithmetic (bias, corrected score, corrected interval,
accept/reject at the boundary) and the champion layout, so a change in the night loop cannot quietly loosen the ruler.
"""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import night_loop  # noqa: E402


def cell(score, low, high, games=2000):
    return {"aScore": score, "aScoreCi95Low": low, "aScoreCi95High": high, "games": games}


class CorrectedVerdictTest(unittest.TestCase):

    def test_the_bias_is_the_mirrors_distance_from_one_half(self):
        reading = night_loop.corrected_verdict(cell(0.53, 0.51, 0.55, 500), cell(0.56, 0.54, 0.58))
        self.assertAlmostEqual(reading["bias"], 0.03, places=9)
        self.assertAlmostEqual(reading["corrected"], 0.53, places=9)

    def test_the_lower_bound_decides_not_the_point_estimate(self):
        # 53.5 % raw looks like a win, but the seat is worth +3 and the interval is +-2: the corrected lower bound is 48.5
        reading = night_loop.corrected_verdict(cell(0.53, 0.51, 0.55, 500), cell(0.535, 0.515, 0.555))
        self.assertAlmostEqual(reading["correctedCi"][0], 0.485, places=9)
        self.assertIn("REJECT", reading["verdict"])

    def test_a_clear_corrected_gain_is_accepted(self):
        reading = night_loop.corrected_verdict(cell(0.52, 0.50, 0.54, 500), cell(0.57, 0.55, 0.59))
        self.assertAlmostEqual(reading["correctedCi"][0], 0.53, places=9)
        self.assertEqual(reading["verdict"], "ACCEPT")

    def test_exactly_fifty_is_not_evidence(self):
        reading = night_loop.corrected_verdict(cell(0.53, 0.51, 0.55, 500), cell(0.55, 0.53, 0.57))
        self.assertAlmostEqual(reading["correctedCi"][0], 0.50, places=9)
        self.assertIn("REJECT", reading["verdict"], "a lower bound AT 50 % is not above it")


class ChampionPartsTest(unittest.TestCase):

    def test_the_deployed_layout_is_read(self):
        with tempfile.TemporaryDirectory() as root:
            for name in ("policy", "value_1", "value_2", "value_3", "phase", "mulligan"):
                os.makedirs(os.path.join(root, name))
            policy, values, phase, mulligan = night_loop.champion_parts(root)
            self.assertEqual(policy, os.path.join(root, "policy"))
            self.assertEqual(len(values.split(",")), 3, "the trio is one comma-separated spec")
            self.assertTrue(values.endswith("value_3"))
            self.assertEqual(phase, os.path.join(root, "phase"))
            self.assertEqual(mulligan, os.path.join(root, "mulligan"))

    def test_a_missing_trio_is_empty_not_a_guess(self):
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "policy"))
            _, values, _, _ = night_loop.champion_parts(root)
            self.assertEqual(values, "", "no value_1..3 means no critic, and the verdict must skip instead of guess")


if __name__ == "__main__":
    unittest.main()
