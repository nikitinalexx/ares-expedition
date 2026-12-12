"""Two gate defects found by review 7 (06/12), both silent.

1. `brick_gate.gate()` passed `champion` as the 7th POSITIONAL argument of `gate_pieces`, whose 7th parameter is
   `allow_extra_mask` - so the CLI gate judged every bundle against the pinned 27/11 ruler and allowed extra masks always
   (a non-empty string is truthy), while printing that it had used `--champion`.
2. The trio MEAN dilutes a one-slot swap by three: a 0.01 bar on the mean admits a 0.03 downgrade of the member that was
   actually replaced - the wife-type case the gate exists to refuse.
"""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import brick_gate  # noqa: E402
import comparable  # noqa: E402
import value_rows  # noqa: E402


class GateCallTest(unittest.TestCase):

    def test_the_champion_argument_reaches_gate_pieces_as_a_keyword(self):
        captured = {}

        def fake_gate_pieces(policy, values, phase, mulligan, common_pack, max_rows, **kwargs):
            captured.update(kwargs)
            captured["common_pack"] = common_pack
            return [], [], 3

        original = brick_gate.gate_pieces
        brick_gate.gate_pieces = fake_gate_pieces
        try:
            with tempfile.TemporaryDirectory() as root:
                models = os.path.join(root, "models")
                for brick in ("policy", "value_1", "value_2", "value_3", "phase", "mulligan"):
                    os.makedirs(os.path.join(models, brick), exist_ok=True)
                    with open(os.path.join(models, brick, "model.json"), "w", encoding="utf-8") as handle:
                        handle.write("{}")
                with open(os.path.join(root, "RUN.json"), "w", encoding="utf-8") as handle:
                    json.dump({"built_from": {"value": [os.path.join(models, f"value_{i}") for i in (1, 2, 3)],
                                              "phase": os.path.join(models, "phase"),
                                              "mulligan": os.path.join(models, "mulligan")}}, handle)
                brick_gate.gate(root, champion="D:/ares/bundles/my_champion/models")
        finally:
            brick_gate.gate_pieces = original
        self.assertEqual(captured.get("champion"), "D:/ares/bundles/my_champion/models",
                         "the yardstick must be the caller's champion, not the pinned one")
        self.assertFalse(captured.get("allow_extra_mask", False),
                         "a champion path is not an extra-mask permission")


class SlotBarTest(unittest.TestCase):

    def test_a_one_slot_downgrade_is_refused_even_when_the_mean_looks_fine(self):
        # champion trio: 0.64, 0.63, 0.65 - candidate: 0.64, 0.63, 0.62 (one slot -0.03, mean -0.01)
        def fake_metrics(directory, kind):
            return {"auc": 0.95, "dropped": 0, "games": 20000, "r2": 0.64, "target": "margin"}

        def fake_same_rows(candidate_values, pack, max_rows, champion, metric="r2"):
            return 0.640, [0.64, 0.63, 0.65], [0.64, 0.63, 0.62]

        original = (comparable.metrics, comparable.same_rows)
        comparable.metrics = fake_metrics
        comparable.same_rows = fake_same_rows
        try:
            with tempfile.TemporaryDirectory() as root:
                dirs = []
                for name in ("cand_1", "cand_2", "cand_3"):
                    path = os.path.join(root, name)
                    os.makedirs(path, exist_ok=True)
                    with open(os.path.join(path, "model.json"), "w", encoding="utf-8") as handle:
                        json.dump({"observationHash": "same"}, handle)
                    dirs.append(path)
                rows, failures = comparable.check(
                    dirs[0], ",".join(dirs), dirs[0], dirs[0], 3, None, champion=root, common_pack="/pack",
                    expect_trio=True, members=3)
        finally:
            comparable.metrics, comparable.same_rows = original
        self.assertTrue(any("slot 3" in failure for failure in failures), failures)
        self.assertTrue(any(row[0].startswith("value[slot") for row in rows), rows)


if __name__ == "__main__":
    unittest.main()
