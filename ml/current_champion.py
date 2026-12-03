"""Which bundle is the current champion - one file, so a chain cannot quietly measure the previous one.

Why (03/12, two misses in one night): the `four` chain carried a `make_bundle` command written before `--members` existed
(caught by the builder), and the treatments chain carried `CHAMPION = 2026-12-02_it1` written before `it2` was accepted - it
ran 4 000 games on the WRONG player and the only trace was the log line "2026-12-02_it1 vs NETWORK". Both were caught in
minutes because the runner prints the bundle it launches, but a print is not a check.

    py -3 ml/current_champion.py                    # print it
    py -3 ml/current_champion.py --set D:/ares/bundles/2026-12-02_it2
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
POINTER = os.path.join(os.path.dirname(HERE), "..", "ares_champion.txt")
# The pointer lives next to the bundles' parent when it exists; otherwise it sits in the repository root.
POINTERS = ("D:/ares/CURRENT_CHAMPION.txt", os.path.join(os.path.dirname(HERE), "CURRENT_CHAMPION.txt"))


def path():
    for candidate in POINTERS:
        if os.path.exists(candidate):
            return candidate
    return POINTERS[0]


def read():
    """The current champion's bundle name, or empty when nothing has been recorded."""
    try:
        with open(path(), encoding="utf-8") as handle:
            return handle.read().strip()
    except OSError:
        return ""


def write(bundle):
    with open(path(), "w", encoding="utf-8") as handle:
        handle.write(os.path.basename(bundle.rstrip("/\\")) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--set", default="", help="bundle root to record as the current champion")
    args = parser.parse_args()
    if args.set:
        write(args.set)
    current = read()
    print(current or "(no current champion recorded)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
