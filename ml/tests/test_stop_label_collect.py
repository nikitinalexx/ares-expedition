"""Round 21 collector launcher tests (exact 16 flags, path guards, log validation, refusal/mocked runner)."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import stop_label_collect as collector  # noqa: E402

BASE_DIR = "C:/ares/tmp/coplan21"


def fake_flags():
    return {
        "ares.agent.search": "oneply",
        "ares.agent.search.symmetric": "true",
        "ares.agent.search.pairs": "true",
        "ares.agent.search.phasePlayout": "true",
        "ares.agent.search.playout": "MULLIGAN",
        "ares.agent.search.junkGate": "MULLIGAN",
        "ares.agent.search.junkMargin": "117",
        "ares.agent.search.determinize": "true",
        "ares.agent.search.determinizeSamples": "1",
        "ares.agent.search.types": "BUILD_CARD,PICK_PHASE",
        "ares.obs.layout": "2026-12a",
        "ares.agent.sell": "false",
        "ares.agent.models": "C:/x/models/policy",
        "ares.agent.valueModel": "C:/x/models/value_1,C:/x/models/value_2,C:/x/models/value_3",
        "ares.agent.valueModel.phase": "C:/x/models/phase",
        "ares.agent.valueModel.mulligan": "C:/x/models/mulligan",
    }


def write_bundle(root, flags):
    os.makedirs(root, exist_ok=True)
    with open(os.path.join(root, "RUN.json"), "w", encoding="utf-8") as handle:
        json.dump({"flags": flags}, handle)


def good_log(flags):
    lines = ["[CONFIG] %s=%s" % (k, v) for k, v in sorted(flags.items())]
    lines.append("[CONFIG] ares.haltOnOutOfMemory=true")
    lines.append("[CONFIG] args=--mode relabel --out X")
    lines.append("[SEARCH] one-ply on [BUILD_CARD], value model C:/x")
    lines.append("[POLICY] models=14 from %s" % flags["ares.agent.models"])
    return "\n".join(lines) + "\n"


class StopLabelCollectTest(unittest.TestCase):

    def setUp(self):
        os.makedirs(BASE_DIR, exist_ok=True)
        self.tmp = tempfile.mkdtemp(prefix="testcollect_", dir=BASE_DIR)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_build_command_has_all_16_flags_and_exact_args(self):
        flags = fake_flags()
        out = self.tmp + "/out.json"
        cmd = collector.build_java_command(flags, out, 240, 8, 14, 1, 20, 3910000, cp="CP")
        dflags = [x for x in cmd if x.startswith("-D")]
        self.assertEqual(len(dflags), 16)
        self.assertEqual(sorted(x[2:].split("=", 1)[0] for x in dflags), sorted(flags.keys()))
        for x in dflags:
            key = x[2:].split("=", 1)[0]
            self.assertEqual(x, "-D%s=%s" % (key, flags[key]))
        joined = " ".join(cmd)
        self.assertIn("com.terraforming.ares.selfplay.SelfPlayMain --mode relabel --out %s --type BUILD_CARD" % out, joined)
        self.assertIn("--forceId 65535 --rate 1.0 --positions 240 --worlds 8 --threads 14 --minTurn 1 --maxTurn 20 --seed0 3910000 --require any", joined)
        self.assertNotIn("explore", joined.lower())
        self.assertNotIn("noSwap", joined)

    def test_path_guards_refuse_existing_and_bad_drives(self):
        flags = fake_flags()
        bundle = os.path.join(self.tmp, "bundle")
        write_bundle(bundle, flags)
        out = self.tmp + "/out.json"
        for bad in ("relative.json", "D:/ares/tmp/x.json", "C:/ares/tmp/other/x.json"):
            with self.assertRaises(SystemExit):
                collector.check_output_paths(bad)
        for suffix, content in (("", "sentinel_out"), (".log", "sentinel_log")):
            path = out + suffix
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(content)
            with self.assertRaises(SystemExit):
                collector.run_collect(bundle, out)
            with open(path, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), content)
            os.remove(path)

    def test_bundle_flags_exact_set_and_generator_conflicts_refused(self):
        flags = fake_flags()
        bundle = os.path.join(self.tmp, "bundle")
        write_bundle(bundle, flags)
        self.assertEqual(set(collector.load_bundle_flags(bundle).keys()), set(flags.keys()))
        bad = dict(flags)
        bad.pop("ares.agent.sell")
        write_bundle(bundle, bad)
        with self.assertRaises(SystemExit):
            collector.load_bundle_flags(bundle)
        bad = dict(flags, **{"ares.agent.explore.stop": "BUILD_CARD:0.15"})
        write_bundle(bundle, bad)
        with self.assertRaises(SystemExit):
            collector.load_bundle_flags(bundle)
        bad = dict(flags, **{"ares.selfplay.noSwap": "true"})
        write_bundle(bundle, bad)
        with self.assertRaises(SystemExit):
            collector.load_bundle_flags(bundle)
        os.remove(os.path.join(bundle, "RUN.json"))
        with self.assertRaises(SystemExit):
            collector.load_bundle_flags(bundle)

    def test_bad_command_arguments_refused(self):
        flags = fake_flags()
        out = self.tmp + "/out.json"
        with self.assertRaises(ValueError):
            collector.build_java_command(flags, out, 0, 8, 14, 1, 20, 1, cp="CP")
        with self.assertRaises(ValueError):
            collector.build_java_command(flags, out, 1, 8, 14, 0, 20, 1, cp="CP")
        with self.assertRaises(ValueError):
            collector.build_java_command(flags, out, 1, 8, 14, 20, 10, 1, cp="CP")

    def test_validate_log_accepts_full_and_catches_missing_extra_and_wrong_policy(self):
        flags = fake_flags()
        log = good_log(flags)
        configs = collector.validate_log(log, flags)
        self.assertEqual(configs["ares.agent.models"], flags["ares.agent.models"])
        missing = log.replace("[CONFIG] ares.agent.models=%s\n" % flags["ares.agent.models"], "")
        with self.assertRaises(SystemExit):
            collector.validate_log(missing, flags)
        extra = log + "[CONFIG] ares.agent.explore.stop=BUILD_CARD:0.15\n"
        with self.assertRaises(SystemExit):
            collector.validate_log(extra, flags)
        no_search = log.replace("[SEARCH] one-ply on", "[SEARCH] off")
        with self.assertRaises(SystemExit):
            collector.validate_log(no_search, flags)
        wrong_policy = log.replace("[POLICY] models=14 from %s" % flags["ares.agent.models"],
                                   "[POLICY] models=14 from C:/wrong/policy")
        with self.assertRaises(SystemExit):
            collector.validate_log(wrong_policy, flags)

    def test_run_collect_mocked_success_and_failures(self):
        flags = fake_flags()
        bundle = os.path.join(self.tmp, "bundle")
        write_bundle(bundle, flags)
        out = self.tmp + "/ok.json"
        log = good_log(flags)

        def fake_runner(cmd, **kwargs):
            with open(out, "w", encoding="utf-8") as handle:
                json.dump([{"positionKey": 1}], handle)
            return SimpleNamespace(returncode=0, stdout=log)

        self.assertEqual(collector.run_collect(bundle, out, runner=fake_runner), 1)
        self.assertTrue(os.path.exists(out + ".log"))
        self.assertTrue(os.path.exists(out + ".log.meta.json"))
        # nonzero exit
        out2 = self.tmp + "/fail.json"
        with self.assertRaises(SystemExit):
            collector.run_collect(bundle, out2, runner=lambda cmd, **kw: SimpleNamespace(returncode=2, stdout="bad"))
        # exit 0 but missing output
        out3 = self.tmp + "/missing.json"
        with self.assertRaises(SystemExit):
            collector.run_collect(bundle, out3, runner=lambda cmd, **kw: SimpleNamespace(returncode=0, stdout=log))
        # malformed JSON
        out4 = self.tmp + "/malformed.json"

        def malformed(cmd, **kw):
            with open(out4, "w", encoding="utf-8") as handle:
                handle.write("not json")
            return SimpleNamespace(returncode=0, stdout=log)

        with self.assertRaises(SystemExit):
            collector.run_collect(bundle, out4, runner=malformed)
        # empty list output
        out5 = self.tmp + "/empty.json"

        def empty(cmd, **kw):
            with open(out5, "w", encoding="utf-8") as handle:
                handle.write("[]")
            return SimpleNamespace(returncode=0, stdout=log)

        with self.assertRaises(SystemExit):
            collector.run_collect(bundle, out5, runner=empty)


if __name__ == "__main__":
    unittest.main()
