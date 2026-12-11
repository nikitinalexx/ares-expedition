"""A bundle's value ensemble is whatever its recipe says - never the first three members by convention (11/12).

Why: `bundle_value` returned `value_1..3` unconditionally, so every 4- or 5-member bundle was SILENTLY TRUNCATED to the first three
members in every league cell. T12/T13/T14 (the deployment shape: the base's trio plus one or two fresh members) therefore compared
the base's trio with the base's trio and read exactly 50.00 % - while the same bundles' anchor against NETWORK, which reads the
RUN.json, read 62.65 %. The mirror was a self-mirror and the "the deploy shape is at parity" conclusion (L657) is void.
"""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "ml"))

import league_run  # noqa: E402


def bundle(root, members, recipe_members=None):
    models = os.path.join(root, "models")
    for member in members:
        os.makedirs(os.path.join(models, member), exist_ok=True)
    with open(os.path.join(root, "RUN.json"), "w", encoding="utf-8") as handle:
        json.dump({"flags": {"ares.agent.valueModel": ",".join(
            os.path.join(models, member) for member in (recipe_members or members))}}, handle)
    return models


class BundleValueTest(unittest.TestCase):

    def setUp(self):
        self.root = tempfile.mkdtemp()

    def test_four_members_are_all_returned(self):
        models = bundle(os.path.join(self.root, "four"), ["value_1", "value_2", "value_3", "value_4"])
        value = league_run.bundle_value(models)
        self.assertEqual(len([part for part in value.split(",") if part]), 4, value)

    def test_five_members_are_all_returned(self):
        models = bundle(os.path.join(self.root, "five"), ["value_1", "value_2", "value_3", "value_4", "value_5"])
        value = league_run.bundle_value(models)
        self.assertEqual(len([part for part in value.split(",") if part]), 5, value)

    def test_without_a_recipe_every_value_dir_counts(self):
        # NO RUN.json at all: the bricks a cell loads are a fact about the directory
        models = bundle(os.path.join(self.root, "bare"), ["value_1", "value_2", "value_3", "value_4"])
        os.remove(os.path.join(os.path.dirname(models), "RUN.json"))
        value = league_run.bundle_value(models)
        self.assertEqual(len([part for part in value.split(",") if part]), 4, value)

    def test_one_declared_member_is_one_member(self):
        # a recipe that declares ONE member means ONE member (the critic's catch: the old fallback made the recipe decide only
        # above one, so a one-member ensemble silently became every value_* directory on disk)
        models = bundle(os.path.join(self.root, "single"), ["value_1", "value_2", "value_3"],
                        recipe_members=["value_1"])
        value = league_run.bundle_value(models)
        self.assertEqual(len([part for part in value.split(",") if part]), 1, value)


if __name__ == "__main__":
    unittest.main()
