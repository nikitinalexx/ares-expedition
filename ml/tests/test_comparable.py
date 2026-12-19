"""The brick gate must refuse a half-built candidate, and name the brick.

Why: on 01/12 the agent wrote the plan (docs/archive/WORLD_PIPELINE.md: "iterate"; docs/archive/BRICKS.md: the brick list) and then, half a
day later, was one command away from comparing a one-lap candidate with a value R2 of 0.38 against a five-link champion
reading 0.66. The lesson was prose and prose does not stop a command. This test pins the gate: a comparable set passes, and
each missing or weak brick is named.
"""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import comparable  # noqa: E402

HEADS = ["BUILD_CARD", "PICK_PHASE", "MULLIGAN", "DRAFT_CARDS", "BLUE_INPUT", "BUILD_INPUT", "BUILD_PAYMENT",
         "DISCARD_CARDS", "PERFORM_BLUE_ACTION", "PICK_CORPORATION", "SELL_CARDS", "SELL_CARDS_LAST_ROUND",
         "STANDARD_ACTION", "UNMI_RT"]


def make(root, r2=0.62, phase_auc=0.88, mulligan_auc=0.88, games=19000, value_games=19000, corpora=None):
    policy = os.path.join(root, "policy")
    for head in HEADS:
        os.makedirs(os.path.join(policy, head), exist_ok=True)
    values = []
    for index in (1, 2, 3):
        directory = os.path.join(root, f"value_{index}")
        os.makedirs(directory, exist_ok=True)
        payload = {"val_r2": r2, "auc": 0.92, "dropped_columns": 268, "games": value_games, "target": "margin"}
        if corpora:
            payload["data"] = corpora[index - 1]
        with open(os.path.join(directory, "train_metrics.json"), "w") as handle:
            json.dump(payload, handle)
        values.append(directory)
    phase = os.path.join(root, "phase")
    os.makedirs(phase, exist_ok=True)
    json.dump({"auc": phase_auc, "dropped_columns": 268, "games": games, "target": "margin"},
              open(os.path.join(phase, "train_metrics.json"), "w"))
    mulligan = os.path.join(root, "mulligan")
    os.makedirs(mulligan, exist_ok=True)
    json.dump({"auc": mulligan_auc, "dropped_columns": 0, "games": games, "target": "margin"},
              open(os.path.join(mulligan, "train_metrics.json"), "w"))
    return policy, ",".join(values), phase, mulligan


class DistinctCorporaTest(unittest.TestCase):
    """The rule the day adopted is one member per CORPUS; counting members does not enforce it (critic 02/12)."""

    def test_a_declared_volume_waiver_moves_the_bar_not_the_rule(self):
        """`cycle3` stopped at 17 941 of 18 000 with a DISK_LOW event (Review 35): 59 games short, a declared waiver."""
        root = tempfile.mkdtemp()
        policy, values, phase, mulligan = make(root, value_games=17941, corpora=["a", "b", "c"])
        _, failures = comparable.check(policy, values, phase, mulligan, laps=3, require_distinct_corpora=True)
        self.assertTrue(any("17941" in item for item in failures), failures)
        _, failures = comparable.check(policy, values, phase, mulligan, laps=3, require_distinct_corpora=True,
                                       volume_waiver=59)
        self.assertFalse(any("17941" in item for item in failures), failures)

    def test_three_seeds_of_one_corpus_are_refused(self):
        root = tempfile.mkdtemp()
        policy, values, phase, mulligan = make(root, corpora=["same", "same", "same"])
        _, failures = comparable.check(policy, values, phase, mulligan, laps=3,
                                       require_distinct_corpora=True)
        self.assertTrue(any("distinct corpora" in item for item in failures), failures)

    def test_three_distinct_corpora_pass(self):
        root = tempfile.mkdtemp()
        policy, values, phase, mulligan = make(root, corpora=["a", "b", "c"])
        _, failures = comparable.check(policy, values, phase, mulligan, laps=3,
                                       require_distinct_corpora=True)
        self.assertEqual(failures, [])

    def test_an_unprovable_corpus_fails_rather_than_counting_as_distinct(self):
        # No `data` in train_metrics: "unknown" three times must not read as three distinct corpora.
        root = tempfile.mkdtemp()
        policy, values, phase, mulligan = make(root)
        _, failures = comparable.check(policy, values, phase, mulligan, laps=3,
                                       require_distinct_corpora=True)
        self.assertTrue(any("cannot prove distinct corpora" in item for item in failures), failures)

    def test_a_four_member_ensemble_is_allowed_when_asked(self):
        root = tempfile.mkdtemp()
        policy, values, phase, mulligan = make(root, corpora=["a", "b", "c", "d"])
        four = values + "," + os.path.join(root, "value_3")
        # a 4-member candidate must be gated as four, not refused for not being three
        _, failures = comparable.check(policy, four, phase, mulligan, laps=3, members=4,
                                       require_distinct_corpora=True)
        self.assertFalse(any("deploys 4 members" in item for item in failures), failures)


class BrickGateTest(unittest.TestCase):

    def test_a_comparable_candidate_passes(self):
        with tempfile.TemporaryDirectory() as root:
            policy, values, phase, mulligan = make(root)
            _, failures = comparable.check(policy, values, phase, mulligan, laps=3, guard_l1=0.20)
            self.assertEqual([], failures)

    def test_a_low_value_is_named(self):
        with tempfile.TemporaryDirectory() as root:
            policy, values, phase, mulligan = make(root, r2=0.38)
            _, failures = comparable.check(policy, values, phase, mulligan, laps=3, guard_l1=0.20)
            self.assertTrue(any("R2" in failure for failure in failures), failures)

    def test_a_borrowed_mulligan_is_named(self):
        with tempfile.TemporaryDirectory() as root:
            policy, values, phase, _ = make(root)
            _, failures = comparable.check(policy, values, phase, "", laps=3, guard_l1=0.20)
            self.assertTrue(any("mulligan" in failure for failure in failures), failures)

    def test_one_lap_is_not_a_runner(self):
        with tempfile.TemporaryDirectory() as root:
            policy, values, phase, mulligan = make(root)
            _, failures = comparable.check(policy, values, phase, mulligan, laps=1, guard_l1=0.20)
            self.assertTrue(any("lap" in failure for failure in failures), failures)

    def test_a_hybrid_fails_the_guard_bar(self):
        with tempfile.TemporaryDirectory() as root:
            policy, values, phase, mulligan = make(root)
            _, failures = comparable.check(policy, values, phase, mulligan, laps=3, guard_l1=0.664)
            self.assertTrue(any("L1" in failure for failure in failures), failures)

    def test_a_wrong_mask_is_named(self):
        with tempfile.TemporaryDirectory() as root:
            policy, values, phase, mulligan = make(root)
            json.dump({"val_r2": 0.62, "auc": 0.92, "dropped_columns": 0, "games": 19000},
                      open(os.path.join(values.split(",")[0], "train_metrics.json"), "w"))
            _, failures = comparable.check(policy, values, phase, mulligan, laps=3, guard_l1=0.20)
            self.assertTrue(any("dropped columns" in failure for failure in failures), failures)


    def test_mixed_critic_targets_are_refused(self):
        with tempfile.TemporaryDirectory() as root:
            policy, values, phase, mulligan = make(root)
            path = os.path.join(values.split(",")[1], "train_metrics.json")
            blob = json.load(open(path))
            blob["target"] = "outcome"
            json.dump(blob, open(path, "w"))
            _, failures = comparable.check(policy, values, phase, mulligan, laps=3, guard_l1=0.20)
            self.assertTrue(any("mixed critic targets" in failure for failure in failures), failures)


if __name__ == "__main__":
    unittest.main()
