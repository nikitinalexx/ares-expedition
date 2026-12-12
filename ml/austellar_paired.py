"""Two arms on the SAME seeded deals: what does a decision do, within the game?

`SelfPlayMain --seed` makes game i draw from `Random(seed * 1_000_003 + i)`, so two runs with the same seed play the same deals -
but the logged `game` id is a CREATION-ORDER counter (a random base plus one per game created), and games are created by 6 virtual
threads, so the same index lands on different uids in the two runs. The pairing therefore joins on the DEAL, not on the uid: the
mulligan menu lists the starting hand as candidate ids (the STOP id stripped), and that tuple is a fingerprint of the seeded deck.

Two uses, one tool:
  * an EXPLORATION ARM (`-Dares.agent.preferCorporation=10204`): does taking the corporation pay? `--expect-all` checks that the
    arm really took every offer, so a flag that did nothing cannot masquerade as a null.
  * a CANDIDATE vs the CHAMPION on the same deals: how much does the take rate move, and what does the level do (paired margins).

    py -3 ml/austellar_paired.py --natural C:/ares/data/austellar2k --forced C:/ares/data/austellar_forced --expect-all
    py -3 ml/austellar_paired.py --a C:/ares/data/austellar2k --b C:/ares/data/twins_rate

Checks, in order, and each one FAILS loudly (METHOD 4 - a silent no-op costs a night):
  1. the deal fingerprints are unique inside each arm and cover both arms (the pairing exists);
  2. the offers of the corporation are the same deals in both;
  3. `--expect-all`: the forced arm took every offer (the flag acted);
  4. only then the numbers: the take rates, the discordant table, the paired margin on the offered seats and on all seats.
"""
import argparse
import math
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ares_data  # noqa: E402

AUSTELLAR = 10204
STOP_ID = 65535


def read_arm(raw, corporation):
    """deal fingerprint -> (margin, offered, taken) for every logged PICK_CORPORATION row."""
    deals = {}
    for path in ares_data.chunk_paths(raw, "PICK_CORPORATION"):
        _, rows = ares_data.read_decisions(path)
        for row in rows:
            candidates = [int(x) for x in row["ids"][:int(row["count"])]]
            chosen = int(row["ids"][int(row["chosen"])])
            deals[int(row["game"])] = (float(row["margin"]), corporation in candidates, chosen == corporation)
    fingerprints = deal_fingerprints(raw)
    out = {}
    for uid, value in deals.items():
        if uid not in fingerprints:
            continue
        key = fingerprints[uid]
        if key in out:
            raise SystemExit("%s: two games share a deal fingerprint - the join would be ambiguous" % raw)
        out[key] = value
    return out


def deal_fingerprints(raw):
    """uid -> sorted tuple of the mulligan menu's card ids (the seeded starting hand; the STOP id is not a card)."""
    hands = {}
    for path in ares_data.chunk_paths(raw, "MULLIGAN"):
        _, rows = ares_data.read_decisions(path)
        for row in rows:
            uid = int(row["game"])
            ids = [int(x) for x in row["ids"][:int(row["count"])] if int(x) != STOP_ID]
            hands.setdefault(uid, set()).update(ids)
    return {uid: tuple(sorted(cards)) for uid, cards in hands.items()}


def interval(values):
    n = len(values)
    mean = statistics.mean(values)
    if n < 2:
        return mean, float("nan"), float("nan")
    half = 1.96 * statistics.stdev(values) / math.sqrt(n)
    return mean, mean - half, mean + half


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--natural", "--a", dest="natural", required=True, help="the control arm")
    parser.add_argument("--forced", "--b", dest="forced", required=True, help="the treatment arm (same seed)")
    parser.add_argument("--id", type=int, default=AUSTELLAR)
    parser.add_argument("--expect-all", action="store_true",
                        help="the treatment arm must take EVERY offer (an exploration arm, not a candidate)")
    args = parser.parse_args()

    natural = read_arm(args.natural, args.id)
    forced = read_arm(args.forced, args.id)
    if not natural or not forced:
        raise SystemExit("one of the arms has no PICK_CORPORATION rows")

    # 1. the pairing
    natural_keys, forced_keys = set(natural), set(forced)
    if natural_keys != forced_keys:
        missing = len(natural_keys - forced_keys)
        extra = len(forced_keys - natural_keys)
        raise SystemExit(
            "NOT PAIRED: %s has %d deals, %s has %d, %d shared (%d control-only, %d treatment-only) - are the seeds equal?"
            % (args.natural, len(natural_keys), args.forced, len(forced_keys), len(natural_keys & forced_keys),
               missing, extra))

    # 2. the same deals
    natural_offers = {key for key in natural_keys if natural[key][1]}
    forced_offers = {key for key in forced_keys if forced[key][1]}
    if natural_offers != forced_offers:
        raise SystemExit(
            "the OFFER SET differs between the arms (%d vs %d, %d shared) - the corpora are not the same deals"
            % (len(natural_offers), len(forced_offers), len(natural_offers & forced_offers)))
    if not natural_offers:
        raise SystemExit("the corporation was never offered - nothing to treat")

    natural_taken = {key for key in natural_offers if natural[key][2]}
    forced_taken = {key for key in forced_offers if forced[key][2]}

    # 3. an exploration arm that did not take everything did not explore
    if args.expect_all and forced_taken != forced_offers:
        raise SystemExit(
            "the treatment arm took only %d of %d offers - the exploration flag did not reach every offer"
            % (len(forced_taken), len(forced_offers)))

    # 4. the numbers
    treated = [forced[key][0] - natural[key][0] for key in sorted(natural_offers)]
    t_mean, t_lo, t_hi = interval(treated)
    itt = [forced[key][0] - natural[key][0] for key in sorted(natural_keys)]
    i_mean, i_lo, i_hi = interval(itt)
    gained = forced_taken - natural_taken
    lost = natural_taken - forced_taken
    print("%s vs %s: %d paired deals, %d offers of %d"
          % (os.path.basename(args.forced.rstrip("\\/")), os.path.basename(args.natural.rstrip("\\/")),
             len(natural_keys), len(natural_offers), args.id))
    print("  take rate: control %d/%d (%.1f %%), treatment %d/%d (%.1f %%)"
          % (len(natural_taken), len(natural_offers), 100.0 * len(natural_taken) / len(natural_offers),
             len(forced_taken), len(forced_offers), 100.0 * len(forced_taken) / len(forced_offers)))
    print("  discordant: +%d offers now taken, -%d offers now declined, %d agree"
          % (len(gained), len(lost), len(natural_offers) - len(gained) - len(lost)))
    print("  TREATED (offered deals): margin difference %+7.2f +- %.2f (95 %%)  [%.2f, %.2f]  n=%d"
          % (t_mean, t_hi - t_mean, t_lo, t_hi, len(treated)))
    print("  ALL DEALS:               margin difference %+7.2f [%.2f, %.2f]  n=%d" % (i_mean, i_lo, i_hi, len(itt)))
    print("  reading: on the offered deals the difference is the within-game effect of the different pick; on all deals it is")
    print("  the effect on the whole game. An interval covering zero on the treated deals says the sample cannot decide - a")
    print("  positive interval clear of zero is the licence to teach the continuation, a negative one says the refusal is right.")


if __name__ == "__main__":
    main()
