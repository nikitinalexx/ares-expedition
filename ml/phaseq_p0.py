"""P0 of the phase-Q plan (v2, signed 13/12): the ceiling and the learner, on the judged dump.

P0-A (ceiling): the within-game cross-fitted gain over the PLAYOUT's pick, game-clustered - the oracle that sees this
deal's interaction, so it is a ceiling, not a licence.
P0-B (licence): a capacity-matched learner (linear in the candidate features and their interactions with a small
pre-registered state summary set, ~108 parameters) trained on 70 % of the GAMES and evaluated on the other 30 %,
inside the pre-registered band (the smallest T whose treated set is >= N = 100 decisions, computed on the TRAIN split).

    py -3 ml/phaseq_p0.py --dump C:/ares/tmp/phaseq_p0.jsonl
    py -3 ml/phaseq_p0.py --dump ... --names D:/ares/tmp/names_2026-12a.json
"""
import argparse
import json
import os

import numpy as np

# Pre-registered before the dump was analysed (the critic's condition): 17 named state summaries.
SUMMARIES = [
    "extra:round/40",
    "planet:open_at_phase_start_oceans",
    "planet:open_at_phase_start_temperature",
    "planet:open_at_phase_start_oxygen",
    "mc", "plants", "heat", "blue_cards_count", "op_blue_cards_count",
    "hand:cards/10", "hand:sum_price/50", "hand:sum_effective_price/50",
    "score:my_winning_points", "score:opponent_winning_points",
    "mc_income", "plants_income", "heat_income",
]
TREATED_N = 100  # pre-registered: the band must treat >= 100 decisions of the ~500-decision dump


def load(dump):
    rows = []
    for line in open(dump, encoding="utf-8", errors="replace"):
        line = line.strip()
        if not line:
            continue
        d = json.loads(line)
        margins = np.array([[np.nan if v is None else v for v in w] for w in d["margins"]], dtype=float)
        values = np.array([np.nan if v is None else v for v in d["values"]], dtype=float)
        rows.append({
            "game": d["game"], "seat": d["seat"], "round": d["round"], "picker": d["picker"],
            "phasePlayout": d["phasePlayout"], "ids": d["ids"], "chosen": d["chosen"],
            "policy": d["policy"], "argmaxV": d["argmaxV"], "top2Gap": d["top2Gap"],
            "margins": margins, "values": values,
            "candidates": np.array(d["candidates"], dtype=float),
            "obs": np.array(d["obs"], dtype=float),
        })
    return rows


def summaries(rows, names):
    idx = [names.index(name) for name in SUMMARIES]
    for row in rows:
        row["summary"] = row["obs"][idx]
    return rows


def mean_margin(row, c):
    column = row["margins"][:, c]
    return float(np.nanmean(column)) if np.isfinite(column).any() else np.nan


def baseline_index(row):
    try:
        return row["ids"].index(row["chosen"])
    except ValueError:
        return -1


def design(row, c):
    cand = row["candidates"][c]
    return np.concatenate([cand, np.outer(cand, row["summary"]).ravel()])


def crossfit_gain(row, folds=(((0, 1), (2, 3)), ((2, 3), (0, 1)))):
    base = baseline_index(row)
    if base < 0:
        return None
    gains = []
    for choose, score in folds:
        mean_choose = np.nanmean(row["margins"][list(choose)], axis=0)
        if not np.isfinite(mean_choose).any():
            return None
        pick = int(np.nanargmax(mean_choose))
        held = np.nanmean(row["margins"][list(score)], axis=0)
        if not np.isfinite(held[[pick, base]]).all():
            return None
        gains.append(float(held[pick] - held[base]))
    return float(np.mean(gains))


def reliability(rows):
    same = 0
    total = 0
    for row in rows:
        a = np.nanmean(row["margins"][[0, 1]], axis=0)
        b = np.nanmean(row["margins"][[2, 3]], axis=0)
        if not (np.isfinite(a).any() and np.isfinite(b).any()):
            continue
        total += 1
        same += int(np.nanargmax(a) == np.nanargmax(b))
    return same / total if total else float("nan"), total


def clustered_bootstrap(rows, gains, clusters, draws=4000, seed=7):
    rng = np.random.default_rng(seed)
    by_cluster = {}
    for cluster, gain in zip(clusters, gains):
        by_cluster.setdefault(cluster, []).append(gain)
    keys = list(by_cluster)
    means = []
    for _ in range(draws):
        pick = rng.choice(len(keys), len(keys), replace=True)
        sample = [g for k in pick for g in by_cluster[keys[k]]]
        means.append(float(np.mean(sample)))
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def report(name, gains, clusters, total=None):
    gains = np.asarray(gains, dtype=float)
    gains = gains[np.isfinite(gains)]
    if len(gains) == 0:
        print("%-28s no usable decisions" % name)
        return None
    low, high = clustered_bootstrap(gains, gains, clusters[:len(gains)])
    ordered = np.sort(gains)[::-1]
    positive = 100.0 * float((gains > 0).mean())
    wins = float(np.clip(gains, *np.percentile(gains, [5, 95])).mean())
    drop5 = float(gains[np.argsort(gains)[:-5]].mean()) if len(gains) > 10 else float("nan")
    print("%-28s n=%3d mean %+6.2f  CI [%+5.2f, %+5.2f]  pos %4.1f%%  wins5 %+5.2f  drop5 %+5.2f"
          % (name, len(gains), gains.mean(), low, high, positive, wins, drop5))
    return {"n": len(gains), "mean": float(gains.mean()), "low": low, "high": high,
            "positive": positive, "winsorised5": wins, "drop5": drop5}


def band_threshold(rows, treated_n):
    gaps = sorted(float(r["top2Gap"]) for r in rows if np.isfinite(r["top2Gap"]))
    if not gaps:
        return float("inf")
    treated_n = min(treated_n, len(gaps))
    return gaps[treated_n - 1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dump", default="C:/ares/tmp/phaseq_p0.jsonl")
    parser.add_argument("--names", default="D:/ares/tmp/names_2026-12a.json")
    parser.add_argument("--val-fraction", type=float, default=0.30)
    parser.add_argument("--ridge", type=float, default=10.0)
    parser.add_argument("--seed", type=int, default=13)
    args = parser.parse_args()

    rows = load(args.dump)
    names = json.load(open(args.names, encoding="utf-8"))
    rows = summaries(rows, names)
    pickers = {row["picker"] for row in rows}
    print("rows", len(rows), "games", len({row["game"] for row in rows}), "pickers", pickers,
          "phasePlayout", {row["phasePlayout"] for row in rows})
    if pickers != {"PLAYOUT"}:
        raise SystemExit("the dump does not carry the playout's pick (picker != PLAYOUT): the licence baseline is wrong")

    # split by GAME, so the learner never sees a validation game's labels
    games = sorted({row["game"] for row in rows})
    rng = np.random.default_rng(args.seed)
    rng.shuffle(games)
    cut = int(round(len(games) * (1.0 - args.val_fraction)))
    train_games = set(games[:cut])
    train = [row for row in rows if row["game"] in train_games]
    val = [row for row in rows if row["game"] not in train_games]
    print("train games", len(train_games), "rows", len(train), "| val games", len(games) - cut, "rows", len(val))

    # P0-A: the ceiling over the playout's pick, all decisions and inside the pre-registered band
    def ceiling(subset, label):
        gains, clusters = [], []
        for row in subset:
            gain = crossfit_gain(row)
            if gain is None:
                continue
            gains.append(gain)
            clusters.append(row["game"])
        return report(label, gains, clusters)

    T = band_threshold(train, TREATED_N)
    print("pre-registered band T = %.3f (smallest with >= %d treated in TRAIN); val treated %d"
          % (T, TREATED_N, sum(1 for r in val if np.isfinite(r["top2Gap"]) and r["top2Gap"] < T)))
    ceiling(val, "P0-A ceiling (all)")
    ceiling([r for r in val if np.isfinite(r["top2Gap"]) and r["top2Gap"] < T], "P0-A ceiling (band)")
    rel, nrel = reliability(val)
    print("split-half reliability (val): %.1f %% of %d (chance 20 %%)" % (100.0 * rel, nrel))

    # P0-B: the capacity-matched learner - ridge on [candidate, candidate x summary], menu-centred target
    width = 6 + 6 * len(SUMMARIES)
    xtx = np.zeros((width, width))
    xty = np.zeros(width)
    used = 0
    for row in train:
        base = baseline_index(row)
        if base < 0:
            continue
        cols = [c for c in range(len(row["ids"])) if np.isfinite(mean_margin(row, c))]
        if len(cols) < 2:
            continue
        ys = np.array([mean_margin(row, c) for c in cols])
        xs = np.array([design(row, c) for c in cols])
        ys = ys - ys.mean()
        xs = xs - xs.mean(axis=0)
        xtx += xs.T @ xs
        xty += xs.T @ ys
        used += 1
    weights = np.linalg.solve(xtx + args.ridge * np.eye(width), xty)
    print("P0-B learner: %d train decisions, %d parameters" % (used, width))

    def learner_gain(subset, label):
        gains, clusters, agree, agree_n = [], [], 0, 0
        for row in subset:
            base = baseline_index(row)
            if base < 0:
                continue
            cols = [c for c in range(len(row["ids"])) if np.isfinite(mean_margin(row, c))]
            if len(cols) < 2:
                continue
            q = [float(design(row, c) @ weights) for c in cols]
            pick = cols[int(np.argmax(q))]
            fold_b = np.nanmean(row["margins"][[2, 3]], axis=0)
            if np.isfinite(fold_b[cols]).all():
                agree += int(pick == cols[int(np.nanargmax(fold_b[cols]))])
                agree_n += 1
            gain = mean_margin(row, pick) - mean_margin(row, base)
            if np.isfinite(gain):
                gains.append(gain)
                clusters.append(row["game"])
        result = report(label, gains, clusters)
        if result is not None and agree_n:
            print("%-28s agreement with fold-B pick %.1f %% of %d (bar %.1f %%)"
                  % ("", 100.0 * agree / agree_n, agree_n, 100.0 * max(rel - 0.10, 0.45)))
        return result

    learner_gain(val, "P0-B learner (all)")
    learner_gain([r for r in val if np.isfinite(r["top2Gap"]) and r["top2Gap"] < T], "P0-B learner (band)")


if __name__ == "__main__":
    main()
