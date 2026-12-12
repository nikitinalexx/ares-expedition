"""N1 pre-screen: the paired terminal gain of the 2-round playout's pick over the live playout's pick.

The 2-round pick is a FIXED picker (no world selection), so the 4-world terminal mean is a fair outcome, not a
winner's curse; the comparison is paired (both picks are candidates of the same decision). Game-clustered bootstrap.

    py -3 ml/phaseq_n1.py --dump C:/ares/tmp/phaseq_n1.jsonl

Licence (critic, signed): mean >= +4.0 margin points per decision, clustered CI low > 0, n >= 150. Kill on <= 0 or a
CI through 0.
"""
import argparse
import json

import numpy as np


def load(path):
    rows = []
    for line in open(path, encoding="utf-8", errors="replace"):
        line = line.strip()
        if not line:
            continue
        d = json.loads(line)
        if d.get("pick2", -1) < 0 or "scores2" not in d:
            continue
        margins = np.array([[np.nan if v is None else v for v in w] for w in d["margins"]], dtype=float)
        rows.append({
            "game": d["game"],
            "ids": d["ids"],
            "chosen": d["chosen"],
            "pick2": d["pick2"],
            "margins": margins,
        })
    return rows


def mean_margin(row, c):
    column = row["margins"][:, c]
    return float(np.nanmean(column)) if np.isfinite(column).any() else np.nan


def clustered_bootstrap(gains, clusters, draws=4000, seed=7):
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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dump", default="C:/ares/tmp/phaseq_n1.jsonl")
    args = parser.parse_args()

    rows = load(args.dump)
    gains, clusters, same = [], [], 0
    for row in rows:
        try:
            base = row["ids"].index(row["chosen"])
            pick = row["ids"].index(row["pick2"])
        except ValueError:
            continue
        gain = mean_margin(row, pick) - mean_margin(row, base)
        if not np.isfinite(gain):
            continue
        gains.append(gain)
        clusters.append(row["game"])
        same += int(pick == base)
    gains = np.array(gains)
    print("rows with a 2-round pick:", len(rows), "usable:", len(gains), "games:", len(set(clusters)))
    if len(gains) == 0:
        raise SystemExit("no usable N1 rows")
    low, high = clustered_bootstrap(gains, clusters)
    wins = float(np.clip(gains, *np.percentile(gains, [5, 95])).mean())
    drop5 = float(gains[np.argsort(gains)[:-5]].mean()) if len(gains) > 10 else float("nan")
    print("2-round pick == live pick: %.1f %%" % (100.0 * same / len(gains)))
    print("paired gain over the live playout: mean %+6.2f  CI [%+6.2f, %+6.2f]  positive %4.1f %%  "
          "winsorised-5 %+6.2f  drop-top-5 %+6.2f"
          % (gains.mean(), low, high, 100.0 * (gains > 0).mean(), wins, drop5))
    ok = len(gains) >= 150 and low > 0 and gains.mean() >= 4.0
    print("[N1] " + ("LICENCE" if ok else "KILL") + " (bar: n >= 150, mean >= +4.0, CI low > 0)")


if __name__ == "__main__":
    main()
