"""The disk audit's deletion must resolve the pack's OWN root (11/12, the critic's catch on L674).

Why: `--delete-packs` resolved every path against the first root, so a pack on another volume was classified EXPERIMENT, printed
as deletable and never touched. A guard that cannot fire is the defect this record keeps paying for, so the resolution is a
module-level function with a test.
"""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "ml"))

import disk_audit  # noqa: E402


class PackRootTest(unittest.TestCase):

    def setUp(self):
        self.first = tempfile.mkdtemp(prefix="root_a_")
        self.second = tempfile.mkdtemp(prefix="root_b_")

    def test_a_pack_under_the_second_root_resolves_to_it(self):
        os.makedirs(os.path.join(self.second, "mypack"))
        self.assertEqual(disk_audit.resolve_pack_root("mypack", [self.first, self.second]), self.second)

    def test_a_pack_under_the_first_root_resolves_to_the_first(self):
        os.makedirs(os.path.join(self.first, "other"))
        self.assertEqual(disk_audit.resolve_pack_root("other", [self.first, self.second]), self.first)

    def test_a_missing_pack_falls_back_to_the_first_root_and_does_not_crash(self):
        self.assertEqual(disk_audit.resolve_pack_root("absent", [self.first, self.second]), self.first)


if __name__ == "__main__":
    unittest.main()
