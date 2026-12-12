"""Teacher agreement: how often does a policy pick what the SEARCH picked, on a FIXED set of positions?

Pre-registered instrument B of `docs/archive/LEAGUE.md`. Two bundles are compared on the same packed corpus: no games are played,
so the noise is fractions of a percent instead of the ±2 points a 2 000-game win rate carries. That is what lets a
20 000-game update be judged *before* the win rate could possibly see it.

    py -3 ml/agree.py --pack D:/ares/pack/battery --models D:/ares/bundles/A,D:/ares/bundles/B

The pack must be built WITH candidates (`ml/pack_dataset.py --candidates`). The "teacher" is the action recorded in the
corpus, which is the search's choice wherever the search decided the move (the exploration rows are a known minority and
are identical for every model compared here, so they cancel).
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ares_data  # noqa: E402
import phase_model  # noqa: E402

DEFAULT_TYPES = ("BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,DISCARD_CARDS,MULLIGAN,"
                 "PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,BUILD_PAYMENT,SELL_CARDS,SELL_CARDS_LAST_ROUND")


def agree_for_type(pack, decision, manifest, bundle, limit):
    model_dir = os.path.join(bundle, decision)
    if not os.path.exists(os.path.join(model_dir, "model.json")):
        return None
    data = ares_data.open_packed_type(pack, decision, manifest)
    if data is None or "cands" not in data:
        return None
    obs = np.asarray(data["obs"], dtype=np.float64)
    cands = data["cands"]
    chosen = np.asarray(data["chosen"])
    count = np.asarray(data["count"])
    meta, params = phase_model.load_exported(model_dir)
    clip = meta["clip"]
    n = len(chosen) if not limit else min(len(chosen), limit)
    top1 = 0
    ranks = []
    halves = [{}, {}]
    for i in range(n):
        k = int(count[i])
        if k < 2:
            continue
        logits = phase_model.numpy_forward(params, clip, obs[i], np.asarray(cands[i][:k], dtype=np.float64))
        order = np.argsort(-logits)
        pick = int(order[0])
        target = int(chosen[i])
        if target >= k:          # the recorded action is not among the candidates kept by the pack
            continue
        hit = pick == target
        if hit:
            top1 += 1
        ranks.append(int(np.where(order == target)[0][0]) + 1)
        half = halves[i % 2]
        half["n"] = half.get("n", 0) + 1
        half["hit"] = half.get("hit", 0) + (1 if hit else 0)
    if not ranks:
        return None
    stats = {"rows": len(ranks), "top1": round(top1 / len(ranks), 4), "mean_rank": round(float(np.mean(ranks)), 3)}
    # The noise of the instrument itself: the two halves of the battery are independent samples of positions, so their
    # difference estimates how much of a top1 move is just sampling. Used by docs/archive/LEAGUE.md to read a 20k update.
    if all(h.get("n", 0) > 20 for h in halves):
        a = halves[0]["hit"] / halves[0]["n"]
        b = halves[1]["hit"] / halves[1]["n"]
        stats["half_top1"] = [round(a, 4), round(b, 4)]
        stats["half_gap"] = round(abs(a - b), 4)
    return stats


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--types", default=DEFAULT_TYPES)
    parser.add_argument("--models", required=True, help="comma-separated policy bundles (a root with one dir per type)")
    parser.add_argument("--limit", type=int, default=0, help="rows per type (0 = all)")
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    manifest = ares_data.open_pack(args.pack)
    bundles = [b.strip() for b in args.models.split(",") if b.strip()]
    report = {}
    for decision in [t.strip() for t in args.types.split(",") if t.strip()]:
        per_model = {}
        for bundle in bundles:
            stats = agree_for_type(args.pack, decision, manifest, bundle, args.limit)
            if stats is not None:
                per_model[os.path.basename(bundle.rstrip("/\\"))] = stats
        if per_model:
            report[decision] = per_model
            cells = ", ".join(f"{name}: top1 {s['top1']:.3f} rank {s['mean_rank']:.2f}" for name, s in per_model.items())
            print(f"{decision:22s} {cells}")
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            json.dump(report, handle, indent=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
