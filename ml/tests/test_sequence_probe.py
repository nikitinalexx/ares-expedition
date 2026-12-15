"""Sequence-encoder pilot: windows use strictly previous same-(game,seat) steps, never current/future/other game.

Review 40 change 6: the history is the K strictly previous kept snapshots of the same (game, seat); the current row is
excluded; the split is by game; a duplicate/non-increasing step within a trajectory is a hard failure.
"""
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import sequence_probe  # noqa: E402


def make_data():
    # game 1 seat 0: steps 1,2,3; game 1 seat 3: steps 1,2; game 2 seat 0: steps 1,2
    game = np.array([1, 1, 1, 1, 1, 2, 2], dtype=np.uint64)
    seat = np.array([0, 0, 0, 3, 3, 0, 0], dtype=np.int16)
    step = np.array([1, 2, 3, 2, 1, 1, 2], dtype=np.int32)
    round_ = np.array([0, 0, 1, 0, 0, 0, 1], dtype=np.int16)
    typ = np.zeros(len(game), dtype=np.int16)
    within = np.arange(len(game), dtype=np.int32)
    snap = np.zeros((len(game), 4), dtype=np.float16)
    return {"game": game, "seat": seat, "step": step, "round": round_, "type": typ, "within": within,
            "margin": np.zeros(len(game), dtype=np.float32), "snap": snap, "chosen_games": 2, "types": ["X"]}


class SequenceProbeTest(unittest.TestCase):

    def test_previous_window_is_strictly_earlier_same_game_seat(self):
        data = make_data()
        pick, prev, cov = sequence_probe.build_windows(data, K=16, max_rows=100, seed=1, verbose=False)
        self.assertEqual(list(pick), list(range(len(data["margin"]))))
        # row 2 (game1 seat0 step3): previous are rows 1 (step2) then 0 (step1)
        self.assertEqual(int(prev[2, 0]), 1)
        self.assertEqual(int(prev[2, 1]), 0)
        self.assertEqual(int(prev[2, 2]), -1)
        # row 3 (game1 seat3 step2): previous is row 4 (game1 seat3 step1), NOT seat 0 rows
        self.assertEqual(int(prev[3, 0]), 4)
        self.assertEqual(int(prev[3, 1]), -1)
        # row 0 has no previous
        self.assertEqual(int(prev[0, 0]), -1)
        # row 5 (game2 seat0 step1) has no previous (game boundary respected)
        self.assertEqual(int(prev[5, 0]), -1)
        self.assertEqual(int(prev[6, 0]), 5)
        self.assertAlmostEqual(cov["coverage_ge1"], 4.0 / 7.0, places=6)

    def test_duplicate_step_is_rejected(self):
        data = make_data()
        data["step"][1] = 1
        with self.assertRaises(SystemExit):
            sequence_probe.build_windows(data, K=16, max_rows=100, seed=1, verbose=False)

    def test_lift_dataset_remaps_predecessors_outside_the_cap_to_missing(self):
        data = make_data()
        pick = np.array([2], dtype=np.int64)  # only row 2 picked; its predecessors rows 1,0 are not in the subset
        prev = np.zeros((len(data["margin"]), 16), dtype=np.int32) - 1
        prev[2, 0] = 1
        lifted = sequence_probe.lift_dataset(data, pick, prev, seed=1)
        self.assertEqual(int(lifted["prev"][0, 0]), -1, "a predecessor outside the sampled rows must become missing")

    def test_lift_dataset_keeps_predecessors_inside_the_cap(self):
        data = make_data()
        pick = np.array([1, 2], dtype=np.int64)
        prev = np.zeros((len(data["margin"]), 16), dtype=np.int32) - 1
        prev[2, 0] = 1
        lifted = sequence_probe.lift_dataset(data, pick, prev, seed=1)
        self.assertEqual(int(lifted["prev"][1, 0]), 0, "row 2's predecessor row 1 is at position 0 of the lift")

    def test_permuted_prev_preserves_masks_and_stays_within_split(self):
        prev = np.array([[0, -1], [0, -1], [1, 0], [2, 1]], dtype=np.int32)
        train_idx = np.array([0, 2], dtype=np.int64)
        val_idx = np.array([1, 3], dtype=np.int64)
        out, same = sequence_probe.build_permuted_prev(prev, train_idx, val_idx, seed=5)
        self.assertEqual(out.shape, prev.shape)
        # train rows only receive train windows, val rows only val windows
        for idxs in (train_idx, val_idx):
            self.assertTrue(np.array_equal(np.sort(out[idxs].reshape(-1)), np.sort(prev[idxs].reshape(-1))))
        self.assertEqual(same, int((np.all(out == prev, axis=1) & (out[:, 0] >= 0)).sum()))

    def test_parameter_matching_is_within_one_percent(self):
        width = 1014
        target = (width * 512 + 512) + (512 * 256 + 256) + 3 * ((width + 1) * 128 + 128 * 128 + 256) + 385
        h1, gap = sequence_probe.match_width(target, width, h2=256)
        actual = sequence_probe.mlp_params(width, h1, 256)
        self.assertLessEqual(abs(actual - target), max(500, 0.01 * target))


if __name__ == "__main__":
    unittest.main()
