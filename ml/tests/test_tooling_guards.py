"""Cheap guards for audit L903 tooling holes: C:-only treatment copies and --set in both check_player commands."""
import os
import sys
import unittest
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import check_player  # noqa: E402
import treatment_cell  # noqa: E402


class ToolingGuardsTest(unittest.TestCase):
    def test_treatment_bundle_on_c_is_accepted(self):
        self.assertEqual(os.path.normpath("C:/ares/bundles/zero_world"),
                         treatment_cell.resolve_bundle("C:/ares/bundles/zero_world"))

    def test_treatment_bundle_on_d_is_refused(self):
        with self.assertRaises(SystemExit) as caught:
            treatment_cell.resolve_bundle("D:/ares/bundles/zero_world")
        self.assertIn("must be on C:", str(caught.exception))

    def test_check_player_set_reaches_both_behavior_and_compare_flags(self):
        args = SimpleNamespace(value_model="C:/v", horizon=0, samples=1, phase_value_model="",
                               phase_playout=False, must_build=False, phase_search=False,
                               set=["ares.agent.search.seed=7", "ares.agent.search.phaseBias=4:0.5"])
        cmd = check_player.add_search_flags([], args)
        self.assertIn("-Dares.agent.search.seed=7", cmd)
        self.assertIn("-Dares.agent.search.phaseBias=4:0.5", cmd)
        self.assertIn("-Dares.agent.valueModel=C:/v", cmd)

    def test_check_player_rejects_malformed_set(self):
        args = SimpleNamespace(value_model="C:/v", horizon=0, samples=1, phase_value_model="",
                               phase_playout=False, must_build=False, phase_search=False,
                               set=["no-equals-sign"])
        with self.assertRaises(SystemExit):
            check_player.add_search_flags([], args)


if __name__ == "__main__":
    unittest.main()
