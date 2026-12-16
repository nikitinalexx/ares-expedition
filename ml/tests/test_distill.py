"""Policy listwise search-ranking distillation (COPLAN round 18 / Review 49, 49b): instruments, export and screen."""
import contextlib
import io
import json
import math
import os
import struct
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import ares_data  # noqa: E402
import brick_gate  # noqa: E402
import distill  # noqa: E402
import distill_screen as ds  # noqa: E402
import phase_model  # noqa: E402

JUNK = "C:/ares/spl/junk_treat"
STOP = 65535


def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(obj, handle)


def write_rankings(directory, lines, name="RANKING.000001.jsonl"):
    os.makedirs(directory, exist_ok=True)
    with open(os.path.join(directory, name), "w", encoding="utf-8") as handle:
        for item in lines:
            if isinstance(item, str):
                handle.write(item + "\n")
            else:
                handle.write(json.dumps(item) + "\n")


def params_for(obs_size, cand_features, hidden=(4, 3), seed=0):
    rng = np.random.RandomState(seed)
    h1, h2 = hidden

    def rand(*shape, scale=0.2):
        return (rng.randn(*shape) * scale).astype(np.float32)

    return {
        "mean": np.zeros(obs_size, dtype=np.float32), "std": np.ones(obs_size, dtype=np.float32),
        "w_obs": rand(h1, obs_size), "b_obs": rand(h1), "w_cand": rand(h1, cand_features),
        "w_mid": rand(h2, h1), "b_mid": rand(h2), "w_out": rand(h2), "b_out": rand(1),
    }


def make_parent(root, obs_size=4, cand_features=2, hidden=(4, 3), depth=9, seed=0):
    """Parent policy root with a tiny BUILD_CARD head, two non-target dirs, MODEL_INFO with a prev chain of `depth`."""
    root = str(root)
    os.makedirs(root, exist_ok=True)
    prev = None
    if depth > 1:
        base = tempfile.mkdtemp(prefix="distill_prev_")
        chain = [os.path.join(base, "c%d" % i) for i in range(depth - 1)]
        for i, folder in enumerate(chain):
            os.makedirs(folder, exist_ok=True)
            nxt = chain[i + 1] if i + 1 < len(chain) else None
            write_json(os.path.join(folder, "MODEL_INFO.json"), {"prev": nxt} if nxt else {})
        prev = chain[0]
    params = params_for(obs_size, cand_features, hidden, seed)
    phase_model.export_from_arrays(os.path.join(root, "BUILD_CARD"), "testhash", obs_size, cand_features,
                                   list(hidden), 5.0, params, {"dummy": 1}, decision_type="BUILD_CARD",
                                   model_hash_value="testmodelhash")
    for other in ("PICK_PHASE", "DRAFT_CARDS"):
        os.makedirs(os.path.join(root, other), exist_ok=True)
        with open(os.path.join(root, other, "sentinel.bin"), "wb") as handle:
            handle.write(other.encode("utf-8"))
    write_json(os.path.join(root, "MODEL_INFO.json"),
               {"trainer": "test_parent", "prev": prev, "epochs": 1, "data": "synthetic"})
    with open(os.path.join(root, "DONE"), "w", encoding="utf-8") as handle:
        handle.write("parent done\n")
    write_json(os.path.join(root, "ce_metrics.json"), {"stale": True})
    return params, prev


def write_chunk(path, rows, obs_size=4, cand_features=2, max_candidates=4):
    schema = {"obsSize": obs_size, "maxCandidates": max_candidates, "candidateFeatures": cand_features,
              "hash": "testhash"}
    dtype = ares_data.record_dtype(schema, 4)
    arr = np.zeros(len(rows), dtype=dtype)
    for i, r in enumerate(rows):
        arr["obs"][i] = r["obs"]
        arr["count"][i] = r["count"]
        arr["ids"][i] = r["ids"]
        arr["feat"][i] = r["feat"]
        arr["chosen"][i] = r["chosen"]
        arr["seat"][i] = r.get("seat", 0)
        arr["game"][i] = r["game"]
        arr["step"][i] = r.get("step", 0)
    sb = json.dumps(schema).encode("utf-8")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as handle:
        handle.write(b"ARES" + struct.pack("<HI", 4, len(sb)) + sb + arr.tobytes())


def make_dataset(directory, n_rows=1200, with_headers=True, seat=0, parent_params=None, include_invalid_chosen=False,
                 seed=7, decision="BUILD_CARD"):
    rng = np.random.RandomState(seed)
    rows, lines = [], []
    if with_headers:
        lines.append({"game": 0, "breakdown": [[7], [7]]})
    for i in range(n_rows):
        game = i + 1
        obs = rng.randn(4).astype(np.float32)
        feat = rng.randn(4, 2).astype(np.float32)
        ids = np.array([10, 11, 12, STOP], dtype=np.uint16)
        count = 4
        scores = [float(rng.randn()), float(rng.randn()), float(rng.randn()), float(rng.randn())]
        chosen = int(rng.randint(0, 4))
        if parent_params is not None:
            logits = phase_model.numpy_forward(parent_params, 5.0, obs.astype(np.float64), feat.astype(np.float64))
            chosen = int(np.argmax(logits))
        if include_invalid_chosen and i % 100 == 0:
            # chosen points to a failed-candidate sentinel while 2 other valid scores remain -> skipped by BOTH arms
            scores = [1.0, -2.5e6, 0.5, 0.2]
            chosen = 1
        rows.append({"obs": obs, "count": count, "ids": ids, "feat": feat, "chosen": chosen, "game": game,
                     "step": 0, "seat": seat})
        lines.append({"game": game, "step": 0, "round": 1, "type": decision, "seat": seat, "chosen": chosen,
                      "ids": [10, 11, 12, STOP], "scores": scores})
    write_chunk(os.path.join(directory, "%s.000001.ares" % decision), rows)
    write_rankings(directory, lines)
    return rows, lines


class RankingsTest(unittest.TestCase):

    def test_header_skip_validation_and_keys(self):
        folder = tempfile.mkdtemp()
        header = {"game": 5, "breakdown": [[1], [2]]}
        legacy = {"game": 1, "step": 2, "round": 1, "type": "BUILD_CARD", "chosen": 0,
                  "ids": [10, 11], "scores": [0.1, 0.2]}
        new_seat0 = {"game": 1, "step": 2, "round": 1, "type": "BUILD_CARD", "seat": 0, "chosen": 1,
                     "ids": [10, STOP], "scores": [0.1, 0.5]}
        new_seat1 = {"game": 1, "step": 2, "round": 1, "type": "BUILD_CARD", "seat": 1, "chosen": 0,
                     "ids": [10, STOP], "scores": [0.3, 0.1]}
        other_type = {"game": 1, "step": 2, "round": 1, "type": "PICK_PHASE", "seat": 0, "chosen": 0,
                      "ids": [10, 11], "scores": [0.1, 0.2]}
        write_rankings(folder, [header, new_seat0, new_seat1, other_type, legacy])
        rankings, stats = distill.read_rankings(folder)
        self.assertEqual(stats["headers_skipped"], 1)
        self.assertEqual(stats["scored_lines"], 4)
        self.assertEqual(stats["legacy_missing_seat"], 1)
        self.assertEqual(stats["stop_chosen"], 1)
        self.assertIn((1, 2, "BUILD_CARD", 0), rankings)
        self.assertIn((1, 2, "BUILD_CARD", 1), rankings)
        self.assertIn((1, 2, "BUILD_CARD"), rankings)  # legacy key without seat
        self.assertIn((1, 2, "PICK_PHASE", 0), rankings)

    def test_malformed_missing_len_nonfinite_duplicate_refused_loudly(self):
        cases = [
            ["not json"],
            [{"game": 1, "step": 1}],
            [{"game": 1, "step": 1, "type": "BUILD_CARD", "seat": 0, "ids": [1, 2], "scores": [0.1]}],
            [{"game": 1, "step": 1, "type": "BUILD_CARD", "seat": 0, "ids": [1, 2], "scores": [0.1, float("nan")]}],
            [{"game": 1, "step": 1, "type": "BUILD_CARD", "seat": 0, "ids": [True, 2], "scores": [0.1, 0.2]}],
            [{"game": 1, "step": 1, "type": "BUILD_CARD", "seat": 0, "ids": [1, 2], "scores": [0.1, 0.2]},
             {"game": 1, "step": 1, "type": "BUILD_CARD", "seat": 0, "ids": [1, 2], "scores": [0.3, 0.4]}],
            [{"game": 1, "step": 1, "type": "BUILD_CARD", "ids": [1, 2], "scores": [0.1, 0.2]},
             {"game": 1, "step": 1, "type": "BUILD_CARD", "ids": [1, 2], "scores": [0.3, 0.4]}],
        ]
        for lines in cases:
            folder = tempfile.mkdtemp()
            write_rankings(folder, lines)
            with self.assertRaises(SystemExit):
                distill.read_rankings(folder)

    def test_junk_treat_legacy_fixture_stats(self):
        if not os.path.isdir(JUNK) or not any(f.startswith("RANKING.") for f in os.listdir(JUNK)):
            self.skipTest("junk_treat legacy fixture not on disk")
        rankings, stats = distill.read_rankings(JUNK)
        self.assertEqual(stats["files"], 8)
        self.assertEqual(stats["headers_skipped"], 4000)
        self.assertEqual(stats["scored_lines"], 21036)
        self.assertEqual(stats["legacy_missing_seat"], 21036)
        self.assertEqual(stats["stop_chosen"], 0)  # censoring proof of the legacy fixture
        self.assertEqual(stats["by_type"]["BUILD_CARD"], 3464)
        self.assertEqual(stats["by_type"]["PERFORM_BLUE_ACTION"], 2181)
        self.assertEqual(stats["by_type"]["STANDARD_ACTION"], 1305)
        self.assertEqual(stats["by_type"]["SELL_CARDS_LAST_ROUND"], 3057)
        self.assertEqual(stats["by_type"]["MULLIGAN"], 104)
        self.assertEqual(len(rankings), 21036)  # no effective (game,step,type) duplicate


class RowsAndSplitTest(unittest.TestCase):

    def test_read_rows_masks_sentinel_and_filters_invalid(self):
        folder = tempfile.mkdtemp()
        rows = []
        base_obs = np.arange(4, dtype=np.float32)
        base_feat = np.ones((4, 2), dtype=np.float32)
        # row0 valid with sentinel at pos1 and padding
        rows.append({"obs": base_obs, "count": 4, "ids": np.array([10, 11, 12, STOP]), "feat": base_feat,
                     "chosen": 0, "game": 100, "step": 0, "seat": 0})
        # row1 only one valid score -> skipped invalid_menu
        rows.append({"obs": base_obs, "count": 2, "ids": np.array([10, 11, 0, 0]), "feat": base_feat,
                     "chosen": 0, "game": 101, "step": 0, "seat": 0})
        # row2 chosen points to sentinel -> chosen_invalid
        rows.append({"obs": base_obs, "count": 3, "ids": np.array([10, 11, 12, 0]), "feat": base_feat,
                     "chosen": 1, "game": 102, "step": 0, "seat": 0})
        # row3 candidate id mismatch -> candidate_mismatch
        rows.append({"obs": base_obs, "count": 3, "ids": np.array([10, 11, 12, 0]), "feat": base_feat,
                     "chosen": 0, "game": 103, "step": 0, "seat": 0})
        write_chunk(os.path.join(folder, "BUILD_CARD.000001.ares"), rows)
        write_rankings(folder, [
            {"game": 100, "step": 0, "type": "BUILD_CARD", "seat": 0, "chosen": 0,
             "ids": [10, 11, 12, STOP], "scores": [1.0, -5.0e6, 0.5, 0.2]},
            {"game": 101, "step": 0, "type": "BUILD_CARD", "seat": 0, "chosen": 0,
             "ids": [10, 11], "scores": [1.0, -3.0e6]},
            {"game": 102, "step": 0, "type": "BUILD_CARD", "seat": 0, "chosen": 1,
             "ids": [10, 11, 12], "scores": [1.0, -2.0e6, 0.5]},
            {"game": 103, "step": 0, "type": "BUILD_CARD", "seat": 0, "chosen": 0,
             "ids": [10, 11, 99], "scores": [1.0, 0.5, 0.2]},
        ])
        rankings, _ = distill.read_rankings(folder)
        data = distill.read_rows(folder, "BUILD_CARD", rankings)
        self.assertEqual(data["stats"]["rows_total"], 4)
        self.assertEqual(data["stats"]["candidate_mismatch_skipped"], 1)
        self.assertEqual(data["stats"]["invalid_menu_skipped"], 1)
        self.assertEqual(data["stats"]["chosen_invalid_rows"], 1)
        self.assertEqual(data["stats"]["kept_rows"], 1)
        mask = data["mask"][0]
        self.assertEqual(mask.tolist(), [True, False, True, True])
        self.assertEqual(float(data["teacher"][0, 1]), -1e9)  # sentinel replaced by padded target
        self.assertEqual(float(data["teacher"][0, 2]), 0.5)
        self.assertEqual(int(data["counts"][0]), 4)

    def test_split_deterministic_disjoint_boundaries_and_digest(self):
        games = np.arange(1000, dtype=np.uint64)
        train, val, test = distill.game_split(games, 0.1, 0.2)
        self.assertEqual(int(test.sum()), 200)
        self.assertEqual(int(val.sum()), 100)
        self.assertEqual(int(train.sum()), 700)
        self.assertFalse(np.any(test & val) or np.any(test & train) or np.any(val & train))
        bucket = (games * np.uint64(2654435761)) % np.uint64(1000)
        self.assertTrue(np.all(bucket[test] < 200))
        self.assertTrue(np.all((bucket[val] >= 200) & (bucket[val] < 300)))
        self.assertTrue(np.all(bucket[train] >= 300))
        again = distill.game_split(games, 0.1, 0.2)
        for a, b in zip((train, val, test), again):
            self.assertTrue(np.array_equal(a, b))
        for vf, tf in ((0.0, 0.2), (0.1, 0.0), (0.6, 0.5)):
            with self.assertRaises(SystemExit):
                distill.game_split(games, vf, tf)
        m1 = distill.split_manifest(games, train, val, test, 0.1, 0.2)
        m2 = distill.split_manifest(games, train, val, test, 0.1, 0.2)
        self.assertEqual(m1, m2)
        self.assertEqual(m1["test"]["rows"], 200)
        self.assertEqual(m1["test"]["games"], 200)
        self.assertEqual(len(m1["test"]["game_sha256"]), 64)
        games2 = games.copy()
        games2[test] = games2[test] + np.uint64(10000)
        m3 = distill.split_manifest(games2, train, val, test, 0.1, 0.2)
        self.assertNotEqual(m1["test"]["game_sha256"], m3["test"]["game_sha256"])

    def test_temperature_auto_exact_rule(self):
        rng = np.random.RandomState(0)
        target = rng.randn(80, 4).astype(np.float32)
        mask = np.ones((80, 4), dtype=bool)
        val, median, count = distill.temperature_auto(target, mask)
        expected_median = float(np.median([np.std(target[i], ddof=0) for i in range(80)]))
        self.assertAlmostEqual(median, expected_median, places=6)
        self.assertAlmostEqual(val, min(1.0, max(0.01, expected_median)), places=6)
        self.assertEqual(count, 80)
        # includes STOP: changing the last (STOP) column changes the per-row std and the median
        flat = np.ones((80, 4), dtype=np.float32)
        with self.assertRaises(SystemExit):
            distill.temperature_auto(flat, mask)
        small = np.zeros((80, 4), dtype=np.float32)
        small[:, 1] = 1e-6
        val_small, _, _ = distill.temperature_auto(small, mask)
        self.assertEqual(val_small, 0.01)
        big = np.zeros((80, 4), dtype=np.float32)
        big[:, 1] = 10.0
        val_big, _, _ = distill.temperature_auto(big, mask)
        self.assertEqual(val_big, 1.0)
        with self.assertRaises(SystemExit):
            distill.temperature_auto(rng.randn(49, 4).astype(np.float32), np.ones((49, 4), dtype=bool))
        bad = target.copy()
        bad[0, 0] = np.inf
        with self.assertRaises(SystemExit):
            distill.temperature_auto(bad, mask)
        # resolve_temperature semantics: CE refuses any temperature; listwise requires one
        with self.assertRaises(SystemExit):
            distill.resolve_temperature(SimpleNamespace(objective="ce", temperature="auto"), target, mask)
        with self.assertRaises(SystemExit):
            distill.resolve_temperature(SimpleNamespace(objective="listwise", temperature=None), target, mask)
        t, med, cnt = distill.resolve_temperature(SimpleNamespace(objective="listwise", temperature="auto"),
                                                  target, mask)
        self.assertAlmostEqual(t, val, places=6)
        self.assertEqual(med, median)
        self.assertEqual(cnt, count)
        with self.assertRaises(SystemExit):
            distill.resolve_temperature(SimpleNamespace(objective="listwise", temperature="-1"), target, mask)

    def test_first_argmax_ties_and_nonfinite(self):
        self.assertEqual(distill.first_argmax([1.0, 2.0, 2.0, 0.5]), 1)
        self.assertEqual(distill.first_argmax([np.nan, -np.inf, 0.5, 0.5]), 2)
        self.assertEqual(distill.first_argmax([np.inf, 0.1]), 1)  # non-finite skipped, finite candidate still picked
        self.assertEqual(distill.first_argmax([np.inf, np.nan]), -1)


class ExportAndMainTest(unittest.TestCase):

    def _run(self, argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = distill.main()
        return code, out.getvalue()

    def _argv(self, data, parent, out, objective="listwise", temperature="auto", epochs=1, lr=1e-3, batch=128):
        argv = ["distill.py", "--data", data, "--parent", parent, "--type", "BUILD_CARD", "--objective", objective,
                "--epochs", str(epochs), "--lr", str(lr), "--batch", str(batch), "--rows-per-game", "0",
                "--val-fraction", "0.1", "--test-fraction", "0.2", "--seed", "1", "--out", out]
        if temperature is not None:
            argv += ["--temperature", temperature]
        return argv

    def test_main_listwise_and_ce_export_provenance_and_shared_rows(self):
        tmp = tempfile.mkdtemp()
        parent = os.path.join(tmp, "parent_policy")
        _params, prev = make_parent(parent)
        self.assertEqual(brick_gate.laps(parent), 9)
        data = os.path.join(tmp, "data")
        make_dataset(data, n_rows=1200, parent_params=_params, include_invalid_chosen=True, seat=0)
        out_lw = os.path.join(tmp, "policy_listwise")
        out_ce = os.path.join(tmp, "policy_ce")
        with mock.patch.object(sys, "argv", self._argv(data, parent, out_lw)):
            code, _ = self._run(None)
        self.assertEqual(code, 0)
        with mock.patch.object(sys, "argv", self._argv(data, parent, out_ce, objective="ce", temperature=None)):
            code_ce, _ = self._run(None)
        self.assertEqual(code_ce, 0)
        mlw = json.load(open(os.path.join(out_lw, "distill_BUILD_CARD.json"), encoding="utf-8"))
        mce = json.load(open(os.path.join(out_ce, "distill_BUILD_CARD.json"), encoding="utf-8"))
        self.assertEqual(mlw["split_manifest"], mce["split_manifest"])
        self.assertEqual(mlw["rows_train"], mce["rows_train"])
        self.assertEqual(mlw["rows_val"], mce["rows_val"])
        self.assertEqual(mlw["rows_test"], mce["rows_test"])
        self.assertGreater(mlw["row_stats"]["chosen_invalid_rows"], 0)
        self.assertEqual(mlw["row_stats"]["chosen_invalid_rows"], mce["row_stats"]["chosen_invalid_rows"])
        self.assertIsNotNone(mlw["temperature"])
        self.assertTrue(mlw["temperature_includes_stop"])
        self.assertIsNone(mce["temperature"])
        self.assertFalse(mce["temperature_includes_stop"])
        # provenance truthfulness, no stale parent metadata, non-target heads byte-identical
        info = json.load(open(os.path.join(out_lw, "MODEL_INFO.json"), encoding="utf-8"))
        self.assertEqual(info["trainer"], "distill_search_ranking")
        self.assertEqual(info["prev"], prev)
        self.assertEqual(info["type"], "BUILD_CARD")
        self.assertIn("split_manifest", info)
        self.assertFalse(os.path.exists(os.path.join(out_lw, "ce_metrics.json")))
        self.assertTrue(os.path.exists(os.path.join(out_lw, "DONE")))
        self.assertEqual(brick_gate.laps(out_lw), 9)
        self.assertEqual(sorted(os.listdir(out_lw)),
                         sorted(["BUILD_CARD", "PICK_PHASE", "DRAFT_CARDS", "MODEL_INFO.json", "DONE",
                                 "distill_BUILD_CARD.json"]))
        for other in ("PICK_PHASE", "DRAFT_CARDS"):
            with open(os.path.join(parent, other, "sentinel.bin"), "rb") as handle:
                original = handle.read()
            with open(os.path.join(out_lw, other, "sentinel.bin"), "rb") as handle:
                copied = handle.read()
            self.assertEqual(original, copied)
        meta, _ = phase_model.load_exported(os.path.join(out_lw, "BUILD_CARD"))
        pmeta, _ = phase_model.load_exported(os.path.join(parent, "BUILD_CARD"))
        self.assertEqual(meta["modelHash"], pmeta["modelHash"])
        self.assertEqual(meta["schemaHash"], pmeta["schemaHash"])
        self.assertEqual(meta["weightsCount"], pmeta["weightsCount"])
        self.assertNotEqual(meta["weightsSha256"], pmeta["weightsSha256"])
        # reference forward check from the exported reference.json matches numpy_forward
        ref = json.load(open(os.path.join(out_lw, "BUILD_CARD", "reference.json"), encoding="utf-8"))
        exported = phase_model.load_exported(os.path.join(out_lw, "BUILD_CARD"))[1]
        for obs_i, cand_i, want in zip(ref["inputs"], ref["candidates"], ref["logits"]):
            got = phase_model.numpy_forward(exported, meta["clip"], np.asarray(obs_i, dtype=np.float64),
                                            np.asarray(cand_i, dtype=np.float64))
            self.assertLess(float(np.max(np.abs(got - np.asarray(want)))), 1e-4)
        # CE refuses temperature flag; existing output is refused and preserved
        with self.assertRaises(SystemExit):
            with mock.patch.object(sys, "argv",
                                   self._argv(data, parent, os.path.join(tmp, "bad_ce"), objective="ce",
                                              temperature="auto")):
                distill.main()
        sentinel = os.path.join(tmp, "existing_out")
        os.makedirs(sentinel)
        marker = os.path.join(sentinel, "keep.txt")
        with open(marker, "w", encoding="utf-8") as handle:
            handle.write("precious")
        with self.assertRaises(SystemExit):
            with mock.patch.object(sys, "argv", self._argv(data, parent, sentinel)):
                distill.main()
        self.assertTrue(os.path.exists(marker))


class ScreenFunctionsTest(unittest.TestCase):

    def test_screen_metrics_choice_all_legal_invalid_pick_and_regret(self):
        logits = np.array([[0.2, 0.9, 0.1, 5.0], [0.5, 0.5, -np.inf, -np.inf]], dtype=np.float64)
        counts = np.array([3, 2])
        teacher = np.array([[1.0, 0.5, -9.0e6, 0.0], [0.2, -5.0, 0.0, 0.0]], dtype=np.float64)
        mask = np.array([[True, False, True, False], [True, True, False, False]])
        stop_pos = np.array([1, 1])
        binary_stop = np.array([False, False])
        m = ds.screen_metrics(logits, counts, teacher, mask, stop_pos, binary_stop)
        self.assertEqual(m["invalid_pick"], 1)  # row0 chose legal pos1 whose teacher score is masked/invalid
        self.assertAlmostEqual(m["stop_agreement"], 0.5)  # row0 disagree (choice stop, teacher not stop); row1 agree
        self.assertAlmostEqual(m["agree_top1"], 0.5)
        self.assertAlmostEqual(m["agree_top3"], 1.0)
        self.assertAlmostEqual(m["mean_regret"], 0.0)  # row1 only valid pick; row0 excluded from regret
        self.assertEqual(m["regret_denominator"], 1)
        self.assertAlmostEqual(m["stop_rate"], 0.5)

    def test_bootstrap_paired_deterministic_and_difference(self):
        games = np.repeat(np.arange(40, dtype=np.uint64), 5)
        ones = np.ones(200)
        zeros = np.zeros(200)
        ci = ds.bootstrap_paired(ones, zeros, games, 100, 27018)
        self.assertEqual(ci["ci95_low"], 1.0)
        self.assertEqual(ci["ci95_high"], 1.0)
        ci0 = ds.bootstrap_paired(ones, ones, games, 100, 27018)
        self.assertEqual(ci0["ci95_low"], 0.0)
        rng = np.random.RandomState(3)
        a = rng.randn(200)
        b = rng.randn(200)
        c1 = ds.bootstrap_paired(a, b, games, 100, 27018)
        c2 = ds.bootstrap_paired(a, b, games, 100, 27018)
        self.assertEqual(c1, c2)

    def test_verdict_truth_table(self):
        crit = {"a": True, "b": True}
        mand = {"m": True}
        self.assertEqual(ds.verdict_from(crit, mand), ("GO", 0))
        self.assertEqual(ds.verdict_from({"a": True, "b": False}, mand), ("NO_GO", 3))
        self.assertEqual(ds.verdict_from(crit, {"m": False}), ("VOID", 1))

    def test_screen_end_to_end_on_synthetic_data(self):
        tmp = tempfile.mkdtemp()
        parent = os.path.join(tmp, "parent_policy")
        pparams, _prev = make_parent(parent)
        data = os.path.join(tmp, "data")
        make_dataset(data, n_rows=8000, parent_params=pparams, seat=0)
        out_lw = os.path.join(tmp, "lw")
        out_ce = os.path.join(tmp, "ce")
        argv_base = ["distill.py", "--data", data, "--parent", parent, "--type", "BUILD_CARD", "--epochs", "1",
                     "--lr", "1e-3", "--batch", "256", "--rows-per-game", "0", "--val-fraction", "0.1",
                     "--test-fraction", "0.2", "--seed", "1"]
        with mock.patch.object(sys, "argv", argv_base + ["--objective", "listwise", "--temperature", "auto",
                                                         "--out", out_lw]):
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(distill.main(), 0)
        with mock.patch.object(sys, "argv", argv_base + ["--objective", "ce", "--out", out_ce]):
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(distill.main(), 0)
        report_path = os.path.join(tmp, "screen.json")
        argv_screen = ["distill_screen.py", "--data", data, "--type", "BUILD_CARD", "--parent", parent,
                       "--candidate", out_lw, "--ce", out_ce, "--rows-per-game", "0", "--val-fraction", "0.1",
                       "--test-fraction", "0.2", "--bootstrap", "30", "--seed", "27018", "--out", report_path]
        with mock.patch.object(sys, "argv", argv_screen):
            with contextlib.redirect_stdout(io.StringIO()):
                code = ds.main()
        self.assertIn(code, (0, 3))
        report = json.load(open(report_path, encoding="utf-8"))
        self.assertEqual(report["verdict"], "GO" if code == 0 else "NO_GO")
        self.assertTrue(all(report["mandatory"].values()), report["mandatory"])
        self.assertGreaterEqual(report["D"], 1500)
        self.assertEqual(report["metrics"]["parent"]["invalid_pick"], 0)
        self.assertEqual(report["metrics"]["candidate"]["invalid_pick"], 0)
        self.assertEqual(report["split_manifest"]["test"]["rows"],
                         json.load(open(os.path.join(out_lw, "distill_BUILD_CARD.json"), encoding="utf-8"))
                         ["rows_test"])
        # existing output refused
        with mock.patch.object(sys, "argv", argv_screen):
            with self.assertRaises(SystemExit):
                ds.main()


if __name__ == "__main__":
    unittest.main()
