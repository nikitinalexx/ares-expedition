"""Round 24 Stage 1 replay launcher tests."""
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
import vstop_outcome_fixtures as fx  # noqa: E402
import vstop_outcome_replay as replay  # noqa: E402

BASE_DIR = "C:/ares/tmp/coplan24"


def fake_flags():
    return {
        "ares.agent.search": "oneply", "ares.agent.search.symmetric": "true", "ares.agent.search.pairs": "true",
        "ares.agent.search.phasePlayout": "true", "ares.agent.search.playout": "MULLIGAN",
        "ares.agent.search.junkGate": "MULLIGAN", "ares.agent.search.junkMargin": "117",
        "ares.agent.search.determinize": "true", "ares.agent.search.determinizeSamples": "1",
        "ares.agent.search.types": "BUILD_CARD,STANDARD_ACTION,PICK_PHASE", "ares.obs.layout": "2026-12a",
        "ares.agent.sell": "false", "ares.agent.models": "C:/x/models/policy",
        "ares.agent.valueModel": "C:/x/models/value_1,C:/x/models/value_2,C:/x/models/value_3",
        "ares.agent.valueModel.phase": "C:/x/models/phase",
        "ares.agent.valueModel.mulligan": "C:/x/models/mulligan",
    }


def write_bundle(root, flags):
    os.makedirs(root, exist_ok=True)
    with open(os.path.join(root, "RUN.json"), "w", encoding="utf-8") as handle:
        json.dump({"flags": flags}, handle)


def good_log(flags, doc):
    lines = ["[CONFIG] %s=%s" % (k, v) for k, v in sorted(flags.items())]
    lines.append("[CONFIG] ares.haltOnOutOfMemory=true")
    lines.append("[CONFIG] args=--mode relabelvgap --out C:/ares/tmp/coplan24/x.json --type STANDARD_ACTION "
                 "--forceId 0 --rate 1.0 --positions 240 --threads 14 --minTurn 1 --maxTurn 20 --seed0 4110000 "
                 "--require any")
    lines.append("[SEARCH] one-ply on [STANDARD_ACTION], value model C:/x")
    lines.append("[POLICY] models=14 from %s" % flags["ares.agent.models"])
    c = doc["counters"]
    lines.append("[RELABEL-VGAP] type=STANDARD_ACTION positions=240 threads=14 rows=%d noCaptureRetries=%d "
                 "rejectedDeployedStopPositions=%d rejectedDeployedStopEvents=%d missingAfterChoiceErrors=%d "
                 "invalidChoiceErrors=%d policyArgmaxMismatch=%d invalidRows=%d unscoredActMenus=%d"
                 % (c["rowsWritten"], c["noCaptureRetries"], c["rejectedDeployedStopPositions"],
                    c["rejectedDeployedStopEvents"], c["missingAfterChoiceErrors"], c["invalidChoiceErrors"],
                    c["policyArgmaxMismatch"], c["invalidRows"], c["unscoredActMenus"]))
    return "\n".join(lines) + "\n"


class VStopOutcomeReplayTest(unittest.TestCase):

    def setUp(self):
        os.makedirs(BASE_DIR, exist_ok=True)
        self.tmp = tempfile.mkdtemp(prefix="testvor_", dir=BASE_DIR)
        self.flags = fake_flags()
        self.bundle = os.path.join(self.tmp, "bundle")
        write_bundle(self.bundle, self.flags)
        self.doc = fx.make_replay_doc()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_command_flags_args_and_guards(self):
        cmd = replay.build_java_command(self.flags, self.tmp + "/out.json", cp="CP")
        dflags = [x for x in cmd if x.startswith("-D")]
        self.assertEqual(len(dflags), 16)
        self.assertEqual(sorted(x[2:].split("=", 1)[0] for x in dflags), sorted(self.flags.keys()))
        joined = " ".join(cmd)
        self.assertIn("SelfPlayMain --mode relabelvgap --out %s/out.json --type STANDARD_ACTION --forceId 0 "
                      "--rate 1.0 --positions 240 --threads 14 --minTurn 1 --maxTurn 20 --seed0 4110000 "
                      "--require any" % self.tmp, joined)
        out = self.tmp + "/out.json"
        for bad in ("relative.json", "D:/ares/tmp/x.json", "C:/ares/tmp/other/x.json",
                    "C:/ares/tmp/coplan24/../x.json"):
            with self.assertRaises(SystemExit):
                replay.check_output_paths(bad)
        for suffix in ("", ".log", ".log.meta.json"):
            path = out + suffix
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("sentinel" + suffix)
            with self.assertRaises(SystemExit):
                replay.run_replay(self.bundle, out)
            with open(path, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "sentinel" + suffix)
            os.remove(path)

    def test_bundle_and_log_validation(self):
        self.assertEqual(set(replay.load_bundle_flags(self.bundle).keys()), set(self.flags.keys()))
        bad = dict(self.flags)
        bad.pop("ares.agent.sell")
        write_bundle(self.bundle, bad)
        with self.assertRaises(SystemExit):
            replay.load_bundle_flags(self.bundle)
        bad = dict(self.flags, **{"ares.agent.explore.stop": "STANDARD_ACTION:0.1"})
        write_bundle(self.bundle, bad)
        with self.assertRaises(SystemExit):
            replay.load_bundle_flags(self.bundle)
        write_bundle(self.bundle, self.flags)
        log = good_log(self.flags, self.doc)
        configs, fields = replay.validate_log(log, self.flags)
        self.assertEqual(fields["rows"], 240)
        self.assertEqual(fields["noCaptureRetries"], 7)
        self.assertEqual(configs["ares.agent.models"], self.flags["ares.agent.models"])
        mutations = [
            log.replace("[CONFIG] ares.agent.models=%s\n" % self.flags["ares.agent.models"], ""),
            log + "[CONFIG] ares.agent.explore.stop=STANDARD_ACTION:0.1\n",
            log + "[CONFIG] ares.other.flag=1\n",
            log.replace("[SEARCH] one-ply on", "[SEARCH] off"),
            log.replace("[POLICY] models=14 from %s" % self.flags["ares.agent.models"],
                        "[POLICY] models=14 from C:/wrong"),
            log.replace("--mode relabelvgap", "--mode relabel"),
            log.replace("[RELABEL-VGAP] ", "[OTHER] "),
            log.replace("noCaptureRetries=7", "noCaptureRetries=x"),
            log.replace(" threads=14", " threads=12"),
            log + "[RELABEL-VGAP] type=STANDARD_ACTION positions=240 threads=14 rows=240 noCaptureRetries=7 "
                  "rejectedDeployedStopPositions=0 rejectedDeployedStopEvents=0 missingAfterChoiceErrors=0 "
                  "invalidChoiceErrors=0 policyArgmaxMismatch=0 invalidRows=0 unscoredActMenus=0\n",
        ]
        for mutated in mutations:
            with self.assertRaises(SystemExit):
                replay.validate_log(mutated, self.flags)
        no_line = "\n".join(x for x in log.splitlines() if not x.startswith("[RELABEL-VGAP]")) + "\n"
        with self.assertRaises(SystemExit):
            replay.validate_log(no_line, self.flags)

    def test_run_success_and_failures(self):
        out = os.path.join(self.tmp, "ok.json")
        log = good_log(self.flags, self.doc)

        def fake_runner(cmd, **kwargs):
            with open(out, "w", encoding="utf-8") as handle:
                json.dump(self.doc, handle)
            return SimpleNamespace(returncode=0, stdout=log)

        doc = replay.run_replay(self.bundle, out, runner=fake_runner)
        self.assertEqual(len(doc["rows"]), 240)
        meta = json.load(open(out + ".log.meta.json", encoding="utf-8"))
        self.assertEqual(meta["rows"], 240)
        self.assertEqual(meta["engine_base_commit"].__len__() >= 7, True)
        self.assertIn("classpath_sha256", meta)
        self.assertIn("classes_sha256", meta)
        self.assertIn("source_diff_sha256", meta)
        # Java failure / missing / malformed / schema failure
        out2 = os.path.join(self.tmp, "fail.json")
        with self.assertRaises(SystemExit):
            replay.run_replay(self.bundle, out2, runner=lambda cmd, **kw: SimpleNamespace(returncode=2, stdout="bad"))
        out3 = os.path.join(self.tmp, "missing.json")
        with self.assertRaises(SystemExit):
            replay.run_replay(self.bundle, out3, runner=lambda cmd, **kw: SimpleNamespace(returncode=0, stdout=log))
        out4 = os.path.join(self.tmp, "malformed.json")

        def malformed(cmd, **kw):
            with open(out4, "w", encoding="utf-8") as handle:
                handle.write("not json")
            return SimpleNamespace(returncode=0, stdout=log)

        with self.assertRaises(SystemExit):
            replay.run_replay(self.bundle, out4, runner=malformed)
        out5 = os.path.join(self.tmp, "badschema.json")
        bad = json.loads(json.dumps(self.doc))
        bad["counters"]["noCaptureRetries"] = 6

        def badschema(cmd, **kw):
            with open(out5, "w", encoding="utf-8") as handle:
                json.dump(bad, handle)
            return SimpleNamespace(returncode=0, stdout=good_log(self.flags, bad))

        with self.assertRaises(SystemExit):
            replay.run_replay(self.bundle, out5, runner=badschema)


if __name__ == "__main__":
    unittest.main()
