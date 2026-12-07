"""PAIRED cells: two arms, the same decks, one game-by-game comparison.

L571: the engine is reproducible (`--seed` pins every draw, including the player ids), and `SimulationCompareController` now writes
per-game outcomes (`-Dares.compare.pergame=FILE`). With the same seed, game i of the candidate plays the SAME deck as game i of the
control, so the two arms can be compared PAIRED - the variance of the difference collapses and far fewer games are needed for the
same precision.

    py -3 ml/paired_cell.py --a <bundle> --b <bundle> --opponent NETWORK --games 2000 --seed 7 --out DIR

Writes `paired.json`: the per-arm score, the paired difference with its paired bootstrap interval, discordant counts (McNemar), and
the score the same design would need UNPAIRED for the same precision (the variance ratio, as a dividend).
"""
import argparse
import json
import os
import random
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import league_run  # noqa: E402

ROOT = os.path.dirname(HERE)


def run_arm(bundle, opponent, games, seed, out, pergame):
    models = os.path.join(bundle, "models")
    league_run.BUNDLE_MEMBERS["arm"] = models
    league_run.BUNDLE_MEMBERS["opp"] = os.path.join(opponent, "models") if os.path.isdir(os.path.join(opponent, "models")) else opponent
    extra = [f"ares.compare.pergame={pergame}"]
    league_run.run_cell("bundle", "arm", "opp", os.path.join(out, os.path.basename(bundle)), games,
                        concurrency=14, swap=False, force=True, extra=extra, design=None, seed=seed)
    return os.path.join(out, os.path.basename(bundle), "arm-vs-opp.json")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--a", required=True, help="candidate bundle")
    parser.add_argument("--b", required=True, help="control bundle")
    parser.add_argument("--opponent", default="D:/ares/bundles/2026-12-07_phaseworld4")
    parser.add_argument("--games", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    os.makedirs(args.out, exist_ok=True)
    pergame_a = os.path.join(args.out, "pergame_a.csv")
    pergame_b = os.path.join(args.out, "pergame_b.csv")
    cell_a = run_arm(args.a, args.opponent, args.games, args.seed, args.out, pergame_a)
    cell_b = run_arm(args.b, args.opponent, args.games, args.seed, args.out, pergame_b)

    def outcomes(path):
        """index -> (outcome, deck fingerprint). Outcome: 1 win, -1 loss, 0 draw, 2 failed.

        A 2-column line is a file written by an older build (no fingerprint): it cannot prove the pairing, so it is counted and
        the run exits with a reason instead of dividing by an empty intersection (review 14).
        """
        table, legacy = {}, 0
        with open(path, encoding="utf-8") as handle:
            for line in handle:
                if not line.strip():
                    continue
                parts = line.strip().split(",")
                if len(parts) < 3:
                    legacy += 1
                table[int(parts[0])] = (int(parts[1]), parts[2] if len(parts) > 2 else "-")
        return table, legacy

    a, legacy_a = outcomes(pergame_a)
    b, legacy_b = outcomes(pergame_b)
    if legacy_a or legacy_b:
        print("[PAIRED] REFUSED: %d and %d lines carry no deck fingerprint - these files predate the pinned build, so the pairing "
              "cannot be verified. Re-run both arms from one build." % (legacy_a, legacy_b))
        sys.exit(1)
    common = [index for index in sorted(set(a) & set(b))
              if a[index][0] != 2 and b[index][0] != 2 and a[index][1] == b[index][1] and a[index][1] != "-"]
    if len(common) < args.games * 0.9:
        print("[PAIRED] WARNING: only %d of %d games have the same deck and no failure - the pairing is not real" % (
            len(common), args.games))
    diffs = [a[index][0] - b[index][0] for index in common]
    mean_diff = sum(diffs) / len(diffs)
    # paired bootstrap over games
    random.seed(1)
    boots = []
    for _ in range(400):
        sample = [diffs[random.randrange(len(diffs))] for _ in range(len(diffs))]
        boots.append(sum(sample) / len(sample))
    boots.sort()
    low, high = boots[int(0.025 * len(boots))], boots[int(0.975 * len(boots))]
    # unpaired variance of the two arms, for the dividend
    # draws count 0.5, as the cell itself scores them (review 13: a wins-only rate disagrees with the cell beside it)
    score_a = sum(0.5 if a[index][0] == 0 else (1.0 if a[index][0] > 0 else 0.0) for index in common) / len(common)
    score_b = sum(0.5 if b[index][0] == 0 else (1.0 if b[index][0] > 0 else 0.0) for index in common) / len(common)
    var_paired = (sum((d - mean_diff) ** 2 for d in diffs) / (len(diffs) - 1)) / len(diffs)
    var_unpaired = (score_a * (1 - score_a) + score_b * (1 - score_b)) / len(common)
    dividend = (var_unpaired / var_paired) if var_paired > 0 else None
    payload = {"candidate": os.path.basename(args.a), "control": os.path.basename(args.b),
               "opponent": os.path.basename(args.opponent), "games": len(common), "seed": args.seed,
               "candidate_score": score_a, "control_score": score_b,
               "paired_delta": mean_diff, "paired_ci": [low, high],
               "discordant": {"candidate_only": sum(1 for d in diffs if d > 0),
                              "control_only": sum(1 for d in diffs if d < 0)},
               "games_needed_ratio": dividend,
               "reading": "the candidate is better" if low > 0 else ("the control is better" if high < 0 else "no difference")}
    json.dump(payload, open(os.path.join(args.out, "paired.json"), "w", encoding="utf-8"), indent=1)
    print("[PAIRED] %s %.3f vs %s %.3f over %d games: delta %+.3f [%+.3f, %+.3f] -> %s (paired variance dividend %.1fx)" % (
        os.path.basename(args.a), score_a, os.path.basename(args.b), score_b, len(common), mean_diff, low, high,
        payload["reading"], dividend or 0))


if __name__ == "__main__":
    main()
