"""The end-game window pre-screen: the paired terminal gain of the judge's pick over the playout's pick,
on the window `max(oxygen_left, temperature_left, oceans_left) <= R`, game-clustered, with the tail.

    py -3 ml/endgame_window.py --dump C:/ares/tmp/phaseq_end.jsonl --window 0.5

The window is the observation's own distances (indices 0-2); the margins are the 4-world judge matrix. This is the
pre-screen of docs/PLAN_ENDGAME.md (signed): (2) the held-out headroom over the playout (the L585 split is the
cross-fit itself), (3) the paired gain, mean >= +1.0, CI low > 0, with winsorised-5 % >= +0.5 and drop-top-5 > 0.
"""
import argparse
import json

import numpy as np


def load(path, window):
    rows = []
    for line in open(path, encoding="utf-8", errors="replace"):
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue  # the run may still be writing its last row
        max_left = max(d["obs"][0], d["obs"][1], d["obs"][2])
        if max_left > window:
            continue
        margins = np.array([[np.nan if v is None else v for v in w] for w in d["margins"]], dtype=float)
        rows.append({"game": d["game"], "ids": d["ids"], "chosen": d["chosen"], "argmaxV": d.get("argmaxV", -1),
                     "round": d["round"], "margins": margins, "max_left": max_left})
    return rows


def worldrow(row, k):
    return row["margins"][k]


def gain(row, key):
    try:
        base = row["ids"].index(row[key])
    except (ValueError, KeyError):
        return None
    g = []
    for choose, score in (((0, 1), (2, 3)), ((2, 3), (0, 1))):
        a = np.nanmean(np.array([worldrow(row, k) for k in choose]), axis=0)
        if not np.isfinite(a).any():
            return None
        p = int(np.nanargmax(a))
        h = np.nanmean(np.array([worldrow(row, k) for k in score]), axis=0)
        if not np.isfinite(h[[p, base]]).all():
            return None
        g.append(float(h[p] - h[base]))
    return float(np.mean(g))


def bootstrap(vals, games, draws=5000, seed=7):
    rng = np.random.default_rng(seed)
    by = {}
    for c, x in zip(games, vals):
        by.setdefault(c, []).append(x)
    keys = list(by)
    means = []
    for _ in range(draws):
        pick = rng.choice(len(keys), len(keys), replace=True)
        means.append(float(np.mean([x for k in pick for x in by[keys[k]]])))
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def report(tag, vals, games):
    v = np.asarray(vals, dtype=float)
    if len(v) == 0:
        print(tag + ": empty")
        return
    low, high = bootstrap(v, games)
    wins = float(np.clip(v, *np.percentile(v, [5, 95])).mean())
    drop5 = float(v[np.argsort(v)[:-5]].mean()) if len(v) > 10 else float("nan")
    print("%-26s n=%4d games=%3d mean %+6.2f CI [%+6.2f,%+6.2f] pos %4.1f%% wins5 %+6.2f drop5 %+6.2f"
          % (tag, len(v), len(set(games)), v.mean(), low, high, 100 * (v > 0).mean(), wins, drop5))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dump", default="C:/ares/tmp/phaseq_end.jsonl")
    parser.add_argument("--window", type=float, default=0.5)
    args = parser.parse_args()
    rows = load(args.dump, args.window)
    print("window max(*_left) <= %.2f: %d decisions over %d games" % (args.window, len(rows),
                                                                     len({r["game"] for r in rows})))
    for key in ("chosen", "argmaxV"):
        vals = [g for g in (gain(r, key) for r in rows) if g is not None]
        games = [r["game"] for r in rows if gain(r, key) is not None]
        report("over " + key, vals, games)
    rounds = [r["round"] for r in rows]
    if rounds:
        print("round: min %d median %.0f max %d" % (min(rounds), np.median(rounds), max(rounds)))


if __name__ == "__main__":
    main()
