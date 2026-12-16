"""Round 23 V-STOP collector launcher tests."""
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
import vstop_collect as collector  # noqa: E402
import vstop_fixtures as fx  # noqa: E402

BASE_DIR = "C:/ares/tmp/coplan23"


def fake_flags():
    return {
        "ares.agent.search": "oneply", "ares.agent.search.symmetric": "true", "ares.agent.search.pairs": "true",
        "ares.agent.search.phasePlayout": "true", "ares.agent.search.playout": "MULLIGAN",
        "ares.agent.search.junkGate": "MULLIGAN", "ares.agent.search.junkMargin": "117",
        "ares.agent.search.determinize": "true", "ares.agent.search.determinizeSamples": "1",
        "ares.agent.search.types": "BUILD_CARD,STANDARD_ACTION,PERFORM_BLUE_ACTION,PICK_PHASE",
        "ares.obs.layout": "2026-12a", "ares.agent.sell": "false",
        "ares.agent.models": "C:/x/models/policy",
        "ares.agent.valueModel": "C:/x/models/value_1,C:/x/models/value_2,C:/x/models/value_3",
        "ares.agent.valueModel.phase": "C:/x/models/phase",
        "ares.agent.valueModel.mulligan": "C:/x/models/mulligan",
    }


def write_bundle(root, flags):
    os.makedirs(root, exist_ok=True)
    with open(os.path.join(root, "RUN.json"), "w", encoding="utf-8") as handle:
        json.dump({"flags": flags}, handle)


def good_log(flags, doc, games=200, seed=43100):
    lines = ["[CONFIG] %s=%s" % (k, v) for k, v in sorted(flags.items())]
    lines.append("[CONFIG] ares.haltOnOutOfMemory=true")
    lines.append("[CONFIG] args=--mode vstop --out C:/ares/tmp/coplan23/x.json --games %d --threads 14 --seed %d"
                 % (games, seed))
    lines.append("[SEARCH] one-ply on [STANDARD_ACTION], value model C:/x")
    lines.append("[POLICY] models=14 from %s" % flags["ares.agent.models"])
    c = doc["counters"]
    lines.append("[VSTOP-LABEL] mode=vstop games=%d seed=%d count1StopOnlyMenus=%d eligibleMenus=%d "
                 "rowsWritten=%d unscoredActMenus=%d deployedStop0Menus=%d excludedDeployedStop0Menus=%d "
                 "stopLabels=%d actLabels=%d missingScores=%d invalidRows=%d policyArgmaxMismatch=%d "
                 "blueMenus=%d blueRankedMenus=%d blueStopGapMenus=%d blueScoresMissing=%d"
                 % (games, seed, c["count1StopOnlyMenus"], c["eligibleMenus"], c["rowsWritten"],
                    c["unscoredActMenus"], c["deployedStop0Menus"], c["excludedDeployedStop0Menus"],
                    c["stopLabels"], c["actLabels"], c["missingScores"], c["invalidRows"],
                    c["policyArgmaxMismatch"], c["blueMenus"], c["blueRankedMenus"],
                    c["blueStopGapMenus"], c["blueScoresMissing"]))
    return "\n".join(lines) + "\n"


class VStopCollectTest(unittest.TestCase):

    def setUp(self):
        os.makedirs(BASE_DIR, exist_ok=True)
        self.tmp = tempfile.mkdtemp(prefix="testvsc_", dir=BASE_DIR)
        self.flags = fake_flags()
        self.bundle = os.path.join(self.tmp, "bundle")
        write_bundle(self.bundle, self.flags)
        self.preflight = os.path.join(self.tmp, "preflight.json")
        with open(self.preflight, "w", encoding="utf-8") as handle:
            json.dump(fx.preflight_doc(0, 100), handle)
        self.doc = fx.make_doc(3, 3, 3)
        self.doc["games"], self.doc["seed"], self.doc["threads"] = 200, 43100, 14

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_command_flags_and_paths_and_refusals(self):
        cmd = collector.build_java_command(self.flags, self.tmp + "/out.json", 200, 14, 43100, cp="CP")
        dflags = [x for x in cmd if x.startswith("-D")]
        self.assertEqual(len(dflags), 16)
        self.assertEqual(sorted(x[2:].split("=", 1)[0] for x in dflags), sorted(self.flags.keys()))
        joined = " ".join(cmd)
        self.assertIn("SelfPlayMain --mode vstop --out %s/out.json --games 200 --threads 14 --seed 43100" % self.tmp, joined)
        with self.assertRaises(ValueError):
            collector.build_java_command(self.flags, "x", 0, 14, 43100, cp="CP")
        with self.assertRaises(ValueError):
            collector.build_java_command(self.flags, "x", 200, 0, 43100, cp="CP")
        out = os.path.join(self.tmp, "out.json")
        for bad in ("relative.json", "D:/ares/tmp/x.json", "C:/ares/tmp/coplan22/x.json",
                    "C:/ares/tmp/coplan23/../x.json"):
            with self.assertRaises(SystemExit):
                collector.check_output_paths(bad)
        for suffix in ("", ".log", ".log.meta.json"):
            path = out + suffix
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("sentinel" + suffix)
            with self.assertRaises(SystemExit):
                collector.run_collect(self.bundle, self.preflight, out)
            with open(path, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "sentinel" + suffix)
            os.remove(path)

    def test_bundle_and_log_validation(self):
        self.assertEqual(set(collector.load_bundle_flags(self.bundle).keys()), set(self.flags.keys()))
        bad = dict(self.flags)
        bad.pop("ares.agent.sell")
        write_bundle(self.bundle, bad)
        with self.assertRaises(SystemExit):
            collector.load_bundle_flags(self.bundle)
        bad = dict(self.flags, **{"ares.agent.explore.stop": "STANDARD_ACTION:0.1"})
        write_bundle(self.bundle, bad)
        with self.assertRaises(SystemExit):
            collector.load_bundle_flags(self.bundle)
        bad = dict(self.flags, **{"ares.agent.search.types": "BUILD_CARD,PICK_PHASE"})
        write_bundle(self.bundle, bad)
        with self.assertRaises(SystemExit):
            collector.load_bundle_flags(self.bundle)
        write_bundle(self.bundle, self.flags)
        log = good_log(self.flags, self.doc)
        configs, parsed = collector.validate_log(log, self.flags)
        self.assertEqual(parsed["mode"], "vstop")
        self.assertEqual(parsed["rowsWritten"], len(self.doc["rows"]))
        self.assertEqual(configs["ares.agent.models"], self.flags["ares.agent.models"])
        mutations = [
            log.replace("[CONFIG] ares.agent.models=%s\n" % self.flags["ares.agent.models"], ""),
            log + "[CONFIG] ares.agent.explore.stop=STANDARD_ACTION:0.1\n",
            log + "[CONFIG] ares.other.flag=1\n",
            log.replace("[SEARCH] one-ply on", "[SEARCH] off"),
            log.replace("[POLICY] models=14 from %s" % self.flags["ares.agent.models"],
                        "[POLICY] models=14 from C:/wrong"),
            log.replace("--mode vstop", "--mode relabel"),
            log.replace("blueStopGapMenus=1", "blueStopGapMenus=x"),
            log.replace(" mode=vstop", " mode=vstop extra=1"),
            log + "[VSTOP-LABEL] mode=vstop games=200 seed=43100\n",
        ]
        for mutated in mutations:
            with self.assertRaises(SystemExit):
                collector.validate_log(mutated, self.flags)
        no_line = "\n".join(x for x in log.splitlines() if not x.startswith("[VSTOP-LABEL]")) + "\n"
        with self.assertRaises(SystemExit):
            collector.validate_log(no_line, self.flags)
        bad_fields = parsed | {"rowsWritten": parsed["rowsWritten"] + 1}
        with self.assertRaises(SystemExit):
            collector.cross_check_log_json(bad_fields, self.doc, 200, 43100)

    def test_run_success_tolerance_and_failures(self):
        out = os.path.join(self.tmp, "ok.json")
        log = good_log(self.flags, self.doc)

        def fake_runner(cmd, **kwargs):
            with open(out, "w", encoding="utf-8") as handle:
                json.dump(self.doc, handle)
            return SimpleNamespace(returncode=0, stdout=log)

        res = collector.run_collect(self.bundle, self.preflight, out, 200, 14, 43100, runner=fake_runner)
        self.assertEqual(len(res["rows"]), len(self.doc["rows"]))
        meta = json.load(open(out + ".log.meta.json", encoding="utf-8"))
        self.assertEqual(meta["baseline_mode"], "preflight_zero_consistency")
        self.assertTrue(meta["tolerance_ok"])
        # tolerated nonzero deployed STOP0: doc counters excluded=1, rows = eligible - 1; need consistent doc
        doc2 = fx.make_doc(40, 40, 40)
        doc2["games"], doc2["seed"], doc2["threads"] = 200, 43100, 14
        doc2["counters"]["eligibleMenus"] += 1
        doc2["counters"]["deployedStop0Menus"] = 1
        doc2["counters"]["excludedDeployedStop0Menus"] = 1
        out2 = os.path.join(self.tmp, "ok2.json")
        log2 = good_log(self.flags, doc2)

        def runner2(cmd, **kwargs):
            with open(out2, "w", encoding="utf-8") as handle:
                json.dump(doc2, handle)
            return SimpleNamespace(returncode=0, stdout=log2)

        collector.run_collect(self.bundle, self.preflight, out2, 200, 14, 43100, runner=runner2)
        # over tolerance: excluded 20 / eligible 200 = 0.1 > tol 0.01 with many rows consistent
        doc3 = fx.make_doc(3, 3, 3)
        doc3["games"], doc3["seed"], doc3["threads"] = 200, 43100, 14
        doc3["counters"]["eligibleMenus"] = len(doc3["rows"]) + 5
        doc3["counters"]["deployedStop0Menus"] = 5
        doc3["counters"]["excludedDeployedStop0Menus"] = 5
        out3 = os.path.join(self.tmp, "bad_tol.json")
        log3 = good_log(self.flags, doc3)

        def runner3(cmd, **kwargs):
            with open(out3, "w", encoding="utf-8") as handle:
                json.dump(doc3, handle)
            return SimpleNamespace(returncode=0, stdout=log3)

        with self.assertRaises(SystemExit):
            collector.run_collect(self.bundle, self.preflight, out3, 200, 14, 43100, runner=runner3)
        # Java failure / missing / malformed / mismatch
        out4 = os.path.join(self.tmp, "fail.json")
        with self.assertRaises(SystemExit):
            collector.run_collect(self.bundle, self.preflight, out4, 200, 14, 43100,
                                  runner=lambda cmd, **kw: SimpleNamespace(returncode=2, stdout="bad"))
        out5 = os.path.join(self.tmp, "missing.json")
        with self.assertRaises(SystemExit):
            collector.run_collect(self.bundle, self.preflight, out5, 200, 14, 43100,
                                  runner=lambda cmd, **kw: SimpleNamespace(returncode=0, stdout=log))
        out6 = os.path.join(self.tmp, "malformed.json")

        def malformed(cmd, **kw):
            with open(out6, "w", encoding="utf-8") as handle:
                handle.write("not json")
            return SimpleNamespace(returncode=0, stdout=log)

        with self.assertRaises(SystemExit):
            collector.run_collect(self.bundle, self.preflight, out6, 200, 14, 43100, runner=malformed)
        out7 = os.path.join(self.tmp, "mismatch.json")

        def mismatch(cmd, **kw):
            with open(out7, "w", encoding="utf-8") as handle:
                json.dump(fx.make_doc(2, 2, 2), handle)
            return SimpleNamespace(returncode=0, stdout=log)

        with self.assertRaises(SystemExit):
            collector.run_collect(self.bundle, self.preflight, out7, 200, 14, 43100, runner=mismatch)


if __name__ == "__main__":
    unittest.main()
