"""Round 28 residual trainer tests (tiny CPU fixture, no real pack/training/cell)."""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
ML = os.path.dirname(HERE)
sys.path.insert(0, ML)
sys.path.insert(0, HERE)
import residual_common as rc  # noqa: E402
import train_value as tv  # noqa: E402

TMP_BASE = "C:/Users/user/AppData/Local/Temp/opencode"
os.makedirs(TMP_BASE, exist_ok=True)
NAMES = "D:/ares/tmp/names_2026-12a.json"
DROP_ALL = sorted(set(range(729, 997)) | {727, 728})
assert len(DROP_ALL) == 270


def locked_ns(**overrides):
    d = {
        "packed": "C:/ares/pack/cycle8", "out": "C:/ares/runs/coplan28/res_c8",
        "names": NAMES, "residual_score": True, "data": "", "stream": False, "types": "",
        "token_twins": False, "td_bootstrap": "", "td_steps": 1, "include_afterstates": False,
        "balance_outcome": False, "train_columns": "", "init_from": "", "cue_twins": False,
        "cue_preserve_a2": False, "cue_twin_weight": 0.0, "cue_preserve_weight": 0.0,
        "drop_hand_identity": False, "drop_hand_all": False, "drop_unprefixed": False,
        "scale_vector": "", "no_shuffle": False, "weight_by": "off", "seats": "", "seat": -1,
        "games_limit": 0, "rows_per_game": 0, "target": "margin", "target_clip": 3.0,
        "margin_scale": 20.0, "hidden": "512,256", "scale": "max99", "clip": 40.0,
        "epochs": 4, "batch": 4096, "lr": 1e-3, "weight_decay": 1e-3, "val_fraction": 0.1,
        "seed": 1, "optimizer": "adam", "momentum": 0.9, "stats": "random",
        "train_eval_games": 0, "train_eval_rows": 0, "batch_probe": 0, "steps": 0,
        "val_every": 10, "pool_ram_gb": 8.0, "score_scale": 30.0,
        "drop_prefix": "cards:in_my_hand_", "dropout_first": 0.0, "dropout_second": 0.0,
        "device": "auto",
    }
    d.update(overrides)
    return SimpleNamespace(**d)


def base_argv(packed="C:/ares/pack/cycle8", out="C:/ares/runs/coplan28/res_c8", names=NAMES):
    return [
        "train_value.py", "--packed", packed, "--out", out, "--names", names,
        "--residual-score", "--target", "margin", "--target-clip", "3.0", "--margin-scale", "20.0",
        "--hidden", "512,256", "--scale", "max99", "--clip", "40", "--epochs", "4", "--batch", "4096",
        "--lr", "1e-3", "--weight-decay", "1e-3", "--val-fraction", "0.1", "--rows-per-game", "0",
        "--seed", "1", "--stats", "random", "--train-eval-games", "0", "--train-eval-rows", "0",
        "--drop-prefix", "cards:in_my_hand_", "--device", "auto",
    ]


def write_fixture_pack(pack):
    os.makedirs(pack, exist_ok=True)
    rows = []
    games = []
    for gid, count in ((1, 20), (2, 20), (3, 20), (4, 20), (21, 10), (25, 10)):
        for step in range(count):
            rows.append((gid, step))
            games.append(gid)
    n = len(rows)
    obs = np.zeros((n, rc.OBS_SIZE), dtype="<f2")
    margin = np.zeros(n, dtype=np.float32)
    outcome = np.zeros(n, dtype=np.float32)
    seat = np.zeros(n, dtype=np.uint8)
    context = np.zeros(n, dtype=np.uint8)
    round_no = np.full(n, 5, dtype=np.uint16)
    step_arr = np.zeros(n, dtype=np.uint16)
    for i, (gid, step) in enumerate(rows):
        diff = (1 + (i % 9)) * (1 if i % 2 == 0 else -1)
        own = 30 + max(diff, 0)
        opp = 30 + max(-diff, 0)
        obs[i, rc.OWN_COL] = own
        obs[i, rc.OP_COL] = opp
        margin[i] = float(own - opp)
        outcome[i] = 1.0 if diff > 0 else 0.0
        step_arr[i] = step
    obs.tofile(os.path.join(pack, "BUILD_CARD.obs.f16"))
    np.savez(os.path.join(pack, "BUILD_CARD.lab.npz"), keep=np.ones(n, dtype=bool),
             margin=margin, outcome=outcome, game=np.asarray(games, dtype=np.uint64),
             seat=seat, context=context, round=round_no, step=step_arr)
    with open(os.path.join(pack, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump({"obsSize": rc.OBS_SIZE, "observationHash": rc.OBS_HASH,
                   "observationLayout": "layout 2026-12a",
                   "types": {"BUILD_CARD": {"rows": n}}}, fh)
    return n


class ResidualTrainTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="test_res_train_", dir=TMP_BASE)
        self.pack = os.path.join(self.tmp, "pack")
        self.n = write_fixture_pack(self.pack)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _fake_exists(self, real, allow_names=True):
        def exists(p):
            low = os.path.normpath(str(p)).replace("\\", "/").lower()
            if low == os.path.normpath(NAMES).replace("\\", "/").lower():
                return bool(allow_names)
            if low.startswith("c:/ares/runs/coplan28/"):
                return False
            return real(p)
        return exists

    def _expect_main_refusal(self, argv):
        real = os.path.exists
        with mock.patch.object(tv.os.path, "exists", side_effect=self._fake_exists(real)), \
                mock.patch.object(tv.os, "makedirs", side_effect=AssertionError("makedirs reached")), \
                mock.patch.object(sys, "argv", argv):
            with self.assertRaises(SystemExit):
                tv.main()

    def test_refusal_matrix_before_makedirs(self):
        base = base_argv()
        # conflicting flags / recipe / paths
        conflicts = [
            ["--data", "C:/x"], ["--stream"], ["--types", "BUILD_CARD"], ["--token-twins"],
            ["--td-bootstrap", "C:/x"], ["--td-steps", "2"], ["--include-afterstates"],
            ["--balance-outcome"], ["--train-columns", "x"], ["--init-from", "C:/x"],
            ["--cue-twins"], ["--cue-preserve-a2"], ["--cue-twin-weight", "1"],
            ["--cue-preserve-weight", "1"], ["--drop-hand-identity"], ["--drop-hand-all"],
            ["--drop-unprefixed"], ["--scale-vector", "C:/x"], ["--no-shuffle"],
            ["--weight-by", "game"], ["--seats", "0,1"], ["--seat", "0"],
            ["--games-limit", "5"], ["--rows-per-game", "5"],
        ]
        for extra in conflicts:
            self._expect_main_refusal(base + extra)
        # locked default deviations
        deviations = [
            ("--target", "outcome"), ("--target-clip", "2.5"), ("--margin-scale", "10"),
            ("--hidden", "256,128"), ("--scale", "mean"), ("--clip", "30"), ("--epochs", "2"),
            ("--batch", "2048"), ("--lr", "0.002"), ("--weight-decay", "0"), ("--val-fraction", "0.2"),
            ("--seed", "2"), ("--optimizer", "sgd"), ("--momentum", "0.5"), ("--stats", "head"),
            ("--train-eval-games", "1"), ("--train-eval-rows", "1"), ("--batch-probe", "1"),
            ("--steps", "1"), ("--val-every", "5"), ("--pool-ram-gb", "0"), ("--score-scale", "20"),
            ("--drop-prefix", "cards:in_my_hand_foo"), ("--dropout-first", "0.1"),
            ("--dropout-second", "0.1"), ("--device", "gpu"), ("--names", "C:/x.json"),
        ]
        def replace_flag(argv, flag, value):
            out = list(argv)
            if flag in out:
                i = out.index(flag)
                out[i + 1] = value
            else:
                out.extend([flag, value])
            return out
        for flag, val in deviations:
            self._expect_main_refusal(replace_flag(base, flag, val))
        # canonical mapping: wrong out for pack, wrong pack, wrong order, relative/D:/case/.. out
        bad_paths = [
            base_argv("C:/ares/pack/cycle8", "C:/ares/runs/coplan28/res_world"),
            base_argv("C:/ares/pack/world_ps0", "C:/ares/runs/coplan28/res_c8"),
            base_argv("C:/ares/pack/world_ps0,C:/ares/pack/cycle8", "C:/ares/runs/coplan28/res_both"),
            base_argv("C:/ares/pack/cycle8,C:/ares/pack/world_ps0", "C:/ares/runs/coplan28/res_c8"),
            base_argv("C:/ares/pack/other", "C:/ares/runs/coplan28/res_c8"),
            base_argv(out="C:/ares/runs/coplan28/../coplan28/res_c8"),
            base_argv(out="c:/ares/runs/coplan28/res_c8"),
            base_argv(out="D:/ares/runs/coplan28/res_c8"),
            base_argv(out="relative_out"),
            base_argv(out=os.path.join(self.tmp, "out")),
        ]
        for argv in bad_paths:
            self._expect_main_refusal(argv)
        # missing/wrong names columns with mocked open; output stays absent
        bad_names = json.load(open(NAMES, encoding="utf-8"))
        bad_names[727] = "wrong"
        for names_list in (bad_names, None):
            nl = names_list
            if nl is None:
                nl = list(json.load(open(NAMES, encoding="utf-8")))
                for i in range(729, 997):
                    if nl[i].startswith("cards:in_my_hand_"):
                        nl[i] = "x"
                        break
            with mock.patch("builtins.open", mock.mock_open(read_data=json.dumps(nl))):
                with self.assertRaises(SystemExit):
                    tv.validate_residual_args(locked_ns())
        # names missing refusal
        real = os.path.exists
        with mock.patch.object(tv.os.path, "exists", side_effect=self._fake_exists(real, allow_names=False)):
            with self.assertRaises(SystemExit):
                tv.validate_residual_args(locked_ns())
        # existing canonical out is refused before makedirs
        def exists_out(p):
            if os.path.normpath(str(p)).replace("\\", "/").lower() == "c:/ares/runs/coplan28/res_c8":
                return True
            if os.path.normpath(str(p)).replace("\\", "/").lower() == os.path.normpath(NAMES).replace("\\", "/").lower():
                return True
            return real(p)
        with mock.patch.object(tv.os.path, "exists", side_effect=exists_out), \
                mock.patch.object(tv.os, "makedirs", side_effect=AssertionError("makedirs reached")):
            with self.assertRaises(SystemExit):
                tv.validate_residual_args(locked_ns())

    def test_canonical_mapping_and_legacy_export_unchanged(self):
        for packed, expected in rc.CANONICAL_TRAINING.items():
            real = os.path.exists
            with mock.patch.object(tv.os.path, "exists", side_effect=self._fake_exists(real)):
                if packed in (expected["data"],):
                    exp, names, drop = tv.validate_residual_args(
                        locked_ns(packed=packed, out=expected["out"]))
                else:
                    # multi-pack string: data equals packed only if comma order cycle8,world_ps0
                    exp, names, drop = tv.validate_residual_args(
                        locked_ns(packed=packed, out=expected["out"]))
            self.assertEqual(exp["rows_train"], expected["rows_train"])
            self.assertEqual(exp["rows_val"], expected["rows_val"])
            self.assertEqual(exp["games"], expected["games"])
            self.assertEqual(exp["data"], expected["data"])
            self.assertEqual(len(drop), 270)
            self.assertIn(727, drop); self.assertIn(728, drop)
        self.assertEqual(rc.CANONICAL_TRAINING["C:/ares/pack/cycle8"]["rows_train"], 2356780)
        self.assertEqual(rc.CANONICAL_TRAINING["C:/ares/pack/world_ps0"]["rows_train"], 1191273)
        self.assertEqual(rc.CANONICAL_TRAINING["C:/ares/pack/cycle8,C:/ares/pack/world_ps0"]["rows_train"], 3548053)
        # legacy export/load/predict unchanged and carries no residual metadata
        params = {"mean": np.zeros(rc.OBS_SIZE, dtype=np.float32),
                  "std": np.ones(rc.OBS_SIZE, dtype=np.float32),
                  "w1": np.zeros((4, rc.OBS_SIZE), dtype=np.float32), "b1": np.zeros(4, dtype=np.float32),
                  "w2": np.zeros((2, 4), dtype=np.float32), "b2": np.zeros(2, dtype=np.float32),
                  "w3": np.zeros(2, dtype=np.float32), "b3": np.zeros(1, dtype=np.float32)}
        out = os.path.join(self.tmp, "legacy_out")
        os.makedirs(out)
        meta = tv.export_value(out, rc.OBS_HASH, rc.OBS_SIZE, [4, 2], 40.0, params,
                               {"inputs": [[0.0] * rc.OBS_SIZE], "logits": [0.0]})
        self.assertEqual(meta["kind"], "value_mlp")
        self.assertNotIn("residual", meta)
        loaded, lmeta = tv.load_exported_value(out)
        self.assertEqual(lmeta["kind"], "value_mlp")
        obs = np.zeros((2, rc.OBS_SIZE), dtype=np.float64); obs[:, 727] = 2.0
        a = tv.predict(loaded, obs, squash=False, clip=40.0)
        b = tv.predict(loaded, obs, squash=False, clip=40.0, meta=lmeta)
        np.testing.assert_array_equal(a, b)
        np.testing.assert_array_equal(a, np.zeros(2, dtype=np.float32))

    def test_raw_score_diff_read_before_mask_and_reference_alignment(self):
        pool = tv.load_packed(self.pack, 0, np.random.default_rng(1), 0.1,
                              drop_columns=DROP_ALL, score_columns=(727, 728),
                              residual_score_columns=(727, 728))
        raw_source = pool["obs"]
        raw = np.asarray(raw_source._gather_global(raw_source.selection), dtype=np.float32)
        raw_diff = raw[:, 727].astype(np.float64) - raw[:, 728].astype(np.float64)
        np.testing.assert_array_equal(pool["score"], raw_diff)
        self.assertTrue(np.any(raw_diff != 0.0))
        self.assertEqual(len(pool["score"]), len(pool["margin"]))
        masked = pool["obs"][np.arange(len(pool["margin"]))]
        self.assertTrue(np.all(masked[:, 727] == 0) and np.all(masked[:, 728] == 0))
        self.assertTrue(np.all(masked[:, 729:997] == 0))
        # raw reference rows must carry real 727/728 values in final (game, seat, step) order
        val_idx = np.flatnonzero(pool["validation"])
        self.assertGreater(len(val_idx), 0)
        sel = val_idx[np.unique(np.linspace(0, len(val_idx) - 1, min(8, len(val_idx))).astype(int))]
        raw_rows = np.asarray(raw_source._gather_global(raw_source.selection[sel]), dtype=np.float32)
        np.testing.assert_array_equal(raw_rows[:, 727].astype(np.float64) - raw_rows[:, 728].astype(np.float64),
                                      pool["score"][sel])
        self.assertTrue(np.any((raw_rows[:, 727] - raw_rows[:, 728]) != 0.0))

    def _run_tiny_training(self, out):
        expected = {"out": out, "slot": "value_test", "data": "C:/ares/pack/test_fixture",
                    "rows_train": 80, "rows_val": 20, "games": 6}
        args = locked_ns(packed=self.pack, out=out, names=NAMES, device="cpu")
        with mock.patch.object(tv, "validate_residual_args", return_value=(expected, ["x"] * rc.OBS_SIZE, DROP_ALL)):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = tv.run_residual_training(args)
        return code, buf.getvalue(), expected

    def test_tiny_residual_training_outputs_and_schema(self):
        torch.manual_seed(1)
        out = os.path.join(self.tmp, "tiny_run")
        code, stdout, expected = self._run_tiny_training(out)
        self.assertEqual(code, 0)
        self.assertIn("[RESIDUAL]", stdout)
        self.assertIn("[RESIDUAL] rows_train=80 rows_val=20 dropped=270", stdout)
        for name in ("model.json", "weights.bin", "reference.json", "model.pt",
                     "train_metrics.json", "history.json"):
            self.assertTrue(os.path.exists(os.path.join(out, name)), name)
        meta = json.load(open(os.path.join(out, "model.json"), encoding="utf-8"))
        metrics = json.load(open(os.path.join(out, "train_metrics.json"), encoding="utf-8"))
        history = json.load(open(os.path.join(out, "history.json"), encoding="utf-8"))
        self.assertEqual(meta["kind"], rc.KIND)
        self.assertEqual(meta["residual"], rc.RESIDUAL_META)
        self.assertEqual(meta["weightsCount"], rc.VALUE_WEIGHTS_COUNT)
        self.assertEqual(tuple(metrics.keys()), rc.TOP_LEVEL_METRICS_KEYS)
        self.assertEqual(tuple(metrics["config"].keys()), rc.CONFIG_KEYS)
        self.assertEqual(len(metrics["config"]), 23)
        self.assertTrue(metrics["config"]["residual_score"])
        self.assertEqual(tuple(metrics["residual_score"].keys()), rc.RESIDUAL_SCORE_KEYS)
        self.assertEqual(metrics["dropped_columns"], 270)
        self.assertEqual(metrics["masked_gain"], 0.0)
        self.assertEqual(metrics["rows_train"], 80)
        self.assertEqual(metrics["rows_val"], 20)
        self.assertEqual(metrics["games"], 6)
        self.assertEqual(metrics["data"], expected["data"])
        self.assertEqual(metrics["residual_val_r2"], 0.0)
        self.assertEqual(metrics["val_r2"], metrics["absolute_val_r2"])
        self.assertEqual(len(history), 4)
        for i, row in enumerate(history):
            self.assertEqual(tuple(row.keys()), rc.HISTORY_KEYS)
            self.assertEqual(row["epoch"], i + 1)
            self.assertEqual(row["batches"], 1)
        vals = [row["val_loss"] for row in history]
        self.assertEqual(metrics["best_epoch"], int(np.argmin(vals)) + 1)
        self.assertEqual(metrics["best_val_loss"], round(vals[int(np.argmin(vals))], 4))
        meta2, params = rc.load_model_absolute(out)
        self.assertTrue(rc.validate_residual_metadata(meta2, require_kind=True))
        self.assertTrue(rc.validate_residual_params(meta2, params))
        rc.validate_reference_absolute(out, meta2, params)
        rc.validate_metrics_doc(metrics, history, meta2, expected)
        for col in DROP_ALL:
            if col in (727, 728):
                continue
            self.assertTrue(np.all(params["w1"][:, col] == 0.0))
            self.assertEqual(params["mean"][col], 0.0)
            self.assertEqual(params["std"][col], 1.0)
        reference = json.load(open(os.path.join(out, "reference.json"), encoding="utf-8"))
        inputs = np.asarray(reference["inputs"], dtype=np.float64)
        self.assertEqual(inputs.shape[1], rc.OBS_SIZE)
        diff = inputs[:, rc.OWN_COL] - inputs[:, rc.OP_COL]
        self.assertTrue(np.any(diff != 0.0))
        logits = rc.forward_absolute(meta2, params, rc.VALUE_CLIP, inputs)
        np.testing.assert_allclose(logits, reference["logits"], atol=5e-3)
        state = torch.load(os.path.join(out, "model.pt"), map_location="cpu", weights_only=False)
        self.assertTrue(state.get("residual_score"))
        self.assertEqual(state.get("target"), "margin")

    def test_partial_output_and_external_log_archive(self):
        out = os.path.join(self.tmp, "partial_run")
        external_log = os.path.join(self.tmp, "partial_run.log")
        with open(external_log, "w", encoding="utf-8") as fh:
            fh.write("trainer stdout before failure\n")
        with mock.patch.object(rc, "validate_metrics_doc", side_effect=SystemExit("simulated schema failure")):
            with self.assertRaises(SystemExit):
                self._run_tiny_training(out)
        self.assertTrue(os.path.exists(out))
        self.assertTrue(os.path.exists(os.path.join(out, "model.json")))
        self.assertTrue(os.path.exists(os.path.join(out, "weights.bin")))
        self.assertFalse(os.path.exists(os.path.join(out, "train_metrics.json")))
        dest_dir = os.path.join(self.tmp, "partial_run_attempt1")
        dest_log = os.path.join(self.tmp, "partial_run_attempt1.log")
        self.assertFalse(os.path.exists(dest_dir) or os.path.exists(dest_log))
        shutil.move(out, dest_dir)
        shutil.move(external_log, dest_log)
        self.assertFalse(os.path.exists(out) or os.path.exists(external_log))
        self.assertTrue(os.path.exists(os.path.join(dest_dir, "model.json")))
        self.assertEqual(open(dest_log, encoding="utf-8").read().strip(), "trainer stdout before failure")


if __name__ == "__main__":
    unittest.main()
