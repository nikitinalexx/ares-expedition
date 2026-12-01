"""The league cell must use the bundle's TRIO, and the swap must play both directions.

Why: the bundle axis took `value_1` alone while the champion deploys value_1..3 as one ensemble (worth 10.28 % against
8.63 % for a single member), so a league cell would have compared every candidate against a weaker champion. And a
one-directional matrix carries the seat bias into the Bradley-Terry fit; METHOD 29 says cancel it by playing the pair
both ways, not by estimating it.
"""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import league_run  # noqa: E402


class BundleValueTest(unittest.TestCase):

    def test_a_trio_is_one_comma_separated_spec(self):
        with tempfile.TemporaryDirectory() as root:
            for name in ("policy", "value_1", "value_2", "value_3"):
                os.makedirs(os.path.join(root, name))
            value = league_run.bundle_value(root)
            self.assertEqual(len(value.split(",")), 3)
            self.assertTrue(value.endswith("value_3"))

    def test_a_single_member_is_used_as_is(self):
        with tempfile.TemporaryDirectory() as root:
            for name in ("policy", "value_1"):
                os.makedirs(os.path.join(root, name))
            self.assertEqual(league_run.bundle_value(root), os.path.join(root, "value_1"))

    def test_a_missing_value_falls_back_to_value_1_rather_than_nothing(self):
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "policy"))
            self.assertEqual(league_run.bundle_value(root), os.path.join(root, "value_1"),
                             "a missing trio must still name a path, so the failure is the JVM's clear one")


class SwapSignatureTest(unittest.TestCase):

    def test_run_cell_can_play_both_directions(self):
        import inspect
        signature = inspect.signature(league_run.run_cell)
        self.assertIn("swap", signature.parameters,
                      "the league must be able to cancel the seat effect by construction (METHOD 29)")


if __name__ == "__main__":
    unittest.main()
