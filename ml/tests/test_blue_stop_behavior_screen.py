"""Round 29 blue STOP held-out behavior screen tests (mocked subprocess, no JVM)."""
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
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import blue_stop_common as common  # noqa: E402
import blue_stop_behavior_screen as mod  # noqa: E402
import blue_stop_fixtures as fx  # noqa: E402
import decision_audit_common as audit  # noqa: E402


def make_profile(games=200, seed=49150, threads=14, blue_deployed=24, blue_policy=0,
                 pick_seats=(50, 50), bad_error=False):
    by_type = {}
    for t in audit.PROFILE_TYPES:
        path = "direct" if t in audit.DIRECT_PATH_TYPES else "search"
        menus = 100
        count1 = 0
        count_ge2 = 100
        ranked = 0 if path == "direct" else 100
        unranked = count_ge2 - ranked
        if t == "PERFORM_BLUE_ACTION":
            policy_stop = blue_policy
            deployed_stop = blue_deployed
            top1_stop = blue_deployed
            top1_equal = blue_deployed
        elif t == "MULLIGAN":
            policy_stop = 0
            deployed_stop = 10
            top1_stop = 10
            top1_equal = 10
        elif t in ("STANDARD_ACTION", "BUILD_CARD", "SELL_CARDS", "SELL_CARDS_LAST_ROUND"):
            policy_stop = 0
            deployed_stop = 0
            top1_stop = 0
            top1_equal = 0
        else:
            policy_stop = deployed_stop = top1_stop = top1_equal = 0
        gap_menus = 0 if path == "direct" else 100
        buckets = {b: 0 for b in audit.GAP_BUCKETS}
        if gap_menus > 0:
            buckets["0_50"] = gap_menus
        seats = pick_seats if t == "PICK_PHASE" else (50, 50)
        entry = {
            "selectionPath": path, "menus": menus, "count1Menus": count1, "countGe2Menus": count_ge2,
            "policyArgmaxEqualsDeployedMenus": menus, "policyArgmaxDiffersDeployedMenus": 0,
            "rankedMenus": ranked, "unrankedMenus": unranked, "noFiniteMenus": 0, "singleFiniteMenus": 0,
            "stopIdMenus": count_ge2 if t in audit.STOP_TYPES else 0,
            "policyStopMenus": policy_stop, "deployedStopMenus": deployed_stop,
            "top1StopMenus": top1_stop, "top1EqualsDeployedMenus": top1_equal,
            "gapBucketCounts": buckets, "gapMenus": gap_menus,
            "lowConfMenus": buckets["0_50"],
            "gapSum": 0 if gap_menus > 0 else None,
            "gapMin": 0 if gap_menus > 0 else None,
            "gapMax": 0 if gap_menus > 0 else None,
            "seats": {"0": seats[0], "1": seats[1]},
            "turnBands": {"turn_le_8": 40, "turn_9_14": 40, "turn_ge_15": 20},
        }
        if t == "STANDARD_ACTION":
            entry["policyArgmaxIdHistogram"] = {"0": 100}
            entry["deployedIdHistogram"] = {"0": 100}
        by_type[t] = entry
    total_menus = sum(v["menus"] for v in by_type.values())
    count_ge2 = sum(v["countGe2Menus"] for v in by_type.values())
    ranked = sum(v["rankedMenus"] for v in by_type.values())
    unranked = sum(v["unrankedMenus"] for v in by_type.values())
    direct = sum(v["countGe2Menus"] for t, v in by_type.items() if t in audit.DIRECT_PATH_TYPES)
    published = sum(v["rankedMenus"] for t, v in by_type.items() if t in audit.SEARCH_PATH_TYPES)
    counters = {
        "totalMenus": total_menus, "otherMenus": 0, "countGe2Menus": count_ge2,
        "searchPublishedMenus": published, "directPathMenus": direct, "rankedMenus": ranked,
        "unrankedMenus": unranked, "noFiniteMenus": 0, "singleFiniteMenus": 0,
        "policyArgmaxMissing": 0, "invalidChoiceErrors": 0, "missingAfterChoiceErrors": 0,
        "nonFiniteErrors": 1 if bad_error else 0,
    }
    return {"type": "decprofile", "schema": "decprofile_v1", "games": games, "seed": seed,
            "threads": threads, "counters": counters, "byType": by_type}


def make_log(flags, games, seed):
    lines = ["[CONFIG] %s=%s" % (k, flags[k]) for k in sorted(flags)]
    lines.append("[CONFIG] args=--mode decprofile --games %d --threads 14 --seed %d" % (games, seed))
    lines.append("[SEARCH] one-ply on")
    lines.append("[POLICY] models=14 from " + flags["ares.agent.models"])
    lines.append("[DECPROFILE] schema=decprofile_v1 games=%d seed=%d totalMenus=1300"
                 % (games, seed))
    return "\n".join(lines) + "\n"


class FakeRunner:
    def __init__(self, profiles, logs):
        self.profiles = list(profiles)
        self.logs = list(logs)
        self.cmds = []

    def __call__(self, cmd, **kwargs):
        self.cmds.append(cmd)
        out = cmd[cmd.index("--out") + 1]
        profile = self.profiles.pop(0)
        log = self.logs.pop(0)
        fx.write_json(out, profile)
        return SimpleNamespace(returncode=0, stdout=log)


class BehaviorScreenTest(unittest.TestCase):
    def setUp(self):
        os.makedirs(common.PREFIX, exist_ok=True)
        self.dir = tempfile.mkdtemp(dir=common.PREFIX, prefix="test_behavior_")
        self.flags = fx.make_flags()
        self.parent = os.path.join(self.dir, "parent")
        self.cand = os.path.join(self.dir, "cand")
        os.makedirs(self.parent)
        os.makedirs(self.cand)
        fx.write_json(os.path.join(self.parent, "RUN.json"), {"flags": self.flags})
        fx.write_json(os.path.join(self.cand, "RUN.json"), {"flags": self.flags})

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def run_case(self, cand_profile, parent_profile=None):
        pp = parent_profile or make_profile()
        runner = FakeRunner([pp, cand_profile], [make_log(self.flags, 200, 49150),
                                                 make_log(self.flags, 200, 49150)])
        out_p = os.path.join(self.dir, "bp.json")
        out_c = os.path.join(self.dir, "bc.json")
        out = os.path.join(self.dir, "screen.json")
        report, code = mod.run_screen(self.parent, self.cand, 200, 14, 49150, out_p, out_c, out,
                                      runner=runner, cp="cp")
        return report, code, out_p, out_c, out

    def test_pass_report_keys_and_live_change(self):
        cand = make_profile(blue_deployed=30, blue_policy=30, pick_seats=(60, 40))
        report, code, out_p, out_c, out = self.run_case(cand)
        self.assertEqual(("PASS", 0), (report["verdict"], code))
        self.assertEqual(
            {"type", "schema", "verdict", "code", "params", "parent_blue", "candidate_blue",
             "deployed_stop_delta", "per_type_deltas", "live_change_beyond_policy_counter",
             "checks", "manifest", "hashes"}, set(report.keys()))
        self.assertEqual({"PERFORM_BLUE_ACTION", "PICK_PHASE", "MULLIGAN"}, set(report["per_type_deltas"]))
        self.assertEqual(6, report["deployed_stop_delta"])
        self.assertTrue(report["live_change_beyond_policy_counter"])
        self.assertTrue(all(report["checks"].values()))

    def test_fail_inert_and_void(self):
        cand = make_profile(blue_deployed=24, blue_policy=30)
        report, code, *_ = self.run_case(cand)
        self.assertEqual(("FAIL_INERT", 3), (report["verdict"], code))
        self.assertFalse(report["live_change_beyond_policy_counter"])
        self.assertTrue(report["checks"]["candidate_blue_policy_stop_ge_20"])
        # VOID: bad profile error counter -> main returns 1, no report
        cand_bad = make_profile(bad_error=True)
        out_p = os.path.join(self.dir, "bp.json")
        out_c = os.path.join(self.dir, "bc.json")
        out = os.path.join(self.dir, "void.json")
        runner = FakeRunner([make_profile(), cand_bad],
                            [make_log(self.flags, 200, 49150), make_log(self.flags, 200, 49150)])
        with mock.patch.object(sys, "argv", [
                "x", "--parent", self.parent, "--candidate", self.cand, "--games", "200",
                "--threads", "14", "--seed", "49150", "--out-parent", out_p,
                "--out-candidate", out_c, "--out", out]):
            with mock.patch.object(mod.subprocess, "run", runner):
                code = mod.main()
        self.assertEqual(1, code)
        self.assertFalse(os.path.exists(out))
        with self.assertRaises(SystemExit):
            mod.check_output_paths("C:/tmp/outside.json")


if __name__ == "__main__":
    unittest.main()
