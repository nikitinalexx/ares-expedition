"""The ZERO seed's census: is the corpus the owner's zero, and what world does it describe?

The six numbers of the plan's Z0 (`docs/PLAN_ZERO.md`) and Review 32's S1, measured from the corpus itself rather than
from the generator's promises:

    1. rows per decision type and rows/game (a seed that logs nothing cannot train - the legacy RANDOM seat logged 0);
    2. the seats' own phase-3 pick share (must be 0.0 % under `-Dares.agent.phase3MinActive=99`);
    3. the share of rounds that carry a phase-3 menu (the dummy hand cycles 1..5, so ~20 % - the phase 3 the seats never
       call is played by the dummy);
    4. the paid standard projects below and above the MC floor (`-Dares.random.spMinMc`), split by whether the menu had a
       stop: the ENDGAME menu lists the paid projects alone (the engine forbids confirming while one is affordable), so a
       paid project below the floor there is the engine, not a broken rule;
    5. the BUILD_CARD stop share and the candidate count (the zero's poverty: a menu with one candidate is an
       unaffordable build, not a policy);
    6. the world: mean final score and median rounds.

    py -3 ml/seed_report.py --data C:/ares/spl/seed_zero --names D:/ares/tmp/names_2026-12a.json --games 20000

Why the tool exists (13/12): the first seed's six numbers were never measured, and three defects hid behind the plan's
sentences - a launched `five_it1` under search (mean 108.2 against the random world's 74.7), a 1256-column corpus against
the champion's 1282, and a floor compared against a normalised `mc` (so the paid projects were banned at every MC).
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ares_data  # noqa: E402

STANDARD_STOP = 0                                # StandardActionDecisions.STOP
BUILD_STOP = 65535                               # BuildCardDecisions.STOP = CardFeatures.STOP_ID
PAID_STANDARD_PROJECTS = (6, 7, 8, 9, 10)        # SP_OCEAN..SP_INFRASTRUCTURE_HEAT
SCORE_KEYS = ("terraformingRating", "forests", "cards", "resourceCards", "milestones", "awards", "extra")


def chunk_paths(directory, kind):
    paths = ares_data.chunk_paths(directory, kind)
    if not paths:
        raise SystemExit("%s has no %s chunk" % (directory, kind))
    return paths


def blocks(directory, kind, size=50000):
    """Stream one decision type in blocks of memmaps - a row carries 65 candidates x 269 features, so a full type does not
    fit in memory (320 000 BUILD_CARD rows are 11 GiB of candidates alone)."""
    for path in chunk_paths(directory, kind):
        _, view = ares_data.open_memmap(str(path))
        for start in range(0, len(view), size):
            yield view[start:start + size]


def count_rows(directory, kind):
    return sum(len(ares_data.open_memmap(str(path))[1]) for path in ares_data.chunk_paths(directory, kind))


def chosen_ids(rows, table=None):
    """The candidate ID each row chose. IDs are not INDEXES: the standard-action menu `[6,7,8,0]` stops at index 3, and
    returning the stop's ID (0) as an index picked SP_OCEAN (L728)."""
    table = rows["ids"] if table is None else table
    chosen = rows["chosen"].astype(np.int64)
    return table[np.arange(len(chosen)), chosen].astype(np.int64)


def menu_has(rows, wanted):
    """Per row: does the menu contain this candidate id? (the endgame menu has no stop)."""
    table, count = rows["ids"], rows["count"].astype(np.int64)
    return np.array([bool((table[i, :count[i]] == wanted).any()) for i in range(len(count))], dtype=bool)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True)
    parser.add_argument("--names", default="D:/ares/tmp/names_2026-12a.json")
    parser.add_argument("--games", type=int, default=0, help="games played (0 = twice the score rows)")
    parser.add_argument("--scores", default="")
    args = parser.parse_args()
    names = json.load(open(args.names, encoding="utf-8"))
    index = {name: i for i, name in enumerate(names)}
    for required in ("mc", "extra:my_previous_phase_3", "ctx:current_phase_3"):
        if required not in index:
            raise SystemExit("%s has no '%s' column: it is not the %d-column layout this tool speaks"
                             % (args.names, required, len(names)))

    kinds = ares_data.discover_decisions(args.data)
    counts = {kind: count_rows(args.data, kind) for kind in kinds}
    scores_path = args.scores or os.path.join(args.data, "scores.csv")
    games = args.games
    if not games and os.path.exists(scores_path):
        try:
            import csv
            with open(scores_path, encoding="utf-8") as handle:
                games = sum(1 for _ in csv.DictReader(handle)) // 2
        except OSError:
            games = 0
    print("layout %d columns; rows per type: %s" % (len(names), json.dumps(counts, sort_keys=True)))
    if games:
        print("games %d, rows/game %.1f" % (games, sum(counts.values()) / games))

    if "PICK_PHASE" in kinds:
        pick_columns = ([index["extra:my_previous_phase_%d" % p] for p in range(1, 6)]
                        + [index["extra:opponent_previous_phase_%d" % p] for p in range(1, 6)])
        mine = np.zeros(5)
        theirs = np.zeros(5)
        used = 0
        rounds = []
        pick_rounds = set()
        for block in blocks(args.data, "PICK_PHASE"):
            obs = block["obs"][:, pick_columns].astype(np.float32)
            round_column = block["round"].astype(np.int64)
            late = round_column >= 2
            if late.any():
                mine += obs[late, :5].sum(axis=0)
                theirs += obs[late, 5:].sum(axis=0)
                used += int(late.sum())
            rounds.append(round_column)
            pick_rounds.update(zip(block["game"].tolist(), round_column.tolist()))
        rounds = np.concatenate(rounds)
        mine = mine / max(1, used)
        theirs = theirs / max(1, used)
        print("seats' own pick mix      :", [round(float(x), 3) for x in mine], "(phase 3 must be 0.000)")
        print("opponent's own pick mix  :", [round(float(x), 3) for x in theirs])
        print("median round of the KEPT rows:", float(np.median(rounds)),
              "(the cap samples 16 rows/game, so this is the middle of the game, NOT its length)")
        if "STANDARD_ACTION" in kinds:
            phase3_rounds = set()
            for block in blocks(args.data, "STANDARD_ACTION"):
                phase3_rounds.update(zip(block["game"].tolist(), block["round"].astype(np.int64).tolist()))
            shared = pick_rounds & phase3_rounds
            print("rounds with a phase-3 menu: %d of %d seen (%.1f%%)" %
                  (len(shared), len(pick_rounds), 100.0 * len(shared) / max(1, len(pick_rounds))))

    if "STANDARD_ACTION" in kinds:
        # Pass 1: the MC floor, the stop and the menu shape. Pass 2 would cost a second read of 320 000 rows; the bands are
        # computed in the same pass, so the memory is one block of columns, never the type.
        total = 0
        stop_share = []
        with_stop = 0
        paid_counts = {label: np.zeros(4, dtype=np.int64) for label in ("phase-3", "endgame")}
        menu_counts = {label: np.zeros(4, dtype=np.int64) for label in ("phase-3", "endgame")}
        action_counts = {label: np.zeros(4, dtype=np.int64) for label in ("phase-3", "endgame")}
        for block in blocks(args.data, "STANDARD_ACTION"):
            count = block["count"].astype(np.int64)
            ids = block["ids"]
            chosen_id = chosen_ids(block)
            raw_mc = block["obs"][:, index["mc"]].astype(np.float32) * 393.0
            has_stop = menu_has(block, STANDARD_STOP)
            paid = np.isin(chosen_id, list(PAID_STANDARD_PROJECTS))
            stop_share.append(float((chosen_id == STANDARD_STOP).mean()) * len(count))
            total += len(count)
            with_stop += int(has_stop.sum())
            for label, mask in (("phase-3", has_stop), ("endgame", ~has_stop)):
                for band_id, (low, high) in enumerate(((0, 25), (25, 50), (50, 60), (60, 10 ** 6))):
                    band = mask & (raw_mc >= low) & (raw_mc < high)
                    menu_counts[label][band_id] += int(band.sum())
                    paid_counts[label][band_id] += int(paid[band].sum())
                    action_counts[label][band_id] += int((chosen_id[band] != STANDARD_STOP).sum())
        print("STANDARD_ACTION rows %d: stop %.3f, phase-3 menus %d (%.1f%%), endgame menus %d" %
              (total, sum(stop_share) / max(1, total), with_stop, 100.0 * with_stop / max(1, total),
               total - with_stop))
        for label in ("phase-3", "endgame"):
            if menu_counts[label].sum():
                print(" %s menus:" % label)
                for band_id, (low, high) in enumerate(((0, 25), (25, 50), (50, 60), (60, 10 ** 6))):
                    n = menu_counts[label][band_id]
                    if n:
                        print("   MC [%3d,%4d): n=%6d paid SP %6d (%5.2f%%), any action %5.2f%%" %
                              (low, high, n, paid_counts[label][band_id],
                               100.0 * paid_counts[label][band_id] / n, 100.0 * action_counts[label][band_id] / n))

    if "BUILD_CARD" in kinds:
        built = set()
        stops = 0
        total = 0
        candidates = 0
        for block in blocks(args.data, "BUILD_CARD"):
            count = block["count"].astype(np.int64)
            chosen_id = chosen_ids(block)
            stops += int((chosen_id == BUILD_STOP).sum())
            total += len(count)
            candidates += float(np.median(count)) * len(count)
            built.update(chosen_id[chosen_id != BUILD_STOP].tolist())
        print("BUILD_CARD rows %d: stop %.3f, median candidates %.0f, distinct cards %d" %
              (total, stops / max(1, total), candidates / max(1, total), len(built)))

    if os.path.exists(scores_path):
        import csv
        import statistics
        with open(scores_path, encoding="utf-8") as handle:
            score_rows = list(csv.DictReader(handle))
        totals = [sum(float(row[key]) for key in SCORE_KEYS) for row in score_rows]
        if totals:
            print("the world: mean final score %.1f over %d seat-rows" % (statistics.mean(totals), len(totals)))
            channel = {key: statistics.mean(float(row[key]) for row in score_rows) for key in SCORE_KEYS}
            print("the channels (points per seat): " + ", ".join("%s %.1f" % (k, v) for k, v in channel.items()))

    # THE GAME'S LENGTH, not the sampling's: the runner's summary carries it (`rounds` = mean/min/max over games), and the
    # median round of the capped rows is not the same number (13/12: 17 against a real 33.6 - Review 33, finding 2).
    summary_path = os.path.join(args.data, "summary.json")
    if os.path.exists(summary_path):
        try:
            summary = json.load(open(summary_path, encoding="utf-8-sig"))
        except (ValueError, OSError):
            summary = {}
        rounds = summary.get("rounds") if isinstance(summary, dict) else None
        if rounds:
            print("the game length: mean %.2f rounds (min %d, max %d, %d games)" %
                  (rounds.get("mean", 0.0), rounds.get("min", 0), rounds.get("max", 0), rounds.get("games", 0)))


if __name__ == "__main__":
    main()
