"""Regression test for L1298: pack de-dup must key on (game, seat, step), not (game, step).

DecisionLogs.java:358 assigns `step` from a per-player counter, so both seats in one game have the same step numbers
and different observations. The old (game, step) key silently dropped one seat's legitimate decisions from every pack.
"""
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import pack_dataset  # noqa: E402


class PackDatasetDedupTest(unittest.TestCase):

    def test_both_seats_same_step_are_distinct_decisions(self):
        labels = {
            "MULLIGAN": {
                "game": np.array([10, 10], dtype=np.uint64),
                "seat": np.array([0, 1], dtype=np.uint8),
                "step": np.array([0, 0], dtype=np.uint16),
            }
        }
        keep = pack_dataset.dedup_keep_mask(labels, ["MULLIGAN"])
        self.assertEqual(keep.tolist(), [True, True])

    def test_exact_duplicate_same_game_seat_step_keeps_first_only(self):
        labels = {
            "BUILD_CARD": {
                "game": np.array([7, 7, 7], dtype=np.uint64),
                "seat": np.array([0, 0, 1], dtype=np.uint8),
                "step": np.array([3, 3, 3], dtype=np.uint16),
            }
        }
        keep = pack_dataset.dedup_keep_mask(labels, ["BUILD_CARD"])
        self.assertEqual(keep.tolist(), [True, False, True])

    def test_high_uint64_game_ids_do_not_overflow_into_collisions(self):
        big = (1 << 63) + 12345
        labels = {
            "PICK_PHASE": {
                "game": np.array([big, big + 1, big], dtype=np.uint64),
                "seat": np.array([0, 0, 1], dtype=np.uint8),
                "step": np.array([0, 0, 0], dtype=np.uint16),
            }
        }
        keep = pack_dataset.dedup_keep_mask(labels, ["PICK_PHASE"])
        self.assertEqual(keep.tolist(), [True, True, True])


if __name__ == "__main__":
    unittest.main()
