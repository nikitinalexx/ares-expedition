"""Derive the new observation mask from the OLD one BY NAME - never by data, never by shifting indices.

Why this exists (the critic's C2, 10/12): `KEEP = dropLegacy(loadMask())` runs at class init, so with the new layout enabled and no
mask entry, `loadMask()` throws and NO observation exists - which means there is nothing to record for `audit_features --write-mask`.
The mask therefore has to be derived before any game can be encoded. And it must not be derived from data: `audit_features` finds
duplicates by comparing bytes, so on a short recording every all-zero column is an "exact copy" of every other and a feature that
is merely zero in those games would be dropped.

The rule: the kept names keep their identity, the four new names are added, and every other raw column is a duplicate of the first
kept column with its name.

    py -3 ml/mask_from_names.py --old src/main/resources/observation/v3_mask.json \
        --names D:/ares/tmp/names_off.json --raw D:/ares/tmp/raw_names_on.json --layout 2026-12 --out D:/ares/tmp/v3_mask_new.json
    py -3 ml/mask_from_names.py --selftest
"""
import argparse
import json
import os
import sys


def derive(old_mask, old_names, raw_names, added_names):
    keep_old = old_mask["keep"]
    base_old = old_mask["baseSize"]
    if len(old_names) < len(keep_old):
        raise SystemExit("the names file is shorter than the old keep list (%d < %d)" % (len(old_names), len(keep_old)))
    first_index = {}
    for index, name in enumerate(raw_names):
        first_index.setdefault(name, index)

    keep_new = []
    for position, raw_index in enumerate(keep_old):
        name = old_names[position]
        if name not in first_index:
            raise SystemExit("kept name %r (old raw index %d) is not in the new raw names" % (name, raw_index))
        keep_new.append(first_index[name])
    for name in added_names:
        if name not in first_index:
            raise SystemExit("the added name %r is not in the new raw names" % name)
        keep_new.append(first_index[name])
    if len(set(keep_new)) != len(keep_new):
        raise SystemExit("the derived keep list has duplicates - two names resolved to one raw column")
    keep_new.sort()

    # every raw column that is not kept must be a duplicate of a kept one, and it is paired with the KEPT position
    position_of_raw = {raw: position for position, raw in enumerate(keep_new)}
    drop = []
    for raw_index, name in enumerate(raw_names):
        if raw_index in position_of_raw:
            continue
        if name not in first_index:
            raise SystemExit("raw column %d has no name" % raw_index)
        twin = first_index[name]
        if twin not in position_of_raw:
            raise SystemExit("raw column %d (%r) duplicates %d, which is itself not kept" % (raw_index, name, twin))
        drop.append([raw_index, position_of_raw[twin]])
    expected = len(raw_names) - len(keep_new)
    if len(drop) != expected:
        raise SystemExit("drop has %d entries, expected %d" % (len(drop), expected))
    return keep_new, drop


def selftest():
    """A synthetic case with the exact shape that breaks a shift: a block repeated twice, one duplicate pair, one added name."""
    raw = ["a", "b", "c", "a", "b", "c", "d"]
    old_names = ["a", "b", "c", "d"]                   # the observation after the old mask
    old_mask = {"baseSize": 7, "keep": [0, 1, 2, 6], "drop": [[3, 0], [4, 1], [5, 2]]}
    keep, drop = derive(old_mask, old_names, raw, [])
    assert keep == [0, 1, 2, 6], keep
    assert drop == [[3, 0], [4, 1], [5, 2]], drop
    # now insert a new column "x" after "c" in the raw vector and in the names
    raw2 = ["a", "b", "c", "x", "a", "b", "c", "x", "d"]
    old_names2 = ["a", "b", "c", "x", "d"]
    old_mask2 = {"baseSize": 9, "keep": [0, 1, 2, 3, 8], "drop": [[4, 0], [5, 1], [6, 2], [7, 3]]}
    keep2, drop2 = derive({"baseSize": 9, "keep": [0, 1, 2, 8], "drop": [[3, 0], [4, 1], [5, 2]]},
                          ["a", "b", "c", "d"], raw2, ["x"])
    assert keep2 == [0, 1, 2, 3, 8], keep2
    assert drop2 == [[4, 0], [5, 1], [6, 2], [7, 3]], drop2
    # a name that is missing must fail loudly
    try:
        derive(old_mask, old_names, ["a", "b", "c"], [])
    except SystemExit as failure:
        assert "not in the new raw names" in str(failure)
    else:
        raise AssertionError("a missing name did not fail")
    print("SELFTEST OK (identity, insert, duplicate pairing, missing-name failure)")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--old", help="the existing observation/v3_mask.json")
    parser.add_argument("--names", help="the OFF observation names (the kept layout)")
    parser.add_argument("--raw", help="the ON raw names (one per raw V2 column)")
    parser.add_argument("--layout", default="2026-12", help="the key the new entry is stored under")
    parser.add_argument("--added", default="milestone_BUILDER_isInGame,milestone_BUILDER_myProgress,"
                                         "milestone_BUILDER_opponentProgress,milestone_BUILDER_isAustellarPick")
    parser.add_argument("--out", default="")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args()
    if args.selftest:
        selftest()
        return
    for required in ("old", "names", "raw"):
        if not getattr(args, required):
            raise SystemExit("--%s is required" % required)

    old_mask = json.load(open(args.old, encoding="utf-8"))
    old_names = json.load(open(args.names, encoding="utf-8"))
    raw_names = json.load(open(args.raw, encoding="utf-8"))
    added = [name.strip() for name in args.added.split(",") if name.strip()]
    keep, drop = derive(old_mask, old_names, raw_names, added)
    print("[MASK] %s keep %d of %d (old %d + %d)" % (args.layout, len(keep), len(raw_names),
                                                     len(old_mask["keep"]), len(added)))
    out = args.out or os.path.join(os.path.dirname(args.old), "v3_mask.json")
    payload = {"baseSize": len(raw_names), "keep": keep, "drop": drop}
    if os.path.abspath(out) == os.path.abspath(args.old):
        # the old entry must survive: a layout-keyed file keeps both, so that the OFF path still reads its own mask
        payload = {"entries": {old_mask.get("layout", "2026-01"): old_mask, args.layout: payload}}
    json.dump(payload, open(out, "w", encoding="utf-8"), indent=0)
    print("[MASK] written " + out)


if __name__ == "__main__":
    main()
