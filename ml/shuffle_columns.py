"""A PLACEBO pack: the same rows with chosen observation columns permuted across them.

Why (11/12, L681, the owner's objection): adding knowledge of the eleventh milestone cannot make the player worse - at worst it
changes nothing. The fine-tuned member's mirror says otherwise (42.95 % against the champion's 50 %), so before believing that
"the knowledge costs 7 points", the same four columns are trained on data where their relationship with the outcome has been
destroyed by a permutation. If the placebo costs the same, the cost is the PERTURBATION of a critic the search amplifies, not the
knowledge; if the placebo holds 50 %, the learned relationship is actively wrong and that is a finding about the corpus or target.

    py -3 ml/shuffle_columns.py --pack C:/ares/pack/champ12sp8k --out C:/ares/pack/champ12sp8k_shuf --prefix milestone_BUILDER_
"""
import argparse
import json
import os
import shutil
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--prefix", required=True, help="comma-separated column name prefixes to permute")
    parser.add_argument("--names", default="D:/ares/tmp/names_2026-12.json")
    parser.add_argument("--seed", type=int, default=11)
    args = parser.parse_args()

    names = json.load(open(args.names, encoding="utf-8"))
    prefixes = [part.strip() for part in args.prefix.split(",") if part.strip()]
    columns = [index for index, name in enumerate(names) if any(name.startswith(prefix) for prefix in prefixes)]
    if not columns:
        raise SystemExit("no column starts with %s" % prefixes)
    print("permuting columns %s (%s)" % (columns, [names[i] for i in columns]))

    if os.path.isdir(args.out):
        shutil.rmtree(args.out)
    shutil.copytree(args.pack, args.out)
    manifest_path = os.path.join(args.out, "manifest.json")
    manifest = json.load(open(manifest_path, encoding="utf-8"))
    rng = np.random.default_rng(args.seed)
    for decision, info in manifest["types"].items():
        path = os.path.join(args.out, decision + ".obs.f16")
        if not os.path.exists(path) or not info.get("rows"):
            continue
        rows = int(info["rows"])
        # permute the chosen columns ACROSS ROWS, in place: the marginal distribution of each column is unchanged, its
        # relationship with the outcome (and with the rest of the state) is destroyed
        data = np.memmap(path, dtype=np.float16, mode="r+").reshape(rows, len(names))
        for column in columns:
            values = np.array(data[:, column])
            data[:, column] = values[rng.permutation(rows)]
        data.flush()
        del data
        print("  %-20s %d rows permuted" % (decision, rows))
    manifest["shuffledColumns"] = [names[i] for i in columns]
    manifest["shuffledSeed"] = args.seed
    json.dump(manifest, open(manifest_path, "w", encoding="utf-8"), indent=1)
    print("written " + args.out)


if __name__ == "__main__":
    main()
