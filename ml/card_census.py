"""Which cards does a corpus ever BUILD? (the owner's question: where does the player learn the cards it never plays?)

Reads the BUILD_CARD rows of a candidates pack, counts the chosen card ids, maps ids to class names from `CardFactory`,
and prints the cards that are never built plus the share of builds in the long tail. This is the card-level counterpart of
`ml/action_coverage.py`: coverage says "the menu is used", this says "which cards are ever chosen out of 268".

    py -3 ml/card_census.py --pack C:/ares/pack/fresh_cand [--pack C:/ares/pack/tree10k_cand]
"""
import argparse
import glob
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402

ROOT = os.path.dirname(HERE)
FACTORY = os.path.join(ROOT, "src", "main", "java", "com", "terraforming", "ares", "services", "CardFactory.java")


def id_to_name():
    text = open(FACTORY, encoding="utf-8", errors="ignore").read()
    result = {}
    for name, ident in re.findall(r"new\s+(\w+)\s*\(\s*(\d+)\s*\)", text):
        result.setdefault(int(ident), name)
    return result


def census(pack):
    manifest = ares_data.open_pack(pack)
    if "BUILD_CARD" not in manifest["types"]:
        print(f"{pack}: no BUILD_CARD")
        return None
    data = ares_data.open_packed_type(pack, "BUILD_CARD", manifest)
    if "chosen" not in data:
        raise SystemExit(f"{pack}: packed without --candidates, the census needs the chosen index")
    chosen = np.asarray(data["chosen"])
    ids = data["ids"]
    values = np.empty(len(chosen), dtype=np.int64)
    for start in range(0, len(chosen), 4096):
        block = np.arange(start, min(start + 4096, len(chosen)))
        rows = ids[block]
        values[block] = rows[np.arange(len(block)), chosen[block]]
    values = values[values != 0xFFFF]
    unique, counts = np.unique(values, return_counts=True)
    return unique, counts, int(manifest["types"]["BUILD_CARD"]["rows"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", action="append", required=True)
    args = parser.parse_args()
    names = id_to_name()
    pool = set(names)
    print(f"CardFactory: {len(pool)} card ids")
    for pack in args.pack:
        found = census(pack)
        if found is None:
            continue
        unique, counts, rows = found
        built = set(int(x) for x in unique)
        never = sorted(pool - built)
        total = int(counts.sum())
        order = np.argsort(-counts)
        print(f"\n{pack}: {rows} BUILD_CARD rows, {total} builds, {len(built)} distinct cards built, "
              f"{len(never)} of {len(pool)} never built")
        top = [(int(unique[i]), names.get(int(unique[i]), "?"), int(counts[i])) for i in order[:10]]
        print("  most built: " + ", ".join(f"{n} ({c})" for _, n, c in top))
        if never:
            print("  never built: " + ", ".join(names[i] for i in never[:40]) +
                  (f" ... (+{len(never) - 40})" if len(never) > 40 else ""))
        share_tail = float(np.sort(counts)[:-20].sum() / total) if len(counts) > 20 else 1.0
        print(f"  share of builds outside the 20 most-built cards: {share_tail:.2f}")


if __name__ == "__main__":
    main()
