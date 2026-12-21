"""Repair stale cross-type `keep` masks in existing packs after L1298 (missing seat in dedup key).

The pack files store every raw decision row in `<TYPE>.obs.f16` and `<TYPE>.lab.npz`; only the labels' `keep` mask was
computed with the buggy (game, step) key that dropped legitimate rows from the other seat (DecisionLogs assigns `step`
per player). This script recomputes the exact mask with the fixed (game, seat, step) key from the stored labels, updates
only `keep` in each `.lab.npz` and `manifest.json`'s `duplicateRows`, and verifies row counts/identities. No raw corpus is
needed. Usage:
    py -3 ml/repair_pack_keep.py --packs C:/ares/pack/pack1,C:/ares/pack/pack2
"""
import argparse
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pack_dataset  # noqa: E402


def repair(pack):
    manifest_path = os.path.join(pack, "manifest.json")
    with open(manifest_path, encoding="utf-8") as handle:
        manifest = json.load(handle)
    order = list(manifest["types"].keys())
    labels = {}
    for t in order:
        path = os.path.join(pack, f"{t}.lab.npz")
        with np.load(path) as data:
            labels[t] = {key: np.asarray(data[key]) for key in data.files}
    dedup_order = [t for t in order if t != "AFTERSTATE"]
    dedup_keep = pack_dataset.dedup_keep_mask(labels, dedup_order)
    dropped = int(len(dedup_keep) - dedup_keep.sum())
    offset = 0
    before_keep = 0
    after_keep = 0
    for t in order:
        rows = int(manifest["types"][t]["rows"])
        lab = labels[t]
        if len(lab["keep"]) != rows:
            raise SystemExit(f"{pack}/{t}: lab rows {len(lab['keep'])} != manifest rows {rows}")
        before_keep += int(lab["keep"].sum())
        new_keep = np.ones(rows, dtype=bool) if t == "AFTERSTATE" else dedup_keep[offset:offset + rows].copy()
        offset += rows
        after_keep += int(new_keep.sum())
        lab["keep"] = new_keep
        np.savez(os.path.join(pack, f"{t}.lab.npz"), **lab)
    if offset != len(dedup_keep):
        raise SystemExit(f"{pack}: offset {offset} != dedup length {len(dedup_keep)}")
    manifest["duplicateRows"] = dropped
    manifest["keepRepair"] = {"reason": "L1298 dedup key includes seat", "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                              "oldKept": before_keep, "newKept": after_keep, "dropped": dropped}
    with open(manifest_path, "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=1)
    print(f"{pack}: rows {after_keep + dropped} kept {before_keep} -> {after_keep} (restored {after_keep - before_keep}, dropped {dropped})")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--packs", required=True, help="comma-separated pack directories")
    args = parser.parse_args()
    for pack in [p.strip() for p in args.packs.split(",") if p.strip()]:
        if not os.path.isfile(os.path.join(pack, "manifest.json")):
            raise SystemExit(f"not a pack: {pack}")
        repair(pack)


if __name__ == "__main__":
    main()
