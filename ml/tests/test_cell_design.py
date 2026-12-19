"""The gate the owner asked for (07/12): every cell declares what it means, and the runner refuses a mismatch.

The test that matters is the L547 mistake: a question about a CALLER opponent, launched as a mirror of two bundles with no clamp.
That cell ran for an hour and produced a number I published as the answer. It must be impossible to launch now.
"""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import cell_design  # noqa: E402


CALLER_QUESTION = {"question": "does a critic trained against a caller play better against a caller?",
                   "kind": "vs_opponent", "candidate": "2026-12-07_callerworld",
                   "opponent": "2026-12-06_phase2", "opponent_behaviour": "caller",
                   "rule": "candidate > 65.06 % by more than the interval"}


class TheMistakeCannotLaunchTest(unittest.TestCase):

    def test_the_L547_mirror_is_refused(self):
        # exactly what ran: candidate vs champion, no clamp anywhere
        failures = cell_design.validate(CALLER_QUESTION, "caller", "champ", extra=[])
        self.assertTrue(any("mirror of two bundles" in failure for failure in failures), failures)

    def test_the_same_question_with_the_clamp_is_allowed(self):
        failures = cell_design.validate(CALLER_QUESTION, "2026-12-07_callerworld", "2026-12-06_phase2",
                                        extra=["ares.agent.preferPhase2=3"])
        self.assertEqual(failures, [])

    def test_the_candidate_must_sit_in_the_candidate_seat(self):
        failures = cell_design.validate(CALLER_QUESTION, "2026-12-06_phase2", "2026-12-07_callerworld",
                                        extra=["ares.agent.preferPhase2=3"])
        self.assertTrue(any("CANDIDATE" in failure for failure in failures), failures)

    def test_a_clamp_on_the_wrong_seat_is_refused(self):
        failures = cell_design.validate(CALLER_QUESTION, "2026-12-07_callerworld", "2026-12-06_phase2",
                                        extra=["ares.agent.preferPhase=3"])
        self.assertTrue(any("mirror of two bundles" in failure for failure in failures), failures)

    def test_a_bundle_against_itself_is_refused(self):
        design = dict(CALLER_QUESTION, candidate="2026-12-06_phase2", opponent="2026-12-06_phase2")
        failures = cell_design.validate(design, "2026-12-06_phase2", "2026-12-06_phase2",
                                        extra=["ares.agent.preferPhase2=3"])
        self.assertTrue(any("against itself" in failure for failure in failures), failures)

    def test_a_global_flag_on_a_self_pair_is_refused(self):
        # 08/12: the blue-playout re-probe ran this shape and measured a symmetric mirror, not the lever (L586 -> L588).
        design = {"question": "does the blue round playout pay?", "kind": "flag", "candidate": "2026-12-06_phase2",
                  "opponent": "2026-12-06_phase2", "opponent_behaviour": "none", "rule": "> 50 + 2 SE"}
        failures = cell_design.validate(design, "champ", "champ",
                                        extra=["ares.agent.search.playout=PERFORM_BLUE_ACTION"])
        self.assertTrue(any("SYMMETRIC" in failure for failure in failures), failures)

    def test_a_seat_b_flag_on_a_self_pair_is_allowed(self):
        design = {"question": "does a caller-clamped seat B beat an unclamped one?", "kind": "flag",
                  "candidate": "2026-12-06_phase2", "opponent": "2026-12-06_phase2",
                  "opponent_behaviour": "caller", "rule": "> 50 + 2 SE"}
        failures = cell_design.validate(design, "champ", "champ", extra=["ares.agent.preferPhase2=3"])
        self.assertEqual(failures, [])

    def test_a_mirror_needs_no_clamp_but_needs_a_rule(self):
        design = {"question": "does the new phase critic beat the champion?", "kind": "mirror",
                  "candidate": "2026-12-07_phaseworld4", "opponent": "2026-12-06_phase2",
                  "opponent_behaviour": "none", "rule": "swapped > 50 %"}
        self.assertEqual(cell_design.validate(design, "cand", "champ"), [])

    def test_a_declared_none_but_clamped_cell_is_refused(self):
        design = {"question": "mirror", "kind": "mirror", "candidate": "a", "opponent": "b",
                  "opponent_behaviour": "none", "rule": "swapped > 50 %"}
        failures = cell_design.validate(design, "a", "b", extra=["ares.agent.preferPhase2=3"])
        self.assertTrue(any("declare the behaviour" in failure for failure in failures), failures)

    def test_a_treatment_copy_with_a_jvm_global_flag_is_refused(self):
        design = {"question": "does playout pay?", "kind": "flag", "candidate": "bundle_treat",
                  "opponent": "bundle", "opponent_behaviour": "none", "rule": "> 50 + 2 SE",
                  "treatment": True}
        for flag in ("ares.agent.search.playout=PERFORM_BLUE_ACTION",
                     "ares.agent.search.junkGate=MULLIGAN",
                     "ares.agent.search.phasePlayout=true",
                     "ares.agent.search.determinize=true"):
            failures = cell_design.validate(design, "bundle_treat", "bundle", extra=[flag])
            self.assertTrue(any("JVM-global" in failure for failure in failures), (flag, failures))

    def test_a_treatment_copy_with_a_one_seat_port_is_allowed(self):
        design = {"question": "does blue playout pay?", "kind": "flag", "candidate": "bundle_treat",
                  "opponent": "bundle", "opponent_behaviour": "none", "rule": "> 50 + 2 SE",
                  "treatment": True}
        failures = cell_design.validate(design, "bundle_treat", "bundle",
                                        extra=["ares.agent.search.playoutExtra=PERFORM_BLUE_ACTION"])
        self.assertEqual(failures, [])


class TheAuditSeesWhoPlayedTest(unittest.TestCase):

    def test_a_members_file_that_contradicts_the_declaration_fails(self):
        with tempfile.TemporaryDirectory() as root:
            cell_design.write(CALLER_QUESTION, root)
            os.makedirs(os.path.join(root, "x"))
            import json
            json.dump({"cand": {"models": "D:/ares/bundles/2026-12-07_callerworld/models/policy"},
                       "opp": {"models": "D:/ares/bundles/2026-12-07_phaseworld4/models/policy"}},
                      open(os.path.join(root, "members.json"), "w", encoding="utf-8"))
            failures = cell_design.audit(root)
        self.assertTrue(any("seat B played" in failure for failure in failures), failures)

    def test_an_undeclared_cell_fails_the_audit(self):
        with tempfile.TemporaryDirectory() as root:
            failures = cell_design.audit(root)
        self.assertTrue(any("without a declaration" in failure for failure in failures), failures)


if __name__ == "__main__":
    unittest.main()
