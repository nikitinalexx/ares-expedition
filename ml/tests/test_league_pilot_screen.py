"""Round 20 league pilot screen unit tests (Review 51 exact spec)."""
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
import history_probe as hp  # noqa: E402
import league_pilot_screen as lps  # noqa: E402
import stop_pilot_screen as sps  # noqa: E402


def fake_packed(ids_per_row):
    flat, offsets = [], []
    for ids in ids_per_row:
        offsets.append(len(flat))
        flat.extend(ids)
    flat.append(0)
    return {
        "keep": np.ones(len(ids_per_row), dtype=bool),
        "count": np.asarray([len(x) for x in ids_per_row], dtype=np.int64),
        "chosen": np.zeros(len(ids_per_row), dtype=np.int64),
        "cands": SimpleNamespace(offsets=np.asarray(offsets, dtype=np.int64),
                                 ids=np.asarray(flat, dtype=np.uint16)),
    }


class LeaguePilotScreenTest(unittest.TestCase):

    def test_feature_indices(self):
        names = ["x"] * 1282
        names[87] = "mc"
        names[1236] = "hand:cards/10"
        names[1255] = "hand:affordable_cards/10"
        names[997] = "extra:round/40"
        self.assertEqual(lps.resolve_feature_indices(names),
                         {"mc": 87, "hand": 1236, "affordable": 1255, "round": 997})
        bad = list(names)
        bad[997] = "wrong"
        with self.assertRaises(SystemExit):
            lps.resolve_feature_indices(bad)

    def test_chosen_ids_bounds_and_tvd_known_values(self):
        packed = fake_packed([[10, 11], [20], [30, 31, 32]])
        self.assertEqual(lps.chosen_ids_checked(packed).tolist(), [10, 20, 30])
        bad = fake_packed([[10]])
        bad["chosen"] = np.asarray([1])
        with self.assertRaises(SystemExit):
            lps.chosen_ids_checked(bad)
        bad2 = fake_packed([[10]])
        bad2["cands"].ids = np.asarray([0, 1])  # flat index 0 fine? make chosen out of range
        bad2["count"] = np.asarray([0]) if False else bad2["count"]
        p = {1: 0.5, 2: 0.5}
        q = {1: 0.5, 2: 0.5}
        self.assertAlmostEqual(lps.tvd(p, q), 0.0)
        self.assertAlmostEqual(lps.tvd({1: 1.0}, {2: 1.0}), 1.0)
        self.assertAlmostEqual(lps.tvd({1: 0.75, 2: 0.25}, {1: 0.25, 2: 0.75}), 0.5)
        self.assertAlmostEqual(lps.tvd({3: 1.0}, {3: 0.5, 5: 0.5}), 0.5)

    def test_histogram_top_and_quantiles(self):
        h = lps.histogram([5, 5, 3, 1, 5, 3])
        self.assertEqual(h, {1: 1 / 6, 3: 2 / 6, 5: 3 / 6})
        top = lps.top_chosen([5, 5, 3, 1, 5, 3], k=2)
        self.assertEqual(top, [{"id": 5, "count": 3}, {"id": 3, "count": 2}])
        q = lps.quantile_stats([1, 2, 3, 4, 10])
        self.assertAlmostEqual(q["median"], 3.0)
        self.assertAlmostEqual(q["p90"], float(np.percentile([1, 2, 3, 4, 10], 90, method="linear")))
        self.assertAlmostEqual(q["mean"], 4.0)

    def _dist(self, ids, seat, keep=None):
        return {"ids": np.asarray(ids, dtype=np.int64),
                "keep": np.ones(len(ids), dtype=bool) if keep is None else np.asarray(keep, dtype=bool),
                "seat": np.asarray(seat, dtype=np.int64),
                "games": np.zeros(len(ids), dtype=np.uint64)}

    def _feature_dict(self, medians):
        return {"kept_seat0": {k: {"median": v} for k, v in medians.items()},
                "raw_seat0": {k: {"median": v} for k, v in medians.items()}}

    def test_shift_truth_table_and_phase_support(self):
        pilot_pick = self._dist([1, 2, 2, 2], [0, 0, 3, 3])
        cycle_pick = self._dist([1, 1, 2, 2], [0, 0, 3, 3])
        pilot_build = self._dist([10, 65535, 10, 11], [0, 0, 3, 3])
        cycle_build = self._dist([10, 11, 12, 13], [0, 0, 3, 3])
        f0 = self._feature_dict({"mc": 1.0, "hand": 1.0, "affordable": 1.0, "round": 1.0})
        fake_manifest = {"obsSize": 1282}
        # identical feature medians and PICK_PHASE hists? pilot seat0/seat3 both [1,2]? set equal
        pilot_pick = self._dist([1, 2, 1, 2], [0, 0, 3, 3])
        cycle_pick = self._dist([1, 2, 1, 2], [0, 0, 3, 3])
        chk = lps.shift_checks(pilot_pick and fake_manifest, fake_manifest,
                               {"pick": pilot_pick, "build": pilot_build},
                               {"pick": cycle_pick, "build": cycle_build}, f0, f0)
        self.assertFalse(chk["shift_ok"])
        # feature median ratio outside [0.98,1.02] => shift_ok
        f1 = self._feature_dict({"mc": 1.05, "hand": 1.0, "affordable": 1.0, "round": 1.0})
        chk = lps.shift_checks(fake_manifest, fake_manifest,
                               {"pick": pilot_pick, "build": pilot_build},
                               {"pick": cycle_pick, "build": cycle_build}, f1, f0)
        self.assertTrue(chk["shift_ok"])
        self.assertTrue(chk["feature_median_outside_band"])
        # PICK_PHASE seat0 vs seat3 TVD >= 0.02 => shift_ok
        pp = self._dist([1, 1, 2, 2], [0, 0, 3, 3])
        cp = self._dist([1, 1, 1, 1], [0, 0, 3, 3])
        chk = lps.shift_checks(fake_manifest, fake_manifest,
                               {"pick": pp, "build": pilot_build},
                               {"pick": cp, "build": cycle_build}, f0, f0)
        self.assertGreaterEqual(chk["pick_phase"]["seat0_vs_seat3_tvd"], 0.02)
        self.assertTrue(chk["shift_ok"])
        self.assertEqual(chk["pick_phase"]["seat0_vs_seat3_support"], [1, 2])
        # bad PICK_PHASE id refused
        bad_pick = self._dist([1, 6, 2, 2], [0, 0, 3, 3])
        with self.assertRaises(SystemExit):
            lps.shift_checks(fake_manifest, fake_manifest,
                             {"pick": bad_pick, "build": pilot_build},
                             {"pick": cycle_pick, "build": cycle_build}, f0, f0)

    def test_structure_checks_pilot_and_full_thresholds(self):
        manifest = {"types": {str(i): {} for i in range(14)}, "obsSize": 1282,
                    "observationHash": "bb5a02d3f816b7bb"}
        c8 = {"obsSize": 1282, "observationHash": "bb5a02d3f816b7bb"}
        games = np.repeat(np.arange(1000, dtype=np.uint64), 60)
        seat = np.tile(np.array([0, 3], dtype=np.int64), 30000)
        meta = {"games": games, "seat": seat}
        c = lps.structure_checks(meta, manifest, c8, 1000, stats_only=False)
        self.assertTrue(all(c[k] for k in ("expected_games", "kept_total_or_rate", "seats_exactly_0_3",
                                           "seat_shares_0.35_0.65", "seat_floor", "types_14", "obs_1282_hash")), c)
        bad_seat = dict(meta, seat=np.tile(np.array([0, 1]), 30000))
        self.assertFalse(lps.structure_checks(bad_seat, manifest, c8, 1000, False)["seats_exactly_0_3"])
        self.assertFalse(lps.structure_checks(meta, manifest, c8, 1001, False)["expected_games"])
        # full stats-only expected 18000, >=1.05M total, >=400k/seat, kept/game>=60
        games_full = np.repeat(np.arange(18000, dtype=np.uint64), 60)
        seat_full = np.tile(np.array([0, 3], dtype=np.int64), 540000)
        full = lps.structure_checks({"games": games_full, "seat": seat_full}, manifest, c8, 18000, True)
        self.assertTrue(all(full[k] for k in ("expected_games", "kept_total_or_rate", "seats_exactly_0_3",
                                              "seat_shares_0.35_0.65", "seat_floor", "types_14", "obs_1282_hash")), full)

    def test_label_stats_all_types_kept_denominators(self):
        meta = {"games": np.array([1, 1, 2, 2], dtype=np.uint64),
                "seat": np.array([0, 0, 3, 3], dtype=np.int64),
                "outcomes": np.array([1.0, 0.5, 0.0, 1.0], dtype=np.float32),
                "margins": np.array([-10.0, 2.0, 0.0, 6.0], dtype=np.float32)}
        s = lps.label_stats(meta)
        self.assertEqual(s["rows"], 4)
        self.assertEqual(s["games"], 2)
        self.assertAlmostEqual(s["outcome_mean"], 0.625)
        self.assertAlmostEqual(s["close_share"], 0.5)  # margins 2,0 close; -10,6 not
        self.assertEqual(s["seats"]["0"]["rows"], 2)
        self.assertAlmostEqual(s["seats"]["0"]["outcome_mean"], 0.75)
        self.assertAlmostEqual(s["seats"]["3"]["close_share"], 0.5)  # 0 close, 6 no
        self.assertTrue(s["finite"])
        bad = dict(meta, outcomes=np.array([1.0, np.nan, 0.0, 1.0], dtype=np.float32))
        self.assertFalse(lps.label_stats(bad)["finite"])

    def test_split_and_disjoint_helpers(self):
        games = np.arange(1000, dtype=np.uint64)
        ev = sps.pilot_split_mask(games)
        self.assertEqual(int(ev.sum()), 200)
        b1, e1 = sps.sample_train_pools(np.arange(2000), 120, 300, seed=38101)
        b2, e2 = sps.sample_train_pools(np.arange(2000), 120, 300, seed=38101)
        self.assertTrue(np.array_equal(b1, b2) and np.array_equal(e1, e2))
        self.assertEqual(len(b1), 300)
        self.assertEqual(len(e1), 120)
        self.assertEqual(np.intersect1d(b1, e1).size, 0)
        with self.assertRaises(SystemExit):
            sps.assert_disjoint([1, 2], [2, 3], "overlap")

    def test_verdict_mapping_void_filter_pass_stats_only(self):
        ok_s = {"liveness": True, "seats": True}
        ok_q = {"outcome": True, "offline": True}
        self.assertEqual(lps.verdict_from_checks(ok_s, ok_q, False), ("PASS", 0))
        self.assertEqual(lps.verdict_from_checks(ok_s, ok_q, True), ("PASS_STATS", 0))
        self.assertEqual(lps.verdict_from_checks(dict(ok_s, seats=False), ok_q, False), ("VOID", 1))
        self.assertEqual(lps.verdict_from_checks(dict(ok_s, expected_games=False), ok_q, True), ("VOID", 1))
        self.assertEqual(lps.verdict_from_checks(ok_s, dict(ok_q, outcome=False), False), ("FILTER_REJECT", 3))
        self.assertEqual(lps.verdict_from_checks(ok_s, dict(ok_q, offline=False), False), ("FILTER_REJECT", 3))
        self.assertEqual(lps.verdict_from_checks(ok_s, dict(ok_q, outcome=False), True), ("FILTER_REJECT", 3))

    def test_out_existing_refused_preserving_sentinel(self):
        out = os.path.join(tempfile.mkdtemp(), "exists.json")
        with open(out, "w", encoding="utf-8") as handle:
            handle.write("precious")
        argv = ["league_pilot_screen.py", "--pilot-pack", "X", "--cycle8-pack", "Y", "--names", "Z", "--out", out]
        with mock.patch.object(sys, "argv", argv):
            with self.assertRaises(SystemExit):
                lps.main()
        with open(out, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "precious")

    def test_small_synthetic_offline_arms_finite(self):
        rng = np.random.RandomState(11)
        obs = (rng.randn(32, 8) * 0.2).astype(np.float32)
        y = np.clip(rng.randn(32).astype(np.float32), -3, 3).astype(np.float32)
        mean = np.zeros(8, dtype=np.float32)
        std = np.ones(8, dtype=np.float32)
        for label in ("M0", "M0_vol", "M_pilot"):
            model, device, loss = sps.train_arm(obs, y, mean, std, epochs=1, seed=1, device_arg="cpu")
            self.assertTrue(np.isfinite(loss), label)
            pred = sps.predict_model(model, obs[:8], device)
            self.assertTrue(np.isfinite(pred).all(), label)
            r2 = hp.r2_score_weighted(y, sps.predict_model(model, obs, device))
            auc = hp.auc_weighted(pred, hp.auc_labels(y[:8]))
            self.assertTrue(np.isfinite(r2), label)
            self.assertTrue(np.isfinite(auc) or len(set(y[:8].tolist())) == 1, label)

    def test_shift_feature_median_exact_band_edges(self):
        pil = self._dist([1, 2, 1, 2], [0, 0, 3, 3])
        cyc = self._dist([1, 2, 1, 2], [0, 0, 3, 3])
        pilb = self._dist([10, 65535, 10, 11], [0, 0, 3, 3])
        cycb = self._dist([10, 11, 12, 13], [0, 0, 3, 3])
        f_cycle = self._feature_dict({"mc": 10.0, "hand": 10.0, "affordable": 10.0, "round": 10.0})
        f_edge = self._feature_dict({"mc": 10.2, "hand": 9.8, "affordable": 10.0, "round": 10.0})
        chk = lps.shift_checks({}, {}, {"pick": pil, "build": pilb}, {"pick": cyc, "build": cycb},
                               f_edge, f_cycle)
        self.assertFalse(chk["feature_median_outside_band"])
        self.assertFalse(chk["shift_ok"])
        f_out = self._feature_dict({"mc": 10.3, "hand": 10.0, "affordable": 10.0, "round": 10.0})
        chk = lps.shift_checks({}, {}, {"pick": pil, "build": pilb}, {"pick": cyc, "build": cycb},
                               f_out, f_cycle)
        self.assertTrue(chk["feature_median_outside_band"])
        self.assertTrue(chk["shift_ok"])


if __name__ == "__main__":
    unittest.main()
