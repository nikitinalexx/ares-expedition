"""S3's pre-screen: does a fresher teacher (`determinizeSamples=2`) change any decision at all?

Review 19's condition: `determinizeSamples` bites only where a candidate's action deals cards, so a divergence count over all
fixed states cannot decide the line - it must be read where the teacher's averaging can act. The honest screen is an upper
BOUND: run the champion at samples 1 and 2 on the same seeds, compare every recorded decision, and report the divergence
overall and per type. Any deal-sensitive divergence is a subset of what this counts, so a small share kills the line without
needing a deal mark; a large share says the teacher is a different teacher and a distillation night is worth spending.

    py -3 ml/teacher_divergence.py --games 200 --seed 5 --threads 6
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402
import gen_corpus  # noqa: E402

CHAMPION = "D:/ares/bundles/2026-12-08_policyit6"


def flags():
    return json.load(open(os.path.join(CHAMPION, "RUN.json"), encoding="utf-8-sig"))["flags"]


def run_arm(samples, games, seed, threads, out):
    if os.path.isdir(out):
        shutil.rmtree(out, ignore_errors=True)
    command = ["java", "-Xmx10g"]
    for key, value in flags().items():
        command.append(f"-D{key}={value}")
    command.append(f"-Dares.agent.search.determinizeSamples={samples}")
    command += ["-cp", gen_corpus.classpath(), "com.terraforming.ares.selfplay.SelfPlayMain", "--mode", "play",
                "--out", out, "--games", str(games), "--games-per-chunk", str(games), "--threads", str(threads),
                "--seed", str(seed), "--max-rows-per-game-type", "99"]
    if subprocess.run(command, cwd=os.path.dirname(HERE)).returncode != 0:
        raise SystemExit(f"arm determinizeSamples={samples} failed")


def choices(pack, decision):
    """chosen candidate id per (game ORDINAL, step, seat).

    The game id is a timestamp-based u64, so two runs of the same seed carry DIFFERENT ids for the same game (measured 08/12:
    15939...86016 against 15386...608192, both 200 contiguous values). The join therefore uses the ordinal inside the run, which
    is the same game when the seed and the chunking are the same - and the row counts (138 913 in both arms) confirm that they
    played the same games.
    """
    block = ares_data.open_packed_type(pack, decision)
    ids = block["ids"]
    chosen = block["chosen"]
    games = [int(value) for value in block["game"]]
    steps = block["step"]
    seats = block["seat"]
    low = min(games) if games else 0
    out = {}
    for index in range(len(chosen)):
        pick = int(ids[index][int(chosen[index])])
        out[((games[index] - low), int(steps[index]), int(seats[index]))] = pick
    return out


def compare(pack_a, pack_b, types):
    report = {}
    total_same = total_diff = 0
    games_differ = set()
    for decision in types:
        try:
            one = choices(pack_a, decision)
            two = choices(pack_b, decision)
        except Exception:      # a type absent from one arm
            continue
        shared = set(one) & set(two)
        differ = sum(1 for key in shared if one[key] != two[key])
        total_same += len(shared) - differ
        total_diff += differ
        games_differ |= {key[0] for key in shared if one[key] != two[key]}
        report[decision] = {"rows": len(shared), "differ": differ,
                            "share": round(differ / len(shared), 4) if shared else None}
    total = total_same + total_diff
    report["_all"] = {"rows": total, "differ": total_diff,
                      "share": round(total_diff / total, 4) if total else None,
                      "games_with_a_difference": len(games_differ)}
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--games", type=int, default=200)
    parser.add_argument("--seed", type=int, default=5)
    parser.add_argument("--threads", type=int, default=6)
    parser.add_argument("--out", default="C:/ares/tmp/teacher_divergence.json")
    args = parser.parse_args()
    root = os.path.dirname(HERE)
    arms = {}
    for samples in (1, 2):
        data = f"C:/ares/data/teacher_s{samples}"
        pack = f"C:/ares/pack/teacher_s{samples}"
        if not os.path.exists(os.path.join(pack, "manifest.json")):
            run_arm(samples, args.games, args.seed, args.threads, data)
            subprocess.run([sys.executable, "ml/pack_dataset.py", "--data", data, "--out", pack, "--candidates"],
                           cwd=root, check=True, capture_output=True)
        arms[samples] = pack
    manifest = ares_data.open_pack(arms[1])
    types = sorted({name for name in manifest.get("types", {})} if isinstance(manifest.get("types"), dict) else [])
    if not types:
        types = sorted(os.listdir(os.path.join(arms[1], "decisions")))
    report = compare(arms[1], arms[2], types)
    if not report["_all"]["rows"]:
        # A divergence screen that compares nothing reads as "the teacher changes nothing" - the silent-no-op class. The two
        # arms must play the SAME games (same --seed) for a decision-by-decision comparison to exist at all.
        raise SystemExit("no shared decisions between the two arms: they did not play the same games (check --seed), so the "
                         "divergence cannot be measured")
    payload = {"games": args.games, "seed": args.seed, "by_type": report,
               "reading": ("the fresher teacher changes a meaningful share of decisions: a distillation night is worth it"
                           if report["_all"]["share"] and report["_all"]["share"] > 0.02
                           else "the fresher teacher barely changes a decision: the lever cannot pay above the noise")}
    json.dump(payload, open(args.out, "w", encoding="utf-8"), indent=1)
    print(json.dumps(payload, indent=1))


if __name__ == "__main__":
    main()
