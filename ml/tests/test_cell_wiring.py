"""The gate must be CALLED by the cell runner, and a cell must fail when its log does not show the ensemble (critic 02/12).

The adversarial review of the 02/12 evidence (docs/CRITIQUES.md) found that the nine gate tests all called
`league_run.gate_member` or the helpers DIRECTLY: deleting the two lines that call the gate from `run_cell` would have left
every test green. And `cell_log` was wired into `bundle_vs_network` only, while the ledger claimed `league_run` too. Both are
wiring facts, so they are tested as wiring: with the gate mocked to fail, the JVM must never be launched.
"""
import json
import os
import subprocess
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import league_run  # noqa: E402


class CellWiringTest(unittest.TestCase):
    def setUp(self):
        self.members = dict(league_run.BUNDLE_MEMBERS)
        self.gate = dict(league_run.GATE)
        self.run = mock.patch.object(subprocess, "run")

    def tearDown(self):
        league_run.BUNDLE_MEMBERS.clear()
        league_run.BUNDLE_MEMBERS.update(self.members)
        league_run.GATE.update(self.gate)

    def test_a_failing_gate_never_launches_the_jvm(self):
        league_run.BUNDLE_MEMBERS["cand"] = "C:/nowhere/models"
        league_run.BUNDLE_MEMBERS["opp"] = "C:/nowhere/models"
        with mock.patch.object(league_run, "member_models", return_value=("C:/nowhere/policy", "a")), \
             mock.patch.object(league_run, "gate_member", side_effect=SystemExit("[GATE] cand is NOT comparable")), \
             mock.patch.object(subprocess, "run") as fake_run:
            with self.assertRaises(SystemExit):
                league_run.run_cell("bundle", "cand", "opp", "C:/ares/tmp/nowhere", 10, 1, force=True)
        fake_run.assert_not_called()

    def test_a_log_without_the_ensemble_report_fails_the_cell(self):
        import tempfile
        leagues = tempfile.mkdtemp(prefix="wiring_")
        league_run.BUNDLE_MEMBERS["cand"] = "C:/nowhere/models"
        league_run.BUNDLE_MEMBERS["opp"] = "C:/nowhere/models"
        # the cell's result file exists (the run "produced" a number) but its log names no trio: the NET COUNT must refuse it
        with open(os.path.join(leagues, "cand-vs-opp.json"), "w", encoding="utf-8") as handle:
            json.dump({"games": 10, "aWins": 5, "bWins": 5, "draws": 0, "aScore": 0.5}, handle)
        fake = subprocess.CompletedProcess(args=["java"], returncode=0, stdout="no search output here", stderr="")

        def write_and_return(*_args, **_kwargs):
            with open(os.path.join(leagues, "cand-vs-opp.json"), "w", encoding="utf-8") as handle:
                json.dump({"games": 10, "aWins": 5, "bWins": 5, "draws": 0, "aScore": 0.5}, handle)
            return fake
        with mock.patch.object(league_run, "member_models",
                               side_effect=lambda axis, name: ("C:/nowhere/policy", "a,b,c")), \
             mock.patch.object(league_run, "gate_member", return_value="[GATE] ok"), \
             mock.patch.object(league_run, "shared_critics", return_value=("p", "p", "m", "m")), \
             mock.patch.object(league_run, "classpath", return_value="cp"), \
             mock.patch.object(subprocess, "run", side_effect=write_and_return):
            with self.assertRaises(SystemExit) as caught:
                league_run.run_cell("bundle", "cand", "opp", leagues, 10, 1, force=True)
        self.assertIn("net(s)", str(caught.exception))

    def test_a_heavy_cell_requires_the_launch_gate_even_when_called_directly(self):
        league_run.BUNDLE_MEMBERS["cand"] = "C:/nowhere/models"
        league_run.BUNDLE_MEMBERS["opp"] = "C:/nowhere/models"
        with mock.patch.dict(os.environ, {}, clear=False) as env:
            env.pop("ARES_PLAN_GATE", None)
            with mock.patch.object(subprocess, "run") as fake_run:
                with self.assertRaises(SystemExit):
                    league_run.run_cell("bundle", "cand", "opp", "C:/ares/tmp/nowhere", 201, 1,
                                        force=True)
        fake_run.assert_not_called()

    def test_the_gate_is_asked_about_both_seats(self):
        asked = []

        def record(axis, name, strict=True, champion_models="", port_of=""):
            asked.append((name, strict))
            return "[GATE] ok"

        import tempfile
        leagues = tempfile.mkdtemp(prefix="wiring2_")
        league_run.BUNDLE_MEMBERS["cand"] = "C:/nowhere/models"
        league_run.BUNDLE_MEMBERS["opp"] = "C:/nowhere/models"
        with open(os.path.join(leagues, "cand-vs-opp.json"), "w", encoding="utf-8") as handle:
            json.dump({"games": 10, "aWins": 5, "bWins": 5, "draws": 0, "aScore": 0.5}, handle)
        fake = subprocess.CompletedProcess(args=["java"], returncode=0, stdout="(3 net(s)", stderr="")

        def write_and_return2(*_args, **_kwargs):
            with open(os.path.join(leagues, "cand-vs-opp.json"), "w", encoding="utf-8") as handle:
                json.dump({"games": 10, "aWins": 5, "bWins": 5, "draws": 0, "aScore": 0.5}, handle)
            return fake
        with mock.patch.object(league_run, "member_models",
                               side_effect=lambda axis, name: ("C:/nowhere/policy", "a,b,c")), \
             mock.patch.object(league_run, "gate_member", side_effect=record), \
             mock.patch.object(league_run, "shared_critics", return_value=("p", "p", "m", "m")), \
             mock.patch.object(league_run, "classpath", return_value="cp"), \
             mock.patch.object(subprocess, "run", side_effect=write_and_return2):
            league_run.run_cell("bundle", "cand", "opp", leagues, 10, 1, force=True)
        self.assertEqual(asked, [("cand", True), ("opp", False)])


if __name__ == "__main__":
    unittest.main()
