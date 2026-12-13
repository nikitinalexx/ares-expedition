"""A chunk directory is APPENDED to, never replaced: refuse a directory that another world wrote.

Why (15/12, the zero seed): `C:/ares/spl/seed_zero` still held the 0-row legacy RANDOM run's scores.csv / card_yields.csv /
summary.json, and the AGENT_R launch appended 20 000 games to them. The chunks were clean, but the scores.csv read as
60 000 games and every per-game number taken from it would have been a mix of two worlds - the stale output METHOD 4 forbids.
The guard has two teeth: csv/ranking WITHOUT a chunk (a run that logged no rows), and a recipe.json whose identity differs.
"""
import argparse
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import gen_corpus  # noqa: E402


def identity(**overrides):
    base = {"generator": "C:/ares/bundles/champ", "matchups": "AGENT_R:AGENT_R:1", "seed": 1201,
            "max_rows_per_game_type": 16, "phase_profile": "", "phase_profile_rate": 1.0, "phase_profile_when": "",
            "phase_profile_condition": "", "opponent_bundle": "", "opponent_code": -1, "explore": "",
            "prefer_cards": "", "prefer_corporation": -1, "prefer_phase": ""}
    base.update(overrides)
    return base


class ForeignOutputTest(unittest.TestCase):

    def test_a_missing_directory_is_not_foreign(self):
        with tempfile.TemporaryDirectory() as parent:
            self.assertIsNone(gen_corpus.foreign_output(os.path.join(parent, "seed"), identity()))

    def test_an_empty_directory_is_not_foreign(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertIsNone(gen_corpus.foreign_output(directory, identity()))

    def test_the_lock_alone_is_not_foreign(self):
        with tempfile.TemporaryDirectory() as directory:
            open(os.path.join(directory, ".run.lock"), "w").close()
            self.assertIsNone(gen_corpus.foreign_output(directory, identity()))

    def test_csvs_without_a_chunk_refuse(self):
        """The 15/12 case: a 0-row run leaves scores.csv and no *.ares, and the next launch would append to it."""
        with tempfile.TemporaryDirectory() as directory:
            for name in ("scores.csv", "card_draws.csv", "RANKING.000001.jsonl", "summary.json"):
                open(os.path.join(directory, name), "w").close()
            self.assertIn("NO chunk", gen_corpus.foreign_output(directory, identity()))

    def test_csvs_with_a_chunk_are_a_normal_resume(self):
        with tempfile.TemporaryDirectory() as directory:
            for name in ("scores.csv", "BUILD_CARD.000001.ares"):
                open(os.path.join(directory, name), "w").close()
            self.assertIsNone(gen_corpus.foreign_output(directory, identity()))

    def test_a_matching_recipe_is_a_resume(self):
        with tempfile.TemporaryDirectory() as directory:
            open(os.path.join(directory, "BUILD_CARD.000001.ares"), "w").close()
            with open(os.path.join(directory, "recipe.json"), "w", encoding="utf-8") as handle:
                json.dump(identity(games=20000), handle)
            self.assertIsNone(gen_corpus.foreign_output(directory, identity()))

    def test_a_different_world_refuses_and_names_the_field(self):
        """A resumption with another matchup or another generator is another corpus, not a continuation."""
        with tempfile.TemporaryDirectory() as directory:
            open(os.path.join(directory, "BUILD_CARD.000001.ares"), "w").close()
            with open(os.path.join(directory, "recipe.json"), "w", encoding="utf-8") as handle:
                json.dump(identity(matchups="AGENT:AGENT_V2:1"), handle)
            reason = gen_corpus.foreign_output(directory, identity())
            self.assertIsNotNone(reason)
            self.assertIn("matchups", reason)

    def test_the_corpus_identity_does_not_depend_on_the_game_count(self):
        """A resume asks for the REMAINDER (L521), so --games must not be part of the identity or every resume would refuse."""
        self.assertNotIn("games", gen_corpus.corpus_identity(argparse.Namespace(
            bundle="C:/ares/bundles/champ", matchups="AGENT:AGENT:1", seed=0, max_rows_per_game_type=8,
            phase_profile="", phase_profile_rate=1.0, phase_profile_when="", phase_profile_condition="",
            opponent_bundle="", opponent_code=-1, explore="", prefer_cards="", prefer_phase="")))


if __name__ == "__main__":
    unittest.main()
