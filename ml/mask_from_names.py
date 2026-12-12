"""Derive the new observation mask from the OLD one by BLOCK-SHIFT AND NAME - never by data, never by a hand-shifted list.

Why this exists (the critic's C2, 10/12): `KEEP = dropLegacy(loadMask())` runs at class init, so with the new layout enabled and no
mask entry, `loadMask()` throws and NO observation exists - there is nothing to record for `audit_features --write-mask`. The mask
has to be derived before any game can be encoded, and it must not be derived from data (`audit_features` compares columns by bytes,
so on a short recording every all-zero column is a duplicate of every other).

What the old mask says, and what can be reused:
  * `keep` - the raw indices the observation keeps, in order. The new keep is those SAME COLUMNS (re-found by name inside their own
    block, because the new layout inserts four columns into each block) plus the four new BUILDER columns. Names are the identity
    here, and they are unambiguous inside a block.
  * `drop` - pairs (raw index, kept POSITION) for the columns that were duplicates of a kept one. Those pairs were found by VALUE,
    not by name (the hand block's names differ from the table's, e.g. `oxygen_left_ratio` repeats `oxygen_left`), so they are
    re-derived as an INDEX SHIFT here: the four inserted columns sit at 43-46 of each block, so a raw index moves by +4 after the
    insertion and by +8 after both blocks grew; the new BUILDER hand copies are added as four new pairs.

    py -3 ml/mask_from_names.py --old src/main/resources/observation/v3_mask.json \
        --raw-off D:/ares/tmp/raw_names_off.json --raw D:/ares/tmp/raw_names_on.json --layout 2026-12 --out D:/ares/tmp/v3_mask_new.json
    py -3 ml/mask_from_names.py --selftest
"""
import argparse
import json

INSERT_AT = 43  # BUILDER's four columns start here in each block (after GARDENER's 39-42)


def reindex(raw_index, table_off, table_on, insert_at):
    """Where an old raw column lands in the new vector: +0 before the insertion, +4 inside the first block after it, +8 after
    the second block grew."""
    if raw_index < insert_at:
        return raw_index
    if raw_index < table_off + insert_at:
        return raw_index + 4
    hand_local = raw_index - table_off
    if hand_local < insert_at:
        return table_on + hand_local + 4
    return raw_index + 8


def derive(old_mask, raw_off, raw_on, added_names, table_off=417, table_on=421, insert_at=INSERT_AT):
    keep_old = old_mask["keep"]
    old_table = raw_off[:table_off]
    old_hand = raw_off[table_off:]
    new_table = raw_on[:table_on]
    new_hand = raw_on[table_on:]

    def find(name, in_table):
        block = new_table if in_table else new_hand
        if name not in block:
            raise SystemExit("the kept name %r is not in the new %s block" % (name, "table" if in_table else "hand"))
        return block.index(name) + (0 if in_table else table_on)

    keep_new = []
    for raw in keep_old:
        keep_new.append(find(raw_off[raw], raw < table_off))
    for name in added_names:
        keep_new.append(find(name, True))
    if len(set(keep_new)) != len(keep_new):
        raise SystemExit("the derived keep list has duplicates - two columns resolved to one")
    # the observation's order IS the encoder's write order, so the kept columns are the RAW indices in ascending order and the
    # four inserted columns land where the encoder puts them (43-46 of the table block), not at the end
    keep_new.sort()
    old_position_of = {raw: position for position, raw in enumerate(keep_old)}
    position_of_new = {raw: position for position, raw in enumerate(keep_new)}
    old_to_new = {}
    for old_position, raw in enumerate(keep_old):
        new_raw = find(raw_off[raw], raw < table_off)
        old_to_new[old_position] = position_of_new[new_raw]

    dropped_old = {raw for raw, _ in old_mask["drop"]}
    drop_new = []
    for raw in range(len(raw_off)):
        if raw in old_position_of or raw in dropped_old:
            continue
        raise SystemExit("old raw column %d is neither kept nor dropped - the old mask is inconsistent" % raw)
    for raw, position in old_mask["drop"]:
        drop_new.append([reindex(raw, table_off, table_on, insert_at), old_to_new[position]])
    # the four BUILDER hand copies repeat the BUILDER table columns and are dropped like every other hand repeat
    table_position = {raw: position for position, raw in enumerate(keep_new)}
    for offset in range(4):
        table_raw = insert_at + offset
        if table_raw not in table_position:
            raise SystemExit("the BUILDER table column %d is not kept" % table_raw)
        drop_new.append([table_off + insert_at + offset + 4, table_position[table_raw]])
    drop_new.sort()
    kept = set(keep_new)
    for raw, position in drop_new:
        if raw in kept:
            raise SystemExit("the drop list names raw %d, which is kept" % raw)
        if not 0 <= position < len(keep_new):
            raise SystemExit("a drop points at position %d, outside the %d kept columns" % (position, len(keep_new)))
    if len(drop_new) != len(raw_on) - len(keep_new):
        raise SystemExit("drop has %d entries, expected %d" % (len(drop_new), len(raw_on) - len(keep_new)))
    return keep_new, drop_new


def selftest():
    # A synthetic layout with the real shape: two blocks, the hand block repeating table names, four columns inserted into both
    # blocks at one position, and one hand-only column. Names must survive; the drop list must be re-indexed, not re-derived.
    added = ["x1", "x2", "x3", "x4"]
    raw_off = ["a", "b", "c", "d", "e", "f", "a", "b", "g"]          # table 0-5, hand 6-8 (a,b repeat, g unique)
    old_mask = {"baseSize": 9, "keep": [0, 1, 2, 3, 4, 5, 8], "drop": [[6, 0], [7, 1]]}
    raw_on = ["a", "b", "x1", "x2", "x3", "x4", "c", "d", "e", "f",   # table 0-9
              "a", "b", "x1", "x2", "x3", "x4", "g"]                 # hand 10-16
    keep, drop = derive(old_mask, raw_off, raw_on, added, table_off=6, table_on=10, insert_at=2)
    assert keep == [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 16], keep
    assert drop == [[10, 0], [11, 1], [12, 2], [13, 3], [14, 4], [15, 5]], drop
    assert len(drop) == len(raw_on) - len(keep), (len(drop), len(raw_on), len(keep))
    print("SELFTEST OK (both blocks grew, names kept, duplicates re-indexed, the four new hand copies dropped)")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--old")
    parser.add_argument("--raw-off", help="the OFF layout's raw V2 names (898): `--mode rawnames` with the flag unset")
    parser.add_argument("--raw", help="the ON layout's raw V2 names (906): `--mode rawnames` with the flag set")
    parser.add_argument("--layout", default="2026-12")
    parser.add_argument("--table-off", type=int, default=417)
    parser.add_argument("--table-on", type=int, default=421)
    parser.add_argument("--added", default="milestone_BUILDER_isInGame,milestone_BUILDER_myProgress,"
                                          "milestone_BUILDER_opponentProgress,milestone_BUILDER_isAustellarPick")
    parser.add_argument("--out", default="")
    parser.add_argument("--selftest", action="store_true")
    args = parser.parse_args()
    if args.selftest:
        selftest()
        return
    for required in ("old", "raw_off", "raw"):
        if not getattr(args, required):
            raise SystemExit("--%s is required" % required)
    old_mask = json.load(open(args.old, encoding="utf-8"))
    if "entries" in old_mask:
        raise SystemExit("the mask already has per-layout entries: pick the entry, not the file")
    raw_off = json.load(open(args.raw_off, encoding="utf-8"))
    raw_on = json.load(open(args.raw, encoding="utf-8"))
    keep, drop = derive(old_mask, raw_off, raw_on, [n.strip() for n in args.added.split(",") if n.strip()],
                        table_off=args.table_off, table_on=args.table_on)
    print("[MASK] %s keep %d of %d (old %d + %d)"
          % (args.layout, len(keep), len(raw_on), len(old_mask["keep"]), len(keep) - len(old_mask["keep"])))
    entry = {"baseSize": len(raw_on), "keep": keep, "drop": drop}
    out = args.out or "v3_mask.json"
    payload = {"entries": {"2026-01": old_mask, args.layout: entry}}
    json.dump(payload, open(out, "w", encoding="utf-8"), indent=0)
    print("[MASK] written " + out)


if __name__ == "__main__":
    main()
