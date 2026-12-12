"""A general paired arm: did a treatment change the level, on the same deals?

The seed makes game i draw from `Random(seed * 1_000_003 + i)`, and the mulligan hand is a fingerprint of the seeded deck (the
logged `game` id is a creation-order counter, so it cannot be joined - L634). This joins two corpora by that fingerprint and
reports the paired margin difference, which is the causal effect of whatever the treatment changed (a forced corporation, a
phase clamp, a search flag) without the selection that makes two different corpora incomparable.

    py -3 ml/paired_level.py --control C:/ares/data/austellar2k --treatment C:/ares/data/phase3_arm

Reads the PICK_CORPORATION rows only for the margin and the seat (one row per game), so it is cheap and needs no pack.
"""
import argparse
import math
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ares_data  # noqa: E402
from austellar_paired import deal_fingerprints  # noqa: E402


def read_margins(raw):
    out = {}
    fingerprints = deal_fingerprints(raw)
    for path in ares_data.chunk_paths(raw, "PICK_CORPORATION"):
        _, rows = ares_data.read_decisions(path)
        for row in rows:
            uid = int(row["game"])
            if uid not in fingerprints:
                continue
            out[fingerprints[uid]] = (float(row["margin"]), int(row["seat"]))
    return out


def interval(values):
    n = len(values)
    mean = statistics.mean(values)
    half = 1.96 * statistics.stdev(values) / math.sqrt(n) if n > 1 else float("nan")
    return mean, mean - half, mean + half


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--control", required=True)
    parser.add_argument("--treatment", required=True)
    parser.add_argument("--label", default="the treatment")
    args = parser.parse_args()

    control = read_margins(args.control)
    treatment = read_margins(args.treatment)
    if not control or not treatment:
        raise SystemExit("one of the arms has no PICK_CORPORATION rows")
    shared = set(control) & set(treatment)
    if len(shared) != len(control) or len(shared) != len(treatment):
        raise SystemExit("NOT PAIRED: %d vs %d deals, %d shared - are the seeds equal?"
                         % (len(control), len(treatment), len(shared)))
    diffs = [treatment[key][0] - control[key][0] for key in sorted(shared)]
    mean, low, high = interval(diffs)
    c_mean, c_low, c_high = interval([control[key][0] for key in sorted(shared)])
    t_mean, t_low, t_high = interval([treatment[key][0] for key in sorted(shared)])
    c_wins = sum(1 for key in shared if control[key][0] > 0)
    t_wins = sum(1 for key in shared if treatment[key][0] > 0)
    better = sum(1 for d in diffs if d > 0)
    print("%s vs %s: %d paired deals" % (os.path.basename(args.treatment.rstrip("\\/")),
                                         os.path.basename(args.control.rstrip("\\/")), len(shared)))
    print("  control   margin %+6.2f [%+6.2f, %+6.2f], wins %d/%d (%.1f %%)"
          % (c_mean, c_low, c_high, c_wins, len(shared), 100.0 * c_wins / len(shared)))
    print("  treatment margin %+6.2f [%+6.2f, %+6.2f], wins %d/%d (%.1f %%)"
          % (t_mean, t_low, t_high, t_wins, len(shared), 100.0 * t_wins / len(shared)))
    print("  PAIRED difference %+6.2f [%+6.2f, %+6.2f] (95 %%), treatment better on %d of %d deals"
          % (mean, low, high, better, len(diffs)))
    print("  reading: the paired difference is the effect of %s on the same deals; an interval covering zero says the" % args.label)
    print("  sample cannot decide, a positive one that the treatment is better, a negative one that it is worse.")


if __name__ == "__main__":
    main()
