"""Which plan code wins inside a plan-rotation corpus - measured, not named.

The plan code is a private four-bit variable in the observation (prefer income cards, prefer non-green builds, press blue
actions, prefer the build phases) and, when the corpus is generated with `planNudges`, it also selects the exploration
profile. Both seats of a self-play game are the same model, so the only difference between them is the code they drew:
the corpus is therefore an experiment on plan strength by construction, and it needs no extra games.

    py -3 ml/plan_strength.py --pack C:/ares/pack/plan0 --out C:/ares/tmp/plan_strength.json

Reads the last four observation columns (the bits `train_policy_ce --anchor-code` uses), collapses them to (game, seat),
and reports per code: games, wins, Wilson interval, and the phase mix the code actually produced. A code is interesting
only when its interval excludes 50 % - anything else is the same player with a different label.

Caveat, stated rather than hidden: the interval treats seat-games as independent. Both seats of a game are one draw of
the deck and 1/16 of games give both seats the same code, so the true interval is a little wider than Wilson says. This
is a SCREEN (which code deserves a cell); the verdict comes from `ml/plan_accept.py`, where the code plays real games
against the champion.
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402

BITS = np.array([1, 2, 4, 8], dtype=np.int64)
BLOCK = 20_000


def last_bits(rows, start, stop):
    """The plan bits are the LAST four observation columns (`train_policy_ce --anchor-code` reads the same four)."""
    array = getattr(rows, "array", None)
    if array is not None and getattr(rows, "selection", None) is None and getattr(rows, "drop", None) is None:
        return np.asarray(array[start:stop, -4:], dtype=np.float32)
    return np.asarray(rows.take(np.arange(start, stop))[:, -4:], dtype=np.float32)


def wilson(wins, games, z=1.96):
    if games == 0:
        return [0.0, 1.0]
    p = wins / games
    denominator = 1 + z * z / games
    centre = (p + z * z / (2 * games)) / denominator
    spread = z * np.sqrt(p * (1 - p) / games + z * z / (4 * games * games)) / denominator
    return [float(centre - spread), float(centre + spread)]


def codes_and_seats(pack, manifest, decision, max_rows=0):
    """(game, seat) -> (code, outcome), read from the observation's last four columns.

    The code is constant per seat of a game, so the first row of every (game, seat) is enough; a block boundary may split
    a game, and the dictionary keeps the first sighting.
    """
    data = ares_data.open_packed_type(pack, decision, manifest)
    total = len(data["obs"])
    if max_rows:
        total = min(total, max_rows)
    seen = {}
    for start in range(0, total, BLOCK):
        stop = min(start + BLOCK, total)
        bits = (last_bits(data["obs"], start, stop) > 0.5).astype(np.int64)
        code = bits @ BITS
        games = np.asarray(data["game"][start:stop])
        seats = np.asarray(data["seat"][start:stop])
        outcomes = np.asarray(data["outcome"][start:stop])
        order = np.lexsort((np.arange(stop - start), seats, games))
        ordered_games, ordered_seats = games[order], seats[order]
        first = np.ones(len(order), dtype=bool)
        first[1:] = (ordered_games[1:] != ordered_games[:-1]) | (ordered_seats[1:] != ordered_seats[:-1])
        for row in order[first]:
            key = (int(games[row]), int(seats[row]))
            if key not in seen:
                seen[key] = (int(code[row]), float(outcomes[row]))
    return seen


def phase_mix(pack, manifest, decision="PICK_PHASE"):
    """The chosen candidate id per code: the profile a code actually produced (needs a pack made with --candidates)."""
    data = ares_data.open_packed_type(pack, decision, manifest)
    if "chosen" not in data or "ids" not in data:
        return {}
    total = len(data["obs"])
    mix = {}
    for start in range(0, total, BLOCK):
        stop = min(start + BLOCK, total)
        bits = (last_bits(data["obs"], start, stop) > 0.5).astype(np.int64)
        code = bits @ BITS
        chosen = np.asarray(data["chosen"][start:stop], dtype=np.int64)
        ids = np.asarray(data["ids"][np.arange(start, stop)])
        picked = ids[np.arange(stop - start), chosen]
        for value, phase in zip(code.tolist(), picked.tolist()):
            mix.setdefault(value, {})
            mix[value][int(phase)] = mix[value].get(int(phase), 0) + 1
    return {code: {str(k): round(v / sum(row.values()), 3) for k, v in sorted(row.items())}
            for code, row in mix.items()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--type", default="BUILD_CARD", help="rows used to read the code and the outcome")
    parser.add_argument("--max-rows", type=int, default=0, help="quick look: only this many rows")
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    manifest = ares_data.open_pack(args.pack)
    seats = codes_and_seats(args.pack, manifest, args.type, args.max_rows)
    per_code = {}
    for code, outcome in seats.values():
        entry = per_code.setdefault(code, {"games": 0, "wins": 0.0})
        entry["games"] += 1
        entry["wins"] += outcome
    table = {}
    for code, entry in sorted(per_code.items()):
        low, high = wilson(entry["wins"], entry["games"])
        table[str(code)] = {"games": entry["games"], "wins": int(round(entry["wins"])),
                            "rate": round(entry["wins"] / entry["games"], 4), "ci": [round(low, 4), round(high, 4)],
                            "excludes_half": bool(low > 0.5 or high < 0.5)}
    mix = phase_mix(args.pack, manifest)
    report = {"pack": args.pack, "rows": len(seats), "codes": table, "phase_mix": mix,
              "reading": "a code is evidence only when its interval excludes 50 %"}
    if args.out:
        json.dump(report, open(args.out, "w", encoding="utf-8"), indent=1)
    print(f"{'code':>4} {'games':>6} {'rate':>7}  interval            phases")
    for code, row in table.items():
        low, high = row["ci"]
        mark = "  <-" if row["excludes_half"] else ""
        print(f"{code:>4} {row['games']:>6} {row['rate'] * 100:6.1f}%  [{low * 100:4.1f}, {high * 100:4.1f}]{mark}  "
              f"{mix.get(int(code), {})}")


if __name__ == "__main__":
    main()
