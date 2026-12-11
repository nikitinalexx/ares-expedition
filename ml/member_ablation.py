"""The member ablation the critic asked for (L650): which member to build on, before any more games.

All arms use the SAME phase critic (the champion's remapped one), the SAME layout, the SAME seed and 1 500 per direction against the
remapped champion; only the value members differ:

  T0  trio1                                        (already measured: 38.26 % [36.76, 39.77])
  T1  {remap value_1, curr5 s1}                    drop the weak NETWORK member (the aggregate is a MEAN, so it dilutes)
  T2  {remap value_1, curr5 s1, curr5 s2}          replace NETWORK by a second curr5 seed (same family, more members)
  T3  {remap value_1, curr5 s1, curr8sp s1}        the self-play family, whose margins are informative
  T4  trio1 + -Dares.agent.search.aggregate=median a flag, no retraining: does the aggregation interact with member quality?

    py -3 ml/member_ablation.py --arms T1,T2,T4 --games 1500 --seed 601
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REMAPPED = "D:/ares/bundles/2026-12-10_j117_remap"
TRIO1 = "D:/ares/bundles/2026-12-11_trio1"
TRIO1_VALUE = ",".join(os.path.join(TRIO1, "models", "value_%d" % i) for i in (1, 2, 3))
REMAPPED_VALUE_1 = os.path.join(REMAPPED, "models", "value_1")
REMAPPED_VALUE_2 = os.path.join(REMAPPED, "models", "value_2")
REMAPPED_VALUE_3 = os.path.join(REMAPPED, "models", "value_3")
CURR5_S1 = "C:/ares/runs/value/2026-12-11_trio1/from_pack_0"
CURR5_S2 = "C:/ares/runs/value/2026-12-11_trio1/from_pack_0"      # placeholder, replaced below if missing
CURR5_SEEDS = "C:/ares/runs/value/2026-12-11_L1260b"                # value_s1..s3 on curr5
CURR8 = "C:/ares/runs/value/2026-12-11_curr8sp_s1"
CURR9 = "C:/ares/runs/value/2026-12-11_curr9ex_s1"   # the explored corpus member (self-play with 0.2 random on three types)
CURR8_SCORE = "C:/ares/runs/value/2026-12-11_curr8sp_score"   # the same corpus, target `myscore` instead of `margin`
CURR11 = "C:/ares/runs/value/2026-12-11_curr11cond_s1"        # the champion's own CONDITIONAL plan world (planmix's shape)
PHASE = os.path.join(REMAPPED, "models", "phase")

sys.path.insert(0, HERE)
import league_run  # noqa: E402
import league_eval  # noqa: E402

ARMS = {
    "T0": (TRIO1_VALUE, None),
    "T1": (",".join([REMAPPED_VALUE_1, CURR5_S1]), None),
    "T2": (",".join([REMAPPED_VALUE_1, os.path.join(CURR5_SEEDS, "value_s1"),
                     os.path.join(CURR5_SEEDS, "value_s2")]), None),
    "T3": (",".join([REMAPPED_VALUE_1, CURR5_S1, CURR8]), None),
    "T4": (TRIO1_VALUE, "median"),
    "T5": (",".join([REMAPPED_VALUE_1, CURR9]), None),
    "T6": (",".join([REMAPPED_VALUE_1, CURR5_S1, CURR9]), None),   # against T3: explored vs plain self-play
    "T7": (",".join([REMAPPED_VALUE_1, CURR8_SCORE]), None),       # the TARGET question, in the T1 shape
    "T8": (",".join([REMAPPED_VALUE_1, CURR11]), None),            # the CONDITIONAL plan world, in the T1 shape
    # The DEPLOYMENT question the critic says was never run (L656): a fresh member ADDED to the base's trio, and the three swaps
    # that replace ONE base member. The mean aggregation decides whether a fresh member dilutes or adds exactly here.
    "T9": (",".join([REMAPPED_VALUE_1, REMAPPED_VALUE_2, CURR8]), None),
    "T10": (",".join([REMAPPED_VALUE_1, REMAPPED_VALUE_3, CURR8]), None),
    "T11": (",".join([REMAPPED_VALUE_2, REMAPPED_VALUE_3, CURR8]), None),
    "T12": (",".join([REMAPPED_VALUE_1, REMAPPED_VALUE_2, REMAPPED_VALUE_3, CURR8]), None),
    # The deployment shape ABSORBS a fresh member (T12 = 50.00 %, L657), so the next question is whether it absorbs MORE: the
    # ensemble is a mean, and extra members with different corpora/targets add diversity at no measured cost.
    "T13": (",".join([REMAPPED_VALUE_1, REMAPPED_VALUE_2, REMAPPED_VALUE_3, CURR8_SCORE]), None),
    "T14": (",".join([REMAPPED_VALUE_1, REMAPPED_VALUE_2, REMAPPED_VALUE_3, CURR5_S1, CURR8]), None),
    "T15": (",".join([REMAPPED_VALUE_1, REMAPPED_VALUE_2, REMAPPED_VALUE_3, CURR5_S1, CURR8, CURR9]), None),
}


def make_bundle(out, value):
    if os.path.exists(os.path.join(out, "RUN.json")):
        return
    members = len([part for part in value.split(",") if part])
    result = subprocess.run([sys.executable, "ml/make_bundle.py", "--out", out, "--members", str(members),
                             "--policy", os.path.join(REMAPPED, "models", "policy"), "--value", value,
                             "--phase", PHASE, "--mulligan", os.path.join(REMAPPED, "models", "mulligan"),
                             "--flags-from", os.path.join(REMAPPED, "RUN.json")], cwd=ROOT,
                            capture_output=True, text=True)
    if result.returncode != 0:
        raise SystemExit("make_bundle failed for " + out + ": " + (result.stdout or "")[-600:] + (result.stderr or "")[-600:])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--arms", default="T1,T2,T4")
    parser.add_argument("--games", type=int, default=1500)
    parser.add_argument("--seed", type=int, default=601)
    args = parser.parse_args()
    results = {}
    for name in [arm.strip() for arm in args.arms.split(",") if arm.strip()]:
        if name not in ARMS:
            raise SystemExit("unknown arm " + name)
        value, aggregate = ARMS[name]
        if any(not os.path.isdir(part) for part in value.split(",")):
            print("[ABL] %s skipped: a member is missing (%s)" % (name, value), flush=True)
            continue
        bundle = "D:/ares/bundles/2026-12-11_abl_" + name
        make_bundle(bundle, value)
        extra = ["ares.obs.layout=2026-12"] + (["ares.agent.search.aggregate=" + aggregate] if aggregate else [])
        league_run.GATE["off"] = True   # declared: a first-lineage bundle cannot pass the candidate gate (L644/L650)
        r = league_eval.mirror(os.path.join(bundle, "models"), os.path.join(REMAPPED, "models"),
                               os.path.join("C:/ares/tmp/member_ablation", name), args.games, args.seed, extra=extra,
                               shape=True)
        results[name] = r
        print("%s: %.2f%% [%.2f, %.2f]" % (name, 100 * r["score"], 100 * r["ci"][0], 100 * r["ci"][1]), flush=True)
    os.makedirs("C:/ares/tmp/member_ablation", exist_ok=True)
    json.dump(results, open("C:/ares/tmp/member_ablation/verdict.json", "w", encoding="utf-8"), indent=1)
    print(json.dumps({k: round(100 * v["score"], 2) for k, v in results.items()}, indent=1))


if __name__ == "__main__":
    main()
