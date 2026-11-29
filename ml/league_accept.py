"""Acceptance for a new value member: one cell against the incumbent, corrected by the seat bias.

The league's first lesson (L356): the AGENT/AGENT_V2 seats are not identical - the mirror scored 53.5 % for the same value
on both sides - so a raw cell overstates the candidate by ~3.5 points. This runs BOTH cells (mirror and the duel), subtracts
the mirror's edge, and prints the acceptance decision with the corrected interval.

The rule is the one the owner set for the ruler: a candidate replaces the incumbent only if the corrected score's lower
confidence bound is above 50 %. A 400-game cell resolves ~+/-5 points, so a real gain below that needs more games - the
script says so instead of pretending.

    py -3 ml/league_accept.py --candidate C:/ares/runs/value/vol2k_s1 --incumbent D:/ares/bundles/2026-11-27_five_it1/models/value_1 --games 400
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import league_run  # noqa: E402


def cell(a, b, out, games, concurrency):
    path = league_run.run_cell("value", a, b, out, games, concurrency)
    return json.load(open(path, encoding="utf-8"))


def score(cell_result):
    return cell_result["aScore"], cell_result["aScoreCi95Low"], cell_result["aScoreCi95High"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--incumbent", required=True)
    parser.add_argument("--games", type=int, default=400)
    parser.add_argument("--concurrency", type=int, default=10)
    parser.add_argument("--out", default="C:/ares/tmp/league_accept")
    args = parser.parse_args()

    os.makedirs(args.out, exist_ok=True)
    league_run.VALUE_MEMBERS["candidate"] = args.candidate
    league_run.VALUE_MEMBERS["incumbent"] = args.incumbent

    print("[ACCEPT] mirror (seat bias) ...", flush=True)
    mirror = cell("candidate", "candidate", args.out, args.games, args.concurrency)
    bias = mirror["aScore"] - 0.5

    print("[ACCEPT] duel ...", flush=True)
    duel = cell("candidate", "incumbent", args.out, args.games, args.concurrency)
    score_a, low, high = score(duel)
    corrected, clow, chigh = score_a - bias, low - bias, high - bias
    print(f"\nmirror: {mirror['aScore'] * 100:.1f}% -> seat bias {bias * 100:+.1f} points")
    print(f"duel:   candidate {score_a * 100:.1f}% [{low * 100:.1f}, {high * 100:.1f}] over {duel['games']} games")
    print(f"corrected: {corrected * 100:.1f}% [{clow * 100:.1f}, {chigh * 100:.1f}]")
    verdict = "ACCEPT" if clow > 0.5 else "REJECT (or run more games)"
    print(f"verdict: {verdict}")
    if (chigh - clow) * 100 > 8:
        print(f"  note: the interval is +/-{(chigh - clow) * 50:.1f} points - a gain below that cannot be seen at this size")
    json.dump({"mirror": mirror, "duel": duel, "bias": bias, "corrected": corrected,
               "correctedCi": [clow, chigh], "verdict": verdict},
              open(os.path.join(args.out, "acceptance.json"), "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
