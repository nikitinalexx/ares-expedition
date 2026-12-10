"""Attribute the new lineage's mirror gap: which brick costs the 69 points?

The critic (11/12): the L1260b mirror changed TWO bricks (the trio AND the phase), and an AUC gap of 0.008 cannot produce 69 points,
so "a fresh-trio deficit" is unproven. Two free arms, each swapping ONE path:

  A  fresh trio (curr5) + the champion's remapped phase   -> if it still reads ~30 %, the TRIO is the culprit
  B  the champion's remapped trio + the fresh phase       -> if it reads ~60 %, the PHASE is most of the gap

Both keep the remapped champion's policy and mulligan, so only the named brick differs, and `league_run` now takes the deployment
flags from the candidate's RUN.json (junkMargin 117), so these numbers are deployment numbers.

    py -3 ml/attribute_mirror.py --games 1500 --seed 401
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REMAPPED = "D:/ares/bundles/2026-12-10_j117_remap"
FRESH = "D:/ares/bundles/2026-12-11_L1260b"          # curr5: the strongest fresh trio so far
sys.path.insert(0, HERE)
import league_run  # noqa: E402
import league_eval  # noqa: E402


def make_bundle(out, value, phase):
    if os.path.exists(os.path.join(out, "RUN.json")):
        return
    result = subprocess.run([sys.executable, "ml/make_bundle.py", "--out", out,
                             "--policy", os.path.join(REMAPPED, "models", "policy"),
                             "--value", value,
                             "--phase", phase,
                             "--mulligan", os.path.join(REMAPPED, "models", "mulligan"),
                             "--flags-from", os.path.join(REMAPPED, "RUN.json")], cwd=ROOT,
                            capture_output=True, text=True)
    if result.returncode != 0:
        raise SystemExit("make_bundle failed: " + (result.stdout or "")[-800:] + (result.stderr or "")[-800:])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--games", type=int, default=1500)
    parser.add_argument("--seed", type=int, default=401)
    args = parser.parse_args()
    champ_trio = ",".join(os.path.join(REMAPPED, "models", "value_%d" % i) for i in (1, 2, 3))
    champ_phase = os.path.join(REMAPPED, "models", "phase")
    fresh_trio = ",".join(os.path.join(FRESH, "models", "value_%d" % i) for i in (1, 2, 3))
    fresh_phase = os.path.join(FRESH, "models", "phase")

    arms = {"A_trio": (fresh_trio, champ_phase), "B_phase": (champ_trio, fresh_phase)}
    results = {}
    for name, (value, phase) in arms.items():
        bundle = "D:/ares/bundles/2026-12-11_" + name
        make_bundle(bundle, value, phase)
        league_run.GATE["off"] = True
        r = league_eval.mirror(os.path.join(bundle, "models"), os.path.join(REMAPPED, "models"),
                               os.path.join("C:/ares/tmp/attribute_mirror", name), args.games, args.seed,
                               extra=["ares.obs.layout=2026-12"])
        results[name] = r
        print("%s: %.2f%% [%.2f, %.2f] against the remapped champion" % (name, 100 * r["score"], 100 * r["ci"][0], 100 * r["ci"][1]), flush=True)
    json.dump(results, open("C:/ares/tmp/attribute_mirror/verdict.json", "w", encoding="utf-8"), indent=1)
    print(json.dumps({k: round(100 * v["score"], 2) for k, v in results.items()}, indent=1))


if __name__ == "__main__":
    main()
