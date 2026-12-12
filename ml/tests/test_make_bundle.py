"""A bundle's flag must name exactly the critics it carries (silent no-op guard, METHOD 4).

`make_bundle.py` built `-Dares.agent.valueModel` from the hard-coded indices (1, 2, 3). A four-member bundle would copy four
directories and deploy THREE labels - the bundle would claim four critics and play three, and every cell on it would still
produce a number. The count is now an explicit argument and the flag is built from it; this pins both halves.
"""
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
MAKE = os.path.join(ROOT, "ml", "make_bundle.py")


def brick(directory):
    os.makedirs(directory, exist_ok=True)
    with open(os.path.join(directory, "train_metrics.json"), "w") as handle:
        json.dump({"auc": 0.9, "val_r2": 0.6, "games": 20000, "dropped_columns": 268, "target": "margin"}, handle)
    # make_bundle DIGESTS the brick now (weightsSha256 in RUN.json), so a fixture with metrics alone is not a brick: the
    # test failed on a missing weights.bin, which is the fixture being stale, not the guard (12/13).
    with open(os.path.join(directory, "model.json"), "w") as handle:
        json.dump({"obsSize": 4, "hidden": [2], "weightsCount": 2, "weightsSha256": "0" * 64}, handle)
    # DISTINCT bytes per brick: make_bundle refuses three copies of one net (the L682 guard), so a fixture whose members
    # are byte-identical is not a legal ensemble - the fixture must look like three different nets.
    seed = float(1 + sum((index + 1) * ord(character) for index, character in enumerate(directory)) % 997)
    with open(os.path.join(directory, "weights.bin"), "wb") as handle:
        handle.write(struct.pack("<2f", seed, seed * 0.5))


def fixture():
    root = tempfile.mkdtemp()
    brick(os.path.join(root, "policy"))
    for name in ("phase", "mulligan"):
        brick(os.path.join(root, name))
    values = []
    for index in (1, 2, 3, 4):
        path = os.path.join(root, f"value_{index}")
        brick(path)
        values.append(path)
    return root, values


def build(root, values, members=None):
    command = [sys.executable, MAKE, "--out", os.path.join(root, "bundle"),
               "--policy", os.path.join(root, "policy"), "--value", ",".join(values),
               "--phase", os.path.join(root, "phase"), "--mulligan", os.path.join(root, "mulligan")]
    if members is not None:
        command += ["--members", str(members)]
    return subprocess.run(command, capture_output=True, text=True, cwd=ROOT)


class MakeBundleMembersTest(unittest.TestCase):
    def test_a_four_member_bundle_names_four_paths(self):
        root, values = fixture()
        result = build(root, values, members=4)
        self.assertEqual(result.returncode, 0, result.stderr)
        run = json.load(open(os.path.join(root, "bundle", "RUN.json"), encoding="utf-8-sig"))
        self.assertEqual(len(run["flags"]["ares.agent.valueModel"].split(",")), 4)
        self.assertEqual(len(run["built_from"]["value"]), 4)

    def test_four_members_without_the_flag_are_refused(self):
        root, values = fixture()
        result = build(root, values)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--members 4", result.stderr)

    def test_three_members_still_work_by_default(self):
        root, values = fixture()
        result = build(root, values[:3])
        self.assertEqual(result.returncode, 0, result.stderr)
        run = json.load(open(os.path.join(root, "bundle", "RUN.json"), encoding="utf-8-sig"))
        self.assertEqual(len(run["flags"]["ares.agent.valueModel"].split(",")), 3)


if __name__ == "__main__":
    unittest.main()
