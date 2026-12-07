"""The draft judge audit, read: does the deployed critic already pick the candidate the end-of-game judge prefers?

`judgeAudit` prints one line per audited decision: `ids=a,b,c`, `v=Va,Vb,Vc` (the deployed trio's score per candidate) and
`mean=Ma,Mb,Mc` (the mean end-of-game margin over K paired worlds). If argmax(v) is already argmax(mean), the search has no
headroom at that menu; if the judge's best is systematically a different candidate, a per-type critic has a mechanism (S2).

    py -3 ml/judge_headroom.py --log C:/ares/tmp/judge_audit2.log
"""
import argparse
import json
import re
import sys


def parse(path):
    rows = []
    with open(path, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            if not line.startswith("[JUDGE]"):
                continue
            ids = re.search(r"ids=([0-9,]+)", line)
            values = re.search(r"v=([-0-9.,na]+)", line)
            means = re.search(r"mean=([-0-9.,na]+)", line)
            if not (ids and values and means):
                continue
            ids = [int(part) for part in ids.group(1).split(",") if part]
            v = values.group(1).split(",")
            m = means.group(1).split(",")
            if len(v) != len(ids) or len(m) != len(ids):
                continue
            pairs = []
            for index, (value, mean) in enumerate(zip(v, m)):
                if value in ("na", "") or mean in ("na", ""):
                    continue
                pairs.append((ids[index], float(value), float(mean)))
            if len(pairs) >= 2:
                rows.append(pairs)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", required=True)
    parser.add_argument("--out", default="")
    args = parser.parse_args()
    rows = parse(args.log)
    agree = 0
    gain = []
    for pairs in rows:
        best_v = max(pairs, key=lambda item: item[1])
        best_m = max(pairs, key=lambda item: item[2])
        if best_v[0] == best_m[0]:
            agree += 1
        else:
            gain.append(best_m[2] - best_v[2])
    payload = {"decisions": len(rows), "agreement": round(agree / len(rows), 4) if rows else None,
               "divergences": len(gain),
               "mean_gain_when_diverging": round(sum(gain) / len(gain), 2) if gain else None,
               "median_gain_when_diverging": round(sorted(gain)[len(gain) // 2], 2) if gain else None,
               "reading": ("the judge prefers a different candidate often enough to matter (S2 has a mechanism)"
                           if rows and agree / len(rows) < 0.8 and gain and sorted(gain)[len(gain) // 2] > 3
                           else "the search already picks the judge's best candidate (no headroom at this menu)")}
    if args.out:
        json.dump(payload, open(args.out, "w", encoding="utf-8"), indent=1)
    print(json.dumps(payload, indent=1))


if __name__ == "__main__":
    main()
