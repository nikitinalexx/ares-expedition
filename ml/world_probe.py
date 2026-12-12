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

# The reference mix is MEASURED from a pack, never a constant (review 8, 07/12): the constants that used to live here said the
# champion called phase 3 at 0.223 while the champion measured in `onpolicy3` calls it at 0.277, so every "distance" this file
# printed was the distance to a stale player - and the L1 table built on it (L536/L538/L543) was wrong twice over (wrong
# reference AND the world instead of the world+it3 training mix).
# The default reference is the closest measured pack of the player's own play. It is the PREDECESSOR's (`onpolicy3` was written by
# `2026-12-06_phase2`), not the current champion's - the field is named `distance_to_reference` for that reason, and a caller who
# needs the champion's own distance must pass `--reference <its pack>` (review 9).
REFERENCE_PACK = "C:/ares/pack/onpolicy3"
STOP_ID = 0xFFFF


def distance(a, b):
    keys = set(a) | set(b)
    return sum(abs(a.get(key, 0.0) - b.get(key, 0.0)) for key in keys)


def mix_of(pack):
    manifest = ares_data.open_pack(pack)
    phase = ares_data.open_packed_type(pack, "PICK_PHASE", manifest)
    chosen = np.asarray(phase["chosen"], dtype=np.int64)
    ids = np.asarray(phase["ids"][np.arange(len(chosen))])
    picked = ids[np.arange(len(chosen)), chosen]
    values, counts = np.unique(picked, return_counts=True)
    return {str(int(value)): float(count) / counts.sum() for value, count in zip(values, counts)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--out", default="")
    parser.add_argument("--reference", default="",
                        help="pack whose phase mix is the reference for the distance (default: the player's own play, "
                             "`REFERENCE_PACK`); the constant that used to be hard-coded here was stale (review 8)")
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
    reference = args.reference or REFERENCE_PACK
    if reference and os.path.exists(os.path.join(reference, "manifest.json")):
        report["reference_pack"] = reference
        report["reference_mix"] = mix_of(reference)
        report["distance_to_reference"] = round(distance(mix, report["reference_mix"]), 4)
    else:
        report["distance_to_reference"] = None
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

    # NOT `len(rounds)/games`: that is exactly the 8-rows-per-type cap and reads 8.0 on every full pack, which made the
    # `rounds >= 7` playability check vacuous (review 8). The observable quantity is the last round a game reached, taken
    # across every packed type (the cap applies per type, so the maximum over ~14 types is a real span, not a cap).
    # Game ids are hashes, not 0..n-1, so the span is accumulated over a hash -> index map built from the rows themselves.
    game_ids, round_ids = [], []
    for name in manifest["types"]:
        try:
            block = ares_data.open_packed_type(args.pack, name, manifest)
        except Exception:  # noqa: BLE001 - a type that cannot be opened is skipped, the span is still measured
            continue
        game_ids.append(np.asarray(block["game"]))
        round_ids.append(np.asarray(block["round"]))
    if game_ids:
        all_games = np.concatenate(game_ids)
        all_rounds = np.concatenate(round_ids).astype(np.int64)
        uniq, inverse = np.unique(all_games, return_inverse=True)
        spans = np.zeros(len(uniq), dtype=np.int64)
        np.maximum.at(spans, inverse, all_rounds)
        report["rounds_per_game"] = round(float(spans.mean()), 2)
        report["rounds_p10"] = int(np.percentile(spans, 10))
    else:
        report["rounds_per_game"] = None
        report["rounds_p10"] = None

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
