"""A cell must fail when the value ensemble it played is not the one its bundle names (silent no-op guard, METHOD 4).

The trio is deployed as `-Dares.agent.valueModel=a,b,c`. Parsed as a single path, the same bundle plays with `value_1`
alone, every cell still reads ~50 %, and nothing fails - the class of bug that cost three nights (L410, L412, L416).
`OnePlySearch` prints `(N net(s)`, so the cell's own log answers it.
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import cell_log  # noqa: E402

ONE_SEAT_THREE = "[SEARCH] one-ply on BUILD_CARD, ... (3 net(s), obs 1256, hash abc, rank=false, symmetric=true)"
ONE_SEAT_ONE = "[SEARCH] one-ply on BUILD_CARD, ... (1 net(s), obs 1256, hash abc, rank=false, symmetric=true)"


class CellLogTest(unittest.TestCase):
    def test_a_trio_that_loaded_as_a_trio_passes(self):
        sizes, failures = cell_log.check(ONE_SEAT_THREE, [3, 3])
        self.assertEqual(sizes, [3])
        self.assertEqual(failures, [])

    def test_a_trio_that_loaded_as_one_member_fails(self):
        sizes, failures = cell_log.check(ONE_SEAT_ONE, [3, 3])
        self.assertTrue(failures)
        self.assertIn("different value ensemble", failures[0])

    def test_a_log_without_the_report_fails(self):
        sizes, failures = cell_log.check("no search output at all", [3])
        self.assertEqual(sizes, [])
        self.assertTrue(failures)

    def test_two_seats_are_both_read(self):
        sizes, failures = cell_log.check(ONE_SEAT_THREE + "\n" + ONE_SEAT_THREE, [3, 3])
        self.assertEqual(sizes, [3, 3])
        self.assertEqual(failures, [])

    def test_a_single_member_bundle_is_allowed_to_be_one(self):
        sizes, failures = cell_log.check(ONE_SEAT_ONE, [1, 1])
        self.assertEqual(failures, [])

    def test_an_unexpected_count_fails_even_if_another_matches(self):
        sizes, failures = cell_log.check(ONE_SEAT_THREE + "\n" + ONE_SEAT_ONE, [3, 3])
        self.assertTrue(failures)


if __name__ == "__main__":
    unittest.main()
