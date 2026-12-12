"""Is the judge's +2.51 real, or the max-of-noise of picking the best of 5 under 4 worlds?

The L702 pilot printed, per audited decision, every candidate's terminal margin in 4 paired worlds. The oracle gain
(+2.51) was measured by choosing the best candidate on those same worlds - an upward-biased estimator. This recomputes it
CROSS-FITTED on the same log: choose on two worlds, score on the other two (both folds averaged), and compare with the
ranking's pick (argmax v) on the same held-out worlds. No new games.

    py -3 ml/judge_crossfit.py --log C:/ares/tmp/line_pilot.log

Readout: the cross-fitted gain per decision and its bootstrap CI over decisions, plus the oracle's same-worlds gain. If the
cross-fitted gain is >= +0.5 margin points with the CI clear of 0, the counterfactual signal exists; <= 0 kills the +2.51 as
selection of noise.
"""
import argparse
import re

import numpy as np


def parse(path):
    decisions = []
    for line in open(path, encoding="utf-8", errors="replace"):
        if not line.startswith("[JUDGE #"):
            continue
        ids = re.search(r"ids=([0-9,]+)", line)
        values = re.search(r"v=([-0-9.,na]+)", line)
        worlds = [re.search(r"w%d=([-0-9.,na]+)" % k, line) for k in range(4)]
        if not (ids and values) or any(w is None for w in worlds):
            continue
        rows = []
        ok = True
        for w in worlds:
            parts = [float(x) if x not in ("na", "") else None for x in w.group(1).split(",")]
            if any(p is None for p in parts):
                ok = False
                break
            rows.append(parts)
        v = [float(x) if x not in ("na", "") else None for x in values.group(1).split(",")]
        if not ok or any(x is None for x in v) or len(rows[0]) != len(v):
            continue
        decisions.append({"v": np.array(v), "worlds": np.array(rows)})
    return decisions


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", required=True)
    parser.add_argument("--bootstrap", type=int, default=5000)
    args = parser.parse_args()

    decisions = parse(args.log)
    print("decisions with 4 clean worlds:", len(decisions))
    if not decisions:
        raise SystemExit("no usable judge lines")

    gains_oracle, gains_cross, oracle_pos, cross_pos = [], [], 0, 0
    for d in decisions:
        worlds = d["worlds"]  # [4 worlds][candidates]
        base = int(np.argmax(d["v"]))
        full = worlds.mean(axis=0)
        oracle = int(np.argmax(full))
        fold = []
        for choose, score in (((0, 1), (2, 3)), ((2, 3), (0, 1))):
            picked = int(np.argmax(worlds[list(choose)].mean(axis=0)))
            held = worlds[list(score)].mean(axis=0)
            fold.append(float(held[picked] - held[base]))
        gains_oracle.append(float(full[oracle] - full[base]))
        gains_cross.append(float(np.mean(fold)))
        oracle_pos += 1 if gains_oracle[-1] > 0 else 0
        cross_pos += 1 if gains_cross[-1] > 0 else 0

    def report(name, gains, positive):
        gains = np.array(gains)
        print("%-22s mean %+8.3f  positive %5.1f %%  median %+7.3f" %
              (name, gains.mean(), 100.0 * positive / len(gains), np.median(gains)))

    report("oracle (same worlds)", gains_oracle, oracle_pos)
    report("cross-fitted 2-fold", gains_cross, cross_pos)

    rng = np.random.default_rng(7)
    values = np.array(gains_cross)
    boots = []
    for _ in range(args.bootstrap):
        pick = rng.choice(len(values), len(values), replace=True)
        boots.append(float(values[pick].mean()))
    low, high = np.percentile(boots, [2.5, 97.5])
    print("cross-fitted 95 %% CI over decisions: [%+.3f, %+.3f]" % (low, high))
    verdict = ("LICENCE: the counterfactual signal survives cross-fitting" if low > 0 and values.mean() >= 0.5
               else "KILL: the gain is selection of noise (or too small to teach)")
    print("[JUDGE-CF] " + verdict)


if __name__ == "__main__":
    main()
