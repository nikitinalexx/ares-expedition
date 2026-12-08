"""Policy-loop iteration 3: a corpus written by the CURRENT champion, a distilled policy, two fresh seeds.

The loop has paid twice (+1.45 then +0.86, the second below the +1.0 pre-declared bar). This is the third lap, run because it is
the only lever in the record that has ever paid and because the saturation claim deserves a third point rather than an
extrapolation. Nothing else changes: the value trio, the phase critic and the flags are the champion's.

    py -3 ml/policy_it7_chain.py --games 12000 --threads 14

Acceptance (pre-declared, L370): two fresh seeds, each with its own 8 000-game anchor against NETWORK clearing the champion's
65.8 [64.3, 67.2] and a 5 000-game league mirror above 50. A gain below +1.0 over the champion is recorded as the loop's
saturation point, not accepted.
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CHAMPION = "D:/ares/bundles/2026-12-09_j117"
DATA = "D:/ares/data/policy_it7"
PACK = "D:/ares/pack/policy_it7"
POLICIES = {"s1": "C:/ares/runs/policy/policy_it7_seed1", "s2": "C:/ares/runs/policy/policy_it7_seed2"}
BUNDLES = {"s1": "D:/ares/bundles/2026-12-09_policyit7", "s2": "D:/ares/bundles/2026-12-09_policyit7_s2"}


def run(command, **kwargs):
    print("[IT7] " + " ".join(command[:6]) + (" ..." if len(command) > 6 else ""), flush=True)
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, **kwargs)
    if result.returncode != 0:
        tail = (result.stdout or "").strip().splitlines()[-8:]
        err = (result.stderr or "").strip().splitlines()[-8:]
        raise SystemExit("step failed: " + " ".join(command[:4]) + "\n" + "\n".join(tail + err))
    return result


def corpus(games, threads):
    if os.path.exists(os.path.join(PACK, "manifest.json")):
        print("[IT7] pack exists: " + PACK, flush=True)
        return
    if not os.path.isdir(DATA) or not os.listdir(DATA):
        run([sys.executable, "ml/gen_corpus.py", "--out", DATA, "--games", str(games), "--threads", str(threads),
             "--bundle", CHAMPION])
    run([sys.executable, "ml/pack_dataset.py", "--data", DATA, "--out", PACK, "--candidates"])
    import shutil
    shutil.rmtree(DATA, ignore_errors=True)     # rule 7: the raw goes the moment the pack exists
    print("[IT7] packed, raw removed", flush=True)


def train(key):
    out = POLICIES[key]
    if os.path.isdir(out):
        return
    seed = "1" if key == "s1" else "2"
    run([sys.executable, "ml/train_policy_ce.py", "--packed", PACK, "--out", out,
         "--prev", os.path.join(CHAMPION, "models", "policy"), "--epochs", "2", "--seed", seed])


def freeze(key):
    out = BUNDLES[key]
    if os.path.isdir(out):
        return
    models = os.path.join(CHAMPION, "models")
    run([sys.executable, "ml/make_bundle.py", "--out", out, "--policy", POLICIES[key],
         "--value", ",".join(os.path.join(models, name) for name in ("value_1", "value_2", "value_3")),
         "--phase", os.path.join(models, "phase"), "--mulligan", os.path.join(models, "mulligan"),
         "--flags-from", os.path.join(CHAMPION, "RUN.json")])


def anchor(key, seed, out):
    if os.path.exists(out):
        return json.load(open(out, encoding="utf-8"))
    run([sys.executable, "ml/bundle_vs_network.py", "--bundle", BUNDLES[key], "--games", "8000",
         "--concurrency", "14", "--seed", str(seed), "--out", out])
    return json.load(open(out, encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--games", type=int, default=12000)
    parser.add_argument("--threads", type=int, default=14)
    parser.add_argument("--out", default="C:/ares/tmp/policy_it7_verdict.json")
    args = parser.parse_args()
    corpus(args.games, args.threads)
    for key, seed in (("s1", 111), ("s2", 112)):
        train(key)
        freeze(key)
        payload = anchor(key, seed, f"C:/ares/tmp/net_policyit7_{key}.json")
        print(f"[IT7] {key}: {100 * payload['aScore']:.2f}% "
              f"[{100 * payload['aScoreCi95Low']:.2f}, {100 * payload['aScoreCi95High']:.2f}]", flush=True)
    verdict = {"champion": "2026-12-09_j117", "champion_anchor": [0.643, 0.672]}
    for key in ("s1", "s2"):
        data = json.load(open(f"C:/ares/tmp/net_policyit7_{key}.json", encoding="utf-8"))
        verdict[key] = {"score": data["aScore"], "ci": [data["aScoreCi95Low"], data["aScoreCi95High"]],
                        "games": data["games"]}
    json.dump(verdict, open(args.out, "w", encoding="utf-8"), indent=1)
    print(json.dumps(verdict, indent=1))


if __name__ == "__main__":
    main()
