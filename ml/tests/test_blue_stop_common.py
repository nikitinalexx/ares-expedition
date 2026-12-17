"""Round 29 blue_stop_common contracts."""
import copy
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import blue_stop_common as common  # noqa: E402
import blue_stop_fixtures as fx  # noqa: E402


class BlueStopCommonTest(unittest.TestCase):

    def test_prevalence_validation_and_alias_identity(self):
        doc = fx.make_prevalence_doc()
        common.validate_prevalence(doc)
        bad = copy.deepcopy(doc)
        bad["counters"]["parentStopArgmaxGe2Menus"] = 1
        with self.assertRaises(common.ValidationError):
            common.validate_prevalence(bad)
        bad = copy.deepcopy(doc)
        bad["counters"]["malformedStopMenus"] = 1
        with self.assertRaises(common.ValidationError):
            common.validate_prevalence(bad)
        bad = copy.deepcopy(doc)
        bad["counters"]["menus"] += 1
        with self.assertRaises(common.ValidationError):
            common.validate_prevalence(bad)
        bad = copy.deepcopy(doc)
        bad["byType"][common.TYPE]["deployedStopGe2Menus"] = 99
        with self.assertRaises(common.ValidationError):
            common.validate_prevalence(bad)

    def test_blue_labels_validation_c2_identities(self):
        doc = fx.make_label_doc()
        common.validate_blue_labels(doc)
        bad = copy.deepcopy(doc)
        bad["rows"][0]["matchedStopScore"] += 1.0
        with self.assertRaises(common.ValidationError):
            common.validate_blue_labels(bad)
        bad = copy.deepcopy(doc)
        bad["rows"][0]["gapRaw"] += 1.0
        with self.assertRaises(common.ValidationError):
            common.validate_blue_labels(bad)
        bad = copy.deepcopy(doc)
        bad["rows"][0]["deployedIsStop"] = not bad["rows"][0]["deployedIsStop"]
        with self.assertRaises(common.ValidationError):
            common.validate_blue_labels(bad)
        bad = copy.deepcopy(doc)
        bad["counters"]["policyStopMenus"] = 1
        with self.assertRaises(common.ValidationError):
            common.validate_blue_labels(bad)
        bad = copy.deepcopy(doc)
        bad["counters"]["undeployed"] = 0
        with self.assertRaises(common.ValidationError):
            common.validate_blue_labels(bad)
        bad = copy.deepcopy(doc)
        bad["counters"]["eligibleMenus"] += 1
        with self.assertRaises(common.ValidationError):
            common.validate_blue_labels(bad)

    def test_outcome_validation_small_fixture(self):
        doc = fx.make_outcome_doc(positions=4, worlds=2, seed0=4910000, n_stop=2)
        common.validate_outcome(doc, positions=4, worlds=2, seed0=4910000)
        bad = copy.deepcopy(doc)
        bad["counters"]["policyStopMenus"] = 1
        with self.assertRaises(common.ValidationError):
            common.validate_outcome(bad, positions=4, worlds=2, seed0=4910000)
        bad = copy.deepcopy(doc)
        bad["counters"]["rejectedDeployedStopPositions"] = 0
        with self.assertRaises(common.ValidationError):
            common.validate_outcome(bad, positions=4, worlds=2, seed0=4910000)
        bad = copy.deepcopy(doc)
        bad["rows"][0]["stopWorlds"] = bad["rows"][0]["stopWorlds"][:-1]
        with self.assertRaises(common.ValidationError):
            common.validate_outcome(bad, positions=4, worlds=2, seed0=4910000)
        bad = copy.deepcopy(doc)
        bad["rows"][0]["rawStopScore"] = 5.0
        with self.assertRaises(common.ValidationError):
            common.validate_outcome(bad, positions=4, worlds=2, seed0=4910000)

    def test_corrected_replay_validation_identity_and_schema(self):
        doc = fx.make_replay_doc(positions=2)
        common.validate_corrected_replay_doc(doc, positions=2, seed0=4110000)
        bad = copy.deepcopy(doc)
        bad["rows"][0]["matchedStopScore"] = 1.0
        with self.assertRaises(common.ValidationError):
            common.validate_corrected_replay_doc(bad, positions=2, seed0=4110000)
        bad = copy.deepcopy(doc)
        bad["counters"]["unscoredActMenus"] = 1
        with self.assertRaises(common.ValidationError):
            common.validate_corrected_replay_doc(bad, positions=2, seed0=4110000)
        bad = copy.deepcopy(doc)
        bad["counters"]["extra"] = 0
        with self.assertRaises(common.ValidationError):
            common.validate_corrected_replay_doc(bad, positions=2, seed0=4110000)
        bad = copy.deepcopy(doc)
        bad["rows"][0]["deployedId"] = 0
        with self.assertRaises(common.ValidationError):
            common.validate_corrected_replay_doc(bad, positions=2, seed0=4110000)


if __name__ == "__main__":
    unittest.main()
