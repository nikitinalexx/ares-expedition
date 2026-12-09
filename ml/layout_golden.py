"""The layout golden check: the new observation is the old one with exactly four names INTERPOLATED, nothing moved.

Two JVMs are needed (the layout is read once at class init), so the comparison is a file diff rather than a JUnit assertion:

    py -3 ml/layout_golden.py --off D:/ares/tmp/names_off.json --on D:/ares/tmp/names_on.json \
        --added milestone_BUILDER_isInGame,milestone_BUILDER_myProgress,milestone_BUILDER_opponentProgress,milestone_BUILDER_isAustellarPick

Pass condition (the critic's C3/D5): the two lists share 1256 names in the same order, the ON list is longer by exactly the added
names, and those names appear as ONE contiguous run at the position the encoder puts them (after GARDENER's four). A layout that
LOST a column passes a "everything shared is equal" check, which is why the shared count is asserted here.
"""
import argparse
import json
import sys


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--off", required=True)
    parser.add_argument("--on", required=True)
    parser.add_argument("--added", default="milestone_BUILDER_isInGame,milestone_BUILDER_myProgress,"
                                          "milestone_BUILDER_opponentProgress,milestone_BUILDER_isAustellarPick")
    args = parser.parse_args()
    off = json.load(open(args.off, encoding="utf-8"))
    on = json.load(open(args.on, encoding="utf-8"))
    added = [name.strip() for name in args.added.split(",") if name.strip()]

    if len(off) != 1256:
        raise SystemExit("[GOLDEN] the OFF layout is %d wide, expected 1256" % len(off))
    if len(on) - len(off) != len(added):
        raise SystemExit("[GOLDEN] the ON layout is %d wide against %d: expected +%d, got %+d"
                         % (len(on), len(off), len(added), len(on) - len(off)))
    # the ON list with the added run removed must be the OFF list, name for name, in order
    positions = [index for index, name in enumerate(on) if name in added]
    if len(positions) != len(added):
        raise SystemExit("[GOLDEN] the added names appear %d times, expected %d" % (len(positions), len(added)))
    if positions != list(range(positions[0], positions[0] + len(added))):
        raise SystemExit("[GOLDEN] the added names are not one contiguous run: %s" % positions)
    at = positions[0]
    if on[at:at + len(added)] != added:
        raise SystemExit("[GOLDEN] the added run is in a different ORDER than declared: %s" % on[at:at + len(added)])
    stripped = on[:at] + on[at + len(added):]
    shared = len(off)
    if stripped != off:
        first = next((i for i in range(min(len(stripped), len(off))) if stripped[i] != off[i]), None)
        raise SystemExit("[GOLDEN] the layouts differ outside the inserted run at position %s: %r vs %r"
                         % (first, stripped[first], off[first]))
    print("[GOLDEN] shared=%d identical=true inserted=%d at %d (after %r)"
          % (shared, len(added), at, on[at - 1] if at else None))
    if at and on[at - 1] != "milestone_GARDENER_isAustellarPick":
        raise SystemExit("[GOLDEN] the run is not immediately after GARDENER (it follows %r)" % on[at - 1])


if __name__ == "__main__":
    main()
