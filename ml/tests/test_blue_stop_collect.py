"""Round 29 blue STOP label launcher/contract tests."""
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
import blue_stop_collect as mod  # noqa: E402


def log_for(flags, doc):
    c = doc["counters"]
    lines = ["[CONFIG] %s=%s" % (k, flags[k]) for k in sorted(flags)]
    lines.append("[CONFIG] args=--mode bluestop")
    lines.append("[SEARCH] one-ply on")
    lines.append("[POLICY] models=14 from " + flags["ares.agent.models"])
    fields = ["mode=bluestop", "games=200", "seed=49100"]
    for key in mod.LOG_FIELDS:
        if key in ("mode", "games", "seed"):
            continue
        fields.append("%s=%d" % (key, int(c[key])))
    lines.append("[BLUESTOP-LABEL] " + " ".join(fields))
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


class CollectTest(unittest.TestCase):
    def setUp(self):
        os.makedirs(mod.common.PREFIX, exist_ok=True)
        self.dir = tempfile.mkdtemp(dir=mod.common.PREFIX, prefix="test_collect_")
        self.flags = fx.make_flags()
        self.bundle = os.path.join(self.dir, "bundle")
        os.makedirs(self.bundle)
        fx.write_json(os.path.join(self.bundle, "RUN.json"), {"flags": self.flags})

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_success_and_command(self):
        doc = fx.make_label_doc(count1=4)
        log = log_for(self.flags, doc)
        runner = FakeRunner(doc, log)
        out = os.path.join(self.dir, "labels.json")
        got = mod.run_collect(self.bundle, out, runner=runner)
        self.assertEqual(len(doc["rows"]), len(got["rows"]))
        self.assertIn("--mode bluestop", " ".join(runner.cmd))
        meta = json.load(open(out + ".log.meta.json", encoding="utf-8"))
        self.assertEqual(len(doc["rows"]), meta["rows"])
        with self.assertRaises(SystemExit):
            mod.run_collect(self.bundle, out, runner=runner)

    def test_invalid_labels_refused(self):
        doc = fx.make_label_doc()
        doc["rows"][0]["matchedStopScore"] = 9.0
        runner = FakeRunner(doc, log_for(self.flags, fx.make_label_doc()))
        # log reflects original counters; doc invalid should fail before log validation
        out = os.path.join(self.dir, "bad.json")
        with self.assertRaises(SystemExit):
            mod.run_collect(self.bundle, out, runner=runner)
        good = fx.make_label_doc()
        with self.assertRaises(SystemExit):
            mod.cross_check(mod.validate_log(log_for(self.flags, good), self.flags), good, 201, 49100)
        with self.assertRaises(ValueError):
            mod.build_java_command(self.flags, out, games=0, cp="cp")


if __name__ == "__main__":
    unittest.main()
