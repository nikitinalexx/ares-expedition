"""Every heavy trainer wrapper must refuse to start without ARES_PLAN_GATE (audit L903/L907).

The audit found `train_policy_ppo.py`, `train_adv_policy.py` and `train_phase.py` could be launched like heavy jobs
without a launch gate. These tests invoke each CLI with missing gate and a nonexistent input path: the gate must fire
before any data read, torch work, or output directory creation.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ML = HERE.parent
sys.path.insert(0, str(ML))
sys.path.insert(0, str(HERE))
import plan_gate  # noqa: E402
from gate_fixture import write_gate  # noqa: E402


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

    def test_other_heavy_trainers_refuse_without_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            miss = str(t / "missing")
            cases = {
                "train_all.py": ["--data", miss],
                "train_blue_stop_policy.py": ["--labels", miss, "--probe", miss, "--outcome-report", miss,
                                              "--parent-policy", miss, "--preflight", miss],
                "train_breakdown.py": ["--pack", miss],
                "train_network_v2.py": ["--csv", miss],
                "train_network_v2_torch.py": ["--csv", miss],
                "train_pairs.py": ["--rows", miss, "--template", miss],
                "train_phase_value.py": [],
                "train_stop_policy.py": ["--labels", miss, "--parent", miss],
                "train_stub.py": ["--data", miss],
                "train_subset.py": ["--pack", miss, "--max-game", "5"],
                "train_vstop_policy.py": ["--labels", miss, "--parent", miss],
            }
            for name, flags in cases.items():
                out = t / ("out_" + name.replace(".py", ""))
                r = self.run_refused([str(ML / name), *flags, "--out", str(out)])
                self.assertEqual(2, r.returncode, name + ": " + r.stdout + r.stderr)
                self.assertIn("[PLAN-GATE] REFUSE", r.stderr, name)
                self.assertFalse(out.exists(), "gate must refuse before creating the output directory: " + name)

    def test_named_instruments_refuse_without_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            miss = str(t / "missing")
            cases = {
                "check_player.py": ["--model", miss, "--games", "201"],
                "night_loop.py": [],
                "treatment_cell.py": ["--name", "pilot", "--bundle", miss, "--games", "2500"],
                "world_run.py": ["--policy", miss, "--value", miss, "--pack", miss, "--games", "2500"],
                "plan_gen.py": ["--games", "300", "--arms", "1", "--data-root", str(t / "data"),
                                 "--pack-root", str(t / "pack")],
            }
            for name, flags in cases.items():
                r = self.run_refused([str(ML / name), *flags])
                self.assertEqual(2, r.returncode, name + ": " + r.stdout + r.stderr)
                self.assertIn("[PLAN-GATE] REFUSE", r.stderr, name)
            self.assertFalse((t / "data").exists(), "plan_gen must refuse before generating")
            self.assertFalse((t / "pack").exists(), "plan_gen must refuse before packing")

    def test_direct_selfplay_launchers_refuse_without_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            miss = str(t / "missing")
            cases = {
                "build_prescreen.py": ["--games", "201", "--out", str(t / "bp.json")],
                "bundle_vs_network.py": ["--bundle", miss, "--games", "201"],
                "ensemble_check.py": ["--pack", miss, "--policy", miss, "--games", "201"],
                "hof.py": ["duel", "--a", miss, "--b", miss, "--games", "201"],
                "parent_stop_preflight.py": ["--bundle", miss, "--out", miss, "--games", "201"],
                "phaseq_p0_run.py": ["--games", "201", "--bundle", miss],
                "head_to_head.py": ["--new", miss, "--old", miss, "--games", "201"],
                "junk_margin_check.py": ["--games", "201"],
                "junk_sale_gaps.py": ["--games", "201"],
                "teacher_divergence.py": ["--games", "201"],
                "tree_judge_run.py": ["--games", "201"],
                "round_line_cost.py": ["--games", "101"],
                "tree_cost.py": ["101"],
                "audit_player.py": ["--policy", miss, "--critics", miss, "--games", "101"],
                "opponent_engine.py": ["--games", "201"],
                "blue_stop_behavior_screen.py": ["--parent", miss, "--candidate", miss,
                                                 "--out-parent", miss, "--out-candidate", miss,
                                                 "--out", miss, "--games", "201"],
                "regret_report.py": ["--run", "--positions", "201", "--policy", miss, "--critics", miss],
            }
            for name, flags in cases.items():
                r = self.run_refused([str(ML / name), *flags])
                self.assertEqual(2, r.returncode, name + ": " + r.stdout + r.stderr)
                self.assertIn("[PLAN-GATE] REFUSE", r.stderr, name)

    def test_collectors_and_pipeline_refuse_without_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            miss = str(t / "missing")
            out = str(t / "out")
            cases = {
                "blue_stop_collect.py": ["--bundle", miss, "--out", miss, "--games", "201"],
                "vstop_collect.py": ["--bundle", miss, "--preflight", miss, "--out", miss, "--games", "201"],
                "blue_stop_preflight.py": ["--bundle", miss, "--out", miss, "--games", "201"],
                "blue_stop_outcome_collect.py": ["--bundle", miss, "--out", miss,
                                                 "--positions", "20", "--worlds", "11"],
                "blue_stop_outcome2_collect.py": ["--bundle", miss, "--out", miss],
                "stop_label_collect.py": ["--bundle", miss, "--out", miss,
                                          "--positions", "30", "--worlds", "7"],
                "adv_label_collect.py": ["--bundle", miss, "--preflight", miss, "--out", miss,
                                         "--positions", "30", "--worlds", "7"],
                "stop_outcome_replay_corrected.py": ["--bundle", miss, "--out", miss],
                "vstop_outcome_replay.py": ["--bundle", miss, "--out", miss],
                "blue_stop_gate_cell.py": ["--full", "--out", out],
                "nightly.py": ["run", "--name", "l1024gate"],
            }
            for name, flags in cases.items():
                r = self.run_refused([str(ML / name), *flags])
                self.assertEqual(2, r.returncode, name + ": " + r.stdout + r.stderr)
                self.assertIn("[PLAN-GATE] REFUSE", r.stderr, name)
            self.assertFalse(Path(out).exists(), "blue_stop_gate_cell --full must refuse before output dir")

    def test_gate_with_empty_history_hits_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_gate(tmp, "train_phase.py")
            gate = json.load(open(path, encoding="utf-8"))
            gate["history"]["hits"] = []
            errors = plan_gate.validate_gate(gate, "py -3 ml/train_phase.py --unit-fixture")
            self.assertTrue(any("history.hits" in e for e in errors), errors)

    def test_history_search_includes_archived_ledger(self):
        archive = plan_gate.docs_text()
        self.assertIn("target-clip hand-over is a NULL", archive,
                      "archived pre-compaction closed rows must be searchable by the gate/history queries")
        errors = plan_gate.validate_gate({
            **json.load(open(write_gate(tempfile.mkdtemp(prefix="histgate_"), "train_phase.py"), encoding="utf-8")),
            "history": {"query": "target-clip hand-over", "hits": []},
        }, "py -3 ml/train_phase.py --unit-fixture")
        self.assertTrue(any("history.hits" in e for e in errors), errors)

    def test_self_play_false_requires_owner_amendment(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_gate(tmp, "train_phase.py")
            gate = json.load(open(path, encoding="utf-8"))
            gate["style_boundary"]["self_play_only"] = False
            errors = plan_gate.validate_gate(gate, "py -3 ml/train_phase.py --unit-fixture")
            self.assertTrue(any("self_play_only" in e and "owner_amendment" in e for e in errors), errors)
            gate["style_boundary"]["owner_amendment"] = "Owner removed external-corpus constraint; champion remains ruler-only and is never opponent/data/style"
            gate["style_boundary"]["independent_of_champion_statistics"] = True
            errors = plan_gate.validate_gate(gate, "py -3 ml/train_phase.py --unit-fixture")
            self.assertFalse(any("self_play_only" in e for e in errors), errors)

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
