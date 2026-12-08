"""Does the repaired line choose better than the ranking it would replace? The judge's own worlds answer it.

Review 19's falsifier for S1: a 5 000-game mirror cannot resolve +-1, so the question must be asked on the states where the line
and the ranking DIVERGE, with the end-of-game judge as the referee. `judgeAudit` plays every candidate to the end in K paired
worlds and prints each world's margin; `[TREE-PICK #N]` prints which candidate the line picked for audit N. This joins the two
on N and scores, on HALF the worlds held out, the line's pick against the ranking's pick (`argmax v`) - and against the judge's
own best-on-the-first-half pick, which is the headroom that exists at all (the winner's-curse-free reference).

    py -3 ml/tree_judge.py --log C:/ares/tmp/tree_judge.log
"""
import argparse
import json
import re


def parse(path, worlds):
    auditor = {}
    picks = {}
    for line in open(path, encoding="utf-8", errors="replace"):
        if line.startswith("[JUDGE #"):
            match = re.match(r"\[JUDGE #(\d+)\]", line)
            ids = re.search(r"ids=([0-9,]+)", line)
            values = re.search(r"v=([-0-9.,na]+)", line)
            if not (match and ids and values):
                continue
            series = []
            ok = True
            for k in range(worlds):
                world = re.search(r"w%d=([-0-9.,na]+)" % k, line)
                if not world:
                    ok = False
                    break
                series.append([float(part) if part not in ("na", "") else None for part in world.group(1).split(",")])
            count = len(ids.group(1).split(","))
            if not ok or any(len(row) != count for row in series) or len(values.group(1).split(",")) != count:
                continue
            auditor[int(match.group(1))] = {"ids": ids.group(1), "v": values.group(1).split(","), "worlds": series}
        elif line.startswith("[TREE-PICK #"):
            match = re.match(r"\[TREE-PICK #(\d+)\]", line)
            pick = re.search(r"line=(\d+)", line)
            if match and pick:
                picks[int(match.group(1))] = int(pick.group(1))

    rows = []
    for audit_id in sorted(set(auditor) & set(picks)):
        data = auditor[audit_id]
        ids = [int(part) for part in data["ids"].split(",")]
        pick = picks[audit_id]
        if pick not in ids:
            continue
        if any(data["worlds"][k][col] is None for k in range(len(data["worlds"])) for col in range(len(ids))):
            continue
        if any(data["v"][col] in ("na", "") for col in range(len(ids))):
            continue
        rows.append({"ids": ids, "line": pick, "v": [float(part) for part in data["v"]], "worlds": data["worlds"],
                     "half": len(data["worlds"]) // 2})
    return rows


def held_out(row, index):
    return sum(row["worlds"][k][index] for k in range(row["half"], len(row["worlds"]))) / (
            len(row["worlds"]) - row["half"])


def first_half(row, index):
    return sum(row["worlds"][k][index] for k in range(row["half"])) / row["half"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", required=True)
    parser.add_argument("--worlds", type=int, default=4)
    parser.add_argument("--out", default="")
    args = parser.parse_args()
    rows = parse(args.log, args.worlds)
    if not rows:
        raise SystemExit("no joined [JUDGE #N]/[TREE-PICK #N] pairs: the audit or the trace did not run "
                         "(judgeAudit + judgeTypes + tree.turn must all be on, and both lines must carry the same number)")
    line_gain, oracle_gain, divergent = [], [], 0
    for row in rows:
        ids = row["ids"]
        ranking = max(range(len(ids)), key=lambda index: row["v"][index])
        line = ids.index(row["line"])
        if line != ranking:
            divergent += 1
        best_first = max(range(len(ids)), key=lambda index: first_half(row, index))
        line_gain.append(held_out(row, line) - held_out(row, ranking))
        oracle_gain.append(held_out(row, best_first) - held_out(row, ranking))
    payload = {"decisions": len(rows), "divergent": divergent,
               "line_gain_mean": round(sum(line_gain) / len(line_gain), 2),
               "line_gain_positive_share": round(sum(1 for value in line_gain if value > 0) / len(line_gain), 3),
               "oracle_gain_mean": round(sum(oracle_gain) / len(oracle_gain), 2),
               "oracle_gain_positive_share": round(sum(1 for value in oracle_gain if value > 0) / len(oracle_gain), 3),
               "reading": ("the line beats the ranking on held-out worlds - the repair has a mechanism worth a cell"
                           if sum(line_gain) / len(line_gain) > 1.0
                           and sum(1 for value in line_gain if value > 0) / len(line_gain) > 0.55
                           else "the line does not beat the ranking on held-out worlds: it is a different choice, not a better one")}
    if args.out:
        json.dump(payload, open(args.out, "w", encoding="utf-8"), indent=1)
    print(json.dumps(payload, indent=1))


if __name__ == "__main__":
    main()
