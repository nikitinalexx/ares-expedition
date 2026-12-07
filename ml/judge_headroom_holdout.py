"""The draft judge audit with a HELD-OUT split: pick the judge's card on 4 worlds, score it on the other 4.

The naive reading of the audit (best mean over 8 worlds vs the critic's pick) is inflated by the winner's curse: the max of three
noisy means is biased upward. Splitting the worlds removes it - the candidate chosen on worlds 0-3 is evaluated on worlds 4-7, the
same worlds the critic's pick is evaluated on.

    py -3 ml/judge_headroom_holdout.py --log C:/ares/tmp/judge_audit3.log
"""
import argparse
import json
import re


def rows(path):
    out = []
    with open(path, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            if not line.startswith("[JUDGE]"):
                continue
            ids = re.search(r"ids=([0-9,]+)", line)
            values = re.search(r"v=([-0-9.,na]+)", line)
            if not (ids and values):
                continue
            ids = [int(part) for part in ids.group(1).split(",") if part]
            worlds = []
            for k in range(8):
                match = re.search(r"w%d=([-0-9.,na]+)" % k, line)
                if not match:
                    worlds = []
                    break
                worlds.append([float(part) if part not in ("na", "") else None for part in match.group(1).split(",")])
            v = values.group(1).split(",")
            if not worlds or len(v) != len(ids):
                continue
            candidates = []
            for index in range(len(ids)):
                series = [world[index] if world is not None and index < len(world) else None for world in worlds]
                if any(value is None for value in series):
                    continue
                if v[index] in ("na", ""):
                    continue
                candidates.append((ids[index], float(v[index]), series))
            if len(candidates) >= 2:
                out.append(candidates)
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", required=True)
    parser.add_argument("--out", default="")
    args = parser.parse_args()
    data = rows(args.log)
    agree = same = 0
    diffs = []
    for candidates in data:
        pick = max(candidates, key=lambda item: sum(item[2][:4]) / 4.0)      # chosen on the first four worlds
        critic = max(candidates, key=lambda item: item[1])                    # the deployed critic's pick
        held_out_pick = sum(pick[2][4:]) / 4.0
        held_out_critic = sum(critic[2][4:]) / 4.0
        if pick[0] == critic[0]:
            same += 1
        diffs.append(held_out_pick - held_out_critic)
    diffs.sort()
    payload = {"decisions": len(data), "same_pick": same,
               "mean_held_out_gain": round(sum(diffs) / len(diffs), 2) if diffs else None,
               "median_held_out_gain": round(diffs[len(diffs) // 2], 2) if diffs else None,
               "share_positive": round(sum(1 for value in diffs if value > 0) / len(diffs), 3) if diffs else None,
               "reading": ("the judge's card is better on held-out worlds - real headroom at the draft"
                           if diffs and sum(diffs) / len(diffs) > 1.0 and
                           sum(1 for value in diffs if value > 0) / len(diffs) > 0.55
                           else "no held-out headroom: the naive gain was the winner's curse")}
    if args.out:
        json.dump(payload, open(args.out, "w", encoding="utf-8"), indent=1)
    print(json.dumps(payload, indent=1))


if __name__ == "__main__":
    main()
