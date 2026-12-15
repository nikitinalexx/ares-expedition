"""The offline history pilot: exact pairing, game split, 40-col field map (Review 39).

Pins the three things a wrong implementation would silently fake:
  * H_round links a row to the LAST recorded row of the exact previous round of the same (game, seat), never to
    a multi-gap predecessor or to the other seat;
  * H_step links a row to the immediately preceding recorded row of the same (game, seat) in the SAME round;
  * the train/val split is by game (both seats of a game on one side, no overlap);
  * the 40 history columns are 40 distinct real observation columns and the hand mask is 268 columns.
"""
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import history_probe  # noqa: E402


def synthetic_rows():
    # one game, seat 0: round 0 step 1; round 1 steps 5, 6; round 2 step 9; round 4 step 12; seat 3 rows interleaved
    games = np.array([7, 7, 7, 7, 7, 7], dtype=np.uint64)
    seats = np.array([0, 0, 0, 0, 0, 3], dtype=np.int16)
    rounds = np.array([0, 1, 1, 2, 4, 1], dtype=np.int16)
    steps = np.array([1, 5, 6, 9, 12, 2], dtype=np.int32)
    types = np.array([0, 0, 0, 0, 0, 0], dtype=np.int16)
    within = np.arange(6, dtype=np.int32)
    return {"game": games, "seat": seats, "round": rounds, "step": steps, "type": types, "within": within,
            "margin": np.arange(6, dtype=np.float32)}


class HistoryProbeTest(unittest.TestCase):

    def test_h_round_links_only_the_exact_previous_round_same_seat(self):
        data = synthetic_rows()
        out_idx, prev_idx = history_probe.pair_rows(data, "round", verbose=False)
        pairs = {(int(data["step"][o]), int(data["step"][p])) for o, p in zip(out_idx, prev_idx)}
        # round 1 rows (steps 5, 6) both link to the last row of round 0 (step 1)
        self.assertIn((5, 1), pairs)
        self.assertIn((6, 1), pairs)
        # round 2 (step 9) links to the last row of round 1 (step 6)
        self.assertIn((9, 6), pairs)
        # round 4 has no round-3 predecessor -> not paired (never linked to round 2 across the gap)
        self.assertNotIn(12, {int(data["step"][o]) for o in out_idx})
        # seat 3's round 1 has no round-0 row of seat 3 -> not paired with seat 0
        self.assertNotIn(2, {int(data["step"][o]) for o in out_idx})
        self.assertEqual(len(pairs), 3)

    def test_h_step_links_the_previous_same_round_row(self):
        data = synthetic_rows()
        out_idx, prev_idx = history_probe.pair_rows(data, "step", verbose=False)
        pairs = {(int(data["step"][o]), int(data["step"][p])) for o, p in zip(out_idx, prev_idx)}
        self.assertEqual(pairs, {(6, 5)})  # step 5 has no same-round predecessor at step 1 (round 0)

    def test_split_by_game_has_no_overlap_and_keeps_both_seats_together(self):
        games = np.repeat(np.arange(100, dtype=np.uint64), 2)
        ds = {"game": games, "snap": None, "delta": None, "y": None, "type": None}
        train_idx, val_idx = history_probe.split_by_game(ds, seed=3)
        train_games = set(int(g) for g in games[train_idx])
        val_games = set(int(g) for g in games[val_idx])
        self.assertFalse(train_games & val_games)
        self.assertEqual(len(train_games) + len(val_games), 100)
        for g in val_games:
            self.assertEqual(int((games[val_idx] == g).sum()), 2, "both seats of a game must be on one side")

    def test_resolve_columns_finds_40_distinct_history_columns_and_keeps_1014(self):
        names = ["col%d" % i for i in range(1282)]
        for j, (_, my, op) in enumerate(history_probe.HIST_FIELDS):
            names[j] = my
            names[100 + j] = op
        for j in range(268):
            names[500 + j] = "cards:in_my_hand_card%d" % j
        keep_cols, hist_cols = history_probe.resolve_columns(names)
        self.assertEqual(len(hist_cols), 40)
        self.assertEqual(len(set(hist_cols.tolist())), 40)
        self.assertEqual(len(keep_cols), 1282 - 268)
        self.assertTrue(all(not names[i].startswith("cards:in_my_hand_") for i in keep_cols))

    def test_r2_and_auc_metrics_basics(self):
        y = np.array([1.0, -1.0, 0.5, -0.5], dtype=np.float32)
        pred = np.array([1.0, -0.9, 0.4, -0.4], dtype=np.float32)
        self.assertGreater(history_probe.r2_score_weighted(y, pred), 0.9)
        self.assertAlmostEqual(history_probe.auc_weighted(pred, history_probe.auc_labels(y)), 1.0, places=6)
        self.assertAlmostEqual(history_probe.auc_weighted(-pred, history_probe.auc_labels(y)), 0.0, places=6)


if __name__ == "__main__":
    unittest.main()
