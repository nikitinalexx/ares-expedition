"""The plan flags must reach the JVM: a rotation that forgets them is the 30/11 card rotation again.

Why: `ml/gen_corpus.py` builds the generation command from the champion's RUN.json plus the arm's flags. The card
rotation passed `preferCards` only, so `planNudges` stayed off and no arm practised a different plan while the log said
"planRandom" (L411). The flags are now built by a pure function, and this test pins that (a) the plan flags appear with
the requested rate, (b) the default arm carries none of them.
"""
import argparse
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import gen_corpus  # noqa: E402


def arm(**overrides):
    values = {"out": "C:/ares/data/arm", "games": 5000, "games_per_chunk": 500,
              "matchups": "AGENT:AGENT:1", "threads": 8, "max_seconds": 0,
              "max_rows_per_game_type": 8, "prefer_cards": "", "plan_nudges": -1.0,
              "prefer_phase": "", "prefer_phase_rate": 0.35,
              "phase_profile": "", "phase_profile_rate": 1.0}
    values.update(overrides)
    return argparse.Namespace(**values)


FLAGS = {"ares.agent.search": "oneply", "ares.agent.valueModel": "C:/critic"}


class PlanFlagsTest(unittest.TestCase):

    def test_the_plan_rotation_switches_the_nudges_on(self):
        command = gen_corpus.build_command(arm(plan_nudges=0.5), FLAGS, "cp")
        self.assertIn("-Dares.agent.planRandom=true", command)
        self.assertIn("-Dares.agent.planNudges=true", command, "without this the codes are labels, not styles")
        self.assertIn("-Dares.agent.planNudgeRate=0.5", command)

    def test_a_default_arm_carries_no_plan_flags(self):
        command = gen_corpus.build_command(arm(), FLAGS, "cp")
        self.assertFalse([part for part in command if "planNudges" in part or "planRandom" in part],
                         "the deployed recipe must stay untouched unless the arm asks for a rotation")

    def test_the_card_rotation_still_assigns_codes(self):
        command = gen_corpus.build_command(arm(prefer_cards="12,34"), FLAGS, "cp")
        self.assertIn("-Dares.agent.planRandom=true", command)
        self.assertIn("-Dares.agent.preferCards=12,34", command)
        self.assertFalse([part for part in command if "planNudges" in part])

    def test_the_champion_flags_are_passed_through(self):
        command = gen_corpus.build_command(arm(), FLAGS, "cp")
        self.assertIn("-Dares.agent.search=oneply", command)
        self.assertIn("-Dares.agent.valueModel=C:/critic", command)

    def test_a_phase_profile_corpus_leans_to_the_listed_phases(self):
        command = gen_corpus.build_command(arm(prefer_phase="1,2,5"), FLAGS, "cp")
        self.assertIn("-Dares.agent.preferPhase=1,2,5", command)
        self.assertIn("-Dares.agent.preferPhaseRate=0.35", command,
                      "a rate of 1 is a compulsion that starves the economy; the profile must stay a preference")

    def test_a_default_arm_has_no_phase_preference(self):
        command = gen_corpus.build_command(arm(), FLAGS, "cp")
        self.assertFalse([part for part in command if "preferPhase" in part],
                         "the deployed recipe must keep picking its own phases unless the arm asks otherwise")


if __name__ == "__main__":
    unittest.main()
