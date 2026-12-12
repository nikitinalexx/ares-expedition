"""The yield-split test must REFUSE a v2 file and must see a planted signal (11/12, L661).

Why: the critic's condition was "cross-fit by game, not by row". A test that only checks the happy path would not notice a
reader that accepts a file without a `game` column - and that file would produce a leak-free-looking number that is a leak.
"""
import os
import random
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "ml"))

import card_yield_split as split  # noqa: E402

V3 = ("game,seat,player,difficulty,cardId,roundBuilt,totalRounds,collectionsAfter,points,resourcePoints,resourcesOnCard,"
      "resourceBank,price,dMc,dPlants,dHeat,dCards,dSteel,dTitanium\n")
V2 = ("seat,difficulty,cardId,roundBuilt,totalRounds,points,price,dMc,dPlants,dHeat,dCards,dSteel,dTitanium\n")


def v3_row(game, card, points, resource_points=0):
    return "%s,0,%s0,AGENT,%d,3,%d,8,%d,%d,0,0,%d,0,0,0,0,0,0\n" % (
        game, game[-3:], card, 24, points, resource_points, 10)


def v2_row(card):
    return "uuid0,AGENT,%d,3,24,1,10,0,0,0,0,0,0\n" % card


class CardYieldSplitTest(unittest.TestCase):

    def file(self, header, rows):
        directory = tempfile.mkdtemp()
        path = os.path.join(directory, "card_yields.csv")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(header)
            handle.writelines(rows)
        return directory

    def test_v2_file_is_refused(self):
        directory = self.file(V2, [v2_row(100) for _ in range(60)])
        with self.assertRaises(SystemExit) as caught:
            split.read_rows(os.path.join(directory, "card_yields.csv"))
        self.assertIn("no `game` column", str(caught.exception))

    def test_a_planted_per_card_signal_is_stable_across_game_halves(self):
        random.seed(4)
        rows = []
        for game in range(120):
            for card, base in ((101, 5), (102, 0), (103, -6), (104, 2), (105, -2), (106, 8), (107, -9), (108, 1),
                               (109, 4), (110, -4), (111, 6), (112, -1)):
                if random.random() < 0.7:
                    rows.append(v3_row("game%04d" % game, card, base + int(random.gauss(0, 1))))
        directory = self.file(V3, rows)
        path = split.find_yields(directory)
        loaded = split.read_rows(path)
        games = sorted({row["game"] for row in loaded})
        even = set(games[::2])
        first = split.per_card([row for row in loaded if row["game"] in even], 10)
        second = split.per_card([row for row in loaded if row["game"] not in even], 10)
        common = sorted(set(first) & set(second))
        self.assertGreaterEqual(len(common), 10)
        rho = split.spearman([first[card] for card in common], [second[card] for card in common])
        self.assertGreater(rho, 0.5, rho)

    def test_collections_beat_rounds(self):
        # one build, 2 collections left of 21 rounds: the v3 label must use 2, not 21
        row = {"points": "0", "price": "10", "resourcePoints": "0", "collectionsAfter": "2", "totalRounds": "24",
               "roundBuilt": "3", "dMc": "1", "dPlants": "0", "dHeat": "0", "dCards": "0", "dSteel": "0", "dTitanium": "0"}
        self.assertEqual(split.yield_of(row), -8.0)

    def test_impossible_collections_are_refused(self):
        # 90 collections in a 22-turn game is the signature of simulated turns being counted (L661)
        rows = [v3_row("game%04d" % game, 101, 1) for game in range(50)]
        rows[7] = "game0007,0,0007,AGENT,101,3,22,90,1,0,0,0,10,0,0,0,0,0,0\n"
        directory = self.file(V3, rows)
        with self.assertRaises(SystemExit) as caught:
            split.read_rows(os.path.join(directory, "card_yields.csv"))
        self.assertIn("physically impossible", str(caught.exception))

    def test_the_resource_channel_must_match_the_games_own_breakdown(self):
        rows = [v3_row("game%04d" % game, 101, 1, resource_points=3) for game in range(4)]
        directory = self.file(V3, rows)
        path = os.path.join(directory, "card_yields.csv")
        with open(os.path.join(directory, "scores.csv"), "w", encoding="utf-8") as handle:
            handle.write("game,seat,player,difficulty,terraformingRating,forests,cards,resourceCards,milestones,awards,extra\n")
            handle.write("game0000,0,a,AGENT,10,2,5,3,0,0,0\n")
            handle.write("game0001,0,a,AGENT,10,2,5,2,0,0,0\n")  # 3 recorded vs 2 scored: a mismatch
        checked, mismatches = split.check_resource_identity(path, split.read_rows(path))
        self.assertEqual(checked, 2)
        self.assertEqual(mismatches, 1)


if __name__ == "__main__":
    unittest.main()
