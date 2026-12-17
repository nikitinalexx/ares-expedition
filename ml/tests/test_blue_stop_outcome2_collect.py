"""Round 30 blue_stop_outcome2_collect tests (mocked subprocess, coplan30/tests only)."""
import json
import os
import shutil
import sys
import unittest
from types import SimpleNamespace
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import blue_stop_outcome2_collect as mod  # noqa: E402
import blue_stop_outcome2_common as common  # noqa: E402
import blue_stop_outcome2_fixtures as fx  # noqa: E402


def flags():
    return {
        "ares.agent.search": "oneply", "ares.agent.search.symmetric": "true",
        "ares.agent.search.pairs": "true", "ares.agent.search.phasePlayout": "true",
        "ares.agent.search.playout": "MULLIGAN", "ares.agent.search.junkGate": "MULLIGAN",
        "ares.agent.search.junkMargin": "117", "ares.agent.search.determinize": "true",
        "ares.agent.search.determinizeSamples": "1",
        "ares.agent.search.types": "BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,"
                                   "DISCARD_CARDS,SELL_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,"
                                   "PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,MULLIGAN",
        "ares.agent.models": "C:/ares/bundles/zero_world/models/policy",
        "ares.agent.valueModel": "C:/ares/bundles/zero_world/models/value_1,"
                                 "C:/ares/bundles/zero_world/models/value_2,"
                                 "C:/ares/bundles/zero_world/models/value_3",
        "ares.agent.valueModel.phase": "C:/ares/bundles/zero_world/models/phase",
        "ares.agent.valueModel.mulligan": "C:/ares/bundles/zero_world/models/mulligan",
        "ares.obs.layout": "2026-12a", "ares.agent.sell": "false",
    }


def make_log(fl, doc):
    lines = ["[CONFIG] %s=%s" % (k, fl[k]) for k in sorted(fl)]
    lines.append("[CONFIG] args=--mode bluestopoutcome2 --out x")
    lines.append("[SEARCH] one-ply on")
    lines.append("[POLICY] models=14 from " + fl["ares.agent.models"])
    fields = ["mode=bluestopoutcome2"]
    for key in mod.LOG_FIELDS:
        if key == "mode":
            continue
        if key in ("positions", "stopPositions", "actPositions", "worlds", "seed0", "minTurn", "maxTurn",
                   "threads"):
            fields.append("%s=%d" % (key, int(doc[key])))
        else:
            fields.append("%s=%d" % (key, int(doc["counters"][key])))
    lines.append("[BLUESTOP-OUTCOME2] " + " ".join(fields))
    return "\n".join(lines) + "\n"


class FakeRunner:
    def __init__(self, doc, log):
        self.doc = doc
        self.log = log
        self.cmd = None

    def __call__(self, cmd, **kwargs):
        self.cmd = cmd
        out = cmd[cmd.index("--out") + 1]
        with open(out, "w", encoding="utf-8") as handle:
            json.dump(self.doc, handle)
        return SimpleNamespace(returncode=0, stdout=self.log)


class Collect2Test(unittest.TestCase):
    def setUp(self):
        self.base = "C:/ares/tmp/coplan30/tests/blue_stop_outcome2_collect"
        if os.path.exists(self.base):
            shutil.rmtree(self.base)
        os.makedirs(self.base, exist_ok=True)
        self.flags = flags()
        self.bundle = os.path.join(self.base, "bundle")
        os.makedirs(self.bundle)
        with open(os.path.join(self.bundle, "RUN.json"), "w", encoding="utf-8") as handle:
            json.dump({"flags": self.flags}, handle)
        self.out_a = os.path.join(self.base, "smoke_a.json")
        self.out_b = os.path.join(self.base, "smoke_b.json")
        self.patch = mock.patch.multiple(mod, SMOKE_OUT_A=self.out_a, SMOKE_OUT_B=self.out_b)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        shutil.rmtree(self.base, ignore_errors=True)
        parent = os.path.dirname(self.base)
        if os.path.isdir(parent) and not os.listdir(parent):
            os.rmdir(parent)

    def test_smoke_success_meta_and_refusal(self):
        doc = fx.make_smoke()
        log = make_log(self.flags, doc)
        runner = FakeRunner(doc, log)
        got = mod.run_collect(self.bundle, self.out_a, common.SMOKE_CONFIG, smoke=True, runner=runner, cp="cp")
        self.assertEqual(12, len(got["rows"]))
        self.assertIn("--mode bluestopoutcome2", " ".join(runner.cmd))
        with open(self.out_a + ".log.meta.json", encoding="utf-8") as handle:
            meta = json.load(handle)
        for key in ("command", "bundle", "stopPositions", "actPositions", "positions", "worlds", "seed0",
                    "minTurn", "maxTurn", "threads", "returncode", "elapsed", "rows", "counters",
                    "file_sha256", "log_sha256", "meta_sha256", "classpath_sha256", "commit", "source_diff"):
            self.assertIn(key, meta)
        self.assertEqual(12, meta["rows"])
        with self.assertRaises(SystemExit):
            mod.run_collect(self.bundle, self.out_a, common.SMOKE_CONFIG, smoke=True, runner=runner, cp="cp")
        # smoke path enforcement
        other = os.path.join(self.base, "not_smoke.json")
        with self.assertRaises(SystemExit):
            mod.run_collect(self.bundle, other, common.SMOKE_CONFIG, smoke=True, runner=runner, cp="cp")
        # locked validator refuses smoke doc
        with self.assertRaises(common.ValidationError):
            common.validate_outcome2(doc, config=common.LOCKED_CONFIG)

    def test_bad_log_and_invalid_doc_refused(self):
        doc = fx.make_smoke()
        log = make_log(self.flags, doc)
        bad_log = log.replace("mode=bluestopoutcome2", "mode=wrong", 1)
        runner = FakeRunner(doc, bad_log)
        with self.assertRaises(SystemExit):
            mod.run_collect(self.bundle, self.out_b, common.SMOKE_CONFIG, smoke=True, runner=runner, cp="cp")
        bad_doc = json.loads(json.dumps(doc))
        bad_doc["rows"][0]["rawStopScore"] = 3.0
        runner2 = FakeRunner(bad_doc, make_log(self.flags, doc))
        out_c = os.path.join(self.base, "smoke_c.json")
        with mock.patch.multiple(mod, SMOKE_OUT_A=self.out_a, SMOKE_OUT_B=out_c):
            with self.assertRaises(SystemExit):
                mod.run_collect(self.bundle, out_c, common.SMOKE_CONFIG, smoke=True, runner=runner2, cp="cp")
        with self.assertRaises(ValueError):
            mod.build_java_command({"bad": "1"}, common.SMOKE_CONFIG, self.out_a, cp="cp")


if __name__ == "__main__":
    unittest.main()
