"""Round 22 STANDARD_ACTION label collector tests."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import adv_label_collect as collector  # noqa: E402
import adv_label_common as common  # noqa: E402

BASE_DIR = "C:/ares/tmp/coplan22"


def fake_flags():
    return {
        "ares.agent.search": "oneply", "ares.agent.search.symmetric": "true", "ares.agent.search.pairs": "true",
        "ares.agent.search.phasePlayout": "true", "ares.agent.search.playout": "MULLIGAN",
        "ares.agent.search.junkGate": "MULLIGAN", "ares.agent.search.junkMargin": "117",
        "ares.agent.search.determinize": "true", "ares.agent.search.determinizeSamples": "1",
        "ares.agent.search.types": "BUILD_CARD,STANDARD_ACTION,PICK_PHASE", "ares.obs.layout": "2026-12a",
        "ares.agent.sell": "false", "ares.agent.models": "C:/x/models/policy",
        "ares.agent.valueModel": "C:/x/models/value_1,C:/x/models/value_2,C:/x/models/value_3",
        "ares.agent.valueModel.phase": "C:/x/models/phase", "ares.agent.valueModel.mulligan": "C:/x/models/mulligan",
    }


def write_bundle(root, flags):
    os.makedirs(root, exist_ok=True)
    with open(os.path.join(root, "RUN.json"), "w", encoding="utf-8") as handle:
        json.dump({"flags": flags}, handle)


def preflight_doc(k=0, n=100):
    rate = k / float(n) if n > 0 else 0.0
    upper = (1.0 - 0.05 ** (1.0 / n)) if (k == 0 and n > 0) else 1.0
    by_type = {}
    for t in common.STOP_TYPES:
        by_type[t] = {"menus": n if t == "STANDARD_ACTION" else 0, "count1Menus": 0,
                      "countGe2Menus": n if t == "STANDARD_ACTION" else 0,
                      "parentStopArgmaxMenus": k if t == "STANDARD_ACTION" else 0,
                      "deployedStopChosenMenus": 0}
    return {"type": "parentstop", "games": 500, "seed": 42000, "threads": 14,
            "eligibleMenus": n, "count1StopOnlyMenus": 0, "parentStop0Menus": k,
            "deployedStop0Menus": 0, "parentStopRate": rate, "parentStop0Upper95": upper,
            "baseline_mode": "preflight_zero_consistency" if k == 0 else "shared_parity_baseline_change",
            "byType": by_type}


def make_rows(n, worlds=16):
    rows = []
    for i in range(n):
        rows.append({
            "positionKey": 4110001 + i, "turn": 5, "seat": i % 2, "count": 2,
            "menuIds": [2, 0], "menuFeatures": [[0.0] * 20, [0.0] * 20],
            "deployedChosenIndex": 0, "deployedChosenId": 2, "stopIndex": 1,
            "stopWorlds": [2.0] * worlds, "actWorlds": [1.0] * worlds,
            "worldSeeds": list(range(worlds)), "observation": [0.0] * 1282, "type": "STANDARD_ACTION",
        })
    return rows


def good_log(flags, rows, requested, rejected=0, events=None, no_capture=0):
    if events is None:
        events = rejected
    lines = ["[CONFIG] %s=%s" % (k, v) for k, v in sorted(flags.items())]
    lines.append("[CONFIG] ares.haltOnOutOfMemory=true")
    lines.append("[CONFIG] args=--mode relabel --out C:/ares/tmp/coplan22/x.json --type STANDARD_ACTION "
                 "--forceId 0 --positions %d --worlds 16" % requested)
    lines.append("[SEARCH] one-ply on [STANDARD_ACTION], value model C:/x")
    lines.append("[POLICY] models=14 from %s" % flags["ares.agent.models"])
    lines.append("[ADV-LABEL] type=STANDARD_ACTION rows=%d requested=%d rejectedDeployedStop=%d "
                 "rejectedDeployedStopEvents=%d rejectedDeployedStopPositions=%d noCaptureRetries=%d "
                 "missingAfterChoiceErrors=0 invalidChoiceErrors=0 forceUseFailures=0"
                 % (len(rows), requested, rejected, events, rejected, no_capture))
    return "\n".join(lines) + "\n"


class AdvLabelCollectTest(unittest.TestCase):

    def setUp(self):
        os.makedirs(BASE_DIR, exist_ok=True)
        self.tmp = tempfile.mkdtemp(prefix="testadvc_", dir=BASE_DIR)
        self.flags = fake_flags()
        self.bundle = os.path.join(self.tmp, "bundle")
        write_bundle(self.bundle, self.flags)
        self.preflight = os.path.join(self.tmp, "preflight.json")
        with open(self.preflight, "w", encoding="utf-8") as handle:
            json.dump(preflight_doc(0), handle)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_build_command_has_16_flags_and_exact_args(self):
        cmd = collector.build_java_command(self.flags, self.tmp + "/out.json", 240, 16, 14, 1, 20, 4110000,
                                           41101, cp="CP")
        dflags = [x for x in cmd if x.startswith("-D")]
        self.assertEqual(len(dflags), 16)
        self.assertEqual(sorted(x[2:].split("=", 1)[0] for x in dflags), sorted(self.flags.keys()))
        joined = " ".join(cmd)
        self.assertIn("com.terraforming.ares.selfplay.SelfPlayMain --mode relabel --out %s/out.json "
                      "--type STANDARD_ACTION --forceId 0 --rate 1.0 --positions 240 --worlds 16 --threads 14 "
                      "--minTurn 1 --maxTurn 20 --seed0 4110000 --require any" % self.tmp, joined)
        self.assertNotIn("explore", joined.lower())
        self.assertNotIn("noSwap", joined)
        for bad in ((0, 16, 14, 1, 20), (1, 0, 14, 1, 20), (1, 16, 0, 1, 20), (1, 16, 14, 20, 10)):
            with self.assertRaises(ValueError):
                collector.build_java_command(self.flags, "x", bad[0], bad[1], bad[2], bad[3], bad[4], 1, 1, cp="CP")
        with self.assertRaises(ValueError):
            collector.build_java_command(self.flags, "x", 1, 16, 14, 1, 20, 1, 1, force_id=1, cp="CP")
        with self.assertRaises(ValueError):
            collector.build_java_command(self.flags, "x", 1, 16, 14, 1, 20, 1, 1, label_type="BUILD_CARD", cp="CP")

    def test_refusal_existing_out_log_meta_and_path_guards(self):
        out = self.tmp + "/out.json"
        for bad in ("relative.json", "D:/ares/tmp/x.json", "C:/ares/tmp/other/x.json"):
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

    def test_bundle_and_preflight_validation(self):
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
        with self.assertRaises(SystemExit):
            collector.load_preflight(self.tmp + "/missing.json")
        badpre = os.path.join(self.tmp, "badpre.json")
        with open(badpre, "w", encoding="utf-8") as handle:
            json.dump(preflight_doc(0, 100) | {"baseline_mode": "wrong"}, handle)
        with self.assertRaises(SystemExit):
            collector.load_preflight(badpre)
        okdoc, pol = collector.load_preflight(self.preflight)
        self.assertEqual(pol["baseline_mode"], "preflight_zero_consistency")
        self.assertEqual(pol["tolerance"], 0.01)

    def test_validate_log_exact_fields_and_mutations(self):
        rows = make_rows(3, worlds=2)
        log = good_log(self.flags, rows, 3)
        configs, parsed, event_lines = collector.validate_log(log, self.flags)
        self.assertEqual(parsed["rows"], 3)
        self.assertEqual(parsed["requested"], 3)
        self.assertEqual(event_lines, 0)
        self.assertEqual(configs["ares.agent.models"], self.flags["ares.agent.models"])
        mutations = [
            log.replace("[CONFIG] ares.agent.models=%s\n" % self.flags["ares.agent.models"], ""),
            log + "[CONFIG] ares.agent.explore.stop=STANDARD_ACTION:0.1\n",
            log + "[CONFIG] ares.other.flag=1\n",
            log.replace("[SEARCH] one-ply on", "[SEARCH] off"),
            log.replace("[POLICY] models=14 from %s" % self.flags["ares.agent.models"],
                        "[POLICY] models=14 from C:/wrong"),
            log.replace("--mode relabel", "--mode parentstop"),
            log.replace("[ADV-LABEL] type=STANDARD_ACTION", "[ADV-LABEL] type=BUILD_CARD"),
            log.replace("rejectedDeployedStopPositions=0", "rejectedDeployedStopPositions=1"),
            log.replace("missingAfterChoiceErrors=0", "missingAfterChoiceErrors=x"),
            log.replace("rows=3", "rows=x"),
            log + "[ADV-LABEL] type=STANDARD_ACTION rows=3 requested=3 rejectedDeployedStop=0 "
                  "rejectedDeployedStopEvents=0 rejectedDeployedStopPositions=0 noCaptureRetries=0 "
                  "missingAfterChoiceErrors=0 invalidChoiceErrors=0 forceUseFailures=0\n",
        ]
        for mutated in mutations:
            with self.assertRaises(SystemExit):
                collector.validate_log(mutated, self.flags)
        no_line = "\n".join(line for line in log.splitlines() if not line.startswith("[ADV-LABEL] type=")) + "\n"
        with self.assertRaises(SystemExit):
            collector.validate_log(no_line, self.flags)

    def test_run_success_and_tolerance_and_failures(self):
        rows = make_rows(240)
        out = self.tmp + "/ok.json"
        log = good_log(self.flags, rows, 240)

        def fake_runner(cmd, **kwargs):
            with open(out, "w", encoding="utf-8") as handle:
                json.dump(rows, handle)
            return SimpleNamespace(returncode=0, stdout=log)

        self.assertEqual(collector.run_collect(self.bundle, self.preflight, out, 240, 16, 14, 1, 20,
                                               4110000, 41101, runner=fake_runner), 240)
        self.assertTrue(os.path.exists(out + ".log"))
        meta = json.load(open(out + ".log.meta.json", encoding="utf-8"))
        self.assertEqual(meta["rows"], 240)
        self.assertEqual(meta["baseline_mode"], "preflight_zero_consistency")
        self.assertTrue(meta["tolerance_ok"])

        # nonzero but inside zero-branch tolerance: 2 / (240+2) = 0.00826 <= 0.01
        out2 = self.tmp + "/ok_rej.json"
        log2 = good_log(self.flags, rows, 242, rejected=2)

        def runner2(cmd, **kwargs):
            with open(out2, "w", encoding="utf-8") as handle:
                json.dump(rows, handle)
            return SimpleNamespace(returncode=0, stdout=log2)

        self.assertEqual(collector.run_collect(self.bundle, self.preflight, out2, 242, 16, 14, 1, 20,
                                               4110000, 41101, runner=runner2), 240)
        # tolerance failure: 3 / (240+3) > 0.01
        out3 = self.tmp + "/bad_tol.json"
        log3 = good_log(self.flags, rows, 243, rejected=3)

        def runner3(cmd, **kwargs):
            with open(out3, "w", encoding="utf-8") as handle:
                json.dump(rows, handle)
            return SimpleNamespace(returncode=0, stdout=log3)

        with self.assertRaises(SystemExit):
            collector.run_collect(self.bundle, self.preflight, out3, 243, 16, 14, 1, 20, 4110000, 41101,
                                  runner=runner3)
        # nonzero preflight branch tolerance 0.04 accepts 3/243
        pre2 = os.path.join(self.tmp, "pre2.json")
        with open(pre2, "w", encoding="utf-8") as handle:
            json.dump(preflight_doc(2, 100), handle)
        out4 = self.tmp + "/ok_branch.json"

        def runner4(cmd, **kwargs):
            with open(out4, "w", encoding="utf-8") as handle:
                json.dump(rows, handle)
            return SimpleNamespace(returncode=0, stdout=log3)

        self.assertEqual(collector.run_collect(self.bundle, pre2, out4, 243, 16, 14, 1, 20, 4110000, 41101,
                                               runner=runner4), 240)
        # Java failure / missing output / malformed JSON / log error / row mismatch
        out5 = self.tmp + "/java_fail.json"
        with self.assertRaises(SystemExit):
            collector.run_collect(self.bundle, self.preflight, out5, 240, 16, 14, 1, 20, 4110000, 41101,
                                  runner=lambda cmd, **kw: SimpleNamespace(returncode=2, stdout="bad"))
        out6 = self.tmp + "/missing.json"
        with self.assertRaises(SystemExit):
            collector.run_collect(self.bundle, self.preflight, out6, 240, 16, 14, 1, 20, 4110000, 41101,
                                  runner=lambda cmd, **kw: SimpleNamespace(returncode=0, stdout=log))
        out7 = self.tmp + "/malformed.json"

        def malformed(cmd, **kw):
            with open(out7, "w", encoding="utf-8") as handle:
                handle.write("not json")
            return SimpleNamespace(returncode=0, stdout=log)

        with self.assertRaises(SystemExit):
            collector.run_collect(self.bundle, self.preflight, out7, 240, 16, 14, 1, 20, 4110000, 41101,
                                  runner=malformed)
        out8 = self.tmp + "/row_mismatch.json"
        log8 = good_log(self.flags, rows, 240)

        def row_mismatch(cmd, **kw):
            with open(out8, "w", encoding="utf-8") as handle:
                json.dump(rows[:2], handle)
            return SimpleNamespace(returncode=0, stdout=log8)

        with self.assertRaises(SystemExit):
            collector.run_collect(self.bundle, self.preflight, out8, 240, 16, 14, 1, 20, 4110000, 41101,
                                  runner=row_mismatch)


if __name__ == "__main__":
    unittest.main()
