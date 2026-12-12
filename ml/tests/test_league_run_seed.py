"""The cell's seed must REACH the cell.

`run_cell(..., seed=...)` has always taken the seed, and `main()` never passed it: `--seed` did not exist, so every league
cell ran with seed 0 while the caller believed the deals were pinned - the same class as the dropped `--seed` in the compare
path (L571) and the `--tree.turn` flag that returned -1 (L279). The test is wiring, not logic: it asserts that `main()`
forwards the value to `run_cell`.
"""
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import league_run  # noqa: E402


class SeedReachesTheCellTest(unittest.TestCase):
    def test_main_forwards_the_seed(self):
        seen = {}

        def fake_run_cell(axis, a, b, out, games, concurrency, swap=False, force=False, extra=None, design=None, seed=0):
            seen["seed"] = seed
            seen["games"] = games

        argv = ["league_run.py", "--axis", "bundle", "--games", "10", "--pairs", "a:b", "--seed", "601",
                "--out", "C:/ares/tmp/nowhere"]
        with mock.patch.object(league_run, "run_cell", side_effect=fake_run_cell), \
                mock.patch.object(sys, "argv", argv), \
                mock.patch.object(league_run.subprocess, "run") as league_fit:
            league_run.main()
        self.assertEqual(601, seen.get("seed"), "main() dropped --seed: the cell would run unseeded")
        self.assertEqual(10, seen.get("games"))
        league_fit.assert_called()  # the fit still runs after the cells

    def test_the_1282_gate_pack_is_registered(self):
        # Without a pack for the candidate's width the gate falls back to the 1256 `fresh20k` and scores shifted columns -
        # the 11/12 refusal (L670). The 1282 entry must be the FOREIGN ruler (L699): `champ1282sp` is the player's own play
        # and sits inside value_1's fine-tune, so it can license a member but never judge one.
        self.assertIn(1282, league_run.GATE_PACK_BY_WIDTH)
        self.assertTrue(league_run.GATE_PACK_BY_WIDTH[1282].endswith("served_net1282"))
        self.assertFalse(league_run.GATE_PACK_BY_WIDTH[1282].endswith("champ1282sp"))


if __name__ == "__main__":
    unittest.main()
