"""Score several critics on ONE pack: the only fair quality comparison (L645/L656).

Why (11/12): I compared AUCs measured on different corpora (0.922/0.934 against 0.912/0.911) and drew a quality claim from them, while
the ledger says cross-corpus AUC is not a comparison. The critic then measured all six models on one foreign pack and got the honest
numbers (base 0.615/0.591/0.584, fresh 0.574/0.568/0.558). This tool makes that a command.

    py -3 ml/common_pack_score.py --pack C:/ares/pack/curr8sp --types PICK_PHASE,BUILD_CARD \
        --models D:/ares/bundles/2026-12-10_j117_remap/models/value_1,C:/ares/runs/value/2026-12-11_curr8sp_s1
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from critic_probe import load_model  # noqa: E402
from train_value import numpy_forward  # noqa: E402


def rows_of(pack, names, types, limit, rng):
    manifest = json.load(open(os.path.join(pack, "manifest.json"), encoding="utf-8"))
    parts, margins = [], []
    for decision in types:
        info = manifest["types"].get(decision)
        path = os.path.join(pack, decision + ".obs.f16")
        if not info or not os.path.exists(path) or info["rows"] == 0:
            continue
        obs = np.memmap(path, dtype=np.float16, mode="r").reshape(int(info["rows"]), len(names))
        with np.load(os.path.join(pack, decision + ".lab.npz")) as labels:
            margin = labels["margin"]
        take = np.arange(info["rows"]) if info["rows"] <= limit else rng.choice(info["rows"], limit, replace=False)
        parts.append(np.asarray(obs[take], dtype=np.float32))
        margins.append(margin[take])
        del obs
    if not parts:
        raise SystemExit("no rows in " + pack + " for " + ", ".join(types))
    return np.concatenate(parts), np.concatenate(margins)


def auc_of_prediction(prediction, margin):
    # the same convention as train_value: labels are the sign of the margin (a draw counts half)
    labels = np.where(margin > 0, 1.0, np.where(margin < 0, 0.0, 0.5))
    order = np.argsort(prediction)
    ranks = np.empty(len(prediction))
    ranks[order] = np.arange(1, len(prediction) + 1)
    positive = labels > 0.5
    n_pos, n_neg = int(positive.sum()), int((~positive & (labels < 0.5)).sum())
    if not n_pos or not n_neg:
        return float("nan")
    return float((ranks[positive].sum() - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--models", required=True)
    parser.add_argument("--names", default="D:/ares/tmp/names_2026-12.json")
    parser.add_argument("--types", default="PICK_PHASE,BUILD_CARD,DRAFT_CARDS")
    parser.add_argument("--rows", type=int, default=20000)
    parser.add_argument("--seed", type=int, default=3)
    args = parser.parse_args()
    names = json.load(open(args.names, encoding="utf-8"))
    rng = np.random.default_rng(args.seed)
    obs, margin = rows_of(args.pack, names, [t.strip() for t in args.types.split(",") if t.strip()], args.rows, rng)
    target = np.clip(margin / 20.0, -3.0, 3.0)
    print("%s: %d rows from %s" % (args.pack, len(obs), ", ".join(args.types.split(","))))
    print("%-56s %8s %8s" % ("model", "R2", "AUC"))
    for directory in [d.strip() for d in args.models.split(",") if d.strip()]:
        meta, params = load_model(directory)
        if meta["obsSize"] != len(names):
            raise SystemExit("%s is %d wide, the pack is %d - another layout" % (directory, meta["obsSize"], len(names)))
        prediction = np.array([numpy_forward(params, meta["clip"], row) for row in obs], dtype=np.float64)
        ss_res = float(((prediction - target) ** 2).sum())
        ss_tot = float(((target - target.mean()) ** 2).sum())
        r2 = 1.0 - ss_res / ss_tot if ss_tot else float("nan")
        print("%-56s %8.4f %8.4f" % (os.path.basename(os.path.dirname(directory)) + "/" + os.path.basename(directory),
                                     r2, auc_of_prediction(prediction, margin)))
    print("\nreading: two conditions, both necessary - the SAME rows, and a pack FOREIGN to every model compared (a critic on its own")
    print("training corpus reads its leakage, not its quality: curr8sp's member scores 0.789 R2 on curr8sp against the base's 0.641).")
    print("A critic's train_metrics number was measured on its own corpus and says nothing about this one (L645/L656).")


if __name__ == "__main__":
    main()
