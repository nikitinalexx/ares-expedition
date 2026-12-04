"""The phase and mulligan bricks are gated on the SAME ROWS of a common pack, not on their own training AUC (05/12).

Why: `comparable` compared a candidate's `train_metrics` AUC with a hardcoded champion number (phase 0.913, mulligan
0.9132) measured on a DIFFERENT corpus - and, for the mulligan, a different observation layout (`bc449b70` vs `99e231bd`
everywhere else). The deployed mulligan itself reads **0.5664** on `fresh20k`'s MULLIGAN rows, so a candidate trained on
current games could never beat the constant. This test pins the comparison to the common pack.
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import comparable  # noqa: E402
import value_rows  # noqa: E402


class SameRowsAucTest(unittest.TestCase):

    def test_the_comparison_reads_the_common_pack_for_both_sides(self):
        calls = []

        def fake_score(pack, model, types_list=None, max_rows=0):
            calls.append((pack, model, tuple(types_list or [])))
            auc = 0.90 if "champion" in model else 0.95
            return {"mean_r2": 0.0, "pooled": {"auc": auc, "rows": 10000}, "types": {}}

        original = value_rows.score
        value_rows.score = fake_score
        try:
            champion_auc, candidate_auc, rows = comparable.same_rows_auc(
                "C:/candidate/mulligan", "MULLIGAN", "C:/pack/common", champion="C:/champion")
        finally:
            value_rows.score = original
        self.assertEqual(champion_auc, 0.90)
        self.assertEqual(candidate_auc, 0.95)
        self.assertEqual(rows, 10000)
        self.assertEqual(len(calls), 2, "both sides must be scored on the same pack")
        self.assertTrue(all(call[0] == "C:/pack/common" for call in calls))
        self.assertTrue(all(call[2] == ("MULLIGAN",) for call in calls))
        self.assertIn(os.path.join("C:/champion", "mulligan"), calls[0][1])

    def test_the_phase_brick_uses_the_phase_directory(self):
        seen = []

        def fake_score(pack, model, types_list=None, max_rows=0):
            seen.append((model, tuple(types_list or [])))
            return {"mean_r2": 0.0, "pooled": {"auc": 0.9, "rows": 10}, "types": {}}

        original = value_rows.score
        value_rows.score = fake_score
        try:
            comparable.same_rows_auc("C:/candidate/phase", "PICK_PHASE", "C:/pack/common", champion="C:/champion")
        finally:
            value_rows.score = original
        self.assertIn(os.path.join("C:/champion", "phase"), seen[0][0])
        self.assertEqual(seen[0][1], ("PICK_PHASE",))


if __name__ == "__main__":
    unittest.main()
