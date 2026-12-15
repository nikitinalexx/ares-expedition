"""Disk audit: what a corpus costs, what is still PROVENANCE, and what is only leftovers.

BEFORE ANY RUN THAT REFUSES FOR SPACE, RUN THIS (owner, 11/12; METHOD 34): C: held ~200 GiB free before this work and 38 GiB on the
night it mattered, while 186 GiB of packs sat on the two ares volumes and 12.7 GiB of them were EXPERIMENT - already deletable.
The owner's instruction, in full: the ares tree ALWAYS contains a lot that can be deleted; when space is short, look for what can
go FIRST, without being asked - never shrink the experiment. A deletion this tool prints must actually happen (delete_pack
verifies), because a tool that lies about freed bytes makes the next decision on a false number. D: IS NOT FOR NEW WORK (owner, 10/12 and
11/12): its throughput is too low - every new corpus, pack and run writes to C:, and D: having 400 GiB is never a reason to write
there; when C: is short, delete per the classes.

Why (owner, 07/12): free space on C: was ~200 GiB before this work and sits at 60-85 GiB after every cleanup - a floor that keeps
rising, because rule 7 ("pack once, keep the pack, delete the raw") was applied to EVERY experimental world, not just to the
corpora that a frozen brick was trained on. 132 GiB of packs, 22 GiB of raw, 8 GiB of old benchmark output: the audit names the
classes so the answer is a policy, not a manual sweep.

The classes (and why each is safe or not):
  PROVENANCE  a pack referenced by a frozen bundle's `built_from` (a champion's brick was trained on it) -> never delete.
  CLOSED      a pack whose ONLY dependants are branches listed in `ml/closed_branches.json`: the bundles stay frozen, the
              line is closed by a ledger row, and the owner decided on 12/12 that the 160 GiB of provenance of CLOSED lines
              is not a monument - a rejected candidate's corpus is an EXPERIMENT whose row is closed. Deletable with
              `--delete-packs`, and the report names the bundles so the decision can be checked.
  PINNED      a pack an instrument reads as a ruler (`fresh20k` = the gate's common pack, `planflat` = the neutral reference,
              `onpolicy3` = the measured "own play" reference) -> never delete.
  EXPERIMENT  a pack no bundle references and no instrument pins: a closed null, or the corpus of a member that exists -> the
              member keeps the finding, the pack can go (`--delete-packs`).
  RAW         `C:/ares/data/<name>` whose `C:/ares/pack/<name>` exists -> already packed, safe to delete.
  IN PROGRESS a data dir with no pack yet.

    py -3 ml/disk_audit.py                 # report only
    py -3 ml/disk_audit.py --apply         # delete RAW dirs that are already packed
    py -3 ml/disk_audit.py --apply --delete-packs   # also delete EXPERIMENT packs
"""
import argparse
import glob
import json
import os
import shutil
import time

BUNDLES = "D:/ares/bundles"
# EVERY BUNDLE ROOT (12/12): new work goes on C: (the owner's rule), so the frozen bundles live on C: while the old ones live on
# D: - and the audit scanned only D:, which made the corpus of the newly frozen candidate look like an EXPERIMENT. A provenance
# classifier that misses a root proposes deletions of provenance, which is the worst failure this tool can have.
BUNDLE_ROOTS = [path for path in ("D:/ares/bundles", "C:/ares/bundles") if os.path.isdir(path)]
PACK = "C:/ares/pack"
# THE HOLE THE CRITIC FOUND (11/12): this audit scanned one root, so a pack written to another volume escaped rule 7 entirely -
# and pack_merge judges free space on the --out volume, so writing to D: (which has 430 GiB) is the natural next move. Every
# root is audited; a missing root is skipped, not an error.
PACK_ROOTS = [path for path in ("C:/ares/pack", "D:/ares/pack") if os.path.isdir(path)]
DATA = "C:/ares/data"
TMP = "C:/ares/tmp"
# The RULERS only: the gate's common pack, the neutral reference, the measured own-play pack, the base corpus every mix uses.
# A champion's world is protected through provenance (it prefixes its mix), not by being listed here - the old list named
# `phaseworld4`, which would have made the NEXT champion's world deletable (review 9).
PINNED = {"fresh20k", "planflat", "onpolicy3", "it3",
          # THE GATE PACKS BY WIDTH (12/12): `league_run.gate_pack_for` reads `curr7net` for a 1260 candidate and
          # `champ1282sp` for 1282. They are rulers, not provenance of a line, and deleting one silently disables the gate
          # for a whole width - the class of failure this file exists to prevent.
          "curr7net", "champ1282sp",
          # 12/12: the FOREIGN 1282 ruler (1 000 games of the served player against NETWORK) - the only 1282 pack that a
          # candidate's own generator did not write, so it judges instead of licensing.
          "served_net1282",
          # 13/12: THE ZERO SEED (`docs/PLAN_ZERO.md`) - the from-scratch lineage's first corpus, and for a while its ONLY
          # provenance: no bundle references it until cycle 1's bricks exist, so the classifier would read it as an
          # EXPERIMENT and propose deleting the lineage's own seed (the worst failure this tool can have). It stays for the
          # life of the lineage; when the lineage closes, it moves to `closed_branches.json`, not to this list.
          "seed_zero",
          # 15/12 (critic round 8): `world_ps0` is the surviving component of the merge `world_c8` that the current best
          # trio's `v_world`, phase and policy were trained on (the merge itself was deleted as a mix) - its metrics name
          # the deleted merge, so the provenance class read it as EXPERIMENT and `--delete-packs` would have removed the
          # best player's own world. Pinned for the life of the lineage.
          "world_ps0"}
CLOSED_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "closed_branches.json")


def pack_owners():
    """pack -> the FROZEN BUNDLES whose bricks were trained on it (bundle names, not member dirs).

    `referenced_packs` answers "is there any dependant"; this answers "which", because a pack of a CLOSED branch (a rejected
    candidate, a measured null) is deletable while a pack of a bundle that is still played is not - and the difference is a
    list of names, not a boolean (owner, 12/12).
    """
    owners = {}
    for root in BUNDLE_ROOTS:
        for run in glob.glob(os.path.join(root, "*", "RUN.json")):
            bundle = os.path.basename(os.path.dirname(run))
            try:
                data = json.load(open(run, encoding="utf-8-sig"))
            except Exception:  # noqa: BLE001
                continue
            members = []
            for value in data.get("built_from", {}).values():
                members.extend(value if isinstance(value, list) else [value])
            for member in members:
                if not isinstance(member, str):
                    continue
                metrics = os.path.join(member, "train_metrics.json")
                if not os.path.exists(metrics):
                    continue
                try:
                    blob = json.load(open(metrics, encoding="utf-8-sig"))
                except Exception:  # noqa: BLE001
                    continue
                for raw in str(blob.get("data", "")).split(","):
                    raw = raw.strip().replace("\\", "/")
                    if "/pack/" in raw:
                        owners.setdefault(raw.rsplit("/pack/", 1)[1].split("/")[0], set()).add(bundle)
    for name in list(owners):
        if name.endswith("mix"):
            owners.setdefault(name[:-3], set()).update(owners[name])
    return owners


def closed_branches():
    """The bundles whose line is closed BY A LEDGER ROW and whose corpora the owner has released (12/12)."""
    if not os.path.exists(CLOSED_FILE):
        return set()
    try:
        return set(json.load(open(CLOSED_FILE, encoding="utf-8")))
    except Exception:  # noqa: BLE001 - a broken list must not silently close everything
        return set()


def size(path):
    total = 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(root, name))
            except OSError:
                pass
    return total


def referenced_packs():
    """Every pack a frozen brick was TRAINED ON: read from each member's `train_metrics.json`.

    The first version of this function looked at `built_from` in RUN.json, which holds MODEL directories, so it found zero
    provenance and would have proposed 103 GiB of deletions - including the corpus of the deployed value member. The chain is
    bundle -> member dir -> `train_metrics.json.data` -> pack (a comma-separated list for ensembles).
    """
    members = set()
    runs = []
    for root in BUNDLE_ROOTS:
        runs.extend(glob.glob(os.path.join(root, "*", "RUN.json")))
    for run in runs:
        try:
            data = json.load(open(run, encoding="utf-8-sig"))
        except Exception:  # noqa: BLE001 - an unreadable bundle is reported by other tools, not here
            continue
        for value in data.get("built_from", {}).values():
            items = value if isinstance(value, list) else [value]
            for item in items:
                if isinstance(item, str):
                    members.add(item.replace("\\", "/").rstrip("/"))
    keep = {}
    for member in members:
        metrics = os.path.join(member, "train_metrics.json")
        if not os.path.exists(metrics):
            continue
        try:
            data = json.load(open(metrics, encoding="utf-8-sig")).get("data", "")
        except Exception:  # noqa: BLE001
            continue
        for raw in str(data).split(","):
            raw = raw.strip().replace("\\", "/")
            if "/pack/" in raw:
                name = raw.rsplit("/pack/", 1)[1].split("/")[0]
                keep.setdefault(name, []).append(os.path.basename(member))
    # A mix is built from a world + a base corpus (`phaseworld4mix` = `phaseworld4` + `it3`), and rule 7 deletes the mix once
    # its member exists - so the WORLD is the only way back to a frozen brick's corpus and must count as provenance too. The
    # project names that pair by convention (`<world>mix`); this reads the convention, and the printout shows the member.
    for name in list(keep):
        if name.endswith("mix"):
            keep.setdefault(name[:-3], keep[name])
    return keep


def resolve_pack_root(name, roots=None):
    """The root a pack actually lives under (deletion must use it, not the first root).

    Why (11/12, the critic's catch on L674): `--delete-packs` resolved every path against the hard-coded first root, so a pack on
    another volume was classified, printed as deletable and left in place - a guard that could not fire.
    """
    roots = list(roots or PACK_ROOTS)
    for candidate in roots:
        if os.path.isdir(os.path.join(candidate, name)):
            return candidate
    return roots[0] if roots else PACK


def delete_pack(name, roots=None):
    """Delete a pack from the root it actually lives under, and FAIL if it is still there.

    Why (11/12, found while exercising the guard): `--delete-packs` printed "deleted experiment policy_it7" and left the 5.8 GiB
    on D: - the helper that resolves the root existed but the call still used the hard-coded `PACK`, and `rmtree(ignore_errors=True)`
    swallowed the result. A tool that reports a deletion it did not perform is worse than one that does nothing, because the next
    decision is taken on a false number.
    """
    root = resolve_pack_root(name, roots)
    target = os.path.join(root, name)
    if not os.path.isdir(target):
        return None
    shutil.rmtree(target)
    if os.path.isdir(target):
        raise SystemExit("the pack %s is still at %s after the deletion - refusing to report a freed byte" % (name, target))
    return target


def free_gib(letter):
    try:
        import ctypes
        value = ctypes.c_ulonglong(0)
        ctypes.windll.kernel32.GetDiskFreeSpaceExW(ctypes.c_wchar_p(letter + ":\\"), None, None, ctypes.byref(value))
        return value.value / 2 ** 30
    except Exception:  # noqa: BLE001
        return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--delete-packs", action="store_true")
    parser.add_argument("--min-age-days", type=float, default=1.0,
                        help="an EXPERIMENT pack younger than this may belong to a running cell; keep it")
    parser.add_argument("--i-know-it-is-fresh", action="store_true",
                        help="allow --min-age-days below 1. LOWERING THE COOLING-OFF IS HOW A 3-HOUR-OLD CORPUS WAS DELETED "
                             "(07/12, L558): the caller world was removed to free space and the owner asked for exactly that "
                             "corpus two hours later, so it had to be regenerated for 2 hours")
    args = parser.parse_args()
    if args.apply and args.min_age_days < 1.0 and not args.i_know_it_is_fresh:
        raise SystemExit("refusing to delete packs younger than a day: a fresh corpus may be needed by a question asked the "
                         "same day (L558 - the caller world was deleted 2 hours before the owner asked for it). Pass "
                         "--i-know-it-is-fresh to override, or delete older packs first.")

    keep = referenced_packs()
    owners = pack_owners()
    closed = closed_branches()
    packs = {}
    pack_dirs = []
    for root in PACK_ROOTS:
        pack_dirs.extend(glob.glob(os.path.join(root, "*")))
    for path in sorted(pack_dirs):
        if os.path.isdir(path):
            packs[os.path.basename(path)] = (path, size(path))

    classes = {"MIX": [], "PROVENANCE": [], "CLOSED": [], "PINNED": [], "EXPERIMENT": []}
    for name, (path, bytes_) in packs.items():
        age = (time.time() - os.path.getmtime(path)) / 86400.0
        if name.endswith("mix") and name not in keep:
            # rule 7: a mix is deleted as soon as the member it trained exists. `planmix` is a corpus in its own right (the
            # deployed value member was trained on it) and is protected by provenance like any other corpus.
            classes["MIX"].append((name, bytes_, age, "rule 7: member exists"))
        elif name in PINNED:
            classes["PINNED"].append((name, bytes_, age, "instrument or a frozen champion's world"))
        elif name in keep:
            dependants = owners.get(name, set())
            if dependants and not (dependants - closed):
                classes["CLOSED"].append((name, bytes_, age, ",".join(sorted(dependants))[:70]))
            else:
                classes["PROVENANCE"].append((name, bytes_, age, ",".join(keep[name])[:60]))
        else:
            classes["EXPERIMENT"].append((name, bytes_, age, "no frozen brick was trained on it"))

    raws = []
    # The raw roots (13/12, Review 33 finding 15): the seed's raw lived in `C:/ares/spl/seed_zero` - 43.5 GiB, the largest
    # object of the zero flow - and `DATA` alone never saw it, so the audit printed "RAW: 0.0 GiB" the day the flow's own
    # corpus was the thing to delete. A root that does not exist is skipped, as everywhere else in this file.
    for root in (DATA, "C:/ares/spl"):
        for path in sorted(glob.glob(os.path.join(root, "*"))):
            if not os.path.isdir(path):
                continue
            name = os.path.basename(path)
            packed = any(os.path.isdir(os.path.join(pack_root, name)) for pack_root in PACK_ROOTS)
            raws.append((name, size(path), packed))

    gb = 2 ** 30
    print("free: C: %.1f GiB, D: %.1f GiB" % (free_gib("C") or 0, free_gib("D") or 0))
    for label, rows in classes.items():
        total = sum(row[1] for row in rows) / gb
        print("\n%s: %d packs, %.1f GiB" % (label, len(rows), total))
        for name, bytes_, age, note in sorted(rows, key=lambda row: -row[1]):
            print("  %-24s %7.1f GiB  %5.1f d  %s" % (name, bytes_ / gb, age, note))

    raw_total = sum(row[1] for row in raws if row[2]) / gb
    print("\nRAW: %d dirs, %.1f GiB total, %.1f GiB already packed" % (
        len(raws), sum(row[1] for row in raws) / gb, raw_total))
    for name, bytes_, packed in sorted(raws, key=lambda row: -row[1]):
        print("  %-24s %7.1f GiB  %s" % (name, bytes_ / gb, "PACKED (safe)" if packed else "in progress"))
    tmp_total = size(TMP) / gb if os.path.isdir(TMP) else 0.0
    print("\nTMP: %.1f GiB of experiment output" % tmp_total)

    if args.apply:
        freed = 0.0
        for root in (DATA, "C:/ares/spl"):
            for path in sorted(glob.glob(os.path.join(root, "*"))):
                if not os.path.isdir(path):
                    continue
                name = os.path.basename(path)
                if any(os.path.isdir(os.path.join(pack_root, name)) for pack_root in PACK_ROOTS):
                    # METHOD 34 (L548): a deletion must not swallow the failure and must not report a size it did not free -
                    # `size()` AFTER `rmtree` reads 0, and `ignore_errors=True` printed "deleted" for a live directory. The
                    # pack path has this guard; the raw path, newly extended to a second root, did not (Review 34, E.1).
                    bytes_ = size(path)
                    shutil.rmtree(path)
                    if os.path.exists(path):
                        raise SystemExit("raw %s is still there after the delete" % path)
                    freed += bytes_ / gb
                    print("deleted raw %s (%.2f GiB)" % (name, bytes_ / gb))
        if args.delete_packs:
            index_path = os.path.join(PACK_ROOTS[0], "deleted_packs.json")
            # THE PACK'S OWN ROOT (11/12): deletion used the first root only, so a D: pack was classified EXPERIMENT, printed
            # as deletable and never touched - a guard half fixed is a guard that cannot fire.
            pack_root = resolve_pack_root
            index = {}
            if os.path.exists(index_path):
                try:
                    index = json.load(open(index_path, encoding="utf-8"))
                except Exception:  # noqa: BLE001 - a corrupt index is rebuilt, not fatal
                    index = {}
            for label in ("MIX", "EXPERIMENT", "CLOSED"):
                for name, bytes_, age, _note in classes[label]:
                    if age >= args.min_age_days:
                        ingredients = [name[:-3], "it3"] if name.endswith("mix") else []
                        removed = delete_pack(name)
                        if removed is None:
                            print("NOT PRESENT (nothing deleted): %s" % name)
                            continue
                        freed += bytes_ / gb
                        index[name] = {"deleted": time.strftime("%Y-%m-%d %H:%M"), "class": label,
                                       "ingredients": ingredients, "gib": round(bytes_ / gb, 1)}
                        print("deleted %s %s (ingredients: %s)" % (label.lower(), name, ", ".join(ingredients) or "-"))
            json.dump(index, open(index_path, "w", encoding="utf-8"), indent=1)
        print("freed %.1f GiB -> C: %.1f GiB free" % (freed, free_gib("C") or 0))


if __name__ == "__main__":
    main()
