"""Tests of the exported value model's contract with the engine.

The engine always feeds the FULL observation. So a critic trained with a block zeroed is only deployable if the exported
weights provably ignore that block - the weights of a column that is always zero never receive a gradient and would keep
their random initial values. `mask_features` zeroes them and `train_value.main` refuses to export a model that reacts.
"""
import os
import sys
import unittest

import numpy as np

ML = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ML)

import train_value  # noqa: E402


def random_params(obs_size=24, hidden=(8, 6), seed=3):
    rng = np.random.default_rng(seed)
    h1, h2 = hidden
    return {"mean": np.zeros(obs_size, dtype=np.float32),
            "std": np.ones(obs_size, dtype=np.float32),
            "w1": rng.normal(0, 0.3, (h1, obs_size)).astype(np.float32),
            "b1": rng.normal(0, 0.1, h1).astype(np.float32),
            "w2": rng.normal(0, 0.3, (h2, h1)).astype(np.float32),
            "b2": rng.normal(0, 0.1, h2).astype(np.float32),
            "w3": rng.normal(0, 0.3, h2).astype(np.float32),
            "b3": np.zeros(1, dtype=np.float32)}


class StepLimit(unittest.TestCase):
    """--steps caps the batches per epoch; 0 keeps a full pass (train_value.fit_value contract)."""

    def test_steps_limits_batches_per_epoch(self):
        rng = np.random.default_rng(4)
        obs = rng.normal(size=(400, 12)).astype(np.float32)
        outcome = (rng.random(400) > 0.5).astype(np.float32)
        one = train_value.fit_value(obs, outcome, hidden=(8, 6), epochs=1, batch=32, seed=2,
                                    device="cpu", steps=1, verbose=False)
        full = train_value.fit_value(obs, outcome, hidden=(8, 6), epochs=1, batch=32, seed=2,
                                     device="cpu", steps=0, verbose=False)
        self.assertEqual(one["history"][0]["batches"], 1)
        self.assertGreater(full["history"][0]["batches"], 1)


class BatchSize(unittest.TestCase):
    """The optimiser step count IS the batch size, and it was never asserted.

    The champion's critics were trained with the default `--batch 4096` on 143 936 rows: 35 updates per epoch, 140 in
    total, 14 seconds of training for the value every later decision was ranked by. The batch is the only knob that sets
    how many times the optimiser sees the data, so a silent default there is a silent cap on the whole model - this test
    pins that a smaller batch really produces more updates on the same rows.
    """

    def fit(self, batch):
        rng = np.random.default_rng(4)
        obs = rng.normal(size=(400, 12)).astype(np.float32)
        outcome = (rng.random(400) > 0.5).astype(np.float32)
        return train_value.fit_value(obs, outcome, hidden=(8, 6), epochs=1, batch=batch, seed=2,
                                     device="cpu", verbose=False)

    def test_a_small_batch_makes_more_updates_on_the_same_rows(self):
        big = self.fit(4096)["history"][0]["batches"]
        small = self.fit(32)["history"][0]["batches"]
        self.assertEqual(big, 1, "400 rows in one 4096-batch is a single update")
        self.assertGreaterEqual(small, 10, "400 rows at batch 32 must be ~12 updates")
        self.assertGreater(small, big * 5)

    def test_the_default_batch_is_the_deployed_recipe(self):
        # REVERSED BY MEASUREMENT (11/12, L669/L672): this test used to forbid batch 4096 because it "made 140 updates in
        # total" - but the champion's value members were trained at exactly 4096 with weight_decay 1e-3, and the same corpus at
        # batch 64 reads 0.5762 on a foreign pack against 0.6367 at 4096, while the sweep finds 1024/2048 clearly WORSE. The
        # default must be the deployed recipe, so the test now asserts that, and a change must be a measurement.
        self.assertEqual(train_value.DEFAULT_BATCH, 4096)


class NestedSubset(unittest.TestCase):
    """The 1 000-game run must be a subset of the 5 000-game run: that is what makes a volume comparison a volume test."""

    def test_smaller_limits_are_nested_and_ascending(self):
        ids = np.repeat(np.arange(100, 0 - 1, -1), 3)  # unsorted ids, several rows per game
        small = train_value.nested_games_subset(ids, 10)
        large = train_value.nested_games_subset(ids, 50)
        np.testing.assert_array_equal(small, np.arange(0, 10))
        self.assertTrue(set(small.tolist()) <= set(large.tolist()), "the small corpus must be inside the large one")
        self.assertEqual(len(large), 50)

    def test_no_limit_keeps_everything(self):
        self.assertIsNone(train_value.nested_games_subset(np.arange(10), 0))


class OptimizerChoice(unittest.TestCase):
    """The owner's recipe is SGD 0.01 + momentum 0.9, and the critic trainer only had Adam.

    Every batch-size claim measured so far was therefore about Adam's update rule, not his. This pins that the optimiser
    is selectable, that it changes the result, and that momentum is passed through.
    """

    def fit(self, optimizer, momentum=0.9):
        rng = np.random.default_rng(4)
        obs = rng.normal(size=(300, 10)).astype(np.float32)
        outcome = (rng.random(300) > 0.5).astype(np.float32)
        return train_value.fit_value(obs, outcome, hidden=(8, 6), epochs=2, batch=32, lr=0.01, seed=2,
                                     device="cpu", verbose=False, optimizer=optimizer, momentum=momentum)

    def test_sgd_trains_and_differs_from_adam(self):
        adam = self.fit("adam")
        sgd = self.fit("sgd")
        self.assertTrue(np.isfinite(sgd["params"]["w1"]).all())
        self.assertFalse(np.allclose(adam["params"]["w1"], sgd["params"]["w1"]),
                         "SGD and Adam produced identical weights: the flag is not wired")

    def test_momentum_changes_the_update(self):
        none = self.fit("sgd", momentum=0.0)
        heavy = self.fit("sgd", momentum=0.9)
        self.assertFalse(np.allclose(none["params"]["w1"], heavy["params"]["w1"]),
                         "momentum 0 and 0.9 gave identical weights: it is not passed to the optimiser")


class BatchProbe(unittest.TestCase):
    """The probe exists to answer "does a batch contain rows of one game or of many?" - the property a permutation of rows
    does NOT by itself guarantee. It must report the distinct games of every probed batch."""

    def test_the_probe_reports_distinct_games_per_batch(self):
        rng = np.random.default_rng(5)
        games = np.repeat(np.arange(40), 10)          # 400 rows, 40 games, sorted like a pack
        obs = rng.normal(size=(400, 8)).astype(np.float32)
        outcome = (rng.random(400) > 0.5).astype(np.float32)
        fitted = train_value.fit_value(obs, outcome, hidden=(8, 6), epochs=1, batch=16, seed=2, device="cpu",
                                       verbose=False, game=games, batch_probe=5)
        probe = fitted["probe"]
        self.assertEqual(len(probe), 5)
        self.assertTrue(all(row["games"] >= 8 for row in probe),
                        f"a batch of 16 rows over 40 games held {[r['games'] for r in probe]} distinct games: the rows are "
                        f"not being shuffled across games")

    def test_an_unshuffled_run_collapses_to_one_game_per_batch(self):
        rng = np.random.default_rng(5)
        games = np.repeat(np.arange(40), 10)
        obs = rng.normal(size=(400, 8)).astype(np.float32)
        outcome = (rng.random(400) > 0.5).astype(np.float32)
        fitted = train_value.fit_value(obs, outcome, hidden=(8, 6), epochs=1, batch=16, seed=2, device="cpu",
                                       verbose=False, game=games, batch_probe=5, shuffle=False)
        self.assertTrue(all(row["games"] <= 3 for row in fitted["probe"]),
                        f"without the shuffle consecutive rows stay grouped by game and a 16-row batch should hold 2-3 "
                        f"games, got {[row['games'] for row in fitted['probe']]}: this is what the probe must catch")


class MaskedColumns(unittest.TestCase):
    def test_a_masked_model_is_invariant_to_the_block_and_the_plain_one_is_not(self):
        params = random_params()
        columns = [2, 5, 7, 11]
        row = np.random.default_rng(9).normal(size=24)
        bumped = row.copy()
        bumped[columns] = 1.0

        masked = train_value.mask_features(params, columns)
        self.assertAlmostEqual(float(train_value.numpy_forward(masked, 8.0, row)),
                               float(train_value.numpy_forward(masked, 8.0, bumped)), places=9)
        self.assertNotAlmostEqual(float(train_value.numpy_forward(params, 8.0, row)),
                                  float(train_value.numpy_forward(params, 8.0, bumped)), places=6,
                                  msg="without the mask the random weights on those columns do react: the test would pass "
                                      "for the wrong reason")

    def test_masking_does_not_touch_anything_else(self):
        params = random_params()
        columns = [0, 3]
        masked = train_value.mask_features(params, columns)
        keep = [i for i in range(24) if i not in columns]
        np.testing.assert_array_equal(masked["w1"][:, keep], params["w1"][:, keep])
        np.testing.assert_array_equal(masked["mean"][keep], params["mean"][keep])
        np.testing.assert_array_equal(masked["std"][keep], params["std"][keep])
        np.testing.assert_array_equal(masked["w1"][:, columns], np.zeros((8, len(columns))))
        np.testing.assert_array_equal(masked["mean"][columns], np.zeros(len(columns)))
        np.testing.assert_array_equal(masked["std"][columns], np.ones(len(columns)))

    def test_no_columns_is_the_identity(self):
        params = random_params()
        self.assertIs(train_value.mask_features(params, []), params)

    def test_the_exported_layout_matches_the_masked_parameters(self):
        for name, shape in train_value.value_weight_layout(24, (8, 6)):
            self.assertEqual(tuple(shape), train_value.mask_features(random_params(), [1])[name].shape)


class WarmStart(unittest.TestCase):
    """`load_exported_value` must return exactly what `export_value` wrote, byte for byte, tensor for tensor.

    Why (11/12, L675): the warm start is the shortest honest path to a BUILDER-aware member, and it works by keeping the
    champion's own input transform and weights. A loader that silently transposed a tensor, or that skipped `mean`/`std`,
    would produce a member that looks fine in `train_metrics` and plays nothing like the model it was started from.
    """

    def test_export_and_load_round_trip(self):
        import tempfile
        params = random_params(obs_size=24, hidden=(8, 6))
        params["mean"] = np.linspace(-1, 1, 24).astype(np.float32)
        params["std"] = np.linspace(0.5, 1.5, 24).astype(np.float32)
        directory = tempfile.mkdtemp(prefix="warmstart_")
        train_value.export_value(directory, "hash", 24, (8, 6), 40.0, params, {"reference": 1})
        loaded, meta = train_value.load_exported_value(directory)
        self.assertEqual(meta["obsSize"], 24)
        self.assertEqual(list(meta["hidden"]), [8, 6])
        for name in ("mean", "std", "w1", "b1", "w2", "b2", "w3", "b3"):
            np.testing.assert_allclose(loaded[name], params[name], rtol=0, atol=1e-7, err_msg=name)

    def test_export_target_metadata_recorded(self):
        import tempfile
        params = random_params(obs_size=24, hidden=(8, 6))
        params["mean"] = np.zeros(24, dtype=np.float32)
        params["std"] = np.ones(24, dtype=np.float32)
        directory = tempfile.mkdtemp(prefix="targetmeta_")
        train_value.export_value(directory, "hash", 24, (8, 6), 40.0, params, {"reference": 1},
                                 extra_meta={"target": "outcome"})
        _, meta = train_value.load_exported_value(directory)
        self.assertEqual(meta.get("target"), "outcome")

    def test_a_warm_start_keeps_the_source_transform(self):
        # the transform belongs to the weights: a warm start that recomputed mean/std would rotate the function it preserves
        import tempfile
        params = random_params(obs_size=24, hidden=(8, 6))
        params["mean"] = np.full(24, 0.25, dtype=np.float32)
        params["std"] = np.full(24, 2.0, dtype=np.float32)
        directory = tempfile.mkdtemp(prefix="warmstart2_")
        train_value.export_value(directory, "hash", 24, (8, 6), 40.0, params, {})
        rng = np.random.default_rng(9)
        obs = rng.normal(0, 1, (200, 24)).astype(np.float32)
        outcome = rng.normal(0, 1, 200).astype(np.float32)
        fitted = train_value.fit_value(obs, outcome, hidden=(8, 6), epochs=1, batch=64, seed=1, verbose=False,
                                       init_from=directory)
        np.testing.assert_allclose(fitted["params"]["mean"], params["mean"], atol=1e-6)
        np.testing.assert_allclose(fitted["params"]["std"], params["std"], atol=1e-6)

    def test_same_seed_is_reproducible_within_one_process(self):
        # L1072 found fit_value(seed=1) left torch's global RNG unseeded, so repeated calls in one process drifted.
        rng = np.random.default_rng(123)
        obs = rng.normal(0, 1, (128, 16)).astype(np.float32)
        outcome = rng.integers(0, 2, 128).astype(np.float32)
        a = train_value.fit_value(obs, outcome, hidden=(8, 6), epochs=1, batch=64, seed=1, verbose=False,
                                  device="cpu")
        b = train_value.fit_value(obs, outcome, hidden=(8, 6), epochs=1, batch=64, seed=1, verbose=False,
                                  device="cpu")
        c = train_value.fit_value(obs, outcome, hidden=(8, 6), epochs=1, batch=64, seed=2, verbose=False,
                                  device="cpu")
        np.testing.assert_allclose(a["params"]["w1"], b["params"]["w1"], rtol=0, atol=0)
        np.testing.assert_allclose(a["params"]["w3"], b["params"]["w3"], rtol=0, atol=0)
        self.assertFalse(np.allclose(a["params"]["w1"], c["params"]["w1"], rtol=0, atol=1e-7))


if __name__ == "__main__":
    unittest.main()
