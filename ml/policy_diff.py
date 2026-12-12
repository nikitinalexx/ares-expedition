"""Did the candidate policy actually change its CHOICES? The diagnostic that must be read before any policy cell.

A policy cell costs 5 000 games (~1.5 h). If the candidate's argmax agrees with the incumbent's on ~99 % of rows, the cell
can only measure how the *sharpness* of the same ranking moves the search - not whether the policy learned a new habit.
That is worth knowing before, not after (01/12: the CE fine-tune's BUILD_CARD argmax stop share was identical to the
champion's to four decimals, 0.2063, while the probabilities moved).

    py -3 ml/policy_diff.py --a DIR --b DIR --pack PACK [--types PICK_PHASE,BUILD_CARD,MULLIGAN]
"""
import argparse
import json
import os
import sys

import numpy as np
import torch

sys.path.insert(0, "ml")
import ares_data  # noqa: E402
from train_policy_ce import Head, load_exported  # noqa: E402

STRIDE = 7
LIMIT = 40_000
BATCH = 512


def load(policy, decision, obs_size, cand_features):
    meta, params = load_exported(os.path.join(policy, decision))
    model = Head(obs_size, cand_features, meta["hidden"])
    model.load_state_dict({
        "obs_layer.weight": torch.as_tensor(params["w_obs"]), "obs_layer.bias": torch.as_tensor(params["b_obs"]),
        "cand_layer.weight": torch.as_tensor(params["w_cand"]), "mid.weight": torch.as_tensor(params["w_mid"]),
        "mid.bias": torch.as_tensor(params["b_mid"]), "out.weight": torch.as_tensor(params["w_out"]).reshape(1, -1),
        "out.bias": torch.as_tensor(params["b_out"]).reshape(1),
    }, strict=False)
    model.eval()
    return model


def argmax_ids(model, data, rows):
    chosen = []
    with torch.no_grad():
        for start in range(0, len(rows), BATCH):
            block = rows[start:start + BATCH]
            obs = torch.from_numpy(np.asarray(data["obs"][block]))
            cands = torch.from_numpy(data["cands"][block])
            count = torch.from_numpy(np.asarray(data["count"][block]).astype(np.int64))
            logits = model(obs, cands)
            mask = torch.arange(cands.shape[1])[None, :] < count[:, None]
            best = logits.masked_fill(~mask, -1e9).argmax(dim=1).numpy()
            ids = np.asarray(data["ids"][block])
            chosen.append(ids[np.arange(len(block)), best])
    return np.concatenate(chosen)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--a", required=True)
    parser.add_argument("--b", required=True)
    parser.add_argument("--pack", required=True)
    parser.add_argument("--types", default="PICK_PHASE,BUILD_CARD,MULLIGAN,DRAFT_CARDS,STANDARD_ACTION")
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    manifest = ares_data.open_pack(args.pack)
    report = {}
    print(f"{'type':22s} {'rows':>6} {'agree':>7}  top differences (id: a/b)")
    for decision in [t.strip() for t in args.types.split(",") if t.strip()]:
        if decision not in manifest["types"]:
            continue
        data = ares_data.open_packed_type(args.pack, decision, manifest)
        rows = np.arange(0, min(len(data["obs"]), LIMIT), STRIDE)
        model_a = load(args.a, decision, manifest["obsSize"], data["candFeatures"])
        model_b = load(args.b, decision, manifest["obsSize"], data["candFeatures"])
        a = argmax_ids(model_a, data, rows)
        b = argmax_ids(model_b, data, rows)
        agree = float((a == b).mean())
        diff = a != b
        pairs = {}
        for left, right in zip(a[diff].tolist(), b[diff].tolist()):
            pairs[(left, right)] = pairs.get((left, right), 0) + 1
        top = sorted(pairs.items(), key=lambda item: -item[1])[:3]
        report[decision] = {"rows": int(len(rows)), "agreement": round(agree, 4),
                            "differences": [{"a": int(k[0]), "b": int(k[1]), "count": v} for k, v in top]}
        print(f"{decision:22s} {len(rows):>6} {agree * 100:6.2f}%  "
              + ", ".join(f"{k[0]}/{k[1]}:{v}" for k, v in top))
        if decision == "PICK_PHASE":
            # The prior's own phase preference, before any search: the plan lives here if it lives anywhere, and a
            # distribution shift is visible at 5 715 rows without a single game (the guard then confirms it in play).
            for label, values in (("a", a), ("b", b)):
                ids_seen, counts = np.unique(values, return_counts=True)
                mix = {int(i): round(float(c) / len(values), 3) for i, c in zip(ids_seen, counts)}
                report[decision][f"prior_mix_{label}"] = mix
                print(f"  prior mix ({label}): {mix}")
    if args.out:
        json.dump(report, open(args.out, "w", encoding="utf-8"), indent=1)
    print("\nreading: agreement ~1.0 means the cell measures sharpness, not a new policy; below ~0.9 the choices differ")


if __name__ == "__main__":
    main()
