"""Policy/GAE objective unit guards (audit L903/L913): wrong behaviour formula and mixed reward/critic units refuse."""
import os
import sys
import unittest
from types import SimpleNamespace

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import gae  # noqa: E402
import train_policy_ce as tpc  # noqa: E402


class PolicyBehaviourGuardTest(unittest.TestCase):
    def args(self, **overrides):
        base = dict(objective="pg-uniform", data="", packed="C:/pack", behaviour=0.2)
        base.update(overrides)
        return SimpleNamespace(**base)

    def test_policy_controlled_type_with_matching_explore_is_allowed(self):
        manifest = {"recipe": {"generator": "C:/missing", "explore": "PICK_PHASE:0.2",
                               "flags": {"ares.agent.search": "oneply",
                                         "ares.agent.search.types": "BUILD_CARD,STANDARD_ACTION"}}}
        tpc.validate_pg_behaviour(self.args(), manifest, ["PICK_PHASE"])

    def test_search_handled_type_is_refused(self):
        manifest = {"recipe": {"generator": "C:/missing", "explore": "BUILD_CARD:0.2",
                               "flags": {"ares.agent.search": "oneply",
                                         "ares.agent.search.types": "BUILD_CARD,STANDARD_ACTION"}}}
        with self.assertRaises(SystemExit) as caught:
            tpc.validate_pg_behaviour(self.args(), manifest, ["BUILD_CARD"])
        self.assertIn("search=oneply", str(caught.exception))

    def test_explore_probability_must_match_behaviour(self):
        manifest = {"recipe": {"generator": "C:/missing", "explore": "PICK_PHASE:0.3",
                               "flags": {"ares.agent.search": "oneply",
                                         "ares.agent.search.types": "BUILD_CARD"}}}
        with self.assertRaises(SystemExit) as caught:
            tpc.validate_pg_behaviour(self.args(behaviour=0.2), manifest, ["PICK_PHASE"])
        self.assertIn("explore probability", str(caught.exception))

    def test_missing_recipe_and_zero_corpus_are_refused(self):
        with self.assertRaises(SystemExit):
            tpc.validate_pg_behaviour(self.args(), None, ["PICK_PHASE"])
        manifest = {"recipe": {"generator": "zero", "zero": True, "explore": "PICK_PHASE:0.2"}}
        with self.assertRaises(SystemExit):
            tpc.validate_pg_behaviour(self.args(), manifest, ["PICK_PHASE"])


class GaeUnitsTest(unittest.TestCase):
    def test_mismatched_or_mixed_targets_are_refused(self):
        self.assertEqual("outcome", gae.validate_targets(["outcome", "outcome"], "outcome"))
        with self.assertRaises(SystemExit):
            gae.validate_targets(["margin", "margin"], "outcome")
        with self.assertRaises(SystemExit):
            gae.validate_targets(["margin", "outcome"], "outcome")

    def test_outcome_value_is_probability_not_raw_margin(self):
        raw = np.array([-2.0, 0.0, 2.0])
        prob = gae.value_for_reward(raw, "outcome")
        self.assertAlmostEqual(0.5, prob[1], places=12)
        self.assertTrue(np.all((prob > 0) & (prob < 1)))
        np.testing.assert_allclose(raw, gae.value_for_reward(raw, "margin"))


if __name__ == "__main__":
    unittest.main()
