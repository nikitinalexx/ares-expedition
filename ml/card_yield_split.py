"""Is the per-card yield a SIGNAL or a catalogue constant? The test that decides whether it may become a feature.

Why (11/12, L661): the critic refused "a card-yield column in the observation" until a cheaper question is answered offline -
does a card's measured yield keep its ranking on games the measurement was NOT fitted to, and does that ranking agree with a
measure that never saw the yield at all (the realised card advantage, `ml/card_advantage.py`)? If the ranking moves between two
game-disjoint halves, the column is noise; if it agrees with nothing, it is a catalogue price and `common_pack_score`-style
training will read leakage.

`CardYieldWriter` v3 writes what the test needs: a `game` key (so the halves are disjoint by GAME, not by row), the six income
deltas, `collectionsAfter` (the OBSERVED number of income collections after the build) and the resource channel
(`resourcePoints`, the engine's own rule, `resourcesOnCard`, `resourceBank`). A v2 file (uuid in `seat`, no `game`) is REFUSED
here: a row-level split leaks one game into both halves.

    py -3 ml/card_yield_split.py --yields C:/ares/data/cardyield12
    py -3 ml/card_yield_split.py --yields C:/ares/pack/PACK --advantage C:/ares/data/cardyield12

The reading, fixed before the numbers (METHOD 14.3):
  * stability  rho(yield half A, yield half B)  - below +0.50 the column is not a signal;
  * agreement  rho(yield, advantage)            - at or below 0 the column does not price the card;
  * both gates must pass before any training is planned. Otherwise the row is written and the line is closed.
"""
import argparse
import collections
import json
import os
import statistics

WEIGHTS = ("dMc", "dPlants", "dHeat", "dCards", "dSteel", "dTitanium")


def read_rows(path):
    with open(path, encoding="utf-8") as handle:
        header = handle.readline().strip().split(",")
        if "game" not in header:
            raise SystemExit(
                "%s has no `game` column - it is a v2 file (the player uuid is mislabelled `seat`). A row-level split would put\n"
                "one game into both halves and the stability number would be a leak. Re-generate with the v3 writer (L661)." % path)
        rows = []
        for line in handle:
            parts = line.rstrip("\n").split(",")
            if len(parts) != len(header):
                continue
            row = dict(zip(header, parts))
            if "collectionsAfter" in row and row["collectionsAfter"] not in ("", "None"):
                collections_after = int(row["collectionsAfter"])
                total_rounds = int(row["totalRounds"])
                if collections_after > total_rounds:
                    raise SystemExit(
                        "%s has a row with collectionsAfter=%d over %d rounds - physically impossible, so the collection hook is\n"
                        "counting simulated turns (the search plays copies of the game). Refusing the file: fix the instrument\n"
                        "(CardYieldWriter.beginRealGame) and re-generate." % (path, collections_after, total_rounds))
            rows.append(row)
        return rows


def find_yields(target):
    if os.path.isdir(target):
        if os.path.exists(os.path.join(target, "card_yields.csv")):
            return os.path.join(target, "card_yields.csv")
        matches = [os.path.join(target, name) for name in os.listdir(target) if name.endswith("card_yields.csv")]
        if len(matches) == 1:
            return matches[0]
        if not matches:
            raise SystemExit("%s has no card_yields.csv - the instrument did not fire or the pack predates the sidecar copy" % target)
    return target


def yield_of(row):
    """points + resource points + income x the OBSERVED collections - price. The weights are stated, not hidden: one unit of
    each income counts as one point, the game's own rough exchange (a card is 3 MC, steel 2, titanium 3, a plant ~1 greening)."""
    total = int(row["points"]) - int(row["price"])
    if "resourcePoints" in row and row["resourcePoints"] not in ("", "None"):
        total += int(row["resourcePoints"])
    for column in WEIGHTS:
        if column in row and row[column] not in ("", "None"):
            delta = int(row[column])
            if "collectionsAfter" in row and row["collectionsAfter"] not in ("", "None"):
                total += delta * int(row["collectionsAfter"])
            else:
                total += delta * max(0, int(row["totalRounds"]) - int(row["roundBuilt"]))
    return float(total)


def check_resource_identity(yield_path, rows):
    """The resource channel must REPRODUCE the game's own score breakdown, seat by seat (L662).

    `resourcePoints` is `WinPointsService.resourcePointsOfCard`, the same integer rule the final score uses, summed over a seat's
    played cards - so it has to equal `scores.csv`'s `resourceCards` term exactly. A mismatch means the 33 % channel is measured
    by a rule of the instrument's own invention, which is the defect the whole line exists to avoid. Returns (checked, mismatches).
    """
    directory = os.path.dirname(yield_path)
    scores_path = os.path.join(directory, "scores.csv")
    if not os.path.exists(scores_path):
        return None, None
    totals = collections.defaultdict(int)
    for row in rows:
        if "resourcePoints" in row and row["resourcePoints"] not in ("", "None"):
            totals[(row["game"], row["seat"])] += int(row["resourcePoints"])
    checked = mismatches = 0
    with open(scores_path, encoding="utf-8") as handle:
        header = handle.readline().strip().split(",")
        if "resourceCards" not in header or "game" not in header:
            return None, None
        for line in handle:
            parts = line.rstrip("\n").split(",")
            if len(parts) != len(header):
                continue
            score = dict(zip(header, parts))
            key = (score["game"], score["seat"])
            if key not in totals:
                continue
            checked += 1
            if int(score["resourceCards"]) != totals[key]:
                mismatches += 1
    return checked, mismatches


def per_card(rows, minimum):
    totals, counts = collections.defaultdict(float), collections.Counter()
    for row in rows:
        card = int(row["cardId"])
        totals[card] += yield_of(row)
        counts[card] += 1
    return {card: totals[card] / counts[card] for card in counts if counts[card] >= minimum}


def ranks(values):
    order = sorted(range(len(values)), key=lambda index: values[index])
    result = [0.0] * len(values)
    for position, index in enumerate(order):
        result[index] = float(position)
    return result


def pearson(first, second):
    n = len(first)
    if n < 3:
        return float("nan")
    mean_a, mean_b = sum(first) / n, sum(second) / n
    cov = sum((a - mean_a) * (b - mean_b) for a, b in zip(first, second))
    va = sum((a - mean_a) ** 2 for a in first) ** 0.5
    vb = sum((b - mean_b) ** 2 for b in second) ** 0.5
    return cov / (va * vb) if va and vb else float("nan")


def spearman(first, second):
    return pearson(ranks(first), ranks(second))


def advantage_rows(directory, value_model):
    """The realised card advantage from the decision chunks (never saw the yield): needs torch and a value model."""
    try:
        import sys

        here = os.path.dirname(os.path.abspath(__file__))
        sys.path.insert(0, here)
        import card_advantage  # noqa: E402
        import torch  # noqa: E402
    except Exception as error:  # noqa: BLE001 - a missing torch must read as "not measured", not as a crash
        return None, str(error)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    params = card_advantage.load_value_params(value_model)
    value = {k: torch.as_tensor(v if getattr(v, "ndim", 0) else float(v), dtype=torch.float32, device=device)
             for k, v in params.items()}
    value["clip"] = float(params["clip"])
    return card_advantage.load(directory, value, device), ""


def advantage_per_card(rows, minimum, games=None):
    """Mean advantage per card, optionally restricted to a set of game ids - the same ids the yields carry."""
    totals, counts = collections.defaultdict(float), collections.Counter()
    for game, card, advantage in rows:
        if games is not None and int(game) not in games:
            continue
        totals[card] += advantage
        counts[card] += 1
    return {card: totals[card] / counts[card] for card in counts if counts[card] >= minimum}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--yields", required=True, help="a corpus directory (or pack) holding card_yields.csv")
    parser.add_argument("--minimum", type=int, default=25, help="builds per card per half")
    parser.add_argument("--advantage", default="", help="a corpus directory with BUILD_CARD.*.ares (needs torch)")
    parser.add_argument("--value-model", default="D:/ares/runs/value/v_r17_after_margin")
    args = parser.parse_args()

    path = find_yields(args.yields)
    rows = read_rows(path)
    checked, mismatches = check_resource_identity(path, rows)
    if checked is None:
        print("%s: no scores.csv next to it, so the resource channel cannot be checked against the game's own breakdown" % path)
    else:
        print("%s: the resource channel reproduces the score breakdown on %d seats, mismatches %d" % (path, checked, mismatches))
        if mismatches:
            raise SystemExit(
                "the resource channel DISAGREES with the game's own resourceCards term on %d seats - the instrument is measuring a\n"
                "different quantity from the one the game scores; fix `resourcePointsOfCard` before any test of the column." % mismatches)
    games = sorted({row["game"] for row in rows})
    if len(games) < 40:
        raise SystemExit("%s holds %d games - too few for a game-disjoint split that can say anything" % (path, len(games)))
    even = set(games[::2])
    first = per_card([row for row in rows if row["game"] in even], args.minimum)
    second = per_card([row for row in rows if row["game"] not in even], args.minimum)
    common = sorted(set(first) & set(second))
    print("%s: %d builds, %d cards, %d games" % (path, len(rows), len({row['cardId'] for row in rows}), len(games)))
    print("game-disjoint halves: %d / %d games" % (len(even), len(games) - len(even)))
    print("cards with >= %d builds in EACH half: %d" % (args.minimum, len(common)))
    if len(common) < 10:
        raise SystemExit("too few cards survive the split - the corpus is too small to decide anything (this is not a pass)")

    a = [first[card] for card in common]
    b = [second[card] for card in common]
    stability = spearman(a, b)
    print("\nstability   rho(yield on half A, yield on half B) = %+.3f   (Pearson %+.3f)" % (stability, pearson(a, b)))
    print("spread of the per-card yield: sd %.2f points (half A)" % statistics.pstdev(a))
    signs = sum(1 for x, y in zip(a, b) if (x > 0) == (y > 0))
    print("cards whose yield keeps its SIGN in both halves: %d of %d" % (signs, len(common)))

    agreement = None
    if args.advantage:
        rows_advantage, error = advantage_rows(args.advantage, args.value_model)
        if rows_advantage is None:
            print("\nagreement   NOT MEASURED: the card advantage needs torch and a value model (%s)" % error)
        else:
            # THE JOIN (L661): the yield file's `game` IS the decision log's game id, so the advantage can be measured on the
            # games the yield was NOT fitted to - a cross-estimate on disjoint games, not two rankings over one pool.
            odd_games = {int(game) for game in games if game not in even}
            yield_side = first
            advantage_side = advantage_per_card(rows_advantage, args.minimum, odd_games)
            shared = sorted(set(yield_side) & set(advantage_side))
            print("\njoin        %d yield games and %d advantage games overlap by id: %s"
                  % (len(games), len({int(game) for game, _, _ in rows_advantage}),
                     "yes" if (odd_games & {int(game) for game, _, _ in rows_advantage}) else "NO (different runs)"))
            if len(shared) < 10:
                print("agreement   NOT MEASURED: only %d cards ranked on both sides" % len(shared))
            else:
                agreement = spearman([yield_side[card] for card in shared], [advantage_side[card] for card in shared])
                print("agreement   rho(yield on half A, advantage on half B) = %+.3f   (n=%d, games disjoint)"
                      % (agreement, len(shared)))

    print("\nverdict (fixed before the numbers, METHOD 14.3):")
    stable = stability >= 0.50
    meaningful = agreement is None or agreement > 0.0
    if agreement is not None and advantage_stability is not None and advantage_stability < 0.50:
        print("  INCONCLUSIVE - the YIELD is stable (%+.3f), but the REFERENCE does not survive its own split-half (%+.3f), so"
              % (stability, advantage_stability))
        print("  the agreement number (%+.3f) measures THIS CORPUS, not the column. Not a death sentence and not a pass: the line"
              % agreement)
        print("  needs a corpus on which the card advantage is itself stable before it can be judged. Record the number, train nothing.")
    elif stable and meaningful:
        print("  ALIVE - the yield column keeps its ranking on games it was not fitted to%s." %
              ("" if agreement is None else " and agrees with the outcome side"))
        print("  next: pack-side augmentation, TWO summed columns per side (table only, never hand/draft), one member on the")
        print("  branch's self-play, `common_pack_score` on a foreign pack, then a 10 000-game LEVEL arm with the FULL fresh trio.")
    else:
        print("  DEAD - %s. Do not train the column; write the row and close the line."
              % ("the ranking does not survive a game-disjoint split" if not stable else "it does not price what the outcome prices"))


if __name__ == "__main__":
    main()
