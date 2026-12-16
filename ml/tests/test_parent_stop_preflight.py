"""Round 22 parent-STOP prevalence launcher tests."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import adv_label_common as common  # noqa: E402
import parent_stop_preflight as pre  # noqa: E402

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


def parent_doc(k=0, n=100, games=500, seed=42000, threads=14):
    rate = k / float(n) if n > 0 else 0.0
    upper = (1.0 - 0.05 ** (1.0 / n)) if (k == 0 and n > 0) else 1.0
    by_type = {}
    for t in common.STOP_TYPES:
        by_type[t] = {"menus": n if t == "STANDARD_ACTION" else 0,
                      "count1Menus": 0, "countGe2Menus": n if t == "STANDARD_ACTION" else 0,
                      "parentStopArgmaxMenus": k if t == "STANDARD_ACTION" else 0,
                      "deployedStopChosenMenus": 0}
    return {"type": "parentstop", "games": games, "seed": seed, "threads": threads,
            "eligibleMenus": n, "count1StopOnlyMenus": 0, "parentStop0Menus": k,
            "deployedStop0Menus": 0, "parentStopRate": rate, "parentStop0Upper95": upper,
            "baseline_mode": "preflight_zero_consistency" if k == 0 else "shared_parity_baseline_change",
            "byType": by_type, "parentArgmaxKindHistogram": {}, "deployedChosenKindHistogram": {},
            "turnBands": {}, "seats": {}, "missingAfterChoiceErrors": 0, "invalidChoiceErrors": 0}


def good_log(flags, doc):
    lines = ["[CONFIG] %s=%s" % (k, v) for k, v in sorted(flags.items())]
    lines.append("[CONFIG] ares.haltOnOutOfMemory=true")
    lines.append("[CONFIG] args=--mode parentstop --out C:/ares/tmp/coplan22/x.json --games %d --threads %d --seed %d"
                 % (doc["games"], doc["threads"], doc["seed"]))
    lines.append("[SEARCH] one-ply on [STANDARD_ACTION], value model C:/x")
    lines.append("[POLICY] models=14 from %s" % flags["ares.agent.models"])
    compact = ",".join("%s{menus=%d,countGe2=%d,parentStop=%d,deployedStop=%d}"
                       % (t, doc["byType"][t]["menus"], doc["byType"][t]["countGe2Menus"],
                          doc["byType"][t]["parentStopArgmaxMenus"], doc["byType"][t]["deployedStopChosenMenus"])
                       for t in common.STOP_TYPES)
    lines.append("[PARENT-STOP] games=%d seed=%d eligibleMenus=%d parentStop0Menus=%d deployedStop0Menus=%d byType=%s"
                 % (doc["games"], doc["seed"], doc["eligibleMenus"], doc["parentStop0Menus"],
                    doc["deployedStop0Menus"], compact))
    return "\n".join(lines) + "\n"


class ParentStopPreflightTest(unittest.TestCase):

    def setUp(self):
        os.makedirs(BASE_DIR, exist_ok=True)
        self.tmp = tempfile.mkdtemp(prefix="testpre_", dir=BASE_DIR)
        self.flags = fake_flags()
        self.bundle = os.path.join(self.tmp, "bundle")
        write_bundle(self.bundle, self.flags)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_command_has_16_flags_mode_and_args(self):
        cmd = pre.build_java_command(self.flags, self.tmp + "/out.json", 500, 14, 42000, cp="CP")
        dflags = [x for x in cmd if x.startswith("-D")]
        self.assertEqual(len(dflags), 16)
        self.assertEqual(sorted(x[2:].split("=", 1)[0] for x in dflags), sorted(self.flags.keys()))
        joined = " ".join(cmd)
        self.assertIn("com.terraforming.ares.selfplay.SelfPlayMain --mode parentstop", joined)
        self.assertIn("--games 500 --threads 14 --seed 42000", joined)
        self.assertNotIn("explore", joined.lower())
        self.assertNotIn("noSwap", joined)
        with self.assertRaises(ValueError):
            pre.build_java_command(self.flags, "x", 0, 14, 42000, cp="CP")
        with self.assertRaises(ValueError):
            pre.build_java_command(self.flags, "x", 1, 0, 42000, cp="CP")

    def test_path_guards_and_existing_out_log_meta_refused(self):
        out = self.tmp + "/out.json"
        for bad in ("relative.json", "D:/ares/tmp/x.json", "C:/ares/tmp/other/x.json"):
            with self.assertRaises(SystemExit):
                pre.check_output_paths(bad)
        for prefix in ("C:/ares/tmp/coplan22/", "C:/ares/tmp/coplan23/"):
            norm, log, meta = pre.check_output_paths(prefix + "check_path.json")
            self.assertTrue(norm.endswith("check_path.json"))
            self.assertTrue(log.endswith(".log"))
            self.assertTrue(meta.endswith(".log.meta.json"))
        for suffix in ("", ".log", ".log.meta.json"):
            path = out + suffix
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("sentinel" + suffix)
            with self.assertRaises(SystemExit):
                pre.run_preflight(self.bundle, out)
            with open(path, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "sentinel" + suffix)
            os.remove(path)

    def test_bundle_flags_exact_and_generator_rejected(self):
        self.assertEqual(set(pre.load_bundle_flags(self.bundle).keys()), set(self.flags.keys()))
        bad = dict(self.flags)
        bad.pop("ares.agent.sell")
        write_bundle(self.bundle, bad)
        with self.assertRaises(SystemExit):
            pre.load_bundle_flags(self.bundle)
        bad = dict(self.flags, **{"ares.agent.explore.stop": "STANDARD_ACTION:0.1"})
        write_bundle(self.bundle, bad)
        with self.assertRaises(SystemExit):
            pre.load_bundle_flags(self.bundle)
        bad = dict(self.flags, **{"ares.agent.search.types": "BUILD_CARD,PICK_PHASE"})
        write_bundle(self.bundle, bad)
        with self.assertRaises(SystemExit):
            pre.load_bundle_flags(self.bundle)
        os.remove(os.path.join(self.bundle, "RUN.json"))
        with self.assertRaises(SystemExit):
            pre.load_bundle_flags(self.bundle)

    def test_validate_log_accepts_halt_and_catches_bad_logs(self):
        doc = parent_doc(0)
        log = good_log(self.flags, doc)
        configs, parsed = pre.validate_log(log, self.flags)
        self.assertEqual(configs["ares.agent.models"], self.flags["ares.agent.models"])
        self.assertEqual(parsed["eligibleMenus"], 100)
        pre.cross_check_log_json(parsed, doc)
        missing = log.replace("[CONFIG] ares.agent.models=%s\n" % self.flags["ares.agent.models"], "")
        with self.assertRaises(SystemExit):
            pre.validate_log(missing, self.flags)
        extra = log + "[CONFIG] ares.agent.explore.stop=STANDARD_ACTION:0.1\n"
        with self.assertRaises(SystemExit):
            pre.validate_log(extra, self.flags)
        unexpected = log + "[CONFIG] ares.other.flag=1\n"
        with self.assertRaises(SystemExit):
            pre.validate_log(unexpected, self.flags)
        wrong = log.replace(self.flags["ares.agent.models"], "C:/wrong/policy", 1)
        with self.assertRaises(SystemExit):
            pre.validate_log(wrong, self.flags) if False else pre.validate_log(
                log.replace("[POLICY] models=14 from %s" % self.flags["ares.agent.models"],
                            "[POLICY] models=14 from C:/wrong"), self.flags)
        for mutation in (
                log.replace("[SEARCH] one-ply on", "[SEARCH] off"),
                log.replace("[POLICY] models=14", "[POLICY] models=13"),
                log.replace("--mode parentstop", "--mode relabel"),
                log.replace("[PARENT-STOP] ", "[OTHER] "),
                log.replace("eligibleMenus=", "eligibleMenusX="),
                log.replace("byType=STANDARD_ACTION", "byType=OTHER"),
        ):
            with self.assertRaises(SystemExit):
                pre.validate_log(mutation, self.flags)
        bad_json = json.loads(json.dumps(doc))
        bad_json["parentStop0Menus"] = 1
        with self.assertRaises(SystemExit):
            pre.cross_check_log_json(parsed, bad_json)
        bad_json2 = json.loads(json.dumps(doc))
        bad_json2["eligibleMenus"] = 99
        with self.assertRaises(SystemExit):
            pre.cross_check_log_json(parsed, bad_json2)

    def test_run_success_zero_and_nonzero_and_failures(self):
        for k in (0, 2):
            doc = parent_doc(k)
            out = self.tmp + "/ok%d.json" % k
            log = good_log(self.flags, doc)

            def fake_runner(cmd, **kwargs):
                with open(out, "w", encoding="utf-8") as handle:
                    json.dump(doc, handle)
                return SimpleNamespace(returncode=0, stdout=log)

            result = pre.run_preflight(self.bundle, out, games=500, threads=14, seed=42000, runner=fake_runner)
            self.assertEqual(result["parentStop0Menus"], k)
            self.assertEqual(result["baseline_mode"], "zero" if False else
                             ("preflight_zero_consistency" if k == 0 else "shared_parity_baseline_change"))
            self.assertTrue(os.path.exists(out + ".log"))
            self.assertTrue(os.path.exists(out + ".log.meta.json"))
            meta = json.load(open(out + ".log.meta.json", encoding="utf-8"))
            self.assertEqual(meta["calls"], 1)
            self.assertEqual(meta["tolerance"], 0.01 if k == 0 else 0.04)

        out_nonzero = self.tmp + "/nonzero.json"
        with self.assertRaises(SystemExit):
            pre.run_preflight(self.bundle, out_nonzero,
                              runner=lambda cmd, **kw: SimpleNamespace(returncode=2, stdout="bad"))
        out_missing = self.tmp + "/missing.json"
        doc = parent_doc(0)
        with self.assertRaises(SystemExit):
            pre.run_preflight(self.bundle, out_missing,
                              runner=lambda cmd, **kw: SimpleNamespace(returncode=0, stdout=good_log(self.flags, doc)))
        out_badjson = self.tmp + "/badjson.json"

        def badjson(cmd, **kw):
            with open(out_badjson, "w", encoding="utf-8") as handle:
                handle.write("not json")
            return SimpleNamespace(returncode=0, stdout=good_log(self.flags, doc))

        with self.assertRaises(SystemExit):
            pre.run_preflight(self.bundle, out_badjson, runner=badjson)
        out_badschema = self.tmp + "/badschema.json"

        def badschema(cmd, **kw):
            with open(out_badschema, "w", encoding="utf-8") as handle:
                json.dump(dict(doc, type="wrong"), handle)
            return SimpleNamespace(returncode=0, stdout=good_log(self.flags, doc))

        with self.assertRaises(SystemExit):
            pre.run_preflight(self.bundle, out_badschema, runner=badschema)


if __name__ == "__main__":
    unittest.main()
