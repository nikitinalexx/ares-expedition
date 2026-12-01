"""Read a plan-world corpus: what the profile actually produced, and whether that world is playable.

The critic (docs/archive/CRITIC_3011.md, E2) asked for exactly these numbers before any 20 000-game corpus is spent:
(i) the phase mix the profile produces, (ii) the cards kept -> built conversion and builds/game (the L417 mechanism),
(iii) whether phase 4 (income) survives at all, and (iv) L1 to the champion's mix, which is the signal the world guard
would have to resolve.

    py -3 ml/world_probe.py --pack C:/ares/pack/worldprobe --out C:/ares/tmp/world_probe.json
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402

CHAMPION_CORPUS = {"1": 0.11, "2": 0.29, "3": 0.33, "4": 0.10, "5": 0.16}  # rot packs, code 0 (plan_strength on rot0)
CHAMPION_PLAYER = {"1": 0.135, "2": 0.270, "3": 0.223, "4": 0.119, "5": 0.254}  # row 373, deployed flags
STOP_ID = 0xFFFF


def distance(a, b):
    keys = set(a) | set(b)
    return sum(abs(a.get(key, 0.0) - b.get(key, 0.0)) for key in keys)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    manifest = ares_data.open_pack(args.pack)
    report = {"pack": args.pack, "types": list(manifest.get("types", {}))}

    phase = ares_data.open_packed_type(args.pack, "PICK_PHASE", manifest)
    chosen = np.asarray(phase["chosen"], dtype=np.int64)
    ids = np.asarray(phase["ids"][np.arange(len(chosen))])
    picked = ids[np.arange(len(chosen)), chosen]
    values, counts = np.unique(picked, return_counts=True)
    mix = {str(int(value)): float(count) / counts.sum() for value, count in zip(values, counts)}
    report["phase_mix"] = {key: round(value, 4) for key, value in sorted(mix.items())}
    report["distance_to_champion_corpus"] = round(distance(mix, CHAMPION_CORPUS), 4)
    report["distance_to_champion_player"] = round(distance(mix, CHAMPION_PLAYER), 4)
    report["phase4_share"] = report["phase_mix"].get("4", 0.0)

    games = len(np.unique(np.concatenate([np.asarray(phase["game"])])))

    build = ares_data.open_packed_type(args.pack, "BUILD_CARD", manifest)
    build_chosen = np.asarray(build["chosen"], dtype=np.int64)
    build_ids = np.asarray(build["ids"][np.arange(len(build_chosen))])
    build_picked = build_ids[np.arange(len(build_chosen)), build_chosen]
    builds = int((build_picked != STOP_ID).sum())

    draft = ares_data.open_packed_type(args.pack, "DRAFT_CARDS", manifest) if "DRAFT_CARDS" in manifest["types"] else None
    drafts = 0
    if draft is not None:
        draft_chosen = np.asarray(draft["chosen"], dtype=np.int64)
        draft_ids = np.asarray(draft["ids"][np.arange(len(draft_chosen))])
        draft_picked = draft_ids[np.arange(len(draft_chosen)), draft_chosen]
        drafts = int((draft_picked != STOP_ID).sum())

    sell = ares_data.open_packed_type(args.pack, "SELL_CARDS", manifest) if "SELL_CARDS" in manifest["types"] else None
    sells = 0
    if sell is not None:
        sells = len(sell["obs"])

    report["games"] = int(games)
    report["builds_per_game"] = round(builds / games, 2) if games else None
    report["drafts_per_game"] = round(drafts / games, 2) if games else None
    report["sell_rows_per_game"] = round(sells / games, 2) if games else None
    report["build_rows_per_game"] = round(len(build["obs"]) / games, 2) if games else None

    rounds = np.asarray(phase["round"])
    report["rounds_per_game"] = round(float(len(rounds) / games), 2) if games else None

    margins = np.asarray(phase["margin"], dtype=np.float32)
    report["margin_mean"] = round(float(margins.mean()), 2)
    report["margin_sd"] = round(float(margins.std()), 2)
    report["blowout_share"] = round(float((np.abs(margins) > 40).mean()), 3)
    report["capped_rows"] = bool(manifest.get("chunkLimit") and len(build["obs"]) / max(games, 1) <= 8.01)

    if args.out:
        json.dump(report, open(args.out, "w", encoding="utf-8"), indent=1)
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
