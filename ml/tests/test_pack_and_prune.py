"""The raw is deleted only after a VERIFIED pack (13/12, cycle 3: the pack refused, the delete ran anyway).

Why: the pair was two shell steps. The packer refused for free space (0.75x the corpus against 29 GiB free), the delete
executed, and 18 000 games (~40 GiB, 23 minutes) were gone with no pack. The lesson is METHOD 4's: an executable check or it
will be repeated. These tests pin the four ways the pair can fail and the one way it succeeds.
"""
import json
import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import pack_and_prune  # noqa: E402


class PackAndPruneTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.raw = os.path.join(self.tmp, "raw")
        os.makedirs(self.raw)
        with open(os.path.join(self.raw, "BUILD_CARD.000001.ares"), "wb") as handle:
            handle.write(b"rows")
        self.out = os.path.join(self.tmp, "pack")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def packer(self, body):
        path = os.path.join(self.tmp, "fake_packer.py")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(body)
        return path

    def test_a_failed_packer_keeps_the_raw(self):
        ok, message = pack_and_prune.pack_and_prune(self.raw, self.out, packer=self.packer("import sys; sys.exit(3)"))
        self.assertFalse(ok)
        self.assertIn("KEPT", message)
        self.assertTrue(os.path.isdir(self.raw), "the corpus must survive a failed pack")

    def test_a_packer_that_writes_no_manifest_keeps_the_raw(self):
        ok, message = pack_and_prune.pack_and_prune(self.raw, self.out, packer=self.packer("import sys; sys.exit(0)"))
        self.assertFalse(ok)
        self.assertIn("no manifest", message)
        self.assertTrue(os.path.isdir(self.raw))

    def test_a_manifest_with_zero_rows_keeps_the_raw(self):
        packer = self.packer(
            "import json, os, sys\n"
            "os.makedirs(%r, exist_ok=True)\n"
            "json.dump({'rows': 0}, open(os.path.join(%r, 'manifest.json'), 'w'))\n" % (self.out, self.out))
        ok, message = pack_and_prune.pack_and_prune(self.raw, self.out, packer=packer)
        self.assertFalse(ok)
        self.assertIn("0 rows", message)
        self.assertTrue(os.path.isdir(self.raw))

    def test_a_verified_pack_deletes_the_raw(self):
        packer = self.packer(
            "import json, os, sys\n"
            "os.makedirs(%r, exist_ok=True)\n"
            "json.dump({'rows': 123}, open(os.path.join(%r, 'manifest.json'), 'w'))\n" % (self.out, self.out))
        ok, message = pack_and_prune.pack_and_prune(self.raw, self.out, packer=packer)
        self.assertTrue(ok, message)
        self.assertFalse(os.path.exists(self.raw), "the raw goes only after a verified pack")


if __name__ == "__main__":
    unittest.main()
