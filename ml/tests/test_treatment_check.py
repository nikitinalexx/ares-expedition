"""The treatment check must refuse what it exists to refuse, and pass a declared port (11/12, L674).

Why: the guard is only real if it fires. This test builds two bundles whose content is identical, then breaks one thing at a
time - the phase's bytes, a value member's width, a value member's mask, the corpus generator being the opponent - and requires
each to be REFUSED, while the declared brick and a declared port pass.
"""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "ml"))

import treatment_check as check  # noqa: E402


def brick(directory, weights, hidden=(512, 256), dropped=268, corpus="", recipe=None):
    os.makedirs(directory, exist_ok=True)
    json.dump({"obsSize": 1260, "hidden": list(hidden)}, open(os.path.join(directory, "model.json"), "w"))
    with open(os.path.join(directory, "weights.bin"), "wb") as handle:
        handle.write(weights)
    metrics = {"config": {"batch": 4096, "weight_decay": 1e-3, "epochs": 4, "target": "margin", "seed": 1},
               "dropped": dropped, "games": 20000, "rows_train": 1000, "data": corpus}
    if recipe:
        metrics["config"].update(recipe)
    json.dump(metrics, open(os.path.join(directory, "train_metrics.json"), "w"))


def pack(directory, generator):
    os.makedirs(directory, exist_ok=True)
    json.dump({"obsSize": 1260, "observationHash": "h", "rows": 1000, "recipe": {"generator": generator}},
              open(os.path.join(directory, "manifest.json"), "w"))


def bundle(root, policy=b"p", phase=b"ph", mulligan=b"m", value=(b"v1", b"v2", b"v3"), corpus="", hidden=(512, 256)):
    models = os.path.join(root, "models")
    brick(os.path.join(models, "policy"), policy, hidden=hidden)
    brick(os.path.join(models, "phase"), phase)
    brick(os.path.join(models, "mulligan"), mulligan)
    value_dirs = []
    for index, weights in enumerate(value, start=1):
        directory = os.path.join(models, f"value_{index}")
        brick(directory, weights, hidden=hidden, corpus=corpus)
        value_dirs.append(directory)
    json.dump({"built_from": {"policy": os.path.join(models, "policy"), "phase": os.path.join(models, "phase"),
                             "mulligan": os.path.join(models, "mulligan"), "value": value_dirs}},
              open(os.path.join(root, "RUN.json"), "w"))
    return root


class TreatmentCheckTest(unittest.TestCase):

    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.pack = os.path.join(self.root, "corpus")
        pack(self.pack, "D:/ares/bundles/generator")
        self.first = bundle(os.path.join(self.root, "a"), corpus=self.pack)
        self.second = bundle(os.path.join(self.root, "b"), corpus=self.pack)

    def failures(self, **kwargs):
        return check.check(self.first, self.second, **kwargs)[1]

    def test_identical_bundles_pass_with_nothing_declared(self):
        self.assertEqual(self.failures(declared_brick="none"), [])

    def test_a_different_phase_is_refused_unless_declared(self):
        brick(os.path.join(self.second, "models", "phase"), b"OTHER")
        self.assertTrue(any("phase differs" in failure for failure in self.failures(declared_brick="value")))
        self.assertFalse(any("phase differs" in failure for failure in self.failures(declared_brick="phase")))

    def test_a_declared_brick_may_not_change_its_width(self):
        bundle(os.path.join(self.root, "c"), corpus=self.pack, value=(b"v1", b"v2", b"v3"), hidden=(256, 128))
        failures = check.check(self.first, os.path.join(self.root, "c"), declared_brick="value")[1]
        self.assertTrue(any("SHAPE" in failure for failure in failures), failures)

    def test_a_different_mask_is_refused(self):
        brick(os.path.join(self.second, "models", "value_1"), b"v1", dropped=100, corpus=self.pack)
        self.assertTrue(any("MASK" in failure for failure in self.failures(declared_brick="value")))

    def test_a_corpus_generated_by_the_opponent_is_refused_without_a_declaration(self):
        pack(self.pack, self.second)
        self.assertTrue(any("OPPONENT" in failure for failure in self.failures(declared_brick="value")))
        self.assertEqual(self.failures(declared_brick="value", allow_opponent_world="a declared port"), [])

    def test_a_recipe_far_from_the_reference_is_not_hidden(self):
        brick(os.path.join(self.second, "models", "value_1"), b"v1", corpus=self.pack, recipe={"batch": 64})
        rows, failures = check.check(self.first, self.second, declared_brick="value")
        self.assertTrue(any("recipe" in row for row in rows))


if __name__ == "__main__":
    unittest.main()
