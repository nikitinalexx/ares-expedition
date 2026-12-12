"""Does every ledger row that is CITED exist?

Why (11/12, the critic's catch): `L669` - the row the whole training-recipe argument rests on - was composed, cited by L670 and by
code comments, and never appended to `docs/LEDGER.md`. A citation is a claim about the record, and a claim the record cannot
confirm is the same class as a flag that cannot fire. This tool makes the citation a check: every `L<number>` mentioned in the
docs, the code and the notes must have a row in the ledger.

    py -3 ml/ledger_check.py                 # the docs and ml/
    py -3 ml/ledger_check.py --paths docs,ml,src
    py -3 ml/ledger_check.py --min 1 --max 700

Exit code 1 when a cited row is missing or the ledger's numbering has a gap.
"""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LEDGER = os.path.join(ROOT, "docs", "LEDGER.md")
ROW = re.compile(r"^\|\s*(\d{1,4})\s*\|", re.M)
# THE KNOWN DEBT (11/12): the ledger was written for months before it was numbered strictly, and these numbers were never used
# (rows were merged or renumbered). They are listed here so the check can fail on any NEW gap while the debt stays visible.
# Adding a number to this set is a claim about the record and must be justified in the commit that does it.
KNOWN_GAPS = {90, 91, 92, 93, 185, 270, 277, 295, 318, 320, 321, 331, 332, 334, 340, 342, 421, 431}
CITE = re.compile(r"\bL(\d{1,4})\b")


def rows(path):
    with open(path, encoding="utf-8") as handle:
        return {int(number) for number in ROW.findall(handle.read())}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ledger", default=LEDGER)
    parser.add_argument("--paths", default="docs,ml,src")
    parser.add_argument("--min", type=int, default=1)
    parser.add_argument("--max", type=int, default=0, help="0 = the ledger's own last row")
    args = parser.parse_args()

    present = rows(args.ledger)
    if not present:
        raise SystemExit("the ledger has no rows: " + args.ledger)
    highest = max(present)
    upper = args.max or highest

    missing = []
    for top in [part.strip() for part in args.paths.split(",") if part.strip()]:
        base = os.path.join(ROOT, top)
        for root, dirs, files in os.walk(base):
            dirs[:] = [d for d in dirs if d not in ("target", ".git", "node_modules")]
            for name in files:
                if not name.endswith((".md", ".py", ".java", ".json")):
                    continue
                path = os.path.join(root, name)
                if os.path.abspath(path) == os.path.abspath(args.ledger):
                    continue
                try:
                    with open(path, encoding="utf-8", errors="ignore") as handle:
                        text = handle.read()
                except OSError:
                    continue
                for number in set(int(value) for value in CITE.findall(text)):
                    if args.min <= number <= upper and number not in present and number not in KNOWN_GAPS:
                        missing.append((number, os.path.relpath(path, ROOT)))
    gaps = [n for n in range(min(present), highest + 1) if n not in present and n not in KNOWN_GAPS]

    print("ledger rows: %d, first %d, last %d (%d known gaps from before 11/12)"
          % (len(present), min(present), highest, len(KNOWN_GAPS)))
    if gaps:
        print("GAPS in the numbering: " + ", ".join("L%d" % n for n in gaps[:20])
              + (" ..." if len(gaps) > 20 else ""))
    if not missing:
        print("every cited row exists")
    else:
        print("\nCITED BUT MISSING:")
        for number, path in sorted(set(missing)):
            print("  L%-4d cited by %s" % (number, path))
    if missing or gaps:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
