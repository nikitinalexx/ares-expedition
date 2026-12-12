"""Property (b) of the hand-visible value: the per-card value from the model, for the ordering test.

For every `cards:in_my_hand_*` bit this reads the value with the card present (only where it is absent) minus the base,
and writes the mean dV per card. The comparator is the competent-use value from `ml/card_values.py` (ridge of the final
margin on the built cards). The rank correlation between the two is the ordering test.

    py -3 ml/hand_dv_all.py --pack C:/ares/pack/cycle3 --model C:/ares/runs/value/hand_u1 \
        --names C:/ares/tmp/obs_names.json --out C:/ares/tmp/hand_dv_u1.json
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ares_data  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--names", required=True)
    parser.add_argument("--type", default="PICK_PHASE")
    parser.add_argument("--rows", type=int, default=30000)
    parser.add_argument("--min-absent", type=int, default=100)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    import torch
    from train_policy_ce import load_value_params, value_of

    names = json.load(open(args.names, encoding="utf-8"))
    hand = [i for i, n in enumerate(names) if str(n).startswith("cards:in_my_hand_")]
    manifest = ares_data.open_pack(args.pack)
    data = ares_data.open_packed_type(args.pack, args.type, manifest)
    total = len(data["obs"])
    take = np.linspace(0, total - 1, min(args.rows, total)).astype(np.int64)
    obs = np.asarray(data["obs"][take], dtype=np.float32)

    params = load_value_params(args.model)
    value = {k: torch.as_tensor(v if np.ndim(v) else float(v), dtype=torch.float32) for k, v in params.items()}
    value["clip"] = float(params["clip"])

    def mean_v(matrix):
        return value_of(torch.from_numpy(matrix.astype(np.float32)), value)

    base = mean_v(obs).numpy()
    result = {}
    for idx in hand:
        absent = obs[:, idx] < 0.5
        if int(absent.sum()) < args.min_absent:
            continue
        probe = obs.copy()
        probe[absent, idx] = 1.0
        dv = (mean_v(probe).numpy() - base)[absent]
        result[str(names[idx]).replace("cards:in_my_hand_", "")] = float(dv.mean())

    json.dump(result, open(args.out, "w", encoding="utf-8"), indent=1)
    print(f"{args.model}: {len(result)} cards written to {args.out}")


if __name__ == "__main__":
    main()
