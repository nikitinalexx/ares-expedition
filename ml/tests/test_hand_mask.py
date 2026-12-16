"""True hand-identity mask (Review 46): columns, suffix-mapped duplicate check, mask_features invariance, gate flag."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import brick_gate  # noqa: E402
import comparable  # noqa: E402
import hand_mask_probe as hmp  # noqa: E402
import league_run  # noqa: E402
import train_value as tv  # noqa: E402

NAMES_PATH = "D:/ares/tmp/names_2026-12a.json"


def load_names():
    if not os.path.exists(NAMES_PATH):
        raise unittest.SkipTest("names_2026-12a.json not available")
    with open(NAMES_PATH, encoding="utf-8") as handle:
        return json.load(handle)


def fake_params(width=1282, h1=4):
    rng = np.random.RandomState(0)
    return {
        "mean": np.zeros(width, dtype=np.float32),
        "std": np.ones(width, dtype=np.float32),
        "w1": rng.randn(h1, width).astype(np.float32) * 0.1,
        "b1": np.zeros(h1, dtype=np.float32),
        "w2": rng.randn(2, h1).astype(np.float32) * 0.1,
        "b2": np.zeros(2, dtype=np.float32),
        "w3": rng.randn(1, 2).astype(np.float32) * 0.1,
        "b3": np.zeros(1, dtype=np.float32),
    }


class HandMaskTest(unittest.TestCase):

    def test_hand_columns_are_536_and_556_with_exact_layout(self):
        names = load_names()
        cols = tv.hand_mask_columns(names, include_summary=False)
        self.assertEqual(len(cols), 536)
        v2 = [i for i in cols if 421 <= i <= 688]
        app = [i for i in cols if 729 <= i <= 996]
        self.assertEqual(len(v2), 268)
        self.assertEqual(len(app), 268)
        self.assertEqual(len(set(cols)), 536)
        cols_all = tv.hand_mask_columns(names, include_summary=True)
        self.assertEqual(len(cols_all), 556)
        self.assertEqual(sorted(set(cols_all) - set(cols)), list(range(1236, 1256)))
        # old --drop-prefix cards:in_my_hand_ alone drops only the appended copy (the original defect)
        old = tv.dropped_columns(NAMES_PATH, "cards:in_my_hand_")
        self.assertEqual(len(old), 268)
        self.assertEqual(old, list(range(729, 997)))

    def test_suffix_mapping_equality_accepts_permuted_copy_and_refuses_corruption(self):
        names = load_names()
        v2 = [i for i, n in enumerate(names) if n.startswith("hand:") and n.endswith("_hand")]
        app = [i for i, n in enumerate(names) if n.startswith("cards:in_my_hand_")]
        v2_suffix = [names[i][len("hand:"):-len("_hand")] for i in v2]
        app_suffix = [names[i][len("cards:in_my_hand_"):] for i in app]
        pos = {s: j for j, s in enumerate(app_suffix)}
        order = [pos[s] for s in v2_suffix]
        # same set in the different order: mapped equality holds even though raw column alignment does not
        a = np.zeros((3, 268), dtype=np.float16)
        a[0, 3] = 1.0
        a[1, 200] = 1.0
        a[2, 0] = a[2, 267] = 1.0
        b = np.zeros_like(a)
        b[:, order] = a
        self.assertEqual(tv.assert_hand_identity_rows(a, b, order, "test"), 3)
        bad = b.copy()
        bad[1, 5] = 1.0
        with self.assertRaises(SystemExit):
            tv.assert_hand_identity_rows(a, bad, order, "test")
        with self.assertRaises(SystemExit):
            tv.assert_hand_identity_rows(a + 0.5, b, order, "test")

    def test_verify_hand_identity_duplicates_reads_cycle8_raw_rows(self):
        if not os.path.exists("C:/ares/pack/cycle8/manifest.json"):
            self.skipTest("cycle8 pack not available")
        names = load_names()
        checked = tv.verify_hand_identity_duplicates("C:/ares/pack/cycle8", names, sample_per_type=50, verbose=False)
        self.assertGreaterEqual(checked, 268)

    def test_mask_features_zeroes_weights_and_is_forward_invariant_for_both_masks(self):
        names = load_names()
        for include_summary, expected in ((False, 536), (True, 556)):
            cols = tv.hand_mask_columns(names, include_summary=include_summary)
            params = fake_params()
            masked = tv.mask_features(params, cols)
            self.assertTrue(np.all(masked["w1"][:, cols] == 0.0))
            self.assertTrue(np.all(masked["mean"][cols] == 0.0))
            self.assertTrue(np.all(masked["std"][cols] == 1.0))
            rng = np.random.RandomState(1)
            probe = rng.randn(1282).astype(np.float64) * 0.2
            base = float(tv.numpy_forward(masked, 40.0, probe))
            for col in cols:
                one = probe.copy()
                one[col] = 1.0
                if one[col] == probe[col]:
                    one[col] = 0.0
                self.assertLess(abs(base - float(tv.numpy_forward(masked, 40.0, one))), 1e-9)
            self.assertEqual(int(np.sum(masked["w1"][:, cols] != 0.0)), 0)
            self.assertEqual(len(cols), expected)

    def test_probe_column_widths_and_params_and_idperm_within_split(self):
        names = load_names()
        kept = np.asarray([i for i, n in enumerate(names) if not n.startswith("cards:in_my_hand_")], dtype=np.int64)
        maps = hmp.column_positions(names, kept)
        self.assertEqual(len(maps["v2"]), 268)
        self.assertEqual(int(maps["v2"][0]), 421)
        self.assertEqual(len(maps["trueid"]), 746)
        self.assertEqual(len(maps["truehand"]), 726)
        self.assertEqual(hmp.expected_params(1014, 512), 651265)
        self.assertEqual(hmp.expected_params(746, 512), 514049)
        self.assertEqual(hmp.expected_params(746, 649), 651460)
        self.assertEqual(hmp.expected_params(726, 512), 503809)
        n = 60
        train = np.arange(0, 45)
        val = np.arange(45, 60)
        perm = hmp.build_idperm(n, train, val, seed=35301)
        self.assertFalse(np.array_equal(perm, np.arange(n)))
        self.assertTrue(set(perm[train].tolist()) <= set(train.tolist()))
        self.assertTrue(set(perm[val].tolist()) <= set(val.tolist()))
        self.assertFalse(np.any(perm == np.arange(n)))
        perm2 = hmp.build_idperm(n, train, val, seed=35301)
        self.assertTrue(np.array_equal(perm, perm2))

    def test_extra_mask_accepts_536_only_with_declared_flag_and_no_other_failure_bypass(self):
        root = tempfile.mkdtemp()
        value = os.path.join(root, "value_1")
        os.makedirs(value)
        with open(os.path.join(value, "train_metrics.json"), "w", encoding="utf-8") as handle:
            json.dump({"data": "C:/ares/pack/cycle8", "val_r2": 0.70, "auc": 0.92, "dropped_columns": 536,
                       "games": 36000, "target": "margin"}, handle)
        rows, failures = comparable.check("/p/policy", value, "", "", 1, common_pack="",
                                          expect_trio=False, allow_extra_mask=False)
        self.assertTrue(any("536 dropped columns" in f for f in failures), failures)
        rows, failures = comparable.check("/p/policy", value, "", "", 1, common_pack="",
                                          expect_trio=False, allow_extra_mask=True)
        self.assertFalse(any("dropped columns" in f for f in failures), failures)
        # other gate failures are not bypassed: a negative own-rows R2 still refuses
        with open(os.path.join(value, "train_metrics.json"), "w", encoding="utf-8") as handle:
            json.dump({"data": "C:/ares/pack/cycle8", "val_r2": -0.01, "auc": 0.5, "dropped_columns": 536,
                       "games": 36000, "target": "margin"}, handle)
        _rows, failures = comparable.check("/p/policy", value, "", "", 1, common_pack="",
                                           expect_trio=False, allow_extra_mask=True)
        self.assertTrue(any("own-rows R2" in f or "R2" in f for f in failures), failures)

    def test_brick_gate_cli_forwards_extra_mask_and_league_value_branch_forwards_it(self):
        captured = {}

        def fake_inner(*args, **kwargs):
            captured["allow_extra_mask"] = kwargs.get("allow_extra_mask")
            return [], [], 1
        original = brick_gate._gate
        brick_gate._gate = fake_inner
        try:
            root = tempfile.mkdtemp()
            os.makedirs(os.path.join(root, "models"))
            with open(os.path.join(root, "RUN.json"), "w", encoding="utf-8") as handle:
                json.dump({"built_from": {"policy": "/p", "value": ["/v"]}}, handle)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rows, failures, depth = brick_gate.gate(root, common_pack=tempfile.mkdtemp(), allow_extra_mask=True)
            self.assertTrue(captured["allow_extra_mask"])
            self.assertIn("[GATE] DECLARED extra mask ablation", out.getvalue())
        finally:
            brick_gate._gate = original
        # league_run value-axis branch passes GATE["extra_mask"] to gate_pieces
        seen = {}

        def fake_pieces(*args, **kwargs):
            seen.update(kwargs)
            return [], [], 1
        original_pieces = brick_gate.gate_pieces
        old_flag = league_run.GATE.get("extra_mask", False)
        brick_gate.gate_pieces = fake_pieces
        try:
            league_run.GATE["extra_mask"] = True
            league_run.gate_member("value", "champion")
            self.assertTrue(seen.get("allow_extra_mask"))
        finally:
            brick_gate.gate_pieces = original_pieces
            league_run.GATE["extra_mask"] = old_flag


if __name__ == "__main__":
    unittest.main()
