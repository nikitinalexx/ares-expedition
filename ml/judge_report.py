"""Read the decision audit: does the value's choice agree with the end-of-game judge, and by how much?

Why this file: the audit (`-Dares.agent.search.judgeAudit`) prints, for every audited decision, the end-of-game margin of each candidate over K worlds
(`mean=`) next to the value's own reading (`v=`). The usable statistic is not a single decision but the aggregate: how often the value's ranking matches
the judge's, and how many points the judge's preferred candidate gains over the value's. That is the first direct measure of "is our value ranking the
phase decision right", as opposed to "does our value fit the final margin" (AUC).

    py -3 ml/judge_report.py --log D:/ares/tmp/audit_champ.log
"""
import argparse
import re


def parse_values(text):
    """'1.0,na,2.5' -> [1.0, None, 2.5]."""
    out = []
    for part in text.split(","):
        part = part.strip()
        out.append(None if part == "na" or part == "" else float(part))
    return out


def parse_line(line):
    """One `[JUDGE]` line into a dict, or None when it does not carry both readings."""
    if "[JUDGE]" not in line:
        return None
    mean = re.search(r"mean=([^\s]+)", line)
    value = re.search(r"v=([^\s]+)", line)
    if not mean or not value:
        return None
    kind = re.search(r"type=(\S+)", line)
    worlds = []
    for match in re.finditer(r"w(\d+)=([^\s]+)", line):
        worlds.append((int(match.group(1)), parse_values(match.group(2))))
    worlds.sort(key=lambda pair: pair[0])
    return {
        "type": kind.group(1) if kind else "?",
        "mean": parse_values(mean.group(1)),
        "v": parse_values(value.group(1)),
        "worlds": [values for _, values in worlds],
    }


def out_of_sample(rows, split):
    """Select the judge's candidate on the first `split` worlds, evaluate it on the remaining ones.

    Why: the judge's argmax over noisy means is biased upward (the winner's curse), so the in-sample advantage says nothing about whether the phase it
    prefers would really have gained anything. Selecting on one half of the worlds and measuring on the other removes most of that bias.
    """
    advantages = []
    agree = 0
    n = 0
    for row in rows:
        worlds = row.get("worlds", []) if row else []
        if len(worlds) <= split:
            continue
        v_best = argmax(row["v"])
        if v_best < 0:
            continue
        in_sample = []
        for c in range(len(row["v"])):
            values = [world[c] for world in worlds[:split] if c < len(world) and world[c] is not None]
            in_sample.append(sum(values) / len(values) if values else None)
        j_best = argmax(in_sample)
        if j_best < 0:
            continue
        tail_j = [world[j_best] for world in worlds[split:] if j_best < len(world) and world[j_best] is not None]
        tail_v = [world[v_best] for world in worlds[split:] if v_best < len(world) and world[v_best] is not None]
        if not tail_j or not tail_v:
            continue
        n += 1
        if j_best == v_best:
            agree += 1
        advantages.append(sum(tail_j) / len(tail_j) - sum(tail_v) / len(tail_v))
    if n == 0:
        return {"decisions": 0}
    mean_advantage = sum(advantages) / len(advantages)
    variance = sum((a - mean_advantage) ** 2 for a in advantages) / max(len(advantages) - 1, 1)
    return {
        "decisions": n,
        "agreement": agree / n,
        "mean_advantage": mean_advantage,
        "sd_advantage": variance ** 0.5,
        "se_advantage": (variance / len(advantages)) ** 0.5,
    }


def argmax(values):
    """Index of the maximum, ignoring None; -1 when nothing is present."""
    best, best_value = -1, None
    for i, value in enumerate(values):
        if value is None:
            continue
        if best_value is None or value > best_value:
            best, best_value = i, value
    return best


def summarise(rows):
    """Agreement and the judge's advantage over the value's choice, averaged over decisions."""
    n = 0
    agree = 0
    advantages = []
    for row in rows:
        if not row:
            continue
        mean = row["mean"]
        # A candidate the engine rejected has `na` as its judge margin, so the value's pick must be compared only on
        # candidates the judge could actually play out - otherwise the subtraction hits None (this aborted the report
        # on DRAFT_CARDS).
        v_best = argmax([value if index < len(mean) and mean[index] is not None else None
                         for index, value in enumerate(row["v"])])
        o_best = argmax(mean)
        if v_best < 0 or o_best < 0 or mean[v_best] is None:
            continue
        n += 1
        if v_best == o_best:
            agree += 1
        advantage = row["mean"][o_best] - row["mean"][v_best]
        advantages.append(advantage)
    if n == 0:
        return {"decisions": 0}
    mean_advantage = sum(advantages) / len(advantages)
    variance = sum((a - mean_advantage) ** 2 for a in advantages) / max(len(advantages) - 1, 1)
    return {
        "decisions": n,
        "agreement": agree / n,
        "mean_advantage": mean_advantage,
        "sd_advantage": variance ** 0.5,
        "se_advantage": (variance / len(advantages)) ** 0.5,
    }


def read_lines(path):
    """Read a log whatever PowerShell wrote it in: `*>` redirects produce UTF-16 with a BOM, python's own writes are UTF-8."""
    with open(path, "rb") as handle:
        head = handle.read(2)
    encoding = "utf-16" if head in (b"\xff\xfe", b"\xfe\xff") else "utf-8"
    with open(path, encoding=encoding, errors="ignore") as handle:
        return handle.readlines()


def decompose(rows, split=4):
    """How much of the outcome's variation is the WORLD, and how much the POSITION.

    For the candidate the value chose, the per-world margins of one decision differ only by the determinisation (and the opponent's play). The pooled sd of
    those differences is the world's contribution; the sd of the per-decision means is how much different positions differ. No new run is needed - the
    audit already printed the whole matrix.
    """
    within = []
    means = []
    for row in rows:
        v_best = argmax(row["v"])
        if v_best < 0:
            continue
        values = [world[v_best] for world in row.get("worlds", []) if v_best < len(world) and world[v_best] is not None]
        if len(values) < 2:
            continue
        mean = sum(values) / len(values)
        means.append(mean)
        within.extend((value - mean) ** 2 for value in values)
    if len(means) < 2 or not within:
        return {"decisions": 0}
    within_sd = (sum(within) / (len(within) - len(means))) ** 0.5
    mean_sd = (sum((m - sum(means) / len(means)) ** 2 for m in means) / (len(means) - 1)) ** 0.5
    return {"decisions": len(means), "world_sd": within_sd, "position_sd": mean_sd}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", required=True)
    parser.add_argument("--split", type=int, default=4,
                        help="worlds used to SELECT the judge's candidate; the remaining worlds evaluate it")
    args = parser.parse_args()
    rows = []
    for line in read_lines(args.log):
        parsed = parse_line(line)
        if parsed:
            rows.append(parsed)
    by_type = {}
    for row in rows:
        by_type.setdefault(row["type"], []).append(row)
    print(f"{args.log}: {len(rows)} audited decisions")
    for kind, group in sorted(by_type.items()):
        stats = summarise(group)
        if stats["decisions"] == 0:
            continue
        print(f"  {kind}: {stats['decisions']} decisions")
        print(f"    value's choice agrees with the end-of-game judge: {stats['agreement'] * 100:.1f}%")
        print(f"    judge's preferred candidate gains {stats['mean_advantage']:+.2f} points "
              f"(sd {stats['sd_advantage']:.1f}, se {stats['se_advantage']:.2f}) over the value's choice")
        honest = out_of_sample(group, args.split)
        if honest["decisions"] > 0:
            print(f"    OUT OF SAMPLE (select on {args.split} worlds, evaluate on the rest): "
                  f"agreement {honest['agreement'] * 100:.1f}%, "
                  f"advantage {honest['mean_advantage']:+.2f} points "
                  f"(se {honest['se_advantage']:.2f}, n {honest['decisions']})")
        spread = decompose(group, args.split)
        if spread["decisions"] > 0:
            share = spread["world_sd"] ** 2 / (spread["world_sd"] ** 2 + spread["position_sd"] ** 2)
            print(f"    VARIANCE: the world moves one decision by sd {spread['world_sd']:.1f} points, "
                  f"the position by sd {spread['position_sd']:.1f} "
                  f"-> about {share * 100:.0f}% of the variation is the deal")


if __name__ == "__main__":
    main()
