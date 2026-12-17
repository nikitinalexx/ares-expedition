"""Round 29 blue STOP label probe tests."""
import copy
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import blue_stop_common as common  # noqa: E402
import blue_stop_fixtures as fx  # noqa: E402
import blue_stop_probe as mod  # noqa: E402
import vstop_fixtures as vfx  # noqa: E402


def make_go_doc(per_split=2000, stop_pattern=2):
    rows = []
    pos = 500000001
    spec = {"train": 49500001, "val": 49600001, "test": 49700001}
    for split_name in ("train", "val", "test"):
        keys = fx.keys_for_split(split_name, max(1, (per_split + 9) // 10), spec[split_name])
        for i in range(per_split):
            label = (i % stop_pattern) == 0 if stop_pattern > 0 else False
            row = fx.make_label_row(pos, keys[i % len(keys)], label,
                                    turn=5 if i % 2 == 0 else 10, seat=i % 2)
            # share constant arrays to keep the 6000-row fixture light
            row["observation"] = fx.ZERO_OBS
            row["menuFeatures"] = fx.ZERO_FEATS2
            rows.append(row)
            pos += 1
    n_stop = sum(1 for r in rows if r["labelStop"])
    counters = {
        "count1StopOnlyMenus": 10, "countGe2Menus": len(rows), "eligibleMenus": len(rows),
        "rowsWritten": len(rows), "unscoredActMenus": 0, "malformedStopMenus": 0,
        "policyStopMenus": 0, "deployedStopMenus": n_stop, "freeBlueActionRows": 0,
        "stopLabels": n_stop, "actLabels": len(rows) - n_stop, "missingScores": 0,
        "invalidRows": 0, "policyArgmaxMismatch": 0, "deployedLabelMismatch": 0,
    }
    return {"type": "bluestop", "schema": "bluestop_v1", "games": 200, "seed": 49100,
            "threads": 14, "counters": counters, "rows": rows}


class ProbeTest(unittest.TestCase):
    def setUp(self):
        os.makedirs(common.PREFIX, exist_ok=True)
        self.dir = tempfile.mkdtemp(dir=common.PREFIX, prefix="test_probe_")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_locked_floors_and_go_report(self):
        self.assertEqual(6000, mod.MIN_ROWS)
        self.assertEqual(100, mod.MIN_TOTAL_STOP)
        doc = make_go_doc()
        names = vfx.valid_names()
        report, code, early = mod.analyse(doc, names, "labels.json", "sha", "names.json", "nsha")
        self.assertIsNone(early)
        self.assertEqual(("GO", 0), (report["verdict"], code))
        self.assertEqual(
            {"type", "schema", "verdict", "code", "labels_path", "file_sha256", "rows",
             "liveness_checks", "contrast_checks", "counters", "metrics", "split_manifest", "hashes"},
            set(report.keys()))
        self.assertEqual(list(mod.liveness_checks(doc)[0].keys()),
                         list(report["liveness_checks"].keys()))
        self.assertTrue(all(report["contrast_checks"].values()))

    def test_void_liveness_and_filter_reject_contrast(self):
        doc = make_go_doc(per_split=10)
        report, code, early = mod.analyse(doc, vfx.valid_names())
        self.assertEqual((None, 1), (report, code))
        self.assertIsNotNone(early)
        doc = make_go_doc(per_split=2000, stop_pattern=2)
        # make stop share >0.85 -> contrast fail -> FILTER_REJECT valid report
        for i, row in enumerate(doc["rows"]):
            row["labelStop"] = True
            row["deployedIsStop"] = True
            row["deployedId"] = common.STOP_ID
            row["deployedIndex"] = row["stopIndex"]
            row["gap"] = -1.0
            row["gapRaw"] = -1.0
            row["bestActScore"] = -1.0
        doc["counters"]["stopLabels"] = len(doc["rows"])
        doc["counters"]["actLabels"] = 0
        doc["counters"]["deployedStopMenus"] = len(doc["rows"])
        report, code, early = mod.analyse(doc, vfx.valid_names())
        self.assertIsNone(early)
        self.assertEqual(("FILTER_REJECT", 3), (report["verdict"], code))
        self.assertFalse(report["contrast_checks"]["stop_share_0.01_0.85"])

    def test_main_void_writes_no_output_and_refuses_existing(self):
        labels = os.path.join(self.dir, "labels.json")
        names = os.path.join(self.dir, "names.json")
        out = os.path.join(self.dir, "probe.json")
        fx.write_json(labels, make_go_doc(per_split=5))
        fx.write_json(names, vfx.valid_names())
        argv = ["x", "--labels", labels, "--names", names, "--out", out]
        with mock.patch.object(sys, "argv", argv):
            self.assertEqual(1, mod.main())
        self.assertFalse(os.path.exists(out))
        with open(out, "w", encoding="utf-8") as handle:
            handle.write("x")
        with mock.patch.object(sys, "argv", argv):
            self.assertEqual(1, mod.main())


if __name__ == "__main__":
    unittest.main()
