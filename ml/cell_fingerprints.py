"""Two different bundles cannot play the same games: an identical cell fingerprint is a self-mirror.

Why (11/12, L659): `bundle_value` truncated every ensemble to its first three members, so the three deployment cells (the base's trio
plus fresh members) all played the base against itself. The tell was in the artefacts: three cells with DIFFERENT member lists and
byte-identical results (aScore 0.493000, 976/1004/20, avgTurns 23.66). Nothing looked. This tool looks: it reads every cell's
`cand-vs-opp.json` and its `members-*.json`, and reports any pair of cells whose results are identical while their enemy lists differ.

    py -3 ml/cell_fingerprints.py --root C:/ares/tmp/member_ablation
    py -3 ml/cell_fingerprints.py --root C:/ares/tmp --recursive
"""
import argparse
import glob
import json
import os


def fingerprint(cell_json):
    with open(cell_json, encoding="utf-8") as handle:
        data = json.load(handle)
    return (data.get("games"), data.get("aWins"), data.get("bWins"), data.get("draws"),
            round(float(data.get("avgTurns", 0)), 4))


def members_of(cell_dir):
    path = os.path.join(cell_dir, "members-cand-vs-opp.json")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    value = []
    for key in ("cand", "opp"):
        entry = data.get(key) or {}
        value.append((entry.get("value", ""), entry.get("phase", "")))
    return tuple(value)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--recursive", action="store_true")
    args = parser.parse_args()
    pattern = "**/cand-vs-opp.json" if args.recursive else "*/cand-vs-opp.json"
    cells = []
    for path in glob.glob(os.path.join(args.root, pattern), recursive=args.recursive):
        members = members_of(os.path.dirname(path))
        cells.append((os.path.dirname(path), fingerprint(path), members))
    if not cells:
        raise SystemExit("no cells under " + args.root)
    print("%d cells under %s" % (len(cells), args.root))
    groups = {}
    for directory, prints, members in cells:
        groups.setdefault(prints, []).append((directory, members))
    suspects = 0
    for prints, entries in groups.items():
        if len(entries) < 2:
            continue
        distinct = {members for _, members in entries}
        if len(distinct) > 1:
            suspects += 1
            print("\nIDENTICAL RESULTS WITH DIFFERENT MEMBERS - a self-mirror or a truncated ensemble:")
            for directory, members in entries:
                print("  %-60s %s" % (directory, members))
            print("  fingerprint: games %s, wins %s/%s, draws %s, turns %s" % prints)
    print("\n%d suspect group(s)" % suspects)
    print("reading: identical results across different bundles are never a coincidence - either the same models were loaded (a")
    print("truncated or overridden member list) or the cell did not run the candidate it names.")


if __name__ == "__main__":
    main()
