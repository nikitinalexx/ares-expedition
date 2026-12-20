"""Design calculator for the LAUNCH GATE's cheap test and cells (no games, no DB).

Why (self-audit L976/L980): a <=200-game win-rate pilot has SE 3.54 pp and only ~9.9 pp
80%-power MDE at p=0.5, so sub-2 pt mechanisms cannot be honestly pre-screened in it.
This script prints the precision of candidate pilot/cell sizes and the same-seat paired
formula SE = sqrt(2*p*(1-p)*(1-rho)/n_pairs), so a plan cannot silently claim power it
does not have. It is a calculator, never play evidence by itself.

    py -3 ml/pilot_power.py
    py -3 ml/pilot_power.py --sizes 200,1000,4000,8000 --rho 0,0.5,0.8,0.95

Reads no corpus/model, writes nothing; pure stdlib.
"""
import argparse
import math

Z95 = 1.959963984540054
Z80 = 0.8416212335729143


def mde(n, p, alpha_z, power_z):
    """Two-sided alpha, normal approximation; returns (SE, MDE) in proportion units."""
    se = math.sqrt(p * (1.0 - p) / n)
    return se, (alpha_z + power_z) * se


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sizes", default="200,1000,4000,8000", help="total game counts for unpaired win-rate")
    parser.add_argument("--p", type=float, default=0.5, help="baseline aScore / win share")
    parser.add_argument("--power", type=float, default=0.80, help="target power (0-1)")
    parser.add_argument("--pairs", default="100", help="paired same-seat pair counts (total games = 2*pairs)")
    parser.add_argument("--rho", default="0,0.2,0.5,0.8,0.95", help="candidate outcome correlations")
    args = parser.parse_args()
    if not 0.0 < args.p <= 1.0:
        raise SystemExit("--p must be in (0,1]")
    if not 0.0 < args.power < 1.0:
        raise SystemExit("--power must be in (0,1)")
    power_z = {0.8: Z80}.get(round(args.power, 2), None)
    if power_z is None:
        # inverse normal CDF by bisection of Phi, stdlib only
        target = args.power
        lo, hi = -8.0, 8.0
        for _ in range(80):
            mid = (lo + hi) / 2.0
            cdf = 0.5 * (1.0 + math.erf(mid / math.sqrt(2.0)))
            if cdf < target:
                lo = mid
            else:
                hi = mid
        power_z = (lo + hi) / 2.0
    print("Unpaired win-rate pilot/cell (two-sided alpha .05, p=%.2f, power=%.0f%%):"
          % (args.p, 100.0 * args.power))
    print("  %8s  %10s  %10s  %10s" % ("games", "SE pp", "MDE pp", "MDE50 pp"))
    for raw in args.sizes.split(","):
        n = int(raw.strip())
        if n <= 0:
            continue
        se, mde80 = mde(n, args.p, Z95, power_z)
        se50 = math.sqrt(args.p * (1.0 - args.p) / n)
        print("  %8d  %+9.2f  %10.2f  %10.2f" % (n, se * 100, mde80 * 100, Z95 * se50 * 100))
    print("Same-seat paired binary (treatment vs control, total games = 2 * pairs):")
    print("  %8s  %6s  %10s  %10s" % ("pairs", "rho", "SE pp", "MDE pp"))
    for raw in args.pairs.split(","):
        pairs = int(raw.strip())
        if pairs <= 0:
            continue
        for rraw in args.rho.split(","):
            rho = float(rraw.strip())
            if not 0.0 <= rho <= 1.0:
                raise SystemExit("--rho entries must be in [0,1]")
            se = math.sqrt(2.0 * args.p * (1.0 - args.p) * (1.0 - rho) / pairs)
            mde_p = (Z95 + power_z) * se
            print("  %8d  %6.2f  %+9.2f  %10.2f" % (pairs, rho, se * 100, mde_p * 100))
    print("Reading: compare the candidate's expected effect with MDE, not with the SE; a <=200-game")
    print("win-rate cheap test cannot license sub-2pt mechanisms. Use a larger cell, or a")
    print("pre-registered independent decision-level middle test, or ask for a constraint change.")


if __name__ == "__main__":
    main()
