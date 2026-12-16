"""Round 22 STANDARD_ACTION probe tests (mini K4 / pilot K16 / full stats-only + VOID mapping)."""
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
import adv_label_common as common  # noqa: E402
import adv_label_probe as probe  # noqa: E402

BASE_DIR = "C:/ares/tmp/coplan22"


def valid_names():
    names = ["x"] * 1282
    names[87] = "mc"
    names[1236] = "hand:cards/10"
    names[1255] = "hand:affordable_cards/10"
    names[997] = "extra:round/40"
    return names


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


def make_row(key, stop_worlds, act_worlds, seat=0, turn=5):
    return {
        "positionKey": int(key), "turn": int(turn), "seat": int(seat), "count": 2,
        "menuIds": [2, 0], "menuFeatures": [[0.0] * 20, [0.0] * 20],
        "deployedChosenIndex": 0, "deployedChosenId": 2, "stopIndex": 1,
        "stopWorlds": list(stop_worlds), "actWorlds": list(act_worlds),
        "worldSeeds": list(range(1, 1 + len(stop_worlds))), "observation": [0.0] * 1282,
        "type": "STANDARD_ACTION",
    }


def make_rows(n, worlds=16, mode="positive", seat_alt=True, turns=True, arrays_differ=True):
    rows = []
    for i in range(n):
        seat = (i % 2) if seat_alt else 0
        turn = (4 if (i % 2 == 0) else 10) if turns else 5
        if mode == "positive":
            stop = [8.0] * (worlds // 2) + [6.0] * (worlds - worlds // 2)
            act = [1.0] * worlds
        elif mode == "negative":
            stop = [1.0] * (worlds // 2) + [2.0] * (worlds - worlds // 2)
            act = [5.0] * worlds
        else:  # mixed halves: sign flips, no majority
            high = [8.0] * (worlds // 2) + [1.0] * (worlds - worlds // 2)
            low = [1.0] * (worlds // 2) + [8.0] * (worlds - worlds // 2)
            if i % 2 == 0:
                stop, act = high, [2.0] * worlds
            else:
                stop, act = low, [5.0] * worlds
        if not arrays_differ:
            act = list(stop)
        rows.append(make_row(4110000 + i, stop, act, seat=seat, turn=turn))
    return rows


class AdvLabelProbeTest(unittest.TestCase):

    def setUp(self):
        os.makedirs(BASE_DIR, exist_ok=True)
        self.tmp = tempfile.mkdtemp(prefix="testadvp_", dir=BASE_DIR)
        self.names = valid_names()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_pilot_go_filter_reject_and_void(self):
        rows = make_rows(210, mode="positive")
        rep, code = probe.analyse(rows, self.names, preflight_doc(0), "pilot", False, 50, 7)
        self.assertEqual((rep["verdict"], code), ("GO", 0))
        self.assertTrue(all(rep["liveness_checks"].values()), rep["liveness_checks"])
        self.assertTrue(all(rep["quality_checks"].values()), rep["quality_checks"])
        self.assertEqual(rep["liveness"]["K"], 16)
        self.assertTrue(rep["liveness_checks"]["selected_worlds_K16"])
        self.assertEqual(rep["liveness_checks"]["selected_worlds_K16"], True)
        self.assertEqual(rep["policy_stop_counters"]["baseline_mode"], "preflight_zero_consistency")
        self.assertIn("saturation", rep)
        self.assertIn("deployed_kind_counts", rep)

        neg = make_rows(210, mode="negative")
        rep, code = probe.analyse(neg, self.names, preflight_doc(0), "pilot", False, 50, 7)
        self.assertEqual((rep["verdict"], code), ("FILTER_REJECT", 3))
        self.assertTrue(all(rep["liveness_checks"].values()))
        self.assertFalse(rep["quality_checks"]["positive_stop_share_ge_0.20"])

        mixed = make_rows(210, mode="mixed")
        rep, code = probe.analyse(mixed, self.names, preflight_doc(0), "pilot", False, 50, 7)
        self.assertEqual((rep["verdict"], code), ("FILTER_REJECT", 3))
        self.assertFalse(rep["quality_checks"]["split_half_sign_agreement_ge_0.60"])

        # liveness failures are VOID
        for bad in (make_rows(199, mode="positive"), make_rows(200, mode="positive", seat_alt=False),
                    make_rows(200, mode="positive", turns=False),
                    make_rows(200, mode="positive", arrays_differ=False)):
            rep, code = probe.analyse(bad, self.names, preflight_doc(0), "pilot", False, 50, 7)
            self.assertEqual((rep["verdict"], code), ("VOID", 1))
        # K mismatch is ValidationError -> VOID via main; in analyse directly it raises
        with self.assertRaises(common.ValidationError):
            probe.analyse(make_rows(200, worlds=4, mode="positive"), self.names, preflight_doc(0), "pilot", False, 50, 7)
        with self.assertRaises(common.ValidationError):
            probe.analyse(rows, self.names, preflight_doc(0), "mini", False, 50, 7)
        with self.assertRaises(common.ValidationError):
            probe.analyse(make_rows(24, worlds=4, mode="positive"), self.names, preflight_doc(0), "pilot", False, 50, 7)

    def test_mini_pass_mini_k4_and_void(self):
        rows = make_rows(30, worlds=4, mode="negative")
        rep, code = probe.analyse(rows, self.names, preflight_doc(0), "mini", False, 50, 7)
        self.assertEqual((rep["verdict"], code), ("PASS_MINI", 0))
        self.assertFalse(rep["quality_checks"]["positive_stop_share_ge_0.20"])
        self.assertTrue(rep["liveness_checks"]["selected_worlds_K4"])
        rep, code = probe.analyse(make_rows(23, worlds=4, mode="positive"), self.names, preflight_doc(0), "mini", False, 50, 7)
        self.assertEqual((rep["verdict"], code), ("VOID", 1))
        rep, code = probe.analyse(make_rows(24, worlds=4, mode="positive", seat_alt=False), self.names,
                                  preflight_doc(0), "mini", False, 50, 7)
        self.assertEqual((rep["verdict"], code), ("VOID", 1))
        # arrays_differ floor 0.05 for mini: all identical -> fail
        rep, code = probe.analyse(make_rows(30, worlds=4, mode="positive", arrays_differ=False), self.names,
                                  preflight_doc(0), "mini", False, 50, 7)
        self.assertEqual((rep["verdict"], code), ("VOID", 1))

    def test_full_stats_only_pass_and_void(self):
        rows = make_rows(700, mode="negative")
        rep, code = probe.analyse(rows, self.names, preflight_doc(0), "full", True, 50, 7)
        self.assertEqual((rep["verdict"], code), ("PASS_STATS", 0))
        self.assertFalse(rep["quality_checks"]["positive_stop_share_ge_0.20"])
        rep, code = probe.analyse(make_rows(639, mode="negative"), self.names, preflight_doc(0), "full", True, 50, 7)
        self.assertEqual((rep["verdict"], code), ("VOID", 1))
        # stats-only on pilot ignores quality bars
        rep, code = probe.analyse(make_rows(210, mode="negative"), self.names, preflight_doc(0), "pilot", True, 50, 7)
        self.assertEqual((rep["verdict"], code), ("PASS_STATS", 0))

    def test_verdict_truth_table_and_names_and_preflight_validation(self):
        live_ok = {"a": True}
        live_bad = {"a": False}
        qual_ok = {"q": True}
        qual_bad = {"q": False}
        self.assertEqual(probe.verdict_from_checks(live_ok, qual_ok, "pilot", False), ("GO", 0))
        self.assertEqual(probe.verdict_from_checks(live_ok, qual_bad, "pilot", False), ("FILTER_REJECT", 3))
        self.assertEqual(probe.verdict_from_checks(live_bad, qual_ok, "pilot", False), ("VOID", 1))
        self.assertEqual(probe.verdict_from_checks(live_ok, qual_bad, "pilot", True), ("PASS_STATS", 0))
        self.assertEqual(probe.verdict_from_checks(live_ok, qual_bad, "full", True), ("PASS_STATS", 0))
        self.assertEqual(probe.verdict_from_checks(live_ok, qual_bad, "mini", False), ("PASS_MINI", 0))
        self.assertEqual(probe.verdict_from_checks(live_bad, qual_bad, "mini", False), ("VOID", 1))
        bad = list(self.names)
        bad[87] = "wrong"
        with self.assertRaises(common.ValidationError):
            probe.validate_names(bad)
        with self.assertRaises(common.ValidationError):
            probe.validate_names(self.names[:-1])
        with self.assertRaises(common.ValidationError):
            probe.analyse(make_rows(210, mode="positive"), self.names,
                          dict(preflight_doc(0), type="wrong"), "pilot", False, 50, 7)
        with self.assertRaises(common.ValidationError):
            probe.expected_worlds_for("unknown")

    def test_path_guard_out_refusal_main_void_and_no_torch_import(self):
        self.assertNotIn("torch", sys.modules)
        out = os.path.join(self.tmp, "exists.json")
        with open(out, "w", encoding="utf-8") as handle:
            handle.write("precious")
        with self.assertRaises(SystemExit):
            probe.check_out_path("relative.json")
        with self.assertRaises(SystemExit):
            probe.check_out_path("D:/ares/tmp/x.json")
        rows_path = os.path.join(self.tmp, "rows.json")
        with open(rows_path, "w", encoding="utf-8") as handle:
            json.dump(make_rows(210, mode="positive"), handle)
        names_path = os.path.join(self.tmp, "names.json")
        with open(names_path, "w", encoding="utf-8") as handle:
            json.dump(self.names, handle)
        pre_path = os.path.join(self.tmp, "preflight.json")
        with open(pre_path, "w", encoding="utf-8") as handle:
            json.dump(preflight_doc(0), handle)
        argv = ["adv_label_probe.py", "--stage", "pilot", "--rows", rows_path, "--names", names_path,
                "--preflight", pre_path, "--out", out, "--bootstrap", "20", "--seed", "7"]
        with mock.patch.object(sys, "argv", argv):
            self.assertEqual(probe.main(), 1)
        with open(out, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "precious")
        badrows = os.path.join(self.tmp, "bad.json")
        with open(badrows, "w", encoding="utf-8") as handle:
            json.dump([{"positionKey": 1}], handle)
        out2 = os.path.join(self.tmp, "new_out.json")
        argv2 = ["adv_label_probe.py", "--stage", "pilot", "--rows", badrows, "--names", names_path,
                 "--preflight", pre_path, "--out", out2]
        with mock.patch.object(sys, "argv", argv2):
            self.assertEqual(probe.main(), 1)
        self.assertNotIn("torch", sys.modules)


if __name__ == "__main__":
    unittest.main()
