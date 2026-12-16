"""Round 23 vstop_common tests."""
import copy
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import vstop_common as common  # noqa: E402
import vstop_fixtures as fx  # noqa: E402


class VStopCommonTest(unittest.TestCase):

    def test_validate_labels_accepts_valid_and_rejects_bad(self):
        doc = fx.make_doc(3, 3, 3)
        common.validate_labels(doc)
        bad = fx.make_doc(3, 3, 3)
        bad["type"] = "wrong"
        with self.assertRaises(common.ValidationError):
            common.validate_labels(bad)
        bad = fx.make_doc(3, 3, 3)
        bad["counters"]["missingScores"] = 1
        with self.assertRaises(common.ValidationError):
            common.validate_labels(bad)
        bad = fx.make_doc(3, 3, 3)
        bad["counters"]["eligibleMenus"] += 1
        with self.assertRaises(common.ValidationError):
            common.validate_labels(bad)
        bad = fx.make_doc(3, 3, 3)
        bad["rows"][0]["gap"] += 1.0
        with self.assertRaises(common.ValidationError):
            common.validate_labels(bad)
        bad = fx.make_doc(3, 3, 3)
        bad["rows"][0]["labelStop"] = not bad["rows"][0]["labelStop"]
        with self.assertRaises(common.ValidationError):
            common.validate_labels(bad)
        bad = fx.make_doc(3, 3, 3)
        bad["rows"][0]["menuIds"] = [10, 11]
        with self.assertRaises(common.ValidationError):
            common.validate_labels(bad)
        bad = fx.make_doc(3, 3, 3)
        bad["rows"][0]["bestActIndex"] = 0
        bad["rows"][0]["bestActId"] = 0
        with self.assertRaises(common.ValidationError):
            common.validate_labels(bad)
        bad = fx.make_doc(3, 3, 3)
        bad["rows"][0]["observation"] = [0.0] * 1281
        with self.assertRaises(common.ValidationError):
            common.validate_labels(bad)
        bad = fx.make_doc(3, 3, 3)
        bad["rows"][0]["menuFeatures"] = [[0.0] * 19, [0.0] * 19]
        with self.assertRaises(common.ValidationError):
            common.validate_labels(bad)
        bad = fx.make_doc(3, 3, 3)
        bad["rows"][0]["rawStopScore"] = float("nan")
        with self.assertRaises(common.ValidationError):
            common.validate_labels(bad)
        bad = fx.make_doc(3, 3, 3)
        bad["blueGap"]["available"] = False
        with self.assertRaises(common.ValidationError):
            common.validate_labels(bad)
        bad = fx.make_doc(3, 3, 3)
        bad["blueGap"] = {"available": False, "rankedMenus": 0, "rawStopGapMenus": 0, "matchedStopGapMenus": 0,
                          "raw": None, "matched": None}
        bad["counters"]["blueRankedMenus"] = 0
        bad["counters"]["blueStopGapMenus"] = 0
        common.validate_labels(bad)

    def test_label_from_gap_and_raw(self):
        self.assertEqual(common.label_from_gap(1.0, 0.0), 0)
        self.assertEqual(common.label_from_gap(0.0, 0.0), 0)  # strict tie ACT
        self.assertEqual(common.label_from_gap(-1.0, 0.0), 1)
        self.assertEqual(common.label_from_raw(5.0, 10.0), 1)
        self.assertEqual(common.label_from_raw(10.0, 10.0), 0)

    def test_split_key_masking_boundaries_manifest_and_disjointness(self):
        d = fx.make_doc(8, 8, 8)
        rows = d["rows"]
        splits = common.split_indices(rows)
        games = {k: {rows[int(i)]["gameKey"] for i in v} for k, v in splits.items()}
        self.assertEqual(games["train"] & games["val"], set())
        self.assertEqual(games["train"] & games["test"], set())
        self.assertEqual(games["val"] & games["test"], set())
        m1 = common.split_manifest(rows)
        m2 = common.split_manifest(rows)
        self.assertEqual(m1, m2)
        self.assertEqual(len(m1["sha256"]), 64)
        common.check_manifest_equal(m1, m2)
        with self.assertRaises(common.ValidationError):
            common.check_manifest_equal(m1, dict(m1, sha256="0" * 64))
        # explicit masking arithmetic
        g = 43100001
        u = g & 0xFFFFFFFFFFFFFFFF
        self.assertEqual(common.split_key(g), ((u * 2654435761) & 0xFFFFFFFFFFFFFFFF) % 1000)
        big = (1 << 63) + 12345
        self.assertEqual(common.split_key(big), (((big & 0xFFFFFFFFFFFFFFFF) * 2654435761) & 0xFFFFFFFFFFFFFFFF) % 1000)
        with self.assertRaises(common.ValidationError):
            common.split_key(0)
        # find keys hitting bucket boundaries via the exact helper
        buckets = {}
        for k in range(1, 100000):
            b = common.split_key(k)
            if b in (0, 599, 600, 799, 800, 999) and b not in buckets:
                buckets[b] = k
            if len(buckets) == 6:
                break
        if 599 in buckets and 600 in buckets and 799 in buckets and 800 in buckets and 999 in buckets:
            self.assertEqual(common.split_name(buckets[799]), "val")
            self.assertEqual(common.split_name(buckets[800]), "test")
            self.assertEqual(common.split_name(buckets[599]), "train")
            self.assertEqual(common.split_name(buckets[600]), "val")
            self.assertEqual(common.split_name(buckets[999]), "test")
            self.assertEqual(common.split_name(buckets[0]), "train")

    def test_label_metrics_and_preflight_and_paths(self):
        doc = fx.make_doc(10, 6, 6, stop_frac=0.5)
        rows = doc["rows"]
        m = common.label_metrics(rows)
        self.assertEqual(m["rows"], len(rows))
        self.assertIn("matched_gap", m)
        self.assertIn("raw_gap", m)
        self.assertEqual(m["stop_labels"] + m["act_labels"], len(rows))
        self.assertGreater(m["stop_share"], 0.0)
        self.assertEqual(m["seats"]["0"] + m["seats"]["1"], len(rows))
        policy = common.validate_preflight(fx.preflight_doc(0, 100))
        self.assertEqual(policy["tolerance"], 0.01)
        policy2 = common.validate_preflight(fx.preflight_doc(2, 100))
        self.assertAlmostEqual(policy2["tolerance"], 0.04)
        with self.assertRaises(common.ValidationError):
            common.validate_preflight({"type": "wrong"})
        with self.assertRaises(SystemExit):
            common.check_c_out("relative.json")
        with self.assertRaises(SystemExit):
            common.check_c_out("D:/x.json")
        with self.assertRaises(SystemExit):
            common.check_c_out("C:/ares/tmp/coplan23/../x.json")
        self.assertTrue(common.check_c_out("C:/ares/tmp/coplan23/vstop_labels.json").startswith("C:/"))


if __name__ == "__main__":
    unittest.main()
