"""The sequential ruler (COPLAN round 10 Stage 3 / Review 41): spending, joint-null boundaries, calibration, refusals."""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import sequential  # noqa: E402


def write_pair(forward_outcomes, reverse_outcomes, forward_decks, reverse_decks):
    folder = tempfile.mkdtemp()
    forward = os.path.join(folder, "forward.csv")
    reverse = os.path.join(folder, "reverse.csv")
    with open(forward, "w", encoding="utf-8") as handle:
        for i, (outcome, deck) in enumerate(zip(forward_outcomes, forward_decks)):
            handle.write("%d,%d,%s\n" % (i, outcome, deck))
    with open(reverse, "w", encoding="utf-8") as handle:
        for i, (outcome, deck) in enumerate(zip(reverse_outcomes, reverse_decks)):
            handle.write("%d,%d,%s\n" % (i, outcome, deck))
    return forward, reverse


class SequentialRulerTest(unittest.TestCase):

    def test_spending_is_monotone_and_exhausts_alpha(self):
        self.assertEqual(sequential.ldobf_spending(0.0, 0.05), 0.0)
        self.assertAlmostEqual(sequential.ldobf_spending(1.0, 0.05), 0.05, places=12)
        values = [sequential.ldobf_spending(k / 8.0, 0.05) for k in range(1, 9)]
        self.assertTrue(all(values[i] < values[i + 1] for i in range(len(values) - 1)))
        self.assertLess(values[0], 1e-6)

    def test_boundaries_come_from_the_joint_null_and_decrease(self):
        looks = [1000 * k for k in range(1, 9)]
        bounds, cumulative = sequential.boundaries(looks, 0.05)
        self.assertEqual(len(bounds), 8)
        self.assertTrue(all(bounds[i] >= bounds[i + 1] for i in range(len(bounds) - 1)),
                        "OBF two-sided boundaries must be non-increasing: %s" % bounds)
        self.assertTrue(bounds[0] > 4.0 and bounds[-1] > 1.96)
        self.assertAlmostEqual(cumulative, 0.05, delta=0.002,
                               msg="joint-null cumulative crossing at the final look must be ~alpha: %.4f" % cumulative)

    def test_calibration_is_seeded_and_the_alternative_beats_the_null(self):
        null_a = sequential.simulate(4000, 0.05, 8, 500, 0.5, 12345, p1=0.52, cp_stop=0.10, use_futility=True)
        null_b = sequential.simulate(4000, 0.05, 8, 500, 0.5, 12345, p1=0.52, cp_stop=0.10, use_futility=True)
        self.assertEqual(null_a["rejection_rate"], null_b["rejection_rate"])
        self.assertGreater(null_a["rejection_rate"], 0.025)
        self.assertLess(null_a["rejection_rate"], 0.075)
        alt = sequential.simulate(4000, 0.05, 8, 500, 0.55, 12345, p1=0.52, cp_stop=0.10, use_futility=True)
        self.assertGreater(alt["rejection_rate"], 0.95)
        self.assertGreater(alt["stopped_early_rate"], 0.5)
        self.assertFalse(sequential.calibration_pass({"rejection_rate": 0.06}, 0.05))

    def test_futility_never_stops_a_negative_candidate(self):
        # look 1: 3 decisive games, 1 win 2 losses -> z < 0; conditional power is tiny, but a two-sided trial must not
        # stop a candidate trending negative for futility (it continues to the harm boundary).
        plan = {"alpha": 0.05, "block_games": 2, "n_looks": 2, "p1": 0.52, "cp_stop": 0.10}
        look1 = write_pair([1, -1], [0, -1], ["f1", "f2"], ["r1", "r2"])
        look2 = write_pair([1, 1], [1, 1], ["f3", "f4"], ["r3", "r4"])
        record = sequential.evaluate_plan(plan, [look1, look2])
        self.assertEqual(record["looks"][0]["verdict"], "continue")

    def test_efficacy_stop_when_all_wins(self):
        plan = {"alpha": 0.05, "block_games": 500, "n_looks": 8, "p1": 0.52, "cp_stop": 0.10}
        pairs = []
        for k in range(1, 9):
            pairs.append(write_pair([1] * 500, [0] * 500, ["f%d_%d" % (k, i) for i in range(500)],
                                    ["r%d_%d" % (k, i) for i in range(500)]))
        record = sequential.evaluate_plan(plan, pairs)
        self.assertEqual(record["verdict"], "efficacy")
        self.assertTrue(record["rejected"])
        self.assertEqual(len(record["looks"]), 1)

    def test_monitor_refuses_failed_games_duplicate_decks_and_wrong_size(self):
        plan = {"alpha": 0.05, "block_games": 2, "n_looks": 2, "p1": 0.52, "cp_stop": 0.10}
        # look 1 negative-trending (z < 0, no futility, no efficacy) so the monitor actually reaches look 2
        view_a = write_pair([-1, -1], [-1, 1], ["d1", "d2"], ["e1", "e2"])
        view_b = write_pair([1, 1], [1, 1], ["d3", "d4"], ["e3", "e4"])
        bad, _ = write_pair([2, 1], [0, 1], ["x1", "x2"], ["y1", "y2"])
        with self.assertRaises(SystemExit):
            sequential.evaluate_plan(plan, [(bad, view_a[1]), view_b])
        repeated, _ = write_pair([1, 0], [0, 1], ["d1", "d9"], ["e5", "e6"])
        with self.assertRaises(SystemExit):
            sequential.evaluate_plan(plan, [(view_a[0], view_a[1]), (repeated, view_b[0])])
        small_f, small_r = write_pair([1], [0], ["s1"], ["s2"])
        with self.assertRaises(SystemExit):
            sequential.evaluate_plan(plan, [(small_f, small_r), view_b])

    def test_monitor_refuses_to_overwrite_a_record(self):
        plan = {"alpha": 0.05, "block_games": 2, "n_looks": 2, "p1": 0.52, "cp_stop": 0.10}
        view_a = write_pair([1, 1], [1, 1], ["d1", "d2"], ["e1", "e2"])
        view_b = write_pair([1, 0], [0, 1], ["d3", "d4"], ["e3", "e4"])
        out = os.path.join(tempfile.mkdtemp(), "record.json")
        sequential.evaluate_plan(plan, [view_a, view_b], out)
        with self.assertRaises(SystemExit):
            sequential.evaluate_plan(plan, [view_a, view_b], out)


if __name__ == "__main__":
    unittest.main()
