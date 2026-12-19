"""Every heavy trainer wrapper must refuse to start without ARES_PLAN_GATE (audit L903/L907).

The audit found `train_policy_ppo.py`, `train_adv_policy.py` and `train_phase.py` could be launched like heavy jobs
without a launch gate. These tests invoke each CLI with missing gate and a nonexistent input path: the gate must fire
before any data read, torch work, or output directory creation.
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ML = HERE.parent


class LaunchGateWrappersTest(unittest.TestCase):
    def run_refused(self, argv):
        env = dict(os.environ)
        env.pop("ARES_PLAN_GATE", None)
        return subprocess.run([sys.executable, *argv], cwd=str(ML.parent), env=env,
                              capture_output=True, text=True, timeout=180)

    def test_train_phase_refuses_without_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            r = self.run_refused([str(ML / "train_phase.py"), "--data", str(Path(tmp) / "missing"), "--out", str(out)])
            self.assertEqual(2, r.returncode, r.stdout + r.stderr)
            self.assertIn("[PLAN-GATE] REFUSE", r.stderr)
            self.assertFalse(out.exists(), "gate must refuse before creating the output directory")

    def test_train_policy_ppo_refuses_without_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            r = self.run_refused([str(ML / "train_policy_ppo.py"), "--data", str(Path(tmp) / "missing"),
                                  "--out", str(out), "--prev", str(Path(tmp) / "missing"),
                                  "--adv-value-model", str(Path(tmp) / "missing")])
            self.assertEqual(2, r.returncode, r.stdout + r.stderr)
            self.assertIn("[PLAN-GATE] REFUSE", r.stderr)
            self.assertFalse(out.exists())

    def test_train_adv_policy_refuses_without_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            r = self.run_refused([str(ML / "train_adv_policy.py"), "--labels", str(Path(tmp) / "missing.json"),
                                  "--parent", str(Path(tmp) / "missing"), "--out", str(out)])
            self.assertEqual(2, r.returncode, r.stdout + r.stderr)
            self.assertIn("[PLAN-GATE] REFUSE", r.stderr)
            self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main()
