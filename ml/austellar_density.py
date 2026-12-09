"""How often does the critic ever SEE a live Austellar commitment?

The owner's diagnosis (10/12) is that Austellar is a delayed reward: the +3 TR arrives only when the cued milestone is
completed, rounds after the corporation was taken. A value network can learn that only from states where the commitment is
live - a cube on a milestone (`milestone_*_isAustellarPick`) whose progress is still short of the target. This counts those
states in a pack, per decision type, so the claim "the cue is rare" becomes a number before anyone trains on it.

    py -3 ml/austellar_density.py --pack C:/ares/pack/fresh20k --names D:/ares/tmp/names_now.json
"""
import argparse
import json
import os
import sys

import numpy as np


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--names", default="D:/ares/tmp/names_now.json")
    args = parser.parse_args()

    names = json.load(open(args.names, encoding="utf-8"))
    manifest = json.load(open(os.path.join(args.pack, "manifest.json"), encoding="utf-8"))
    phone = [i for i, name in enumerate(names) if name.endswith("_isAustellarPick")]
    progress = [i for i, name in enumerate(names) if name.endswith("_myProgress")]
    if not phone or not progress:
        raise SystemExit("the names file has no Austellar/progress columns")
    print("%s: %d Austellar columns, %d progress columns" % (args.pack, len(phone), len(progress)))
    print("%-22s %9s %9s %9s %9s" % ("type", "rows", "cube", "live", "live/all"))
    total_rows = total_hit = total_live = 0
    for decision_type, info in manifest["types"].items():
        path = os.path.join(args.pack, decision_type + ".obs.f16")
        if not os.path.exists(path):
            continue
        rows = int(info["rows"])
        obs = np.memmap(path, dtype=np.float16, mode="r").reshape(rows, len(names))
        cube = np.asarray(obs[:, phone], dtype=np.float32) > 0
        cube_any = cube.any(axis=1)
        short = (np.asarray(obs[:, progress], dtype=np.float32) < 0.999).any(axis=1)
        live = cube_any & short
        hit = int(np.count_nonzero(cube_any))
        alive = int(np.count_nonzero(live))
        total_rows += rows
        total_hit += hit
        total_live += alive
        print("%-22s %9d %9d %9d %8.2f%%" % (decision_type, rows, hit, alive, 100.0 * alive / max(rows, 1)))
        del obs
    print("%-22s %9d %9d %9d %8.2f%%" % ("ALL", total_rows, total_hit, total_live,
                                         100.0 * total_live / max(total_rows, 1)))
    print("reading: 'cube' = a milestone carries the Austellar token, 'live' = the token is on a milestone whose progress")
    print("is still short of the target, i.e. the commitment can still pay. If live is a fraction of a percent, the")
    print("critic cannot learn the continuation from a natural corpus and the forced arm is the only source of it.")


if __name__ == "__main__":
    main()
