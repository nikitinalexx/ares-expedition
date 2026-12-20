import os, sys, unittest
import numpy as np
HERE=os.path.dirname(os.path.abspath(__file__))
ML=os.path.dirname(HERE)
sys.path.insert(0, ML)
import column_probe  # noqa: E402

class Uint64SplitTest(unittest.TestCase):
    def test_large_uint64_game_ids_are_split_integer_exact(self):
        rng=np.random.default_rng(7)
        n=200
        # game ids of the same magnitude as the real packs (some above 2**53)
        game=(np.uint64(6101768245386149888) + np.arange(n, dtype=np.uint64))
        game=game[rng.permutation(n)]
        x_base=rng.normal(size=(n,3)).astype(np.float32)
        x_add=rng.normal(size=(n,2)).astype(np.float32)
        y=(rng.random(n) > 0.5).astype(np.float64)
        expected_rng=np.random.default_rng(3)
        games=np.unique(game)
        expected_rng.shuffle(games)
        test_games=games[:max(1,int(len(games)*0.25))]
        expected_test=int(np.isin(game, test_games).sum())
        scenario=column_probe.evaluate(x_base, x_add, y, game, test_share=0.25, seed=3, bootstrap=2)
        self.assertEqual(expected_test, scenario["rows_test"])
        self.assertEqual(n - expected_test, scenario["rows_train"])
        self.assertGreater(scenario["rows_train"], 0)

if __name__ == "__main__":
    unittest.main()
