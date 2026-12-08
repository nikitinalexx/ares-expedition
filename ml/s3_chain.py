"""S3: distil the policy from the FRESHER teacher (`determinizeSamples=2`) and guard it against the champion.

The lever that has paid twice is the policy-distillation loop (+1.45, then +0.86), and it was saturating because its teacher
is the current search. `determinizeSamples=2` averages two determinised worlds on the decisions whose candidates deal cards,
which changes EVERY game (L595: 200 of 200), so the teacher is materially different. This chain:

  1. writes a 20 000-game corpus with the fresher teacher (the champion's own flags plus the one property),
  2. packs it (rule 7: the raw corpus is deleted as soon as the pack exists),
  3. trains the policy as a CHAIN from the champion's policy (`train_policy_ce --prev`),
  4. freezes `2026-12-09_teacher2` (the champion's bricks, only the policy replaced),
  5. anchors it against NETWORK on two seeds and compares with the champion's 65.8 [64.3, 67.2].

Acceptance (pre-declared): the candidate must not fall below champion - 0.5 (65.3) on either seed, and it is a CANDIDATE only
if it is above 65.8 by more than the combined interval. Anything else is a null recorded with its number.

    py -3 ml/s3_chain.py --games 20000 --threads 14
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CHAMPION = "D:/ares/bundles/2026-12-09_j117"
CANDIDATE = "D:/ares/bundles/2026-12-09_teacher2"
DATA = "D:/ares/data/teacher2_20k"
PACK = "D:/ares/pack/teacher2_20k"
POLICY = "C:/ares/runs/policy/teacher2_it1"
CHAMPION_ANCHOR = {"score": 0.658, "games": 4000, "ci": [0.643, 0.672], "row": "L594"}


def run(command, **kwargs):
    print("[S3] " + " ".join(command[:6]) + (" ..." if len(command) > 6 else ""), flush=True)
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, **kwargs)
    if result.returncode != 0:
        tail = (result.stdout or "").strip().splitlines()[-8:]
        err = (result.stderr or "").strip().splitlines()[-8:]
        raise SystemExit("step failed: " + " ".join(command[:4]) + "\n" + "\n".join(tail + err))
    return result


def corpus(games, threads):
    if os.path.exists(os.path.join(PACK, "manifest.json")):
        print("[S3] pack already exists: " + PACK, flush=True)
        return
    if not os.path.isdir(DATA) or len(os.listdir(DATA)) == 0:
        run([sys.executable, "ml/gen_corpus.py", "--out", DATA, "--games", str(games), "--threads", str(threads),
             "--set", "ares.agent.search.determinizeSamples=2"])
    run([sys.executable, "ml/pack_dataset.py", "--data", DATA, "--out", PACK, "--candidates"])
    # Rule 7: the raw corpus is deleted the moment the pack exists (it is the same information, several times larger).
    shutil.rmtree(DATA, ignore_errors=True)
    print("[S3] packed and the raw corpus removed", flush=True)


def train():
    if os.path.isdir(POLICY):
        print("[S3] policy already trained: " + POLICY, flush=True)
        return
    run([sys.executable, "ml/train_policy_ce.py", "--packed", PACK, "--out", POLICY,
         "--prev", os.path.join(CHAMPION, "models", "policy")])


def freeze():
    if os.path.isdir(CANDIDATE):
        print("[S3] candidate already frozen: " + CANDIDATE, flush=True)
        return
    models = os.path.join(CHAMPION, "models")
    run([sys.executable, "ml/make_bundle.py", "--out", CANDIDATE, "--policy", POLICY,
         "--value", ",".join(os.path.join(models, name) for name in ("value_1", "value_2", "value_3")),
         "--phase", os.path.join(models, "phase"), "--mulligan", os.path.join(models, "mulligan"),
         "--flags-from", os.path.join(CHAMPION, "RUN.json")])


def anchor(seed, out):
    if os.path.exists(out):
        return json.load(open(out, encoding="utf-8"))
    run([sys.executable, "ml/bundle_vs_network.py", "--bundle", CANDIDATE, "--games", "4000", "--concurrency", "14",
         "--seed", str(seed), "--out", out])
    return json.load(open(out, encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--games", type=int, default=20000)
    parser.add_argument("--threads", type=int, default=14)
    parser.add_argument("--out", default="C:/ares/tmp/s3_verdict.json")
    args = parser.parse_args()
    corpus(args.games, args.threads)
    train()
    freeze()
    samples = [anchor(97, "C:/ares/tmp/net_teacher2_s97.json"),
               anchor(98, "C:/ares/tmp/net_teacher2_s98.json")]
    total = sum(item["games"] for item in samples)
    wins = sum(item["aScore"] * item["games"] for item in samples)
    score = wins / total
    low = min(item["aScore"] for item in samples)
    payload = {"candidate": "2026-12-09_teacher2", "score": round(score, 4),
               "samples": [round(item["aScore"], 4) for item in samples], "games": total,
               "champion": CHAMPION_ANCHOR,
               "delta_points": round(100 * (score - CHAMPION_ANCHOR["score"]), 2),
               "guard": ("PASS: not below champion - 0.5 on either seed" if low >= CHAMPION_ANCHOR["score"] - 0.005
                         else "FAIL: a seed fell below champion - 0.5"),
               "verdict": ("ACCEPT (above the champion by more than the combined interval)"
                           if score - CHAMPION_ANCHOR["score"] > 0.005 + (0.0053 ** 2 + (0.0074 ** 2)) ** 0.5
                           else "NULL (inside the champion's interval)")}
    json.dump(payload, open(args.out, "w", encoding="utf-8"), indent=1)
    print(json.dumps(payload, indent=1))


if __name__ == "__main__":
    main()
