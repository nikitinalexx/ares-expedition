"""Score an exported VALUE model on a pack's rows: R2 and AUC against the margin label.

Why: the critic of 01/12 (docs/archive/CRITIC_BRICKS.md, finding 1) showed that comparing two trios by the R2 each one
reports on ITS OWN corpus is a statement about the distributions, not about quality - on the candidate's rows the champion
reads 0.507 against the candidate's 0.666, on a corpus neither trained on it is 0.651 against 0.488. The only fair number
is the one both models get on THE SAME rows, which is what `score()` produces.

    py -3 ml/value_rows.py --pack C:/ares/pack/fresh20k --model .../value_1 --out champion_fresh20k.json
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402
from train_policy_ce import load_value_params  # noqa: E402

BLOCK = 50_000


def auc_of(scores, labels):
    """Rank AUC without sklearn: P(a positive scores above a negative), ties averaged."""
    order = np.argsort(scores)
    ranks = np.empty(len(scores), dtype=np.float64)
    sorted_scores = scores[order]
    start = 0
    for index in range(1, len(scores) + 1):
        if index == len(scores) or sorted_scores[index] != sorted_scores[start]:
            ranks[order[start:index]] = (start + 1 + index) / 2.0
            start = index
    positives = labels > 0.5
    n_pos = int(positives.sum())
    n_neg = int(len(labels) - n_pos)
    if n_pos == 0 or n_neg == 0:
        return float("nan")
    return float((ranks[positives].sum() - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg))


def predict(params, obs, meta=None):
    residual = params.get("kind") == "value_mlp_residual" or (meta is not None and meta.get("kind") == "value_mlp_residual")
    if residual:
        if meta is None:
            raise SystemExit("residual value model requires validated metadata; refusing raw scoring")
        import residual_common as rc
        rc.validate_residual_metadata(meta, require_kind=True)
        rc.validate_residual_params(meta, params)
    elif meta is not None:
        import residual_common as rc
        rc.validate_residual_metadata(meta, require_kind=False)
    z = np.clip((obs - params["mean"]) / params["std"], -params["clip"], params["clip"])
    h1 = np.maximum(z @ params["w1"].T + params["b1"], 0.0)
    h2 = np.maximum(h1 @ params["w2"].T + params["b2"], 0.0)
    raw = (h2 @ params["w3"].reshape(-1) + float(np.ravel(params["b3"])[0])).astype(np.float64)
    if residual:
        o = np.asarray(obs, dtype=np.float64)
        raw = raw + (o[..., 727] - o[..., 728]) / 20.0
    return raw


def warn_on_layout(manifest, model):
    """Print a warning when a model is scored on a pack from a DIFFERENT observation layout.

    Why (05/12, L498): the deployed mulligan carries hash `bc449b70` while the packs are `99e231bd`, so every same-rows score
    of it was computed through partly scrambled columns and nothing said so. This is a print, not a refusal: scoring a model
    on a foreign pack is sometimes exactly the diagnostic (the correlation test in L498 does it on purpose).
    """
    path = os.path.join(model, "model.json")
    try:
        with open(path, encoding="utf-8-sig") as handle:
            found = json.load(handle).get("observationHash", "")
    except (OSError, ValueError):
        return
    expected = manifest.get("observationHash", "")
    if found and expected and found != expected:
        print(f"[WARN] {model} was trained on layout {found}, the pack is {expected} - its score here is read through "
              f"shifted columns (L498)", flush=True)


def score(pack, model, types_list=None, max_rows=0):
    """The report for one model on one pack. Two models compared must both be scored on THIS pack."""
    manifest = ares_data.open_pack(pack)
    warn_on_layout(manifest, model)
    params = load_value_params(model)
    meta = params.get("meta")
    types = types_list or sorted(manifest["types"])
    report = {"pack": pack, "model": model, "types": {}}
    pooled_p, pooled_y = [], []
    for decision in types:
        if decision not in manifest["types"]:
            continue
        data = ares_data.open_packed_type(pack, decision, manifest)
        total = len(data["obs"])
        if max_rows:
            total = min(total, max_rows)
        preds, labels = [], []
        for start in range(0, total, BLOCK):
            stop = min(start + BLOCK, total)
            obs = np.asarray(data["obs"][start:stop], dtype=np.float32)
            preds.append(predict(params, obs, meta=meta))
            labels.append(np.asarray(data["margin"][start:stop], dtype=np.float32) / 20.0)
        p = np.concatenate(preds)
        y = np.concatenate(labels)
        if len(y) < 100:
            continue
        mse = float(((y - p) ** 2).mean())
        var = float(((y - y.mean()) ** 2).mean())
        report["types"][decision] = {"rows": int(len(y)), "r2": round(1 - mse / max(var, 1e-9), 4),
                                     "auc": round(auc_of(p, (y > 0).astype(np.float64)), 4)}
        pooled_p.append(p)
        pooled_y.append((y > 0).astype(np.float64))
    if pooled_y:
        report["pooled"] = {"rows": int(sum(len(y) for y in pooled_y)),
                            "auc": round(auc_of(np.concatenate(pooled_p), np.concatenate(pooled_y)), 4)}
    report["mean_r2"] = round(mean_r2(report), 4)
    return report


def mean_r2(report):
    values = [row["r2"] for row in report["types"].values()]
    return float(sum(values) / len(values)) if values else float("nan")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--types", default="", help="comma-separated decision types (default: every type in the pack)")
    parser.add_argument("--max-rows", type=int, default=0, help="0 = every row")
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    types = [part.strip() for part in args.types.split(",") if part.strip()] or None
    report = score(args.pack, args.model, types, args.max_rows)
    if args.out:
        json.dump(report, open(args.out, "w", encoding="utf-8"), indent=1)
    for decision, row in sorted(report["types"].items(), key=lambda item: -item[1]["rows"])[:8]:
        print(f"{decision:22s} rows {row['rows']:>8}  R2 {row['r2']:>7}  AUC {row['auc']:>7}")
    if "pooled" in report:
        print(f"{'pooled':22s} rows {report['pooled']['rows']:>8}  AUC {report['pooled']['auc']:>7}")
    print(f"mean R2 over types: {report['mean_r2']}")


if __name__ == "__main__":
    main()
