"""Round 19 stop/act boundary pilot validity filter + offline value pre-screen unit tests."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import stop_pilot_screen as sps  # noqa: E402


def fake_packed():
    # rows: 0 keep count2 chosen1 -> STOP boundary; 1 keep count2 chosen0 -> ACT; 2 keep count1 STOP;
    # 3 keep count3 chosen2 -> ACT; 4 keep count2 chosen0 STOP; 5 keep=F count2 chosen1 STOP (raw only)
    cand_ids = [
        [10, 65535], [20, 21], [65535], [10, 11, 22], [65535, 30], [10, 65535],
    ]
    flat, offsets = [], []
    for ids in cand_ids:
        offsets.append(len(flat))
        flat.extend(ids)
    flat.append(0)  # trailing zero row
    return {
        "keep": np.array([True, True, True, True, True, False]),
        "count": np.array([2, 2, 1, 3, 2, 2], dtype=np.int64),
        "chosen": np.array([1, 0, 0, 2, 0, 1], dtype=np.int64),
        "cands": SimpleNamespace(offsets=np.asarray(offsets, dtype=np.int64),
                                 ids=np.asarray(flat, dtype=np.uint16)),
        "game": np.array([1, 1, 2, 2, 3, 3], dtype=np.uint64),
        "seat": np.array([0, 0, 1, 1, 0, 1], dtype=np.uint8),
        "outcome": np.array([1.0, 0.5, 0.0, 1.0, 0.5, 0.0], dtype=np.float32),
        "margin": np.array([-10.0, 3.0, 0.0, 4.0, -2.0, 20.0], dtype=np.float32),
    }


class StopPilotScreenTest(unittest.TestCase):

    def test_boundary_selector_counts_share_seats_and_close(self):
        packed = fake_packed()
        self.assertEqual(sps.row_chosen_ids(packed).tolist(), [65535, 20, 65535, 22, 65535, 65535])
        c = sps.boundary_counts(packed)
        self.assertEqual(c["kept_rows"], 5)
        self.assertEqual(c["kept_count_ge2_rows"], 4)
        self.assertEqual(c["boundary_kept"], 2)
        self.assertEqual(c["boundary_all_raw"], 3)
        self.assertAlmostEqual(c["boundary_share_of_kept_count_ge2"], 0.5)
        self.assertEqual(c["seats"], [0, 1])
        self.assertEqual(c["seat_boundary_counts"], {"0": 2, "1": 0})
        self.assertEqual(c["min_seat_boundary"], 0)
        self.assertAlmostEqual(c["games_boundary_fraction"], 2.0 / 3.0)
        self.assertAlmostEqual(c["boundary_outcome_mean"], 0.75)  # row0 1.0, row4 0.5
        self.assertAlmostEqual(c["boundary_close_share"], 0.5)    # row0 margin -10 not close, row4 -2 close

    def test_boundary_close_share_exact(self):
        packed = fake_packed()
        c = sps.boundary_counts(packed)
        self.assertAlmostEqual(c["boundary_close_share"], 0.5)
        self.assertAlmostEqual(c["kept_close_share"], 0.8)  # margins 3,0,4,-2 close; -10 not => 4/5

    def test_feature_indices_from_names(self):
        names = ["x"] * 1282
        names[87] = "mc"
        names[1236] = "hand:cards/10"
        names[1255] = "hand:affordable_cards/10"
        names[997] = "extra:round/40"
        idx = sps.resolve_feature_indices(names)
        self.assertEqual(idx, {"mc": 87, "hand": 1236, "affordable": 1255, "round": 997})
        bad = list(names)
        bad[1236] = "wrong"
        with self.assertRaises(SystemExit):
            sps.resolve_feature_indices(bad)
        with self.assertRaises(SystemExit):
            sps.resolve_feature_indices(names[:-1])

    def test_pilot_split_hash_and_disjointness(self):
        games = np.arange(1000, dtype=np.uint64)
        ev = sps.pilot_split_mask(games)
        self.assertEqual(int(ev.sum()), 200)
        self.assertEqual(int((~ev).sum()), 800)
        ev2 = sps.pilot_split_mask(games)
        self.assertTrue(np.array_equal(ev, ev2))
        sps.assert_disjoint(games[:100], games[100:200], "ok")
        with self.assertRaises(SystemExit):
            sps.assert_disjoint(games[:100], games[50:150], "overlap")

    def test_sample_train_pools_volume_matched_disjoint_deterministic(self):
        train_pool = np.arange(1000, dtype=np.int64)
        b1, e1 = sps.sample_train_pools(train_pool, 120, 300, seed=37101)
        b2, e2 = sps.sample_train_pools(train_pool, 120, 300, seed=37101)
        self.assertTrue(np.array_equal(b1, b2))
        self.assertTrue(np.array_equal(e1, e2))
        self.assertEqual(len(b1), 300)
        self.assertEqual(len(e1), 120)
        self.assertEqual(np.intersect1d(b1, e1).size, 0)
        with self.assertRaises(SystemExit):
            sps.sample_train_pools(train_pool[:100], 60, 50, seed=1)

    def test_target_margin_clips(self):
        self.assertEqual(sps.target_margin(np.array([-100.0, -20.0, 0.0, 40.0, 100.0])).tolist(),
                         [-3.0, -1.0, 0.0, 2.0, 3.0])

    def test_stats_checks_and_outcome_close_thresholds(self):
        stats = {"boundary_kept": 600, "seat_boundary_counts": {"0": 300, "1": 300},
                 "boundary_share_of_kept_count_ge2": 0.15, "games_boundary_fraction": 0.5,
                 "boundary_outcome_finite": True, "boundary_outcome_mean": 0.5,
                 "boundary_close_share": 0.6}
        c8 = {"kept_close_share": 0.5}
        th = {"min_boundary_total": 500, "min_boundary_seat": 150}
        checks = sps.stats_checks(stats, c8, {}, True, th)
        self.assertTrue(all(checks.values()), checks)
        # boundary outcome mean out of [0.25, 0.75] fails
        bad = dict(stats, boundary_outcome_mean=0.9)
        self.assertFalse(sps.stats_checks(bad, c8, {}, True, th)["boundary_outcome_mean_in_0.25_0.75"])
        # close share below 0.5 x cycle8 close share fails
        bad2 = dict(stats, boundary_close_share=0.2)
        self.assertFalse(sps.stats_checks(bad2, c8, {}, True, th)["boundary_close_ge_half_cycle8"])
        # one seat below floor fails
        bad3 = dict(stats, seat_boundary_counts={"0": 600, "1": 149})
        self.assertFalse(sps.stats_checks(bad3, c8, {}, True, th)["each_seat_ge_min"])
        # novelty false fails
        self.assertFalse(sps.stats_checks(stats, c8, {}, False, th)["state_novelty"])

    def test_verdict_truth_table_all_conjuncts(self):
        base = {"stats1": True, "pre_ok": True}
        self.assertEqual(sps.verdict_from_checks(base, False), ("PASS", 0))
        self.assertEqual(sps.verdict_from_checks(dict(base, pre_ok=False), False), ("FILTER_REJECT", 3))
        self.assertEqual(sps.verdict_from_checks(dict(base, stats1=False), False), ("FILTER_REJECT", 3))
        self.assertEqual(sps.verdict_from_checks({"stats1": True}, True), ("PASS_STATS", 0))
        self.assertEqual(sps.verdict_from_checks({"stats1": True}, False), ("FILTER_REJECT", 3))
        self.assertEqual(sps.verdict_from_checks({"_implementation_error": True}, True), ("VOID", 1))

    def test_out_existing_refused_before_reading(self):
        out = os.path.join(tempfile.mkdtemp(), "exists.json")
        with open(out, "w", encoding="utf-8") as handle:
            handle.write("sentinel")
        argv = ["stop_pilot_screen.py", "--pilot-pack", "X", "--cycle8-pack", "Y", "--names", "Z", "--out", out]
        with mock.patch.object(sys, "argv", argv):
            with self.assertRaises(SystemExit):
                sps.main()
        with open(out, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "sentinel")

    def test_small_synthetic_value_arms_train_finite(self):
        rng = np.random.RandomState(5)
        obs = rng.randn(32, 8).astype(np.float32) * 0.2
        y = np.clip(rng.randn(32).astype(np.float32), -3, 3)
        mean = np.zeros(8, dtype=np.float32)
        std = np.ones(8, dtype=np.float32)
        for label, extra_scale in (("M0", 1.0), ("M0_vol", 1.1), ("M_pilot", 1.2)):
            x = (obs * extra_scale).astype(np.float32)
            model, device, loss = sps.train_arm(x, y, mean, std, epochs=1, seed=1, device_arg="cpu")
            self.assertTrue(np.isfinite(loss), label)
            pred = sps.predict_model(model, x[:8], device)
            self.assertEqual(len(pred), 8)
            self.assertTrue(np.isfinite(pred).all(), label)


if __name__ == "__main__":
    unittest.main()
