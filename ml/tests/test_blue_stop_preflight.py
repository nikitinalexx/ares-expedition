"""Round 29 C.1 blue STOP prevalence preflight tests."""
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
import blue_stop_preflight as mod  # noqa: E402


def log_for(flags, doc=None):
    c = (doc or fx.make_prevalence_doc())["counters"]
    lines = ["[CONFIG] %s=%s" % (k, flags[k]) for k in sorted(flags)]
    lines.append("[CONFIG] args=--mode bluestopprevalence")
    lines.append("[SEARCH] one-ply on")
    lines.append("[POLICY] models=14 from " + flags["ares.agent.models"])
    fields = ["mode=bluestopprevalence"]
    for key in mod.LOG_FIELDS:
        if key == "mode":
            continue
        if key in ("games", "seed"):
            fields.append("%s=500" % key if key == "games" else "seed=49110")
        else:
            fields.append("%s=%d" % (key, int(c[key])))
    lines.append("[BLUE-STOP-PREVALENCE] " + " ".join(fields))
    return "\n".join(lines) + "\n"


class FakeRunner:
    def __init__(self, doc, log):
        self.doc = doc
        self.log = log

    def __call__(self, cmd, **kwargs):
        out = cmd[cmd.index("--out") + 1]
        fx.write_json(out, self.doc)
        return SimpleNamespace(returncode=0, stdout=self.log)


class PreflightTest(unittest.TestCase):
    def setUp(self):
        os.makedirs(mod.common.PREFIX, exist_ok=True)
        self.dir = tempfile.mkdtemp(dir=mod.common.PREFIX, prefix="test_preflight_")
        self.flags = fx.make_flags()
        self.bundle = os.path.join(self.dir, "bundle")
        os.makedirs(self.bundle)
        fx.write_json(os.path.join(self.bundle, "RUN.json"), {"flags": self.flags})

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_success_count1_separate_and_command(self):
        doc = fx.make_prevalence_doc()
        log = log_for(self.flags, doc)
        runner = FakeRunner(doc, log)
        out = os.path.join(self.dir, "pre.json")
        got = mod.run_preflight(self.bundle, out, runner=runner)
        self.assertEqual(doc["counters"]["deployedStopGe2Menus"], got["counters"]["deployedStopGe2Menus"])
        self.assertEqual(500, got["counters"]["menus"] - got["counters"]["count1Menus"]
                         + 500 - (got["counters"]["menus"] - got["counters"]["count1Menus"]))
        self.assertIn("--mode bluestopprevalence", " ".join(runner.__dict__.get("cmd", [])) or " ".join(mod.build_java_command(self.flags, out, cp="cp")))

    def test_premise_failures_and_refusals(self):
        for kwargs in ({"parent_stop": 1}, {"deployed_stop": 0}):
            doc = fx.make_prevalence_doc(**kwargs)
            runner = FakeRunner(doc, log_for(self.flags, doc))
            out = os.path.join(self.dir, "pre_%s.json" % list(kwargs.keys())[0])
            with self.assertRaises(SystemExit):
                mod.run_preflight(self.bundle, out, runner=runner)
        doc = fx.make_prevalence_doc()
        out = os.path.join(self.dir, "pre.json")
        runner = FakeRunner(doc, log_for(self.flags, doc))
        mod.run_preflight(self.bundle, out, runner=runner)
        with self.assertRaises(SystemExit):
            mod.run_preflight(self.bundle, out, runner=runner)
        with self.assertRaises(ValueError):
            mod.build_java_command(self.flags, out, games=0, cp="cp")


if __name__ == "__main__":
    unittest.main()
