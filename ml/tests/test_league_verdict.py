"""The night's verdict must use the SAME arithmetic as the acceptance instruments, and the champion layout must be read.

Why: on 01/12 the night loop's first version subtracted a measured seat bias - the same defect that made a 500-game
mirror turn "no evidence" into an "ACCEPT" in bundle_accept (the mirror's own 2.2-point error was hidden). The verdict is
now the A/B swap, imported from bundle_accept, so a fix in one place lands in both. This test fails if the night grows its
own copy again.
"""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ML = os.path.dirname(HERE)
sys.path.insert(0, ML)
import bundle_accept  # noqa: E402
import night_loop  # noqa: E402


def cell(score, low, high, games=2000):
    return {"aScore": score, "aScoreCi95Low": low, "aScoreCi95High": high, "games": games}


class SharedArithmeticTest(unittest.TestCase):

    def test_the_night_uses_the_same_swap_as_the_instruments(self):
        self.assertIs(night_loop.bundle_accept.swapped, bundle_accept.swapped,
                      "a second copy of the verdict arithmetic is how the mirror defect came back once already")

    def test_a_seat_effect_cancels_in_the_nights_reading_too(self):
        # candidate as A 48 %, as B 53 % -> 50.5 %, inside the interval: no evidence
        reading = night_loop.bundle_accept.swapped(cell(0.48, 0.46, 0.50), cell(0.47, 0.45, 0.49))
        self.assertAlmostEqual(reading["score"], 0.505, places=9)
        self.assertIn("REJECT", reading["verdict"])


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
