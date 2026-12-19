"""Cheap guards for audit L903 tooling holes: C:-only treatment copies and --set in both check_player commands."""
import json
import os
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bundle_accept  # noqa: E402
import check_player  # noqa: E402
import plan_accept  # noqa: E402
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

    def test_bundle_accept_cell_requires_launch_gate(self):
        with mock.patch.dict(os.environ, {}, clear=False) as env:
            env.pop("ARES_PLAN_GATE", None)
            with mock.patch.object(bundle_accept.subprocess, "run") as fake_run:
                with self.assertRaises(SystemExit) as caught:
                    bundle_accept.cell("a", "b", "v", "out", 201, 1, "p", "m",
                                       deployment=["-Dares.agent.search=oneply"])
        self.assertEqual(2, caught.exception.code)
        fake_run.assert_not_called()

    def test_plan_accept_cell_requires_launch_gate(self):
        with mock.patch.dict(os.environ, {}, clear=False) as env:
            env.pop("ARES_PLAN_GATE", None)
            with mock.patch.object(plan_accept.subprocess, "run") as fake_run:
                with self.assertRaises(SystemExit) as caught:
                    plan_accept.cell("a", "v", 0, "b", "v", 0, 201, 1, "out", champion="C:/c")
        self.assertEqual(2, caught.exception.code)
        fake_run.assert_not_called()

    def test_bundle_accept_reads_deployment_flags_from_run_json(self):
        with tempfile.TemporaryDirectory() as root:
            for name, flags in (("cand", {"ares.agent.search.junkMargin": "117", "ares.agent.models": "x"}),
                                ("inc", {"ares.agent.search.junkMargin": "117", "ares.agent.models": "y"})):
                bundle = os.path.join(root, name)
                policy = os.path.join(bundle, "models", "policy")
                os.makedirs(policy)
                os.makedirs(os.path.join(bundle, "models", "phase"))
                os.makedirs(os.path.join(bundle, "models", "mulligan"))
                with open(os.path.join(bundle, "RUN.json"), "w", encoding="utf-8") as handle:
                    json.dump({"flags": flags}, handle)
            cand = os.path.join(root, "cand", "models", "policy")
            inc = os.path.join(root, "inc", "models", "policy")
            self.assertEqual(["-Dares.agent.search.junkMargin=117"],
                             bundle_accept.deployment_flags(cand, inc))
            self.assertEqual(os.path.join(root, "cand", "models", "phase"),
                             bundle_accept.default_critic(cand, "ares.agent.valueModel.phase", "phase"))

    def test_bundle_accept_refuses_mismatched_config_and_missing_critics(self):
        with tempfile.TemporaryDirectory() as root:
            for name, margin in (("a", "117"), ("b", "50")):
                bundle = os.path.join(root, name)
                policy = os.path.join(bundle, "models", "policy")
                os.makedirs(policy)
                with open(os.path.join(bundle, "RUN.json"), "w", encoding="utf-8") as handle:
                    json.dump({"flags": {"ares.agent.search.junkMargin": margin}}, handle)
            a = os.path.join(root, "a", "models", "policy")
            b = os.path.join(root, "b", "models", "policy")
            with self.assertRaises(SystemExit):
                bundle_accept.deployment_flags(a, b)
            with self.assertRaises(SystemExit):
                bundle_accept.default_critic(a, "ares.agent.valueModel.phase", "phase")


if __name__ == "__main__":
    unittest.main()
