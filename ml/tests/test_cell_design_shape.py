"""A cell whose two value ensembles have different member counts must DECLARE it (11/12, L656).

Why: twenty cells compared a TWO-member candidate with a THREE-member base, and every conclusion inherited the shape - the "8 points
behind", the "ceiling = (base + fresh)/2" and the "history" story. The mean of N members is a different estimator for every N, so the
comparison measures the shape as well as the bricks unless both sides have the same count.
"""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "ml"))

import cell_design  # noqa: E402


def bundle(root, name, members):
    directory = os.path.join(root, name)
    os.makedirs(os.path.join(directory, "models"), exist_ok=True)
    with open(os.path.join(directory, "RUN.json"), "w", encoding="utf-8") as handle:
        json.dump({"flags": {"ares.agent.valueModel": ",".join(members)}}, handle)


def design(candidate, opponent, differs=False):
    payload = {"question": "does the candidate play as well as the opponent?",
              "kind": "mirror", "candidate": candidate, "opponent": opponent,
              "opponent_behaviour": "none", "rule": "equal or better"}
    if differs:
        payload["member_count_differs"] = True
    return payload


class ShapeGuardTest(unittest.TestCase):

    def setUp(self):
        self.root = tempfile.mkdtemp()
        bundle(self.root, "three", ["v1", "v2", "v3"])
        bundle(self.root, "two", ["v1", "v2"])
        self.root_three = os.path.join(self.root, "three", "models")
        self.root_two = os.path.join(self.root, "two", "models")

    def check(self, first, second, differs=False):
        members = {"cand": first, "opp": second}
        return cell_design.validate(design("cand", "opp", differs), "cand", "opp", [], bundles=members)

    def test_different_counts_are_refused(self):
        failures = self.check(self.root_two, self.root_three)
        self.assertTrue(any("DIFFERENT member counts" in failure for failure in failures), failures)

    def test_declared_shape_difference_passes(self):
        failures = self.check(self.root_two, self.root_three, differs=True)
        self.assertFalse(any("member counts" in failure for failure in failures), failures)

    def test_equal_counts_pass(self):
        failures = self.check(self.root_three, self.root_three)
        self.assertFalse(any("member counts" in failure for failure in failures), failures)


if __name__ == "__main__":
    unittest.main()
