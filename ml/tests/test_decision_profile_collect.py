"""Round 25 decision profile launcher tests."""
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
import decision_audit_common as common  # noqa: E402
import audit_fixtures as fx  # noqa: E402
import decision_profile_collect as coll  # noqa: E402

BASE_DIR = "C:/ares/tmp/coplan25"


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
    lines.append("[CONFIG] args=--mode decprofile --out C:/ares/tmp/coplan25/x.json --games 200 --threads 14 --seed 45100")
    lines.append("[SEARCH] one-ply on [STANDARD_ACTION], value model C:/x")
    lines.append("[POLICY] models=14 from %s" % flags["ares.agent.models"])
    c = doc["counters"]
    bt = ",".join("%s{menus=%d,count1=%d,countGe2=%d,path=%s,ranked=%d,unranked=%d}"
                  % (t, doc["byType"][t]["menus"], doc["byType"][t]["count1Menus"],
                     doc["byType"][t]["countGe2Menus"], doc["byType"][t]["selectionPath"],
                     doc["byType"][t]["rankedMenus"], doc["byType"][t]["unrankedMenus"])
                  for t in common.PROFILE_TYPES)
    lines.append("[DECPROFILE] schema=decprofile_v1 games=200 seed=45100 totalMenus=%d otherMenus=%d "
                 "countGe2Menus=%d directPathMenus=%d searchPublishedMenus=%d rankedMenus=%d unrankedMenus=%d "
                 "noFiniteMenus=%d singleFiniteMenus=%d byType=%s"
                 % (c["totalMenus"], c["otherMenus"], c["countGe2Menus"], c["directPathMenus"],
                    c["searchPublishedMenus"], c["rankedMenus"], c["unrankedMenus"], c["noFiniteMenus"],
                    c["singleFiniteMenus"], bt))
    return "\n".join(lines) + "\n"


class DecisionProfileCollectTest(unittest.TestCase):

    def setUp(self):
        os.makedirs(BASE_DIR, exist_ok=True)
        self.tmp = tempfile.mkdtemp(prefix="testdpc_", dir=BASE_DIR)
        self.flags = fake_flags()
        self.bundle = os.path.join(self.tmp, "bundle")
        write_bundle(self.bundle, self.flags)
        self.doc = fx.make_profile()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_command_flags_locks_and_paths(self):
        cmd = coll.build_java_command(self.flags, self.tmp + "/out.json", cp="CP")
        dflags = [x for x in cmd if x.startswith("-D")]
        self.assertEqual(len(dflags), 16)
        self.assertIn("SelfPlayMain --mode decprofile --out %s/out.json --games 200 --threads 14 --seed 45100" % self.tmp,
                      " ".join(cmd))
        with self.assertRaises(ValueError):
            coll.build_java_command(self.flags, "x", games=100, cp="CP")
        with self.assertRaises(ValueError):
            coll.build_java_command(self.flags, "x", threads=1, cp="CP")
        with self.assertRaises(ValueError):
            coll.build_java_command(self.flags, "x", seed=1, cp="CP")
        for bad in ("relative.json", "D:/x.json", "C:/ares/tmp/other/x.json",
                    "C:/ares/tmp/coplan25/../x.json"):
            with self.assertRaises(SystemExit):
                coll.check_output_paths(bad)
        out = os.path.join(self.tmp, "out.json")
        for suffix in ("", ".log", ".log.meta.json"):
            p = out + suffix
            with open(p, "w", encoding="utf-8") as handle:
                handle.write("sentinel" + suffix)
            with self.assertRaises(SystemExit):
                coll.run_collect(self.bundle, out)
            with open(p, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "sentinel" + suffix)
            os.remove(p)

    def test_bundle_log_and_cross_check(self):
        self.assertEqual(set(coll.load_bundle_flags(self.bundle).keys()), set(self.flags.keys()))
        bad = dict(self.flags)
        bad.pop("ares.agent.sell")
        write_bundle(self.bundle, bad)
        with self.assertRaises(SystemExit):
            coll.load_bundle_flags(self.bundle)
        bad = dict(self.flags, **{"ares.agent.explore.stop": "STANDARD_ACTION:0.1"})
        write_bundle(self.bundle, bad)
        with self.assertRaises(SystemExit):
            coll.load_bundle_flags(self.bundle)
        write_bundle(self.bundle, self.flags)
        log = good_log(self.flags, self.doc)
        configs, parsed, by = coll.validate_log(log, self.flags)
        self.assertEqual(parsed["totalMenus"], str(self.doc["counters"]["totalMenus"]))
        coll.cross_check_log(parsed, by, self.doc)
        for mutated in (
                log.replace("[SEARCH] one-ply on", "[SEARCH] off"),
                log.replace("[POLICY] models=14 from %s" % self.flags["ares.agent.models"],
                            "[POLICY] models=14 from C:/wrong"),
                log.replace("--mode decprofile", "--mode relabel"),
                log.replace("[DECPROFILE] ", "[OTHER] "),
                log + "[CONFIG] ares.other.flag=1\n",
                log.replace("[CONFIG] ares.agent.models=%s\n" % self.flags["ares.agent.models"], ""),
        ):
            with self.assertRaises(SystemExit):
                coll.validate_log(mutated, self.flags)
        badparsed = dict(parsed)
        badparsed["totalMenus"] = "1"
        with self.assertRaises(SystemExit):
            coll.cross_check_log(badparsed, by, self.doc)
        badby = {t: dict(v) for t, v in by.items()}
        badby["BUILD_CARD"]["selectionPath"] = "direct"
        with self.assertRaises(SystemExit):
            coll.cross_check_log(parsed, badby, self.doc)
        # schema failures
        for mut in (lambda p: p["byType"]["SELL_CARDS"].__setitem__("menus", 5),
                    lambda p: p.__setitem__("schema", "bad"),
                    lambda p: p["byType"]["BUILD_CARD"].__setitem__("gapMin", None)):
            p = fx.make_profile()
            mut(p)
            with self.assertRaises(common.ValidationError):
                common.validate_profile(p)

    def test_run_success_and_failures(self):
        out = os.path.join(self.tmp, "ok.json")
        log = good_log(self.flags, self.doc)

        def fake_runner(cmd, **kw):
            with open(out, "w", encoding="utf-8") as handle:
                json.dump(self.doc, handle)
            return SimpleNamespace(returncode=0, stdout=log)

        doc = coll.run_collect(self.bundle, out, runner=fake_runner)
        self.assertEqual(doc["schema"], "decprofile_v1")
        meta = json.load(open(out + ".log.meta.json", encoding="utf-8"))
        self.assertEqual(meta["zero_world_stored_commit"], "fb944acb")
        out2 = os.path.join(self.tmp, "fail.json")
        with self.assertRaises(SystemExit):
            coll.run_collect(self.bundle, out2, runner=lambda cmd, **kw: SimpleNamespace(returncode=2, stdout="bad"))
        out3 = os.path.join(self.tmp, "missing.json")
        with self.assertRaises(SystemExit):
            coll.run_collect(self.bundle, out3, runner=lambda cmd, **kw: SimpleNamespace(returncode=0, stdout=log))
        out4 = os.path.join(self.tmp, "malformed.json")

        def malformed(cmd, **kw):
            with open(out4, "w", encoding="utf-8") as handle:
                handle.write("not json")
            return SimpleNamespace(returncode=0, stdout=log)

        with self.assertRaises(SystemExit):
            coll.run_collect(self.bundle, out4, runner=malformed)


if __name__ == "__main__":
    unittest.main()
