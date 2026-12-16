"""Round 22 follow-up: executable guard against hard-coded stop ids in the live OnePlySearch gate.

The STANDARD_ACTION bug was a comparison against BuildCardDecisions.STOP (65535) instead of the type-specific
stopId (0). This test fails if a direct candidate-id comparison to BuildCardDecisions.STOP returns to OnePlySearch,
and pins the centralized type-specific helper contract used by the gate.
"""
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
ONEPLY = os.path.join(ROOT, "src", "main", "java", "com", "terraforming", "ares", "services", "agent",
                      "OnePlySearch.java")


class StopGateSourceGuardTest(unittest.TestCase):

    def test_no_hardcoded_build_card_stop_comparison_in_search(self):
        with open(ONEPLY, encoding="utf-8") as handle:
            source = handle.read()
        direct = re.findall(r"(?:==|!=)\s*BuildCardDecisions\.STOP", source)
        self.assertEqual(direct, [],
                         "OnePlySearch must compare candidate ids against the type-specific stopId helper, "
                         "not a hard-coded BuildCardDecisions.STOP")
        self.assertIn("static int stopIdOf(DecisionType type)", source)
        self.assertIn("static boolean isStopId(DecisionType type, int id)", source)
        self.assertIn("int stopId = stopIdOf(decision.type());", source)
        self.assertIn("options.get(policy).id() == stopId", source)
        self.assertEqual(source.count("options.get(policy).id() == stopId"), 2,
                         "both rankThis gate and blueReturnedIndex diagnostic must use stopId")
        self.assertNotIn("forceId > 0", source)


if __name__ == "__main__":
    unittest.main()
