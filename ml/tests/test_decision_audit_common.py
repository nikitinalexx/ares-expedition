"""Round 25 decision_audit_common tests (no torch, no frozen-dir writes)."""
import copy
import json
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import decision_audit_common as common  # noqa: E402
import audit_fixtures as fx  # noqa: E402


class DecisionAuditCommonTest(unittest.TestCase):

    def test_constants_stop_ids_and_names_scales(self):
        self.assertEqual(len(common.PROFILE_TYPES), 13)
        self.assertEqual(common.DIRECT_PATH_TYPES, frozenset({"PICK_CORPORATION", "BUILD_PAYMENT", "BUILD_INPUT", "BLUE_INPUT"}))
        self.assertEqual(set(common.STOP_ID_BY_TYPE.keys()), set(common.STOP_TYPES))
        self.assertEqual(common.STOP_ID_BY_TYPE["STANDARD_ACTION"], 0)
        for t in common.STOP_TYPES:
            if t != "STANDARD_ACTION":
                self.assertEqual(common.STOP_ID_BY_TYPE[t], 65535)
        self.assertEqual(common.INTERNAL_INPUT_STOP_IDS["BUILD_INPUT"], 0xFFF7)
        names = ["x"] * 1282
        for idx, want in common.REQUIRED_NAMES.items():
            names[idx] = want
        self.assertTrue(common.verify_names(names))
        bad = list(names)
        bad[87] = "wrong"
        with self.assertRaises(common.ValidationError):
            common.verify_names(bad)
        scales = [1.0] * 1282
        for idx, sc in common.SCALES.items():
            scales[idx] = sc
        self.assertTrue(common.verify_scales(scales))
        scales[87] = 999.0
        with self.assertRaises(common.ValidationError):
            common.verify_scales(scales)

    def test_validate_profile_accepts_valid_and_rejects_bad(self):
        profile = fx.make_profile()
        self.assertTrue(common.validate_profile(profile) is profile)
        for mut in (
                lambda p: p["byType"]["BUILD_CARD"].__setitem__("selectionPath", "direct"),
                lambda p: p["byType"]["DRAFT_CARDS"].__setitem__("stopIdMenus", 1),
                lambda p: p["byType"]["BUILD_CARD"].__setitem__("menus", 12001),
                lambda p: p["byType"]["BUILD_CARD"]["gapBucketCounts"].__setitem__("lt0", 1),
                lambda p: p["counters"].__setitem__("nonFiniteErrors", 1),
                lambda p: p.__setitem__("seed", 1),
                lambda p: p["byType"]["SELL_CARDS"].__setitem__("menus", 10),
                lambda p: p["byType"]["BUILD_CARD"].__setitem__("gapMin", None),
                lambda p: p["byType"]["STANDARD_ACTION"].__setitem__("policyArgmaxEqualsDeployedMenus", 0),
        ):
            p = fx.make_profile()
            mut(p)
            with self.assertRaises(common.ValidationError):
                common.validate_profile(p)
        # non-stop type with nonzero stop counters
        p = fx.make_profile()
        p["byType"]["DRAFT_CARDS"]["stopIdMenus"] = 1
        with self.assertRaises(common.ValidationError):
            common.validate_profile(p)
        # dead type / SELL_CARDS exercised no liveness
        p = fx.make_profile()
        p["byType"]["MULLIGAN"]["menus"] = 10
        p["byType"]["MULLIGAN"]["count1Menus"] = 10
        p["byType"]["MULLIGAN"]["countGe2Menus"] = 0
        p["byType"]["MULLIGAN"]["rankedMenus"] = 0
        p["byType"]["MULLIGAN"]["unrankedMenus"] = 0
        with self.assertRaises(common.ValidationError):
            common.validate_profile(p)
        # disable liveness lets schema validation pass for same structure if identities fixed
        p = fx.make_profile()
        p["games"], p["seed"], p["threads"] = 1, 1, 1
        common.validate_profile(p, check_liveness=False)

    def test_path_guard_and_real_model_loader_forward(self):
        for bad in ("relative.json", "D:/x.json", "C:/ares/tmp/other/x.json", "C:/ares/tmp/coplan25/../x.json"):
            with self.assertRaises(SystemExit):
                common.check_coplan25_out(bad)
        self.assertTrue(common.check_coplan25_out("C:/ares/tmp/coplan25/a.json").endswith("a.json"))
        if os.path.isdir("C:/ares/bundles/zero_world/models/value_1"):
            meta, params = common.load_value_model("C:/ares/bundles/zero_world/models/value_1")
            self.assertEqual(meta["weightsSha256"], common.EXPECTED_WEIGHTS_SHA["value_1"])
            self.assertEqual(len(meta["tree_sha256"]), 64)
            out = common.forward_value(params, 40.0, np.zeros((2, 1282), dtype=np.float32))
            self.assertEqual(out.shape, (2,))
            self.assertTrue(np.isfinite(out).all())
        # synthetic forward formula check with tiny shapes
        p = {"mean": np.zeros(3, dtype=np.float32), "std": np.ones(3, dtype=np.float32),
             "w1": np.eye(3, 3, dtype=np.float32), "b1": np.zeros(3, dtype=np.float32),
             "w2": np.eye(2, 3, dtype=np.float32), "b2": np.zeros(2, dtype=np.float32),
             "w3": np.ones(2, dtype=np.float32), "b3": np.asarray([0.5], dtype=np.float32)}
        out = common.forward_value(p, 40.0, np.asarray([1.0, 2.0, -1.0], dtype=np.float32))
        # relu([1,2,-1])=[1,2,0]; h2=relu([1,2])=[1,2]; out=3+0.5
        self.assertAlmostEqual(float(out), 3.5, places=6)
        self.assertEqual(len(common.tree_hash("C:/ares/bundles/zero_world/models/value_1")), 64)


if __name__ == "__main__":
    unittest.main()
