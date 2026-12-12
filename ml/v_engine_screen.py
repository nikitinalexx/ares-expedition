"""Does the SERVED trio price the engine interaction the MARGIN shows? Review 32's 1-hour test.

The margin's round-interaction is strong and validated (`engine_column_screen.py`: PICK_PHASE `opponent_activated_blue_cards
x round` t = +15.9 on `curr7net`, L664 measured +14.0; BUILD_CARD `opponent_blue_red_builds x round` t = +30.3 against the
recorded +22.4). The open question is whether the DEPLOYED CRITIC uses the same signal: L501/L502 showed the decisions are flat
in the opponent's engine, which is not the same statement about V. This tool runs the identical design with the served trio's
V as the dependent variable, on the same rows, so the two t's are comparable.

    py -3 ml/v_engine_screen.py --pack C:/ares/pack/champ1282sp --names D:/ares/tmp/names_2026-12a.json \
        --models <served>/value_1,<served>/value_2,<served>/value_3 --types PICK_PHASE,BUILD_CARD --rows 20000

Rule (review 32): margin t >= 10 and ensemble-V t < 2 -> the net does not price what is encoded (a retrained member is the
only test); V |t| >= 3 -> the net does price it and the defect is downstream; 2 <= |t| < 3 -> inconclusive.
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common_pack_score  # noqa: E402
import engine_column_screen as screen  # noqa: E402


def load(pack, names, decision, limit, seed):
    manifest = json.load(open(os.path.join(pack, "manifest.json"), encoding="utf-8"))
    info = manifest["types"].get(decision)
    path = os.path.join(pack, decision + ".obs.f16")
    if not info or not info.get("rows") or not os.path.exists(path):
        return None
    obs = np.memmap(path, dtype=np.float16, mode="r").reshape(int(info["rows"]), len(names))
    with np.load(os.path.join(pack, decision + ".lab.npz")) as labels:
        margin = labels["margin"].astype(np.float32)
        game = labels["game"]
        rounds = labels["round"].astype(np.float32)
    take = np.arange(info["rows"])
    if limit and info["rows"] > limit:
        rng = np.random.default_rng(seed)
        take = np.sort(rng.choice(info["rows"], limit, replace=False))
    rows = np.asarray(obs[take], dtype=np.float32)
    del obs
    columns = {}
    for name in (screen.COUNT,) + screen.CANDIDATES:
        if name in names:
            columns[name] = rows[:, names.index(name)]
    return {"obs": rows, "margin": margin[take] / 20.0 - float((margin[take] / 20.0).mean()),
            "game": game[take], "round": rounds[take], "columns": columns, "rows": len(take)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--names", required=True)
    parser.add_argument("--models", required=True)
    parser.add_argument("--types", default="PICK_PHASE,BUILD_CARD")
    parser.add_argument("--rows", type=int, default=20000)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()

    names = json.load(open(args.names, encoding="utf-8"))
    members = []
    for directory in [part.strip() for part in args.models.split(",") if part.strip()]:
        meta, params = common_pack_score.load_model(directory)
        if int(meta["obsSize"]) != len(names):
            raise SystemExit("%s is %d wide, the pack is %d" % (directory, meta["obsSize"], len(names)))
        members.append((os.path.basename(os.path.dirname(directory)) + "/" + os.path.basename(directory),
                        meta, params))

    for decision in [part.strip() for part in args.types.split(",") if part.strip()]:
        data = load(args.pack, names, decision, args.rows, args.seed)
        if data is None:
            print("%s: no rows" % decision)
            continue
        if screen.COUNT not in data["columns"]:
            raise SystemExit("%s: the pack has no %s column" % (decision, screen.COUNT))
        count = data["columns"][screen.COUNT]
        rounds = data["round"] / 40.0
        game = data["game"]
        v_parts = []
        for _label, meta, params in members:
            v_parts.append(np.array([common_pack_score.numpy_forward(params, meta["clip"], row)
                                     for row in data["obs"]], dtype=np.float64))
        values = np.mean(v_parts, axis=0)
        values = values - values.mean()
        print("\n%s: %d rows, %d games" % (decision, data["rows"], len(np.unique(game))))
        print("%-44s %9s %7s | %9s %7s" % ("engine column (interaction x round)", "margin t", "beta", "V t", "beta"))
        for name in list(screen.CANDIDATES) + ["  " + c + "/(round+1)" for c in screen.CANDIDATES]:
            if name.startswith("  "):
                base_name = name.strip()[:-len("/(round+1)")]
                if base_name not in data["columns"]:
                    continue
                engine = data["columns"][base_name] / (data["round"] + 1.0)
            else:
                if name not in data["columns"]:
                    continue
                engine = data["columns"][name]
            interaction = screen.design(count, engine, rounds, True, True)
            beta_margin, se_margin = screen.cluster_fit(interaction, data["margin"], game)
            beta_value, se_value = screen.cluster_fit(interaction, values, game)
            t_margin = beta_margin[3] / se_margin[3] if se_margin[3] else float("nan")
            t_value = beta_value[3] / se_value[3] if se_value[3] else float("nan")
            print("%-44s %+9.2f %7.3f | %+9.2f %7.3f"
                  % (name, t_margin, beta_margin[3], t_value, beta_value[3]))
        print(json.dumps({"pack": args.pack, "decision": decision, "rows": data["rows"],
                          "games": int(len(np.unique(game)))}, indent=0).replace("\n", " "))

    print("\nreading: margin t >= 10 with ensemble-V |t| < 2 -> the net does not price what is encoded (retrain, no layout);")
    print("ensemble-V |t| >= 3 -> the net prices it, the defect is downstream; 2 <= |t| < 3 -> inconclusive.")


if __name__ == "__main__":
    main()
