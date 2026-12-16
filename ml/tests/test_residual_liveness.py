"""Round 28 liveness probe tests (mocked subprocess, no JVM)."""
import copy
import json
import os
import shutil
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ML = os.path.dirname(HERE)
sys.path.insert(0, ML)
sys.path.insert(0, HERE)
import decision_audit_common as common  # noqa: E402
import residual_liveness as lv  # noqa: E402
import audit_fixtures as fx  # noqa: E402

TMP_BASE = "C:/Users/user/AppData/Local/Temp/opencode"
os.makedirs(TMP_BASE, exist_ok=True)


def _norm(p):
    return os.path.normpath(p).replace("\\", "/")


def base_flags(root):
    r = _norm(os.path.abspath(root))
    return {
        "ares.agent.search": "oneply", "ares.agent.search.symmetric": "true",
        "ares.agent.search.pairs": "true", "ares.agent.search.phasePlayout": "true",
        "ares.agent.search.playout": "MULLIGAN", "ares.agent.search.junkGate": "MULLIGAN",
        "ares.agent.search.junkMargin": "117", "ares.agent.search.determinize": "true",
        "ares.agent.search.determinizeSamples": "1",
        "ares.agent.search.types": "BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,"
                                   "DISCARD_CARDS,SELL_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,"
                                   "PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,MULLIGAN",
        "ares.agent.models": r + "/models/policy",
        "ares.agent.valueModel": ",".join(r + "/models/value_%d" % i for i in (1, 2, 3)),
        "ares.agent.valueModel.phase": r + "/models/phase",
        "ares.agent.valueModel.mulligan": r + "/models/mulligan",
        "ares.obs.layout": "2026-12a", "ares.agent.sell": "false",
    }


def write_bundle(root, flags=None, raw_flags=None):
    os.makedirs(root, exist_ok=True)
    with open(os.path.join(root, "RUN.json"), "w", encoding="utf-8") as fh:
        json.dump({"flags": raw_flags if raw_flags is not None else flags}, fh)
    return root


def good_log(flags, doc, out_path):
    lines = ["[CONFIG] %s=%s" % (k, v) for k, v in sorted(flags.items())]
    lines.append("[CONFIG] ares.haltOnOutOfMemory=true")
    lines.append("[CONFIG] args=--mode decprofile --out %s --games 20 --threads 14 --seed 48100" % out_path)
    lines.append("[SEARCH] one-ply on [STANDARD_ACTION], value model %s" % flags["ares.agent.valueModel"])
    lines.append("[POLICY] models=14 from %s" % flags["ares.agent.models"])
    c = doc["counters"]
    bt = ",".join("%s{menus=%d,count1=%d,countGe2=%d,path=%s,ranked=%d,unranked=%d}"
                  % (t, doc["byType"][t]["menus"], doc["byType"][t]["count1Menus"],
                     doc["byType"][t]["countGe2Menus"], doc["byType"][t]["selectionPath"],
                     doc["byType"][t]["rankedMenus"], doc["byType"][t]["unrankedMenus"])
                  for t in common.PROFILE_TYPES)
    lines.append("[DECPROFILE] schema=decprofile_v1 games=20 seed=48100 totalMenus=%d otherMenus=%d "
                 "countGe2Menus=%d directPathMenus=%d searchPublishedMenus=%d rankedMenus=%d unrankedMenus=%d "
                 "noFiniteMenus=%d singleFiniteMenus=%d byType=%s"
                 % (c["totalMenus"], c["otherMenus"], c["countGe2Menus"], c["directPathMenus"],
                    c["searchPublishedMenus"], c["rankedMenus"], c["unrankedMenus"],
                    c["noFiniteMenus"], c["singleFiniteMenus"], bt))
    return "\n".join(lines) + "\n"


class ResidualLivenessTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="test_res_live_", dir=TMP_BASE)
        self.parent = write_bundle(os.path.join(self.tmp, "parent_bundle"))
        self.candidate = write_bundle(os.path.join(self.tmp, "candidate_bundle"))
        self.pflags = base_flags(self.parent)
        self.cflags = base_flags(self.candidate)
        # rewrite flags with actual bundle roots
        write_bundle(self.parent, self.pflags)
        write_bundle(self.candidate, self.cflags)
        self.pdoc = fx.make_profile(games=20, seed=48100, threads=14)
        self.cdoc = fx.make_profile(games=20, seed=48100, threads=14, low_conf=450)
        self.out_p = os.path.join(self.tmp, "decprofile_parent.json")
        self.out_c = os.path.join(self.tmp, "decprofile_candidate.json")
        self.log_p = self.out_p[:-5] + "_run.log"
        self.log_c = self.out_c[:-5] + "_run.log"
        self.patcher = mock.patch.object(lv.rc, "check_coplan28_out",
                                         side_effect=lambda p: _norm(os.path.abspath(p)))
        self.patcher.start()
        self.calls = []

    def tearDown(self):
        self.patcher.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _runner(self, parent_doc, candidate_doc, parent_log=None, candidate_log=None,
                parent_flags=None, candidate_flags=None, returncodes=(0, 0), write_docs=(True, True)):
        def run(cmd, **kw):
            self.calls.append(cmd)
            out = cmd[cmd.index("--out") + 1]
            is_p = _norm(out).lower() == _norm(self.out_p).lower()
            doc = parent_doc if is_p else candidate_doc
            flags = (parent_flags if is_p else candidate_flags) or (self.pflags if is_p else self.cflags)
            rc_code = returncodes[0] if is_p else returncodes[1]
            if (write_docs[0] if is_p else write_docs[1]) and isinstance(doc, str):
                with open(out, "w", encoding="utf-8") as fh:
                    fh.write(doc)
            elif (write_docs[0] if is_p else write_docs[1]) and doc is not None:
                with open(out, "w", encoding="utf-8") as fh:
                    json.dump(doc, fh)
            log = parent_log if is_p else candidate_log
            if log is None:
                log = good_log(flags, doc if isinstance(doc, dict) else self.pdoc, out)
            return SimpleNamespace(returncode=rc_code, stdout=log)
        return run

    def test_commands_and_path_locks(self):
        cmd = lv.build_java_command(self.pflags, self.out_p, cp="CP")
        dflags = [x for x in cmd if x.startswith("-D")]
        self.assertEqual(len(dflags), 16)
        self.assertIn("SelfPlayMain --mode decprofile --out %s --games 20 --threads 14 --seed 48100" % self.out_p,
                      " ".join(cmd))
        for kwargs in ({"games": 200}, {"threads": 1}, {"seed": 1}):
            with self.assertRaises(ValueError):
                lv.build_java_command(self.pflags, self.out_p, cp="CP", **kwargs)
        bad = dict(self.pflags); bad.pop("ares.agent.sell")
        write_bundle(os.path.join(self.tmp, "bad_bundle"), raw_flags=bad)
        with self.assertRaises(SystemExit):
            lv.load_bundle_flags(os.path.join(self.tmp, "bad_bundle"))
        bad2 = dict(self.pflags, **{"ares.agent.explore.stop": "STANDARD_ACTION:0.1"})
        write_bundle(os.path.join(self.tmp, "bad_bundle2"), raw_flags=bad2)
        with self.assertRaises(SystemExit):
            lv.load_bundle_flags(os.path.join(self.tmp, "bad_bundle2"))
        bad3 = dict(self.pflags); bad3["ares.agent.valueModel"] = "C:/wrong/models/value_1,C:/wrong/x/value_2,C:/wrong/x/value_3"
        write_bundle(os.path.join(self.tmp, "bad_bundle3"), raw_flags=bad3)
        with self.assertRaises(SystemExit):
            lv.load_bundle_flags(os.path.join(self.tmp, "bad_bundle3"))

    def test_prefix_refusal(self):
        self.patcher.stop()
        for bad in ("D:/ares/tmp/coplan28/x.json", "C:/ares/tmp/other/x.json", "relative.json",
                    "C:/ares/tmp/coplan28/../x.json"):
            with self.assertRaises(SystemExit):
                lv._check_out(bad, "--out-parent")
        code = lv.run_liveness(self.parent, self.candidate, "D:/x.json", self.out_c, cp="CP",
                               runner=self._runner(self.pdoc, self.cdoc))
        self.assertEqual(code, 1)
        self.assertFalse(os.path.exists(self.out_c))
        self.patcher.start()

    def test_pass_and_log_cross_check(self):
        code = lv.run_liveness(self.parent, self.candidate, self.out_p, self.out_c, cp="CP",
                               runner=self._runner(self.pdoc, self.cdoc))
        self.assertEqual(code, 0)
        self.assertEqual(len(self.calls), 2)
        self.assertTrue(os.path.exists(self.out_p) and os.path.exists(self.out_c))
        self.assertTrue(os.path.exists(self.log_p) and os.path.exists(self.log_c))
        json.load(open(self.out_p, encoding="utf-8"))
        log_text = open(self.log_c, encoding="utf-8").read()
        self.assertIn("value model " + self.cflags["ares.agent.valueModel"], log_text)
        self.assertIn("[POLICY] models=14 from " + self.cflags["ares.agent.models"], log_text)

    def test_stop_when_profiles_identical(self):
        code = lv.run_liveness(self.parent, self.candidate, self.out_p, self.out_c, cp="CP",
                               runner=self._runner(self.pdoc, copy.deepcopy(self.pdoc)))
        self.assertEqual(code, 3)
        self.assertTrue(os.path.exists(self.out_p) and os.path.exists(self.out_c))

    def test_void_on_bad_profile_or_log_or_process(self):
        # malformed JSON
        code = lv.run_liveness(self.parent, self.candidate, self.out_p, self.out_c, cp="CP",
                               runner=self._runner(self.pdoc, "not json"))
        self.assertEqual(code, 1)
        # nonzero return code (log still written for parent; candidate skipped or run? parent fails)
        shutil.rmtree(self.tmp); os.makedirs(self.tmp)
        self.parent = write_bundle(os.path.join(self.tmp, "parent_bundle"))
        self.candidate = write_bundle(os.path.join(self.tmp, "candidate_bundle"))
        self.pflags = base_flags(self.parent); self.cflags = base_flags(self.candidate)
        write_bundle(self.parent, self.pflags); write_bundle(self.candidate, self.cflags)
        code = lv.run_liveness(self.parent, self.candidate, self.out_p, self.out_c, cp="CP",
                               runner=self._runner(self.pdoc, self.cdoc, returncodes=(2, 0)))
        self.assertEqual(code, 1)
        self.assertFalse(os.path.exists(self.out_c))
        # wrong error counter in profile
        bad_doc = fx.make_profile(games=20, seed=48100, threads=14)
        bad_doc["byType"]["BUILD_CARD"]["noFiniteMenus"] = 1
        bad_doc["counters"]["noFiniteMenus"] = 1
        os.remove(self.out_p); os.remove(self.log_p)
        code = lv.run_liveness(self.parent, self.candidate, self.out_p, self.out_c, cp="CP",
                               runner=self._runner(self.pdoc, bad_doc))
        self.assertEqual(code, 1)
        # wrong log/JSON cross-check for candidate
        for p in (self.out_p, self.out_c, self.log_p, self.log_c):
            if os.path.exists(p): os.remove(p)
        bad_log = good_log(self.cflags, self.cdoc, self.out_c).replace("totalMenus=", "totalMenus=99", 1)
        # the replace corrupts header field but parsed prefix still has totalMenus=99... -> cross-check fails
        code = lv.run_liveness(self.parent, self.candidate, self.out_p, self.out_c, cp="CP",
                               runner=self._runner(self.pdoc, self.cdoc, candidate_log=bad_log))
        self.assertEqual(code, 1)

    def test_no_overwrite_and_refusals_before_run(self):
        # pre-existing output/log sentinels are never touched and no runner call happens
        for target in (self.out_p, self.out_c, self.log_p, self.log_c):
            with open(target, "w", encoding="utf-8") as fh:
                fh.write("sentinel")
            code = lv.run_liveness(self.parent, self.candidate, self.out_p, self.out_c, cp="CP",
                                   runner=self._runner(self.pdoc, self.cdoc))
            self.assertEqual(code, 1)
            self.assertEqual(open(target, encoding="utf-8").read(), "sentinel")
            self.assertEqual(len(self.calls), 0)
            os.remove(target)
        # locked flags mismatch
        code = lv.run_liveness(self.parent, self.candidate, self.out_p, self.out_c, games=200, cp="CP",
                               runner=self._runner(self.pdoc, self.cdoc))
        self.assertEqual(code, 1)
        self.assertFalse(os.path.exists(self.out_p))
        # bad candidate bundle flags
        bad_root = os.path.join(self.tmp, "bad_candidate")
        bad_flags = base_flags(bad_root); bad_flags.pop("ares.agent.sell")
        write_bundle(bad_root, raw_flags=bad_flags)
        code = lv.run_liveness(self.parent, bad_root, self.out_p, self.out_c, cp="CP",
                               runner=self._runner(self.pdoc, self.cdoc))
        self.assertEqual(code, 1)
        self.assertFalse(os.path.exists(self.out_p) or os.path.exists(self.out_c)
                         or os.path.exists(self.log_p) or os.path.exists(self.log_c))

    def test_declared_profile_explicit_locks(self):
        self.assertTrue(lv.validate_declared_profile(self.pdoc, self.pflags))
        for mut in (lambda d: d.__setitem__("games", 200),
                    lambda d: d.__setitem__("seed", 45100),
                    lambda d: d["counters"].__setitem__("invalidChoiceErrors", 1),
                    lambda d: d["counters"].__setitem__("policyArgmaxMissing", 1)):
            d = copy.deepcopy(self.pdoc)
            mut(d)
            with self.assertRaises(SystemExit):
                lv.validate_declared_profile(d, self.pflags)


if __name__ == "__main__":
    unittest.main()
