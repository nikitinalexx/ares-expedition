"""The disk audit's deletion must resolve the pack's OWN root and must PROVE the deletion happened (11/12).

Why: `--delete-packs` printed "deleted experiment policy_it7" and left 5.8 GiB on D: - the helper that resolves the root existed
but the call still used the hard-coded C: root, and `rmtree(ignore_errors=True)` swallowed the failure. A tool that reports a
deletion it did not perform is worse than one that does nothing: the next decision is taken on a false number.
"""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "ml"))

import disk_audit  # noqa: E402


def pack(root, name, payload=b"x" * 1024):
    directory = os.path.join(root, name)
    os.makedirs(directory, exist_ok=True)
    with open(os.path.join(directory, "manifest.json"), "wb") as handle:
        handle.write(payload)
    return directory


class PackRootTest(unittest.TestCase):

    def setUp(self):
        self.first = tempfile.mkdtemp(prefix="root_a_")
        self.second = tempfile.mkdtemp(prefix="root_b_")

    def test_a_pack_under_the_second_root_resolves_to_it(self):
        pack(self.second, "mypack")
        self.assertEqual(disk_audit.resolve_pack_root("mypack", [self.first, self.second]), self.second)

    def test_a_pack_under_the_first_root_resolves_to_the_first(self):
        pack(self.first, "other")
        self.assertEqual(disk_audit.resolve_pack_root("other", [self.first, self.second]), self.first)

    def test_a_missing_pack_falls_back_to_the_first_root_and_does_not_crash(self):
        self.assertEqual(disk_audit.resolve_pack_root("absent", [self.first, self.second]), self.first)

    def test_deletion_removes_the_pack_from_the_second_root(self):
        directory = pack(self.second, "togo")
        removed = disk_audit.delete_pack("togo", [self.first, self.second])
        self.assertEqual(removed, directory)
        self.assertFalse(os.path.isdir(directory), "the deletion must actually happen")

    def test_deletion_of_a_missing_pack_reports_nothing_removed(self):
        self.assertIsNone(disk_audit.delete_pack("nothing", [self.first, self.second]))

    def test_world_ps0_is_pinned_as_the_current_bests_world(self):
        # Critic round 8: world_ps0 is the surviving component of the deleted merge world_c8 that v_world/phase/policy of
        # the current best zero_world were trained on; without the pin the audit classed it EXPERIMENT and would delete it.
        self.assertIn("world_ps0", disk_audit.PINNED)
        self.assertIn("seed_zero", disk_audit.PINNED)


if __name__ == "__main__":
    unittest.main()
