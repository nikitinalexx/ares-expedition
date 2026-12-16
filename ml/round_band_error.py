"""Is the critic WORSE where the game is decided? R2 and AUC by round band on one pack, for the deployed members.

The owner's question (08/12): the early game has fewer decisions, so fewer rows - is the imbalance a sampling defect or a property of
the game? The row count cannot answer it; the error by band can. If the critic predicts the opening as well as the late game, the
row share is irrelevant and re-weighting is a solution to a problem that does not exist. If it is much worse early, the opening is
where its error lives, and a round-weighted corpus has a mechanism.

    py -3 ml/round_band_error.py --pack C:/ares/pack/it3 --models <champion>/models/value_1,<...>/value_2,<...>/value_3
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402
from train_value import load_value_params, predict  # noqa: E402

BANDS = [(1, 3), (4, 6), (7, 10), (11, 99)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", default="C:/ares/pack/it3")
    parser.add_argument("--models", default="")
    parser.add_argument("--max-rows", type=int, default=300000)
    parser.add_argument("--out", default="C:/ares/tmp/round_band_error.json")
    args = parser.parse_args()
    manifest = ares_data.open_pack(args.pack)
    models = [part.strip() for part in args.models.split(",") if part.strip()]
    results = {}
    for model in models:
        params = load_value_params(model)
        rows = []
        for kind in ("BUILD_CARD", "DRAFT_CARDS", "PICK_PHASE", "STANDARD_ACTION", "PERFORM_BLUE_ACTION"):
            if kind not in manifest["types"]:
                continue
            block = ares_data.open_packed_type(args.pack, kind, manifest)
            take = min(len(block["obs"]), max(1, args.max_rows // 5))
            obs = np.asarray(block["obs"][:take], dtype=np.float32)
            margin = np.asarray(block["margin"][:take], dtype=np.float32)
            rounds = np.asarray(block["round"][:take], dtype=np.int32)
            pred = predict(params, obs, meta=params.get("meta")) * 20.0     # the model is margin/20
            rows.append((pred, margin, rounds))
        pred = np.concatenate([part[0] for part in rows])
        margin = np.concatenate([part[1] for part in rows])
        rounds = np.concatenate([part[2] for part in rows])
        per_band = {}
        for low, high in BANDS:
            mask = (rounds >= low) & (rounds <= high)
            if mask.sum() < 100:
                continue
            error = pred[mask] - margin[mask]
            r2 = 1.0 - float(np.var(error)) / float(np.var(margin[mask]))
            win = (margin[mask] > 0).astype(np.int64)
            if 0 < win.sum() < len(win):
                order = np.argsort(pred[mask])
                ranks = np.empty(len(order), dtype=np.float64)
                ranks[order] = np.arange(len(order))
                positives = win == 1
                auc = (ranks[positives].sum() - positives.sum() * (positives.sum() + 1) / 2.0) / (
                    positives.sum() * (len(win) - positives.sum()))
            else:
                auc = float("nan")
            per_band[f"{low}-{high}"] = {"rows": int(mask.sum()), "r2": round(r2, 4),
                                         "rmse": round(float(np.sqrt(np.mean(error ** 2))), 2),
                                         "auc": round(float(auc), 4)}
        results[os.path.basename(model)] = per_band
        print(os.path.basename(model), json.dumps(per_band))
    json.dump(results, open(args.out, "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
