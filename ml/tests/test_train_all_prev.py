"""`--prev` must warm-start something, or say so.

Why: `train_all.py` reads `<type>/model.pt` (the layout it writes itself). An EXPORTED bundle - what the Java engine
loads and what a champion is kept as - has only `model.json` + `weights.bin` per type. On 01/12 a fine-tune from the
deployed policy was launched with `--prev <champion>/policy`: every type was skipped in silence, `loaded_any` stayed
false, and the run produced losses bit-identical to the from-scratch model (`0.3861740431151197` / `0.3544728784035961`
for both). Two policy cells then measured a from-scratch model while the command line said `--prev`, and the ledger's
first reading ("the policy needs volume") was wrong for that reason. A flag that silently does nothing is a defect, so
this test fails CI when the guard is removed.
"""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ML = os.path.dirname(HERE)
sys.path.insert(0, ML)
import train_all  # noqa: E402
from gate_fixture import write_gate  # noqa: E402


def exported_bundle(root):
    """The engine's bundle: model.json + weights.bin, no model.pt."""
    for kind in ("BUILD_CARD", "PICK_PHASE"):
        directory = os.path.join(root, kind)
        os.makedirs(directory, exist_ok=True)
        for name in ("model.json", "weights.bin"):
            with open(os.path.join(directory, name), "wb") as handle:
                handle.write(b"{}")


def trainer_bundle(root):
    """What train_all writes: a model.pt in every type directory."""
    directory = os.path.join(root, "BUILD_CARD")
    os.makedirs(directory, exist_ok=True)
    with open(os.path.join(directory, "model.pt"), "wb") as handle:
        handle.write(b"")


class WarmStartCheckTest(unittest.TestCase):

    def test_an_exported_bundle_cannot_warm_start_this_trainer(self):
        with tempfile.TemporaryDirectory() as root:
            exported_bundle(root)
            self.assertFalse(train_all.warm_start_possible(root),
                             "model.json/weights.bin is not readable by train_all: the check must say so")

    def test_the_trainer_own_layout_warm_starts(self):
        with tempfile.TemporaryDirectory() as root:
            trainer_bundle(root)
            self.assertTrue(train_all.warm_start_possible(root))

    def test_a_missing_directory_is_not_a_warm_start(self):
        self.assertFalse(train_all.warm_start_possible(os.path.join(tempfile.gettempdir(), "ares-no-such-bundle")))

    def test_the_cli_refuses_instead_of_training_from_scratch(self):
        """The end-to-end guard: exit code 2 and a message, before any data is read."""
        with tempfile.TemporaryDirectory() as root:
            exported_bundle(os.path.join(root, "bundle"))
            out = os.path.join(root, "out")
            result = subprocess.run(
                [sys.executable, os.path.join(ML, "train_all.py"),
                 "--data", os.path.join(root, "no-data"), "--out", out,
                 "--prev", os.path.join(root, "bundle")],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300,
                env=dict(os.environ, ARES_PLAN_GATE=write_gate(root, "train_all.py")))
            self.assertEqual(result.returncode, 2, f"a silent from-scratch run is the defect: {result.stdout[-400:]}")
            self.assertIn("cannot be read by this trainer", result.stderr)
            self.assertIn("train_policy_ce", result.stderr, "the message must name the trainer that CAN read it")


if __name__ == "__main__":
    unittest.main()
