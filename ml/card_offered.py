"""Which cards are OFFERED and which are BUILT (the owner's coverage question, measured).

Extends `card_census.py`: per card id, how many times it appeared in a BUILD_CARD menu (offered) and how many times it was
chosen (built). Prints the cards with >= N offers and zero builds - the ones a critic trained on this corpus can never
learn - and the coverage of the played pool.

`action_coverage.py` watches whether a decision TYPE uses its menu; this watches the CATALOGUE. Both are needed: the menu
can be well used while three quarters of the builds are the same twenty cards.

    py -3 ml/card_offered.py --pack C:/ares/pack/fresh_cand --pack C:/ares/pack/gate_off_cand --min-offers 20
"""
import argparse
import json
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402

ROOT = os.path.dirname(HERE)
FACTORY = os.path.join(ROOT, "src", "main", "java", "com", "terraforming", "ares", "services", "CardFactory.java")
PLAYABLE = os.path.join(ROOT, "src", "main", "java", "com", "terraforming", "ares", "services", "agent",
                        "PlayableCards.java")


def id_to_name():
    text = open(FACTORY, encoding="utf-8", errors="ignore").read()
    result = {}
    for name, ident in re.findall(r"new\s+(\w+)\s*\(\s*(\d+)\s*\)", text):
        result.setdefault(int(ident), name)
    return result


def playable_names():
    text = open(PLAYABLE, encoding="utf-8", errors="ignore").read()
    return re.findall(r"(\w+)\.class", text)


def census(pack):
    manifest = ares_data.open_pack(pack)
    data = ares_data.open_packed_type(pack, "BUILD_CARD", manifest)
    if "chosen" not in data:
        raise SystemExit(f"{pack}: packed without --candidates")
    chosen = np.asarray(data["chosen"])
    count = np.asarray(data["count"])
    ids = data["ids"]
    offered = {}
    built = {}
    for start in range(0, len(chosen), 2048):
        block = np.arange(start, min(start + 2048, len(chosen)))
        rows = ids[block]
        for local, row_index in enumerate(block):
            n = int(count[row_index])
            for cid in rows[local][:n]:
                cid = int(cid)
                if cid == 0xFFFF:
                    continue
                offered[cid] = offered.get(cid, 0) + 1
            pick = int(rows[local][int(chosen[row_index])])
            if pick != 0xFFFF:
                built[pick] = built.get(pick, 0) + 1
    return offered, built


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", action="append", required=True)
    parser.add_argument("--min-offers", type=int, default=20)
    parser.add_argument("--out", default="")
    parser.add_argument("--combine", action="store_true", help="merge all packs into one census")
    args = parser.parse_args()

    names = id_to_name()
    pool = playable_names()
    playable_ids = {cid for cid, name in names.items() if name in pool}
    if getattr(args, "combine", False):
        merged_offered, merged_built = {}, {}
        for pack in args.pack:
            offered, built = census(pack)
            for cid, count in offered.items():
                merged_offered[cid] = merged_offered.get(cid, 0) + count
            for cid, count in built.items():
                merged_built[cid] = merged_built.get(cid, 0) + count
        covered = [cid for cid in playable_ids if merged_built.get(cid, 0) > 0]
        dead = sorted((cid for cid in playable_ids
                       if merged_offered.get(cid, 0) >= args.min_offers and merged_built.get(cid, 0) == 0),
                      key=lambda cid: -merged_offered.get(cid, 0))
        print(f"\nCOMBINED {len(args.pack)} packs")
        print(f"  playable {len(playable_ids)}, built at least once {len(covered)}, never built with >= "
              f"{args.min_offers} offers: {len(dead)}")
        conversions = {cid: merged_built.get(cid, 0) / merged_offered[cid]
                       for cid in playable_ids if merged_offered.get(cid, 0) >= 50}
        if conversions:
            values = np.asarray(list(conversions.values()))
            lo = float(np.percentile(values, 25))
            gap = sorted((cid for cid, c in conversions.items() if c <= lo), key=lambda cid: -merged_offered[cid])
            print(f"  gap quadrant (bottom quartile <= {lo:.2f}): {len(gap)} cards")
        return

    result = {}
    for pack in args.pack:
        offered, built = census(pack)
        total_built = sum(built.values())
        covered = [cid for cid in playable_ids if built.get(cid, 0) > 0]
        dead = sorted((cid for cid in playable_ids
                       if offered.get(cid, 0) >= args.min_offers and built.get(cid, 0) == 0),
                      key=lambda cid: -offered.get(cid, 0))
        print(f"\n{pack}")
        print(f"  playable cards {len(playable_ids)}, built at least once {len(covered)}, "
              f"never built with >= {args.min_offers} offers: {len(dead)}")
        for cid in dead[:15]:
            print(f"    {names.get(cid, cid):32s} offered {offered[cid]:6d}  built 0")
        top = sorted(built.items(), key=lambda kv: -kv[1])[:10]
        print("  most built: " + ", ".join(f"{names.get(c, c)} ({n})" for c, n in top))
        tail = [cid for cid in playable_ids if built.get(cid, 0) > 0]
        counts = np.asarray([built[cid] for cid in tail])
        top_share = sum(n for _, n in top) / max(1, total_built)
        print(f"  top-10 share of builds: {top_share:.2f}; "
              f"median builds per covered card: {np.median(counts):.0f}")
        # The decision gap: cards OFFERED often and BUILT rarely. The exposure gap (offered rarely) is a draw/deck fact
        # and cannot be nudged; the decision gap is a choice the generator makes, so it is the style-arm target.
        conversions = {cid: built.get(cid, 0) / offered[cid] for cid in playable_ids if offered.get(cid, 0) >= 50}
        if conversions:
            values = np.asarray(list(conversions.values()))
            lo = float(np.percentile(values, 25))
            gap = sorted((cid for cid, c in conversions.items() if c <= lo),
                         key=lambda cid: -offered[cid])
            print(f"  decision gap (offered >= 50, conversion in the bottom quartile <= {lo:.2f}): {len(gap)} cards")
            for cid in gap[:12]:
                print(f"    {names.get(cid, cid):32s} offered {offered[cid]:6d}  built {built.get(cid, 0):5d}  "
                      f"conversion {conversions[cid]:.3f}")
        result[pack] = {"covered": len(covered), "dead": [names.get(c, str(c)) for c in dead],
                        "top10_share": top_share,
                        "gap": [names.get(c, str(c)) for c in (gap if conversions else [])]}
    if args.out:
        json.dump(result, open(args.out, "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
