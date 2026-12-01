"""A `--prev` that warm-starts nothing must fail, not train from scratch with the parent's name in the metrics.

Why: the critic of 01/12 (docs/archive/CRITIC_3011.md, section 5 item 1) found that `train_policy_ce.py` - the trainer that made
the champion and every policy cell of the day - returns False from `warm_start` in silence while `metrics["prev"]` still
records the parent. That is L410's defect in the trainer the day's results came from, unguarded until now.

The test needs a real pack because the pools must load; it is skipped when the machine has no local pack (the repo does
not ship corpora).
"""
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ML = os.path.dirname(HERE)
PACK = "C:/ares/pack/plansmoke"


@unittest.skipUnless(os.path.isdir(PACK), "no local pack to load pools from")
class WarmStartGuardTest(unittest.TestCase):

    def test_an_unreadable_parent_exits_instead_of_training_from_scratch(self):
        out = os.path.join(os.path.dirname(PACK), "prev_guard_out")
        result = subprocess.run([sys.executable, os.path.join(ML, "train_policy_ce.py"), "--packed", PACK,
                                 "--out", out, "--prev", "C:/no-such-bundle", "--epochs", "1"],
                                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3000)
        self.assertNotEqual(0, result.returncode, "a silent from-scratch run is the defect")
        combined = (result.stdout or "") + (result.stderr or "")
        self.assertIn("warm-started NOTHING", combined)
        self.assertIn("--prev", combined, "the message must name the flag the user has to fix")


if __name__ == "__main__":
    unittest.main()
