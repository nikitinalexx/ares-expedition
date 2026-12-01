"""Zero the four plan-code columns of a pack, so a corpus trained on it sees the deployment condition.

Why (critic 01/12, section 2.1): the card-rotation packs were generated with `planRandom=true`, so their rows carry all 16
plan codes in the LAST FOUR observation columns. The deployed player runs code 0 (RUN.json sets no planCode), i.e. those
columns are always zero at play. A trio trained on the rotation packs therefore learns a code shortcut it can never use -
a confound on top of the hand masking (L416), and one that could be worth the 2 points that closed the style line.

    py -3 ml/zero_plan_columns.py --packs rot0,rot1 --out-root C:/ares/pack/nocode
    # writes C:/ares/pack/nocode/rot0, ... with the last four columns of every obs file set to 0

The pack's other files are copied untouched: only the observation bytes change, and only the four tail columns.
"""
import argparse
import json
import os
import shutil
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402

COLUMNS = 4  # ObservationBuilder.PLAN_SIZE / PlanCodes.BITS


def zero_pack(source, destination, columns=COLUMNS):
    if os.path.exists(destination):
        raise SystemExit(f"{destination} exists: refusing to overwrite a corpus")
    shutil.copytree(source, destination)
    width = ares_data.open_pack(destination)["obsSize"]
    touched = 0
    for name in os.listdir(destination):
        if not name.endswith(".obs.f16"):
            continue
        path = os.path.join(destination, name)
        rows = os.path.getsize(path) // 2  # f16
        if rows % width:
            raise SystemExit(f"{path}: {rows} values is not a multiple of {width}")
        matrix = np.memmap(path, dtype="<f2", mode="r+", shape=(rows // width, width))
        matrix[:, -columns:] = 0
        matrix.flush()
        del matrix
        touched += 1
    return touched


def verify(pack, columns=COLUMNS):
    """The tail columns must be zero for every row of every type: a silent miss here is the whole defect back again."""
    manifest = ares_data.open_pack(pack)
    width = manifest["obsSize"]
    checked = 0
    for name in os.listdir(pack):
        if not name.endswith(".obs.f16"):
            continue
        path = os.path.join(pack, name)
        rows = os.path.getsize(path) // 2 // width
        matrix = np.memmap(path, dtype="<f2", mode="r", shape=(rows, width))
        tail = np.asarray(matrix[:, -columns:])
        if np.any(tail != 0):
            raise SystemExit(f"{path}: {int(np.count_nonzero(tail))} nonzero tail values")
        checked += int(tail.size)
        del matrix
    return checked


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--packs", required=True, help="comma-separated pack names under --pack-root")
    parser.add_argument("--pack-root", default="C:/ares/pack")
    parser.add_argument("--out-root", default="C:/ares/pack/nocode")
    parser.add_argument("--columns", type=int, default=COLUMNS)
    args = parser.parse_args()

    os.makedirs(args.out_root, exist_ok=True)
    for name in [part.strip() for part in args.packs.split(",") if part.strip()]:
        source = os.path.join(args.pack_root, name)
        destination = os.path.join(args.out_root, name)
        touched = zero_pack(source, destination, args.columns)
        print(f"[NOCODE] {name}: {touched} observation files, last {args.columns} columns zeroed -> {destination}",
              flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
