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
              "phase_profile": "", "phase_profile_rate": 1.0, "explore": "",
              "phase_profile_when": "", "phase_profile_condition": "opponentBlueAtLeast:2",
              "opponent_code": -1, "opponent_code_rate": 0.5, "opponent_bundle": ""}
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

    def test_the_opponents_own_plan_reaches_the_jvm(self):
        """One world, two plans (05/12): seat B an engine player who refuses to call phase 3, seat A unchanged."""
        import json
        import tempfile
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "models", "policy"), exist_ok=True)
            with open(os.path.join(root, "RUN.json"), "w", encoding="utf-8") as handle:
                json.dump({"flags": {}}, handle)
            command = gen_corpus.build_command(
                arm(phase_profile2="1:0.25,2:0.35,5:0.25,4:0.10,3:0.05",
                    opponent_code=6, opponent_code_rate=0.5, opponent_bundle=root, matchups="AGENT:AGENT_V2:1"),
                FLAGS, "cp")
            self.assertIn(f"-Dares.agent.models2={os.path.join(root, 'models', 'policy')}", command,
                          "seat B needs its own models to be a player")
        self.assertIn("-Dares.agent.phaseProfile2=1:0.25,2:0.35,5:0.25,4:0.10,3:0.05", command)
        self.assertIn("-Dares.agent.planCode2=6", command, "the code must be seat B's, not both seats'")
        self.assertIn("-Dares.agent.planNudgeRate=0.5", command)
        self.assertNotIn("-Dares.agent.phaseProfile=", command,
                         "seat A must keep its own plan; only the seat-B profile is set")

    def test_a_default_arm_has_no_second_plan(self):
        command = gen_corpus.build_command(arm(), FLAGS, "cp")
        self.assertFalse([part for part in command if "phaseProfile2" in part or "planCode2" in part],
                         "the deployed recipe must not force a plan on the opponent")

    def test_a_second_seat_plan_without_a_second_seat_is_refused(self):
        """`phaseProfile2` is read only for an AGENT_V2 seat: with a mirror matchup it would do nothing (review 5)."""
        with self.assertRaises(SystemExit):
            gen_corpus.build_command(arm(phase_profile2="3:0.05,1:0.25", matchups="AGENT:AGENT:1"), FLAGS, "cp")
        with self.assertRaises(SystemExit):
            gen_corpus.build_command(arm(phase_profile2="3:0.05,1:0.25", phase_profile_rate=0.0,
                                         matchups="AGENT:AGENT_V2:1"), FLAGS, "cp")

    def test_the_engines_half_of_a_plan_is_seat_b_only_and_needs_seat_b(self):
        """An engine opponent needs action cards; the flag is per seat, so a mirror matchup must refuse it (05/12)."""
        with self.assertRaises(SystemExit):
            gen_corpus.build_command(arm(opponent_active_cards=True, matchups="AGENT:AGENT:1"), FLAGS, "cp")
        command = gen_corpus.build_command(arm(opponent_active_cards=True, matchups="AGENT:AGENT_V2:1"), FLAGS, "cp")
        self.assertIn("-Dares.agent.preferActiveCards2=true", command)

    def test_the_opponent_flags_supply_the_second_seat_themselves(self):
        """`--opponent-code`/`--opponent-bundle` set `AGENT:AGENT_V2:1`, so the guards must run AFTER they do.

        The first version checked the matchups before those flags rewrote them, so the exact invocation the engine-world
        chain uses (default matchups + `--opponent-code`) died on a flag that was about to be satisfied.
        """
        import os as _os, tempfile, json as _json
        with tempfile.TemporaryDirectory() as root:
            _os.makedirs(_os.path.join(root, "models", "policy"), exist_ok=True)
            with open(_os.path.join(root, "RUN.json"), "w", encoding="utf-8") as handle:
                _json.dump({"flags": {}}, handle)
            command = gen_corpus.build_command(
                arm(opponent_code=6, opponent_active_cards=True, opponent_bundle=root,
                    phase_profile2="1:0.25,2:0.35,5:0.25,4:0.10,3:0.05"),
                FLAGS, "cp")
        self.assertIn("-Dares.agent.planCode2=6", command)
        self.assertIn("-Dares.agent.preferActiveCards2=true", command)
        self.assertIn("-Dares.agent.phaseProfile2=1:0.25,2:0.35,5:0.25,4:0.10,3:0.05", command)


class ZeroLaunchTest(unittest.TestCase):
    """A `--zero` launch must carry NO learned player and must declare its width.

    Why (critic 13/12, findings 1 and 2): the seed launched without `--bundle` inherited `CHAMPION` (five_it1: search=oneply,
    a policy and four critics), so the "random" seat decided 13 types by search and only the build by `buildAlways`; its
    games averaged 108.2 final score against the legacy random world's 74.7. And the engine's default layout is 1256
    columns while the served champion speaks 1282 (`2026-12a`), so the seed could not be compared with the champion.
    """

    BUNDLE = {"ares.agent.search": "oneply", "ares.agent.search.phasePlayout": "true",
              "ares.agent.models": "C:/b/policy", "ares.agent.models2": "C:/b2/policy",
              "ares.agent.valueModel": "C:/b/value_1,C:/b/value_2", "ares.agent.valueModel.phase": "C:/b/phase",
              "ares.agent.valueModel.mulligan": "C:/b/mulligan", "ares.obs.layout": "2026-12a"}

    def test_no_learned_player_survives(self):
        command = gen_corpus.build_command(arm(zero=True), self.BUNDLE, "cp")
        joined = " ".join(command)
        for prefix in ("-Dares.agent.search", "-Dares.agent.models", "-Dares.agent.valueModel"):
            self.assertNotIn(prefix, joined, "a zero launch cannot inherit %s" % prefix)

    def test_the_width_is_declared_explicitly(self):
        command = gen_corpus.build_command(arm(zero=True), self.BUNDLE, "cp")
        self.assertIn("-Dares.obs.layout=2026-12a", command, "1282 is the served champion's width")

    def test_a_non_zero_launch_is_untouched(self):
        command = gen_corpus.build_command(arm(), self.BUNDLE, "cp")
        self.assertIn("-Dares.agent.search=oneply", command)
        self.assertIn("-Dares.agent.models=C:/b/policy", command)

    def test_the_other_width_is_available(self):
        command = gen_corpus.build_command(arm(zero=True, zero_layout="2026-12"), self.BUNDLE, "cp")
        self.assertIn("-Dares.obs.layout=2026-12", command)

    def test_the_zero_launch_declares_itself(self):
        """The alarm lines (`[POLICY] NO MODEL LOADED`, `[SEARCH] OFF`) are the DEPLOY checks; a zero launch must say that
        its lack of a player is the goal (Review 33, finding 16)."""
        command = gen_corpus.build_command(arm(zero=True), self.BUNDLE, "cp")
        self.assertIn("-Dares.seed.zero=true", command)

    def test_a_set_cannot_re_break_the_width(self):
        """`--set` runs AFTER the zero's forced layout, so this would silently undo it."""
        with self.assertRaises(SystemExit):
            gen_corpus.build_command(arm(zero=True, set=["ares.obs.layout=2026-01"]), self.BUNDLE, "cp")

    def test_the_world_rules_are_part_of_the_corpus_identity(self):
        """The zero's rules arrive through `--set`; a corpus whose rules live only in a shell history cannot be compared
        (METHOD 32.4; Review 33, finding 14)."""
        identity = gen_corpus.corpus_identity(arm(bundle="C:/ares/bundles/champ", seed=1201, zero=True,
                                                 set=["ares.random.spMinMc=51", "ares.agent.buildAlways=true"]))
        self.assertEqual(identity["set"], ["ares.agent.buildAlways=true", "ares.random.spMinMc=51"])


if __name__ == "__main__":
    unittest.main()
