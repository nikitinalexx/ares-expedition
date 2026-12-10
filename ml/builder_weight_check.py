"""Do the new bricks USE BUILDER, or are the four columns four zeros?

The whole point of the layout batch is that the value function can see the eleventh milestone. A remapped brick carries exactly zero
weight there by construction; a brick TRAINED on a new-layout corpus should not. This reads the exported first layer and reports the
norm of the four BUILDER columns against the distribution of all column norms - a silent zero is the one thing that would make the
whole lineage "the champion plus four zeros".

    py -3 ml/builder_weight_check.py --models D:/ares/bundles/2026-12-11_trio1/models/value_1,C:/ares/runs/value/2026-12-11_trio1/from_pack_0,...
"""
import argparse
import json
import sys
import os

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from critic_probe import load_model  # noqa: E402

NAMES = 'D:/ares/tmp/names_2026-12.json'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", required=True, help="comma-separated model directories")
    parser.add_argument("--names", default=NAMES)
    args = parser.parse_args()
    names = json.load(open(args.names, encoding="utf-8"))
    if len(names) != 1260:
        raise SystemExit("the names file is %d wide, expected the 2026-12 layout (1260)" % len(names))
    builder = [i for i, name in enumerate(names) if name.startswith("milestone_BUILDER_")]
    if len(builder) != 4:
        raise SystemExit("BUILDER's four columns are not in the names file: %s" % builder)
    print("BUILDER columns: %s (%s)" % (builder, [names[i] for i in builder]))
    print("%-52s %8s %8s %8s" % ("model", "norm", "median", "p99"))
    for directory in [d.strip() for d in args.models.split(",") if d.strip()]:
        meta, params = load_model(directory)
        if params["w1"].shape[1] != len(names):
            raise SystemExit("%s: w1 is %d wide, the layout is %d" % (directory, params["w1"].shape[1], len(names)))
        norms = np.linalg.norm(params["w1"], axis=0)
        selected = norms[builder]
        print("%-52s %8.4f %8.4f %8.4f" % (os.path.basename(directory), selected.mean(), np.median(norms),
                                           np.percentile(norms, 99)))
        print("   per column: " + ", ".join("%.4f" % value for value in selected))
    print("\nreading: a trained brick's BUILDER columns should look like ordinary columns (within the bulk of the distribution); a")
    print("remapped brick's four are exactly 0.0 - that is the difference this check measures.")


if __name__ == "__main__":
    main()
