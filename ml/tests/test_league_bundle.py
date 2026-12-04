"""The league cell must use the bundle's TRIO, and the swap must play both directions.

Why: the bundle axis took `value_1` alone while the champion deploys value_1..3 as one ensemble (worth 10.28 % against
8.63 % for a single member), so a league cell would have compared every candidate against a weaker champion. And a
one-directional matrix carries the seat bias into the Bradley-Terry fit; METHOD 29 says cancel it by playing the pair
both ways, not by estimating it.
"""
import json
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


class PerSeatCriticsTest(unittest.TestCase):
    """A bundle that changes its PHASE critic must be measurable: each seat gets its own (04/12).

    Before this, `shared_critics` refused any pair whose phase critics differed, so the one brick every champion has kept
    unchanged could not be tested at all.
    """

    def _bundle(self, root, name, weights):
        models = os.path.join(root, name, "models")
        for brick in ("policy", "value_1", "value_2", "value_3", "phase", "mulligan"):
            os.makedirs(os.path.join(models, brick), exist_ok=True)
        with open(os.path.join(models, "phase", "weights.bin"), "wb") as handle:
            handle.write(weights)
        with open(os.path.join(models, "mulligan", "weights.bin"), "wb") as handle:
            handle.write(b"same-mulligan")
        with open(os.path.join(models, "value_1", "model.json"), "w", encoding="utf-8") as handle:
            handle.write("{}")
        with open(os.path.join(models, "policy", "model.json"), "w", encoding="utf-8") as handle:
            handle.write("{}")
        with open(os.path.join(root, name, "RUN.json"), "w", encoding="utf-8") as handle:
            json.dump({"built_from": {"value": [os.path.join(models, "value_1")],
                                      "phase": os.path.join(models, "phase"),
                                      "mulligan": os.path.join(models, "mulligan")}}, handle)
        return os.path.join(root, name)

    def test_two_different_phase_critics_give_four_paths(self):
        with tempfile.TemporaryDirectory() as root:
            first = self._bundle(root, "candidate", b"phase-candidate")
            second = self._bundle(root, "champion", b"phase-champion")
            league_run.BUNDLE_MEMBERS["candidate"] = first
            league_run.BUNDLE_MEMBERS["champion"] = second
            try:
                phase_a, phase_b, mulligan_a, mulligan_b = league_run.shared_critics("bundle", "candidate", "champion")
            finally:
                league_run.BUNDLE_MEMBERS.pop("candidate", None)
                league_run.BUNDLE_MEMBERS.pop("champion", None)
            self.assertIn("candidate", phase_a)
            self.assertIn("champion", phase_b)
            self.assertEqual(os.path.dirname(mulligan_a), os.path.join(first, "models"))
            self.assertEqual(os.path.dirname(mulligan_b), os.path.join(second, "models"))

    def test_an_unfingerprintable_critic_is_refused(self):
        with tempfile.TemporaryDirectory() as root:
            first = self._bundle(root, "candidate", b"phase-candidate")
            second = self._bundle(root, "champion", b"phase-champion")
            os.remove(os.path.join(second, "models", "phase", "weights.bin"))
            league_run.BUNDLE_MEMBERS["candidate"] = first
            league_run.BUNDLE_MEMBERS["champion"] = second
            try:
                with self.assertRaises(SystemExit):
                    league_run.shared_critics("bundle", "candidate", "champion")
            finally:
                league_run.BUNDLE_MEMBERS.pop("candidate", None)
                league_run.BUNDLE_MEMBERS.pop("champion", None)


if __name__ == "__main__":
    unittest.main()
