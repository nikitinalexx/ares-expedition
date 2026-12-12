"""A treatment passed to a swapped cell must reach BOTH directions (05/12).

`run_cell(..., swap=True, extra=["ares.agent.search.phaseBias=4:0.5"])` used to play the forward direction with the
treatment and the reverse direction without it - the swapped average then compared a treated side against an untreated one,
which is the one-directional cell the swap exists to prevent. Nothing failed; the number simply meant something else.
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import league_run  # noqa: E402


class ExtraTravelsWithSwapTest(unittest.TestCase):

    def test_both_directions_carry_the_treatment(self):
        commands = []

        class Result:
            returncode = 0
            stdout = "  RESULT CompareResult[games=10]\n"
            stderr = ""

        original = (league_run.member_models, league_run.shared_critics, league_run.gate_member,
                    league_run.classpath, league_run.subprocess.run, league_run.GATE["off"])
        original_members = dict(league_run.BUNDLE_MEMBERS)
        # run_cell reads the CANDIDATE's RUN.json for the deployment flags (since 11/12, L674), so a member that is only a
        # mock path is not a bundle - the test must give it a real directory with a RUN.json, as every cell does.
        import tempfile
        import json as _json
        roots = {}
        for name in ("a", "b"):
            root = tempfile.mkdtemp()
            os.makedirs(os.path.join(root, "models"), exist_ok=True)
            with open(os.path.join(root, "RUN.json"), "w", encoding="utf-8") as handle:
                _json.dump({"flags": {}}, handle)
            roots[name] = os.path.join(root, "models")
        league_run.BUNDLE_MEMBERS.update(roots)
        import types
        fake_cell_log = types.ModuleType("cell_log")
        fake_cell_log.check = lambda *a, **k: ([], [])
        previous_cell_log = sys.modules.get("cell_log")
        sys.modules["cell_log"] = fake_cell_log
        league_run.member_models = lambda axis, name: ("/m/" + name, "/v/" + name)
        league_run.shared_critics = lambda axis, a, b: ("/p", "/p", "/m", "/m")
        league_run.gate_member = lambda *a, **k: "[GATE] ok"
        league_run.classpath = lambda: "cp"
        league_run.GATE["off"] = True

        def fake_run(command, **kwargs):
            # A cell that RAN and wrote nothing is refused (L553): the fake must produce the result file the runner reads.
            commands.append(command)
            path = command[command.index("--out") + 1]
            with open(path, "w", encoding="utf-8") as handle:
                _json.dump({"games": 10, "aWins": 5, "bWins": 5, "draws": 0, "aScore": 0.5}, handle)
            return Result()

        league_run.subprocess.run = fake_run
        try:
            import tempfile
            with tempfile.TemporaryDirectory() as out:
                league_run.run_cell("bundle", "a", "b", out, 10, 2, swap=True, force=True,
                                    extra=["ares.agent.planCode2=14"])
        finally:
            (league_run.member_models, league_run.shared_critics, league_run.gate_member, league_run.classpath,
             league_run.subprocess.run, league_run.GATE["off"]) = original
            league_run.BUNDLE_MEMBERS.clear()
            league_run.BUNDLE_MEMBERS.update(original_members)
            if previous_cell_log is None:
                sys.modules.pop("cell_log", None)
            else:
                sys.modules["cell_log"] = previous_cell_log
        self.assertEqual(len(commands), 2, "a swapped cell is two launches")
        for command in commands:
            self.assertIn("-Dares.agent.planCode2=14", command,
                          "the treatment must reach every direction, or the swap averages a treated cell with an untreated one")


if __name__ == "__main__":
    unittest.main()
