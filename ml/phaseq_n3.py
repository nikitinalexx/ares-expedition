"""N3 pre-screen analysis: is the 64-world phase LABEL usable?

Two readouts on the same dump:
1. The 32/32 ordering Spearman and argmax agreement (the label's reliability; necessary).
2. The capacity-matched learner (108 parameters: the 6 candidate features x the 17 pre-registered summaries, ridge,
   70/30 game-disjoint) trained on the 64-world labels, read as the BANDED paired terminal gain over the playout's pick
   (the licence: CI low > 0, mean >= +0.5/treated, winsorised-5 % >= +0.25, positive >= 45 %, drop-top-5 > 0).

    py -3 ml/phaseq_n3.py --dump C:/ares/tmp/phaseq_n3.jsonl
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from phaseq_p0 import SUMMARIES, design, mean_margin, summaries  # noqa: E402


def load(path):
    rows = []
    for line in open(path, encoding="utf-8", errors="replace"):
        line = line.strip()
        if not line:
            continue
        d = json.loads(line)
        margins = np.array([[np.nan if v is None else v for v in w] for w in d["margins"]], dtype=float)
        rows.append({
            "game": d["game"], "ids": d["ids"], "chosen": d["chosen"], "top2Gap": d["top2Gap"],
            "margins": margins,
            "candidates": np.array(d["candidates"], dtype=float),
            "obs": np.array(d["obs"], dtype=float),
        })
    return rows


def spearman(a, b):
    ok = np.isfinite(a) & np.isfinite(b)
    if ok.sum() < 3:
        return None
    x, y = a[ok], b[ok]

    def rank(v):
        _, inv, cnt = np.unique(v, return_inverse=True, return_counts=True)
        order = np.argsort(v)
        r = np.empty(len(v))
        r[order] = np.arange(len(v), dtype=float)
        sums = np.zeros(len(cnt))
        np.add.at(sums, inv, r)
        return (sums / cnt)[inv]

    rx, ry = rank(x), rank(y)
    if rx.std() == 0 or ry.std() == 0:
        return None
    return float(np.corrcoef(rx, ry)[0, 1])


def bootstrap(gains, clusters, draws=3000, seed=7):
    rng = np.random.default_rng(seed)
    by = {}
    for cluster, gain in zip(clusters, gains):
        by.setdefault(cluster, []).append(gain)
    keys = list(by)
    means = []
    for _ in range(draws):
        pick = rng.choice(len(keys), len(keys), replace=True)
        means.append(float(np.mean([g for k in pick for g in by[keys[k]]])))
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def report(tag, gains, clusters):
    gains = np.asarray(gains, dtype=float)
    gains = gains[np.isfinite(gains)]
    if len(gains) == 0:
        print(tag + ": no usable rows")
        return None
    low, high = bootstrap(gains, clusters[:len(gains)])
    wins = float(np.clip(gains, *np.percentile(gains, [5, 95])).mean())
    drop5 = float(gains[np.argsort(gains)[:-5]].mean()) if len(gains) > 10 else float("nan")
    print("%-22s n=%3d mean %+6.2f CI [%+6.2f,%+6.2f] pos %4.1f%% wins5 %+5.2f drop5 %+5.2f"
          % (tag, len(gains), gains.mean(), low, high, 100 * (gains > 0).mean(), wins, drop5))
    return {"n": len(gains), "mean": float(gains.mean()), "low": low, "high": high,
            "positive": 100 * float((gains > 0).mean()), "wins5": wins, "drop5": drop5}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dump", default="C:/ares/tmp/phaseq_n3.jsonl")
    parser.add_argument("--names", default="D:/ares/tmp/names_2026-12a.json")
    parser.add_argument("--val-fraction", type=float, default=0.30)
    parser.add_argument("--ridge", type=float, default=10.0)
    parser.add_argument("--treated", type=int, default=50)
    parser.add_argument("--seed", type=int, default=13)
    args = parser.parse_args()

    rows = load(args.dump)
    names = json.load(open(args.names, encoding="utf-8"))
    rows = summaries(rows, names)
    W = len(rows[0]["margins"])
    half = W // 2
    print("rows", len(rows), "games", len({r['game'] for r in rows}), "worlds", W, "summaries", len(SUMMARIES))

    # 1. the label's reliability (necessary)
    sp, agree, n = [], 0, 0
    for row in rows:
        a = np.nanmean(row["margins"][:half], axis=0)
        b = np.nanmean(row["margins"][half:], axis=0)
        s = spearman(a, b)
        if s is not None:
            sp.append(s)
            n += 1
        if np.isfinite(a).any() and np.isfinite(b).any():
            agree += int(np.nanargmax(a) == np.nanargmax(b))
    sp = np.array(sp)
    low, high = bootstrap(sp, [row["game"] for row in rows][:len(sp)])
    print("32/32 ordering: Spearman %+0.3f CI [%+0.3f,%+0.3f] n=%d | argmax agree %.1f%%"
          % (sp.mean(), low, high, len(sp), 100.0 * agree / max(n, 1)))

    # 2. the value licence: the 108-parameter learner on the 64-world labels, 70/30 game-disjoint
    games = sorted({row["game"] for row in rows})
    rng = np.random.default_rng(args.seed)
    rng.shuffle(games)
    cut = int(round(len(games) * (1.0 - args.val_fraction)))
    train_games = set(games[:cut])
    train = [r for r in rows if r["game"] in train_games]
    val = [r for r in rows if r["game"] not in train_games]
    width = 6 + 6 * len(SUMMARIES)
    xtx = np.zeros((width, width))
    xty = np.zeros(width)
    used = 0
    for row in train:
        try:
            base = row["ids"].index(row["chosen"])
        except ValueError:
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
    print("learner: %d train decisions, %d parameters" % (used, width))

    gaps = sorted(float(r["top2Gap"]) for r in train if np.isfinite(r["top2Gap"]))
    treated = min(args.treated, len(gaps))
    T = gaps[treated - 1] if gaps else float("inf")
    print("band T = %.0f (>= %d treated on TRAIN); val treated %d"
          % (T, args.treated, sum(1 for r in val if np.isfinite(r["top2Gap"]) and r["top2Gap"] < T)))

    def learner(subset, tag):
        gains, clusters = [], []
        for row in subset:
            try:
                base = row["ids"].index(row["chosen"])
            except ValueError:
                continue
            cols = [c for c in range(len(row["ids"])) if np.isfinite(mean_margin(row, c))]
            if len(cols) < 2:
                continue
            q = [float(design(row, c) @ weights) for c in cols]
            pick = cols[int(np.argmax(q))]
            gain = mean_margin(row, pick) - mean_margin(row, base)
            if np.isfinite(gain):
                gains.append(gain)
                clusters.append(row["game"])
        return report(tag, gains, clusters)

    learner(val, "learner (all)")
    learner([r for r in val if np.isfinite(r["top2Gap"]) and r["top2Gap"] < T], "learner (band)")


if __name__ == "__main__":
    main()
