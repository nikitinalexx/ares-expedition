"""The world guard: a player keeps a plan only if its behaviour is closer to the world it trained in than to the old one.

Why this exists: the plan screen of 01/12 nudged a phase-3 player into 1/2 and read the loss as "the plan is bad" (L417,
withdrawn in L418). The world experiment trains the player IN the plan's world, so before any cell the player must be shown
to reproduce that world - otherwise the cell would measure the old player again.
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import world_run  # noqa: E402

CHAMPION = {"1": 0.135, "2": 0.270, "3": 0.223, "4": 0.119, "5": 0.254}
WORLD = {"1": 0.28, "2": 0.24, "3": 0.20, "4": 0.10, "5": 0.18}


class GuardTest(unittest.TestCase):

    def test_distance_is_l1_over_the_union_of_keys(self):
        self.assertAlmostEqual(world_run.distance({"1": 0.5, "2": 0.5}, {"1": 0.3, "2": 0.7}), 0.4, places=9)
        self.assertAlmostEqual(world_run.distance({"1": 1.0}, {"2": 1.0}), 2.0, places=9)

    def test_a_player_that_reproduces_its_world_keeps_the_plan(self):
        player = {"1": 0.27, "2": 0.25, "3": 0.19, "4": 0.11, "5": 0.18}
        self.assertTrue(world_run.keeps_plan(player, WORLD, CHAMPION))

    def test_a_player_that_never_left_the_old_plan_does_not(self):
        player = dict(CHAMPION)
        self.assertFalse(world_run.keeps_plan(player, WORLD, CHAMPION),
                         "the champion's own mix must fail its own guard, or the guard measures nothing")

    def test_the_guard_is_not_a_formality_near_the_midpoint(self):
        # equidistant mixes: the closer-to-the-world condition is strict, so a tie is NOT a pass
        middle = {key: (WORLD[key] + CHAMPION[key]) / 2 for key in WORLD}
        self.assertFalse(world_run.keeps_plan(middle, WORLD, CHAMPION))


if __name__ == "__main__":
    unittest.main()
