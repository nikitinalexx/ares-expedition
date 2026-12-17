"""Round 29 blue paired outcome collector launcher tests."""
import copy
import json
import os
import shutil
import sys
import tempfile
import unittest
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import blue_stop_fixtures as fx  # noqa: E402
import blue_stop_outcome_collect as mod  # noqa: E402


def log_for(flags, doc):
    c = doc["counters"]
    lines = ["[CONFIG] %s=%s" % (k, flags[k]) for k in sorted(flags)]
    lines.append("[CONFIG] args=--mode bluestopoutcome")
    lines.append("[SEARCH] one-ply on")
    lines.append("[POLICY] models=14 from " + flags["ares.agent.models"])
    fields = ["mode=bluestopoutcome"]
    for key in mod.LOG_FIELDS:
        if key == "mode":
            continue
        if key in ("positions", "worlds", "seed0", "minTurn", "maxTurn", "threads"):
            fields.append("%s=%d" % (key, int(doc[key])))
        else:
            fields.append("%s=%d" % (key, int(c[key])))
    lines.append("[BLUESTOP-OUTCOME] " + " ".join(fields))
    return "\n".join(lines) + "\n"


class FakeRunner:
    def __init__(self, doc, log):
        self.doc = doc
        self.log = log
        self.cmd = None

    def __call__(self, cmd, **kwargs):
        self.cmd = cmd
        out = cmd[cmd.index("--out") + 1]
        fx.write_json(out, self.doc)
        return SimpleNamespace(returncode=0, stdout=self.log)


class OutcomeCollectTest(unittest.TestCase):
    def setUp(self):
        os.makedirs(mod.common.PREFIX, exist_ok=True)
        self.dir = tempfile.mkdtemp(dir=mod.common.PREFIX, prefix="test_outcome_collect_")
        self.flags = fx.make_flags()
        self.bundle = os.path.join(self.dir, "bundle")
        os.makedirs(self.bundle)
        fx.write_json(os.path.join(self.bundle, "RUN.json"), {"flags": self.flags})

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_success_and_refusals(self):
        doc = fx.make_outcome_doc(positions=4, worlds=2, seed0=4910000, n_stop=2)
        runner = FakeRunner(doc, log_for(self.flags, doc))
        out = os.path.join(self.dir, "outcome.json")
        got = mod.run_collect(self.bundle, out, positions=4, worlds=2, seed0=4910000, min_turn=1,
                              max_turn=20, threads=14, runner=runner)
        self.assertEqual(4, len(got["rows"]))
        self.assertIn("--mode bluestopoutcome", " ".join(runner.cmd))
        with self.assertRaises(SystemExit):
            mod.run_collect(self.bundle, out, positions=4, worlds=2, seed0=4910000, runner=runner)
        bad = copy.deepcopy(doc)
        bad["counters"]["policyStopMenus"] = 1
        runner2 = FakeRunner(bad, log_for(self.flags, bad))
        out2 = os.path.join(self.dir, "bad.json")
        with self.assertRaises(SystemExit):
            mod.run_collect(self.bundle, out2, positions=4, worlds=2, seed0=4910000, runner=runner2)
        with self.assertRaises(ValueError):
            mod.build_java_command(self.flags, out2, positions=0, cp="cp")


if __name__ == "__main__":
    unittest.main()
