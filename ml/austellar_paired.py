"""Paired causal arm for Austellar: the same seeded games played twice, once taking the corporation when offered.

The natural experiment (L629) compared taken games with declined games ACROSS games, so selection (the player takes it when
the position is good) is indistinguishable from the commitment paying. `SelfPlayMain --seed` makes game i draw from
`Random(seed * 1_000_003 + i)`, and each game's uid is recorded, so two runs with the same seed contain the same games:
the same decks and the same corporation offers. Running the arm with `-Dares.agent.preferCorporation=10204` on the same
seed is therefore a within-game treatment: the offer set is identical and the only difference is the pick.

    py -3 ml/austellar_paired.py --natural C:/ares/data/austellar2k --forced C:/ares/data/austellar_forced

Checks, in order, and each one FAILS loudly (METHOD 4 - a silent no-op costs a night):
  1. the two corpora cover the same game uids (the pairing existed at all);
  2. the offers of Austellar are the same seats in both (the treatment hit the intended population);
  3. in the forced arm the offer is actually TAKEN (the flag did something);
  4. only then the difference is reported, on the offered seats (the treated) and on all seats (intention to treat).
"""
import argparse
import math
import statistics
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ares_data  # noqa: E402

AUSTELLAR = 10204


def read_arm(raw, corporation):
    """seat key -> (margin, offered, taken) for every logged PICK_CORPORATION row."""
    out = {}
    for path in ares_data.chunk_paths(raw, "PICK_CORPORATION"):
        _, rows = ares_data.read_decisions(path)
        for row in rows:
            key = (int(row["game"]), int(row["seat"]))
            candidates = [int(x) for x in row["ids"][:int(row["count"])]]
            chosen = int(row["ids"][int(row["chosen"])])
            out[key] = (float(row["margin"]), corporation in candidates, chosen == corporation)
    return out


def interval(diffs):
    n = len(diffs)
    mean = statistics.mean(diffs)
    if n < 2:
        return mean, float("nan"), float("nan")
    sd = statistics.stdev(diffs)
    half = 1.96 * sd / math.sqrt(n)
    return mean, mean - half, mean + half


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--natural", required=True)
    parser.add_argument("--forced", required=True)
    parser.add_argument("--id", type=int, default=AUSTELLAR)
    args = parser.parse_args()

    natural = read_arm(args.natural, args.id)
    forced = read_arm(args.forced, args.id)
    if not natural or not forced:
        raise SystemExit("one of the arms has no PICK_CORPORATION rows")

    # 1. the pairing
    natural_keys, forced_keys = set(natural), set(forced)
    if natural_keys != forced_keys:
        missing = sorted(natural_keys - forced_keys)[:5]
        extra = sorted(forced_keys - natural_keys)[:5]
        raise SystemExit(
            "NOT PAIRED: natural has %d seats, forced %d, %d shared; first natural-only %s, first forced-only %s"
            % (len(natural_keys), len(forced_keys), len(natural_keys & forced_keys), missing, extra))

    # 2. the treatment hit the same population
    natural_offers = {key for key in natural_keys if natural[key][1]}
    forced_offers = {key for key in forced_keys if forced[key][1]}
    if natural_offers != forced_offers:
        raise SystemExit(
            "the OFFER SET differs between the arms (%d vs %d, %d shared) - the corpora are not the same games"
            % (len(natural_offers), len(forced_offers), len(natural_offers & forced_offers)))
    if not natural_offers:
        raise SystemExit("Austellar was never offered - nothing to treat")

    # 3. the flag did something
    forced_taken = sum(1 for key in forced_offers if forced[key][2])
    natural_taken = sum(1 for key in natural_offers if natural[key][2])
    if forced_taken != len(forced_offers):
        raise SystemExit(
            "the forced arm took only %d of %d offers - preferCorporation did not reach every offer"
            % (forced_taken, len(forced_offers)))

    # 4. the difference
    treated = [forced[key][0] - natural[key][0] for key in sorted(natural_offers)]
    t_mean, t_lo, t_hi = interval(treated)
    itt = [forced[key][0] - natural[key][0] for key in sorted(natural_keys)]
    i_mean, i_lo, i_hi = interval(itt)
    print("%s vs %s: %d paired seats, %d offers of %d" %
          (os.path.basename(args.forced.rstrip("\\/")), os.path.basename(args.natural.rstrip("\\/")),
           len(natural_keys), len(natural_offers), args.id))
    print("  taken: forced %d / %d offers, natural %d / %d offers" %
          (forced_taken, len(forced_offers), natural_taken, len(natural_offers)))
    print("  TREATED (offered seats): difference %+7.2f +- %.2f (95 %%)  [%.2f, %.2f]  n=%d"
          % (t_mean, t_hi - t_mean, t_lo, t_hi, len(treated)))
    print("  INTENTION TO TREAT (all seats): %+7.2f [%.2f, %.2f]  n=%d" % (i_mean, i_lo, i_hi, len(itt)))
    print("  reading: the treated difference is the within-game effect of taking the corporation where it was offered.")
    print("  A positive interval clear of zero is the causal licence to train the continuation weight; an interval")
    print("  covering zero says the sample still cannot decide, and a negative one says the refusal is correct.")


if __name__ == "__main__":
    main()
