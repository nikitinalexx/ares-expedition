"""Round 29 corrected standard replay launcher tests."""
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
import stop_outcome_replay_corrected as mod  # noqa: E402


def log_for(flags, positions=240, threads=14, rows=240):
    lines = []
    for key in sorted(flags):
        lines.append("[CONFIG] %s=%s" % (key, flags[key]))
    lines.append("[CONFIG] args=--mode relabelvgap")
    lines.append("[SEARCH] one-ply on")
    lines.append("[POLICY] models=14 from " + flags["ares.agent.models"])
    lines.append("[RELABEL-VGAP] type=STANDARD_ACTION positions=%d threads=%d rows=%d noCaptureRetries=7 "
                 "rejectedDeployedStopPositions=0 rejectedDeployedStopEvents=0 missingAfterChoiceErrors=0 "
                 "invalidChoiceErrors=0 policyArgmaxMismatch=0 invalidRows=0 unscoredActMenus=0"
                 % (positions, threads, rows))
    return "\n".join(lines) + "\n"


class FakeRunner:
    def __init__(self, doc, log):
        self.doc = doc
        self.log = log
        self.cmds = []

    def __call__(self, cmd, **kwargs):
        self.cmds.append(cmd)
        out = cmd[cmd.index("--out") + 1]
        with open(out, "w", encoding="utf-8") as handle:
            json.dump(self.doc, handle)
        return SimpleNamespace(returncode=0, stdout=self.log)


class ReplayCorrectedTest(unittest.TestCase):
    def setUp(self):
        os.makedirs(mod.PREFIX, exist_ok=True)
        self.dir = tempfile.mkdtemp(dir=mod.PREFIX, prefix="test_replay_")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def bundle(self, flags):
        b = os.path.join(self.dir, "bundle")
        os.makedirs(b, exist_ok=True)
        with open(os.path.join(b, "RUN.json"), "w", encoding="utf-8") as handle:
            json.dump({"flags": flags}, handle)
        return b

    def test_build_command_exact_and_prefix_refusals(self):
        flags = fx.make_flags()
        cmd = mod.build_java_command(flags, mod.PREFIX + "test_replay_cmd.json", cp="cp")
        joined = " ".join(cmd)
        self.assertIn("--mode relabelvgap", joined)
        self.assertIn("--type STANDARD_ACTION --forceId 0 --rate 1.0", joined)
        self.assertIn("--require any", joined)
        with self.assertRaises(SystemExit):
            mod.check_output_paths("C:/tmp/bad.json")
        with self.assertRaises(SystemExit):
            mod.check_output_paths("C:/ares/tmp/coplan29/../coplan24/x.json")

    def test_run_replay_success_and_existing_refusal(self):
        flags = fx.make_flags()
        bundle = self.bundle(flags)
        out = os.path.join(self.dir, "replay.json")
        doc = fx.make_replay_doc(positions=240)
        runner = FakeRunner(doc, log_for(flags))
        got = mod.run_replay(bundle, out, runner=runner)
        self.assertEqual(240, len(got["rows"]))
        self.assertTrue(os.path.exists(out + ".log"))
        meta = json.load(open(out + ".log.meta.json", encoding="utf-8"))
        self.assertEqual(0, meta["returncode"])
        self.assertEqual(240, meta["rows"])
        with self.assertRaises(SystemExit):
            mod.run_replay(bundle, out, runner=runner)

    def test_bad_log_fields_refused(self):
        flags = fx.make_flags()
        with self.assertRaises(SystemExit):
            mod.validate_log(log_for(flags).replace("type=STANDARD_ACTION", "type=BUILD_CARD"), flags)
        with self.assertRaises(SystemExit):
            mod.validate_log(log_for(flags) + "[RELABEL-VGAP] type=STANDARD_ACTION positions=240 threads=14 "
                             "rows=240 noCaptureRetries=7 rejectedDeployedStopPositions=0 "
                             "rejectedDeployedStopEvents=0 missingAfterChoiceErrors=0 invalidChoiceErrors=0 "
                             "policyArgmaxMismatch=0 invalidRows=0 unscoredActMenus=0\n", flags)


if __name__ == "__main__":
    unittest.main()
