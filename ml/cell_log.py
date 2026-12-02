"""Read a cell's log and refuse it when the VALUE ENSEMBLE it actually loaded is not the one the bundle names.

Why (METHOD 4): every trio result of 01-02/12 rests on the JVM loading THREE critics (`-Dares.agent.valueModel=a,b,c`).
If that property were parsed as a single path - a one-character regression - the bundle would quietly play with
`value_1` alone, the cells would still read ~50 %, and nothing in the pipeline would fail: exactly the class of silent
no-op that cost three nights (L410, L412, L416). `OnePlySearch` prints `(N net(s), ...)` for the seat it builds, so the
log can be checked, and a mismatch fails the cell.

    py -3 ml/cell_log.py --log C:/ares/tmp/cell.log --expect 3
"""
import argparse
import re
import sys

PATTERN = re.compile(r"\((\d+) net\(s\)")


def ensemble_sizes(text):
    """Every `(N net(s)` the search printed: one per seat that built a search."""
    return [int(match) for match in PATTERN.findall(text or "")]


def check(text, expected):
    """(sizes, failures). `expected` is a list of the counts the seats should have loaded.

    The rule is "every count the search reported must be one of the counts the bundles name": a cell that should play with
    three critics and reports one fails here, while a log with one line for a two-seat cell only prints fewer counts
    (whether the JVM builds one search per seat is an implementation detail this check must not depend on).
    """
    sizes = ensemble_sizes(text)
    failures = []
    if not sizes:
        return sizes, ["the log has no '(N net(s)' line: either the search did not run or its report changed - a cell "
                       "cannot say which critics judged it"]
    unexpected = [size for size in sizes if size not in expected]
    if unexpected:
        failures.append(f"the search loaded net counts {sizes}, the bundles name {sorted(set(expected))} - the cell "
                        f"played with a different value ensemble than the one it is evidence about")
    return sizes, failures


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", required=True)
    parser.add_argument("--expect", type=int, nargs="+", required=True,
                        help="one number per seat, e.g. 3 3 for a bundle cell with two trios")
    args = parser.parse_args()
    with open(args.log, encoding="utf-8", errors="replace") as handle:
        text = handle.read()
    sizes, failures = check(text, args.expect)
    print(f"net counts in the log: {sizes}, expected {sorted(args.expect)}")
    if failures:
        for failure in failures:
            print("  - " + failure)
        return 1
    print("OK: the cell played with the ensemble its bundles name")
    return 0


if __name__ == "__main__":
    sys.exit(main())
