"""P3's pilot: is a counterfactual label RELIABLE, and does it disagree with the deployed choice?

`RelabelQ` writes, per (state, candidate), the per-world terminal margins of the arm played in K shared worlds. L259's relabel
experiment was null at K=2 and blamed "world luck"; this reads the pilot at K >= 10 and answers three questions before any corpus
is spent:

  1. STABILITY - for each state, take the argmax candidate within each world; how often does the per-world argmax agree with the
     argmax of the mean? A label useful to a critic must survive its own worlds.
  2. EFFECT vs NOISE - the gap between the best and the second-best candidate's mean margins against the within-candidate world
     sd: if the gap is smaller than the noise, the label carries nothing a critic could learn.
  3. CAVEAT - the rows contain no record of which candidate the deployed search chose, so "does the argmax differ from the
     search" is answered only if the capture also wrote the chosen index (it does not); the pilot therefore reports 1 and 2 and
     the third question is answered by comparing the argmax with the corpus's `chosen` for the same states, a separate join.

    py -3 ml/relabel_reliability.py --rows C:/ares/tmp/relabelq_pilot.json --out C:/ares/tmp/relabel_pilot.json
"""
import argparse
import json
import math
import os
import statistics
import sys


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rows", required=True)
    parser.add_argument("--out", default="")
    args = parser.parse_args()
    rows = json.load(open(args.rows, encoding="utf-8"))
    states = {}
    for row in rows:
        worlds = [float(value) for value in row["worlds"]]
        states.setdefault(row["state"], []).append({
            "candidate": row["candidate"], "mean": float(row["margin"]), "worlds": worlds})
    k = max(len(item["worlds"]) for rows_ in states.values() for item in rows_)

    stable = total = 0
    gaps, noises = [], []
    for state, arms in states.items():
        if len(arms) < 2:
            continue
        total += 1
        per_world_argmax = []
        for world in range(k):
            values = [(arm["worlds"][world] if world < len(arm["worlds"]) else float("-inf"), arm["candidate"])
                      for arm in arms]
            per_world_argmax.append(max(values)[1])
        overall = max(arms, key=lambda arm: arm["mean"])["candidate"]
        stable += sum(1 for picked in per_world_argmax if picked == overall) / k
        ranked = sorted((arm["mean"] for arm in arms), reverse=True)
        gaps.append(ranked[0] - ranked[1])
        noises.append(statistics.pstdev(arms[0]["worlds"]) if len(arms[0]["worlds"]) > 1 else 0.0)

    stability = stable / total if total else None
    median_gap = statistics.median(gaps) if gaps else None
    median_noise = statistics.median(noises) if noises else None
    reading = ("the label is reliable enough to train on" if stability is not None and stability >= 0.8
               and median_gap is not None and median_noise is not None and median_gap > median_noise
               else "the label does not survive its own worlds - no corpus")
    payload = {"states": total, "worlds": k, "stability": stability, "median_gap": median_gap,
               "median_world_sd": median_noise,
               "ratio_gap_to_noise": (median_gap / median_noise) if median_gap and median_noise else None,
               "reading": reading}
    if args.out:
        json.dump(payload, open(args.out, "w", encoding="utf-8"), indent=1)
    print(json.dumps(payload, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
