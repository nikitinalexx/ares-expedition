"""Structured hand/card-token set-encoder pilot (COPLAN round 12 / Review 43): checks, math, invariance, loud failures."""
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import set_probe  # noqa: E402


class SetProbeTest(unittest.TestCase):

    def test_expected_parameter_counts_and_matching(self):
        self.assertEqual(set_probe.mlp_params(1014, 512, 256), 651265)
        self.assertEqual(set_probe.mlp_params(1282, 512, 256), 788481)
        self.assertEqual(set_probe.set_params(), 668993)
        h1, gap = set_probe.match_width(set_probe.set_params(), 1014, 256)
        self.assertEqual(h1, 526)
        self.assertEqual(set_probe.mlp_params(1014, h1, 256), 669059)
        self.assertLessEqual(gap, max(500, int(0.01 * set_probe.set_params())))

    def test_permutation_invariance_and_empty_set_zero(self):
        import torch
        torch.manual_seed(0)
        emb = torch.randn(268, 64)
        q = torch.randn(64)
        mask = torch.zeros((3, 268), dtype=torch.bool)
        mask[0, [3, 7, 11, 200]] = True
        mask[1, [5]] = True
        # row 2: all empty
        out = set_probe.set_pool_torch(emb, q, mask)
        self.assertTrue(torch.isfinite(out).all())
        self.assertTrue(torch.all(out[2] == 0), "empty set must pool to exactly zero")
        # permute present class slots consistently: reorder emb/mask columns by a random permutation
        perm = torch.randperm(268)
        inv = torch.argsort(perm)
        out2 = set_probe.set_pool_torch(emb[perm], q, mask[:, perm])
        self.assertLess(float((out - out2).abs().max()), 1e-5, "set pooling must be permutation-invariant")
        # a different set gives a different output (not trivially constant)
        mask3 = mask.clone()
        mask3[0, 12] = True
        out3 = set_probe.set_pool_torch(emb, q, mask3)
        self.assertGreater(float((out[0] - out3[0]).abs().max()), 1e-6)

    def test_masks_extracted_from_the_observation_bits(self):
        import torch
        torch.manual_seed(1)
        names = json_names()
        cols = set_probe.resolve_columns(names)
        rows = torch.zeros((2, 1282), dtype=torch.float32)
        rows[0, 729 + 3] = 1.0   # hand card vocab 3
        rows[0, 1070 + 0] = 1.0  # my blue first suffix -> vocab index cols["my_idx"][0]
        rows[0, 1153 + 1] = 1.0  # opp blue second suffix
        h, mb, ob = set_probe.extract_masks_torch(rows, cols, torch.device("cpu"))
        self.assertTrue(bool(h[0, 3]))
        self.assertTrue(bool(mb[0, int(cols["my_idx"][0])]))
        self.assertTrue(bool(ob[0, int(cols["opp_idx"][1])]))
        self.assertEqual(int(h[1].sum()), 0)
        self.assertEqual(int(mb[1].sum()), 0)
        self.assertEqual(int(ob[1].sum()), 0)

    def test_column_resolution_matches_2026_12a_layout(self):
        names = json_names()
        cols = set_probe.resolve_columns(names)
        self.assertEqual(len(cols["hand"]), 268)
        self.assertEqual(int(cols["hand"][0]), 729)
        self.assertEqual(int(cols["hand"][-1]), 996)
        self.assertEqual(len(cols["my_blue"]), 83)
        self.assertEqual(len(cols["opp_blue"]), 83)
        self.assertEqual(int(cols["my_blue"][0]), 1070)
        self.assertEqual(int(cols["opp_blue"][-1]), 1235)
        self.assertEqual(len(cols["kept"]), 1014)
        self.assertEqual(len(cols["other_cards"]), 30)
        # blue indices are inside the kept set (present in masked snapshot)
        self.assertTrue(set(int(i) for i in cols["my_blue"]).issubset(set(int(i) for i in cols["kept"])))
        self.assertFalse(set(int(i) for i in cols["hand"]) & set(int(i) for i in cols["kept"]))

    def test_wrong_names_are_refused_loudly(self):
        names = json_names()
        bad = list(names)
        bad[729] = "not_a_hand_column"
        with self.assertRaises(SystemExit):
            set_probe.resolve_columns(bad)
        with self.assertRaises(SystemExit):
            set_probe.resolve_columns(names[:-1])

    def test_cross_game_permutation_stays_in_split_and_changes_game(self):
        rng = np.random.RandomState(0)
        n_games = 60
        rows_per_game = 3
        game = np.repeat(np.arange(n_games, dtype=np.uint64), rows_per_game)
        data = {"game": game}
        train_idx = np.flatnonzero(game % 5 != 0)
        val_idx = np.flatnonzero(game % 5 == 0)
        perm = set_probe.build_cross_game_perm(data, train_idx, val_idx, seed=33001)
        self.assertFalse(np.array_equal(perm, np.arange(len(game))))
        self.assertTrue(set(int(i) for i in perm[train_idx]) <= set(int(i) for i in train_idx))
        self.assertTrue(set(int(i) for i in perm[val_idx]) <= set(int(i) for i in val_idx))
        self.assertTrue(np.all(game[perm] != game), "permutation must be cross-game")


def json_names():
    import json
    path = "D:/ares/tmp/names_2026-12a.json"
    if not os.path.exists(path):
        raise unittest.SkipTest("names file not available")
    return json.load(open(path, encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
