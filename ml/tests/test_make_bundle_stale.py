"""A bundle directory with a DIFFERENT recipe must be refused, not silently reused (05/12, L518).

The chains guard `make_bundle` with `if not exists(RUN.json)`, so a changed spec left the old bricks on disk while the caller
believed it had built the new ones. That is exactly what happened to the wife candidate: the chain had been changed to replace
`value_3`, the directory already held the earlier spec that replaced `value_1`, and the cell was recorded as a `value_3` swap.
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
    # make_bundle digests weights.bin (weightsSha256 in RUN.json): a fixture with metrics alone is not a brick (12/13).
    with open(os.path.join(directory, "model.json"), "w") as handle:
        json.dump({"obsSize": 4, "hidden": [2], "weightsCount": 2, "weightsSha256": "0" * 64}, handle)
    # DISTINCT bytes per brick: make_bundle refuses three copies of one net (the L682 guard), so a fixture whose members
    # are byte-identical is not a legal ensemble - the fixture must look like three different nets.
    seed = float(1 + sum((index + 1) * ord(character) for index, character in enumerate(directory)) % 997)
    with open(os.path.join(directory, "weights.bin"), "wb") as handle:
        handle.write(struct.pack("<2f", seed, seed * 0.5))


def run(out, policy, values, phase, mulligan, force=False):
    command = [sys.executable, MAKE, "--out", out, "--policy", policy, "--value", ",".join(values),
               "--phase", phase, "--mulligan", mulligan]
    if force:
        command.append("--force")
    return subprocess.run(command, capture_output=True, text=True, cwd=ROOT)


class StaleBundleTest(unittest.TestCase):

    def setUp(self):
        self.root = tempfile.mkdtemp()
        for name in ("policy", "phase", "mulligan", "v1", "v2", "v3", "v1b"):
            brick(os.path.join(self.root, name))
        self.out = os.path.join(self.root, "bundle")
        self.values = [os.path.join(self.root, f"v{i}") for i in (1, 2, 3)]

    def test_a_different_recipe_is_refused(self):
        first = run(self.out, os.path.join(self.root, "policy"), self.values,
                    os.path.join(self.root, "phase"), os.path.join(self.root, "mulligan"))
        self.assertEqual(first.returncode, 0, first.stderr)
        # the same spec is accepted (a chain that re-runs is not an error)
        again = run(self.out, os.path.join(self.root, "policy"), self.values,
                    os.path.join(self.root, "phase"), os.path.join(self.root, "mulligan"))
        self.assertEqual(again.returncode, 0, again.stderr)
        # a changed member is refused, and the message names what changed
        changed = [os.path.join(self.root, "v1"), os.path.join(self.root, "v2"), os.path.join(self.root, "v1b")]
        refused = run(self.out, os.path.join(self.root, "policy"), changed,
                      os.path.join(self.root, "phase"), os.path.join(self.root, "mulligan"))
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("--force", refused.stderr)
        self.assertIn("value", refused.stderr)

    def test_force_rebuilds(self):
        run(self.out, os.path.join(self.root, "policy"), self.values,
            os.path.join(self.root, "phase"), os.path.join(self.root, "mulligan"))
        changed = [os.path.join(self.root, "v1"), os.path.join(self.root, "v2"), os.path.join(self.root, "v1b")]
        rebuilt = run(self.out, os.path.join(self.root, "policy"), changed,
                      os.path.join(self.root, "phase"), os.path.join(self.root, "mulligan"), force=True)
        self.assertEqual(rebuilt.returncode, 0, rebuilt.stderr)
        run_json = json.load(open(os.path.join(self.out, "RUN.json"), encoding="utf-8-sig"))
        self.assertTrue(run_json["built_from"]["value"][2].endswith("v1b"))


if __name__ == "__main__":
    unittest.main()
