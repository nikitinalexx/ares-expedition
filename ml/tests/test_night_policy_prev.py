"""The night's policy must FINE-TUNE the current one, not start over: the ladder is a chain, not a series of fresh models.

Why: the deployed champion's own `ce_metrics.json` records `prev: 1120_clean5000` - every iteration warm-starts from its
predecessor - and HANDOFF says "the ladder is fine-tuning, not from-scratch training". The night loop passed no `--prev`,
so each iteration trained a fresh policy on one 20k corpus, which is exactly the recipe that measured 47.0 against a base
of 49.9 (L200, "expert iteration does not transfer the search"). This test fails if the loop loses the warm start again.
"""
import os
import sys
import types
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import night_loop  # noqa: E402


def args(**overrides):
    values = {"epochs_policy": 2, "entropy": 0.01, "adv_weight_clip": "0.2,3.0", "no_policy_prev": False}
    values.update(overrides)
    return types.SimpleNamespace(**values)


class PolicyCommandTest(unittest.TestCase):

    def test_the_current_policy_is_the_warm_start(self):
        command = night_loop.policy_training_args("PACK", "OUT", "D:/ares/runs/policy/prev", args())
        self.assertIn("--prev", command)
        self.assertEqual(command[command.index("--prev") + 1], "D:/ares/runs/policy/prev")

    def test_the_first_iteration_of_a_fresh_night_also_warm_starts(self):
        command = night_loop.policy_training_args("PACK", "OUT", "D:/ares/runs/policy/boot3", args())
        self.assertIn("--prev", command, "the seed is the first link of the chain, not a special case")

    def test_the_ablation_turns_it_off_and_says_so(self):
        command = night_loop.policy_training_args("PACK", "OUT", "D:/ares/runs/policy/prev", args(no_policy_prev=True))
        self.assertNotIn("--prev", command, "the from-scratch recipe stays available as an ablation")

    def test_the_trainer_is_the_one_that_made_the_champion(self):
        command = night_loop.policy_training_args("PACK", "OUT", "P", args())
        self.assertTrue(any(part.endswith("train_policy_ce.py") for part in command),
                        "train_all.py is a BCE-on-outcome Q trainer, not the candidate-CE imitation the engine consumes")


if __name__ == "__main__":
    unittest.main()
