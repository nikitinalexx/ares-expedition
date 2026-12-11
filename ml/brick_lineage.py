"""Where did a brick really come from? By CONTENT, never by the story in its name.

Why (11/12, L656): I wrote in the ledger that the champion's trio was "three eras of the lineage, accumulated over a chain" - and the
critic hashed the files: `2026-12-09_j117/models/value_1..3` is BYTE-IDENTICAL to `2026-12-04_planmix/models/value_1..3`, i.e. one
training run on three KINDS of corpus, frozen while the player climbed 13 points by other means. The record had the artefacts all
along; nobody looked. This tool makes "where it came from" a hash.

    py -3 ml/brick_lineage.py                       # every bundle under D:/ares/bundles
    py -3 ml/brick_lineage.py --bundles D:/ares/bundles/2026-12-09_j117,D:/ares/bundles/2026-12-04_planmix
    py -3 ml/brick_lineage.py --member value_1      # one member across all bundles
"""
import argparse
import json
import os

ROOT = "D:/ares/bundles"
MEMBERS = ("policy", "value_1", "value_2", "value_3", "phase", "mulligan")


def digest(directory):
    """The exported model's own content hash (weightsSha256), or the policy's per-type hashes concatenated."""
    model = os.path.join(directory, "model.json")
    if os.path.exists(model):
        with open(model, encoding="utf-8") as handle:
            return json.load(handle).get("weightsSha256", "")
    if not os.path.isdir(directory):
        return "(missing)"
    parts = []
    for name in sorted(os.listdir(directory)):
        child = os.path.join(directory, name)
        if os.path.isdir(child):
            parts.append(digest(child))
    return "".join(parts)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundles", default="", help="comma-separated bundle roots (default: every bundle under " + ROOT + ")")
    parser.add_argument("--member", default="", help="only this member (e.g. value_1)")
    parser.add_argument("--root", default=ROOT)
    args = parser.parse_args()
    roots = [part.strip() for part in args.bundles.split(",") if part.strip()] or [
        os.path.join(args.root, name) for name in sorted(os.listdir(args.root))]
    members = [args.member] if args.member else list(MEMBERS)
    rows = []
    for root in roots:
        name = os.path.basename(root.rstrip("\\/"))
        for member in members:
            directory = os.path.join(root, "models", member)
            if not os.path.exists(directory):
                continue
            rows.append((name, member, digest(directory)))

    print("%-32s %-9s %-16s" % ("bundle", "member", "content hash"))
    for name, member, value in rows:
        print("%-32s %-9s %s" % (name, member, value[:16] if value else "(none)"))
    print("\nthe SAME content under different names - a name is not a lineage:")
    groups = {}
    for name, member, value in rows:
        if value and value != "(missing)":
            groups.setdefault((member, value), []).append(name)
    shared = {key: bundles for key, bundles in groups.items() if len(bundles) > 1}
    if not shared:
        print("  (none)")
    for (member, value), bundles in sorted(shared.items()):
        print("  %-9s %s  shared by %s" % (member, value[:16], ", ".join(sorted(bundles))))
    print("\nreading: a member whose hash repeats across bundles was not retrained - the bundles differ elsewhere (policy, phase,")
    print("mulligan, flags), and any claim that the brick 'evolved' must show a DIFFERENT hash.")


if __name__ == "__main__":
    main()
