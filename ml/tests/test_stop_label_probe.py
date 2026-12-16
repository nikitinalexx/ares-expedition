"""Round 21 stop label probe tests (liveness VOID vs quality FILTER_REJECT vs GO/PASS_STATS)."""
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
import stop_label_common as common  # noqa: E402
import stop_label_probe as probe  # noqa: E402

BASE_DIR = "C:/ares/tmp/coplan21"


def valid_names():
    names = ["x"] * 1282
    names[87] = "mc"
    names[1236] = "hand:cards/10"
    names[1255] = "hand:affordable_cards/10"
    names[997] = "extra:round/40"
    return names


def make_row(key, stop_worlds, act_worlds, seat=0, turn=5):
    return {
        "positionKey": int(key), "turn": int(turn), "seat": int(seat), "count": 2,
        "menuIds": [10, 65535], "menuFeatures": [[0.0] * 269, [0.0] * 269],
        "deployedChosenIndex": 0, "deployedChosenId": 10, "stopIndex": 1,
        "stopWorlds": list(stop_worlds), "actWorlds": list(act_worlds),
        "worldSeeds": list(range(1, 1 + len(stop_worlds))), "observation": [0.0] * 1282,
        "type": "BUILD_CARD",
    }


def make_rows(n=210, positive=True, seat_alt=True, turns=True, stop_override=None, act_override=None):
    rows = []
    for i in range(n):
        seat = (i % 2) if seat_alt else 0
        turn = (4 if (i % 2 == 0) else 10) if turns else 5
        if positive:
            if i % 2 == 0:
                stop = [8.0, 2.0, 4.0, 0.0, 8.0, 2.0, 4.0, 0.0]
            else:
                stop = [7.0, 3.0, 4.0, 0.0, 7.0, 3.0, 4.0, 0.0]
            act = [1.0] * 8
        else:
            stop = [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0]
            act = [2.0] * 8
        if stop_override is not None:
            stop = stop_override
        if act_override is not None:
            act = act_override
        rows.append(make_row(3910000 + i, stop, act, seat=seat, turn=turn))
    return rows


class StopLabelProbeTest(unittest.TestCase):

    def setUp(self):
        os.makedirs(BASE_DIR, exist_ok=True)
        self.tmp = tempfile.mkdtemp(prefix="testprobe_", dir=BASE_DIR)
        self.names = valid_names()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_go_when_liveness_and_quality_pass(self):
        rows = make_rows(210, positive=True)
        rep, code = probe.analyse(rows, self.names, SimpleNamespace(stats_only=False, bootstrap=50, seed=7))
        self.assertEqual(code, 0)
        self.assertEqual(rep["verdict"], "GO")
        self.assertTrue(all(rep["liveness_checks"].values()), rep["liveness_checks"])
        self.assertTrue(all(rep["quality_checks"].values()), rep["quality_checks"])
        self.assertGreaterEqual(rep["diagnostics"]["split_half_sign_agreement"], 0.60)
        self.assertGreaterEqual(rep["diagnostics"]["positive_stop_share_delta_gt_2_both_halves"], 0.20)
        self.assertEqual(rep["seats"]["0"]["rows"], 105)
        self.assertEqual(rep["seats"]["1"]["rows"], 105)

    def test_only_quality_failure_is_filter_reject_exit3(self):
        rows = make_rows(210, positive=False)
        rep, code = probe.analyse(rows, self.names, SimpleNamespace(stats_only=False, bootstrap=50, seed=7))
        self.assertEqual(code, 3)
        self.assertEqual(rep["verdict"], "FILTER_REJECT")
        self.assertTrue(all(rep["liveness_checks"].values()))
        self.assertFalse(rep["quality_checks"]["positive_stop_share_ge_0.20"])

    def test_liveness_failures_are_void_exit1(self):
        # too few rows
        rows = make_rows(199)
        rep, code = probe.analyse(rows, self.names, SimpleNamespace(stats_only=False, bootstrap=50, seed=7))
        self.assertEqual(code, 1)
        self.assertEqual(rep["verdict"], "VOID")
        # missing seat 1
        rows = make_rows(200, seat_alt=False)
        rep, code = probe.analyse(rows, self.names, SimpleNamespace(stats_only=False, bootstrap=50, seed=7))
        self.assertEqual((rep["verdict"], code), ("VOID", 1))
        # early/late turn floors each >=50: all turns 5 fails both
        rows = make_rows(200, turns=False)
        rep, code = probe.analyse(rows, self.names, SimpleNamespace(stats_only=False, bootstrap=50, seed=7))
        self.assertEqual((rep["verdict"], code), ("VOID", 1))
        # arrays identical on all states fails arrays differ >=10%
        rows = make_rows(200, stop_override=[1] * 8, act_override=[1] * 8)
        rep, code = probe.analyse(rows, self.names, SimpleNamespace(stats_only=False, bootstrap=50, seed=7))
        self.assertEqual((rep["verdict"], code), ("VOID", 1))
        self.assertFalse(rep["liveness_checks"]["arrays_differ_ge_0.10"])

    def test_stats_only_pass_ignores_quality_and_void_on_liveness(self):
        rows = make_rows(700, positive=False)
        rep, code = probe.analyse(rows, self.names, SimpleNamespace(stats_only=True, bootstrap=50, seed=7))
        self.assertEqual((rep["verdict"], code), ("PASS_STATS", 0))
        self.assertFalse(rep["quality_checks"]["positive_stop_share_ge_0.20"])
        # full rows floor 640; stats-only with only 210 is VOID
        rows = make_rows(210, positive=True)
        rep, code = probe.analyse(rows, self.names, SimpleNamespace(stats_only=True, bootstrap=50, seed=7))
        self.assertEqual((rep["verdict"], code), ("VOID", 1))

    def test_verdict_truth_table_and_names_validation(self):
        live_ok = {"a": True}
        live_bad = {"a": False}
        qual_ok = {"q": True}
        qual_bad = {"q": False}
        self.assertEqual(probe.verdict_from_checks(live_ok, qual_ok, False), ("GO", 0))
        self.assertEqual(probe.verdict_from_checks(live_ok, qual_bad, False), ("FILTER_REJECT", 3))
        self.assertEqual(probe.verdict_from_checks(live_bad, qual_ok, False), ("VOID", 1))
        self.assertEqual(probe.verdict_from_checks(live_bad, qual_bad, True), ("VOID", 1))
        self.assertEqual(probe.verdict_from_checks(live_ok, qual_bad, True), ("PASS_STATS", 0))
        bad = list(self.names)
        bad[87] = "wrong"
        with self.assertRaises(common.ValidationError):
            probe.validate_names(bad)
        with self.assertRaises(common.ValidationError):
            probe.validate_names(self.names[:-1])

    def test_validation_errors_are_void_and_feature_strata_finite(self):
        rows = make_rows(10)
        rows[0]["deployedChosenId"] = 65535
        with self.assertRaises(common.ValidationError):
            common.validate_rows(rows, expected_worlds=8)
        # out existing refused preserving sentinel; non-C: refused
        out = os.path.join(self.tmp, "exists.json")
        with open(out, "w", encoding="utf-8") as handle:
            handle.write("precious")
        with self.assertRaises(SystemExit):
            with mock.patch.object(sys, "argv", ["stop_label_probe.py", "--rows", "x", "--names", "y", "--out", out]):
                probe.main()
        with open(out, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "precious")
        with self.assertRaises(SystemExit):
            probe.check_c_path("relative.json")
        with self.assertRaises(SystemExit):
            probe.check_c_path("D:/ares/tmp/x.json")

    def test_main_invalid_rows_returns_void_exit1(self):
        labels = os.path.join(self.tmp, "bad.json")
        with open(labels, "w", encoding="utf-8") as handle:
            json.dump([{"positionKey": 1}], handle)
        names = os.path.join(self.tmp, "names.json")
        with open(names, "w", encoding="utf-8") as handle:
            json.dump(self.names, handle)
        out = os.path.join(self.tmp, "out.json")
        with mock.patch.object(sys, "argv", ["stop_label_probe.py", "--rows", labels, "--names", names,
                                             "--out", out, "--bootstrap", "20", "--seed", "7"]):
            code = probe.main()
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
