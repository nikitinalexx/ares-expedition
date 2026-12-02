"""A frozen champion's recipe must be generated from its bricks, and must refuse to describe bricks the bundle lacks.

The rule the owner made explicit on 02/12: a new champion is frozen with its recipe AND the bricks it is built from. Written
by hand the document drifts - `2026-12-02_diverse`'s recipe said the policy chain was five links because a human typed
`--laps 5`, while the bundle carries three readable `MODEL_INFO.json` links (L441). These tests pin the generator: the
copy is verified by weight hash, the chain depth is counted, and a broken bundle cannot be frozen.
"""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import bundle_recipe  # noqa: E402


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def brick(directory, sha, kind="value", games=20000, r2=0.6, auc=0.93, data="C:/ares/pack/x", dropped=268, seed=1):
    payload = {"games": games, "target": "margin", "data": data, "dropped_columns": dropped, "auc": auc,
               "weightsSha256": sha, "config": {"seed": seed, "epochs": 4}, "best_epoch": 1}
    if kind == "value":
        payload["val_r2"] = r2
    write(os.path.join(directory, "train_metrics.json"), json.dumps(payload))
    os.makedirs(directory, exist_ok=True)


def make_bundle(root, sources, shas_in_bundle=None, source_shas=None):
    """A minimal bundle: RUN.json with built_from, models/policy with heads and MODEL_INFO, three value dirs."""
    shas_in_bundle = shas_in_bundle or [f"sha_src_{i}" for i in range(1, len(sources) + 1)]
    source_shas = source_shas or list(shas_in_bundle)
    models = os.path.join(root, "models")
    for index, source in enumerate(sources, start=1):
        brick(os.path.join(models, f"value_{index}"), shas_in_bundle[index - 1], "value")
        brick(source, source_shas[index - 1], "value")
    for name in ("phase", "mulligan"):
        brick(os.path.join(models, name), "sha_" + name, "critic", games=18000, auc=0.913, dropped=268 if name == "phase" else 0)
        brick(os.path.join(root, "src_" + name), "sha_" + name, "critic", games=18000, auc=0.913,
              dropped=268 if name == "phase" else 0)
    policy = os.path.join(models, "policy")
    for head in ("BUILD_CARD", "PICK_PHASE", "MULLIGAN"):
        os.makedirs(os.path.join(policy, head), exist_ok=True)
    write(os.path.join(policy, "MODEL_INFO.json"),
          json.dumps({"data": "C:/ares/data/x", "prev": os.path.join(root, "src_policy"), "epochs": 2,
                      "rows_per_game": 8}))
    write(os.path.join(root, "src_policy", "MODEL_INFO.json"), json.dumps({"prev": ""}))
    write(os.path.join(root, "RUN.json"), json.dumps({
        "commit": "abc1234",
        "flags": {"ares.agent.valueModel": "a,b,c"},
        "built_from": {"policy": os.path.join(root, "src_policy"),
                       "value": sources,
                       "phase": os.path.join(root, "src_phase"),
                       "mulligan": os.path.join(root, "src_mulligan")}}))
    return root


class BundleRecipeTest(unittest.TestCase):
    def run_recipe(self, bundle):
        argv = sys.argv
        sys.argv = ["bundle_recipe.py", "--bundle", bundle]
        try:
            return bundle_recipe.main()
        finally:
            sys.argv = argv

    def test_it_writes_a_recipe_and_counts_the_chain(self):
        root = tempfile.mkdtemp()
        sources = [os.path.join(root, "v1"), os.path.join(root, "v2"), os.path.join(root, "v3")]
        make_bundle(root, sources)
        self.assertEqual(self.run_recipe(root), 0)
        text = open(os.path.join(root, "RECIPE.md"), encoding="utf-8").read()
        # three links: the bundle's policy, then one `prev` (the second hop has no MODEL_INFO, which ends the count)
        self.assertIn("2-link chain", text)
        self.assertIn("R2 0.6", text)
        self.assertIn("abc1234", text)

    def test_a_copy_that_is_not_its_source_is_refused(self):
        root = tempfile.mkdtemp()
        sources = [os.path.join(root, "v1"), os.path.join(root, "v2"), os.path.join(root, "v3")]
        make_bundle(root, sources, source_shas=["sha_a", "sha_b", "sha_src_3"])
        self.assertEqual(self.run_recipe(root), 1)
        self.assertFalse(os.path.exists(os.path.join(root, "RECIPE.md")))

    def test_two_members_is_not_a_trio(self):
        root = tempfile.mkdtemp()
        sources = [os.path.join(root, "v1"), os.path.join(root, "v2")]
        make_bundle(root, sources)
        run = json.load(open(os.path.join(root, "RUN.json"), encoding="utf-8"))
        run["built_from"]["value"] = sources
        write(os.path.join(root, "RUN.json"), json.dumps(run))
        self.assertEqual(self.run_recipe(root), 1)

    def test_a_brick_without_provenance_is_refused(self):
        root = tempfile.mkdtemp()
        sources = [os.path.join(root, "v1"), os.path.join(root, "v2"), os.path.join(root, "v3")]
        make_bundle(root, sources)
        os.remove(os.path.join(root, "models", "phase", "train_metrics.json"))
        self.assertEqual(self.run_recipe(root), 1)


if __name__ == "__main__":
    unittest.main()
