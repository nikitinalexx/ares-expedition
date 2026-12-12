"""Does the opponent's engine STRENGTH carry anything beyond the opponent's blue-card COUNT?

Why (11/12, L663, the critic's next step): the card-value line is closed by rule - V is V(state, card), and the state's card
information is the net's job. The one open STATE question is the opponent's engine: the behaviour is learnable (-0.402 weight
when the count is masked, L510) but loses to the count while the count exists, and the count is informative (masking it costs 2.5
points, L511). The record's design sketch (NOW.md, OPEN) asks for `ctx:opponent_engine_score` and a proxy test BEFORE any code:
in a regression of the value on the new column WITH the count included, the new column must carry weight - otherwise it is a
second proxy of the count.

This tool runs that test on an EXISTING pack. Nothing is re-encoded and no game is played: the observation already carries
`op_blue_cards_count` and three activation/composition columns, so the question "is strength beyond the count" can be asked of
the data the net actually sees. The test has two halves, both reported:

  * the coefficient of the engine column CONDITIONAL on the count, with a cluster-robust standard error (rows of one game are
    not independent) - "clear of zero" means |t| > 3;
  * the out-of-sample gain: fit on half the GAMES, score the other half, compare MSE with and without the column. A coefficient
    that is significant but buys nothing out of sample is a re-parameterisation of the count, not information.

    py -3 ml/engine_column_screen.py --pack C:/ares/pack/curr11cond
    py -3 ml/engine_column_screen.py --pack C:/ares/pack/curr11cond --types PICK_PHASE,BUILD_CARD
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

COUNT = "op_blue_cards_count"
CANDIDATES = ("ctx:opponent_activated_blue_cards", "ctx:opponent_extra_blue_activations",
              "ctx:opponent_blue_red_builds")


def load(pack, names, decision, limit, seed):
    manifest = json.load(open(os.path.join(pack, "manifest.json"), encoding="utf-8"))
    info = manifest["types"].get(decision)
    if not info or not info["rows"]:
        return None
    obs_path = os.path.join(pack, decision + ".obs.f16")
    obs = np.memmap(obs_path, dtype=np.float16, mode="r").reshape(int(info["rows"]), len(names))
    with np.load(os.path.join(pack, decision + ".lab.npz")) as labels:
        margin = labels["margin"].astype(np.float32)
        game = labels["game"]
        round_number = labels["round"].astype(np.float32)
    take = np.arange(info["rows"])
    if limit and info["rows"] > limit:
        rng = np.random.default_rng(seed)
        take = rng.choice(info["rows"], limit, replace=False)
        take.sort()
    columns = {}
    for name in (COUNT,) + CANDIDATES:
        index = names.index(name) if name in names else -1
        if index >= 0:
            columns[name] = np.asarray(obs[take, index], dtype=np.float32)
    del obs
    return {"margin": margin[take] / 20.0, "game": game[take], "round": round_number[take],
            "columns": columns, "rows": len(take)}


def design(count, engine, round_number, with_engine, with_interaction):
    parts = [np.ones_like(count), count]
    if with_engine:
        parts.append(engine)
    if with_interaction:
        parts.append(engine * round_number)
    return np.stack(parts, axis=1)


def cluster_fit(X, y, game):
    """OLS with a cluster-robust covariance by game; returns (beta, robust se)."""
    xtx_inv = np.linalg.pinv(X.T @ X)
    beta = xtx_inv @ (X.T @ y)
    residual = y - X @ beta
    meat = np.zeros((X.shape[1], X.shape[1]))
    order = np.argsort(game)
    game_sorted, X_sorted, r_sorted = game[order], X[order], residual[order]
    boundaries = np.flatnonzero(np.diff(game_sorted)) + 1
    for block_x, block_r in zip(np.split(X_sorted, boundaries), np.split(r_sorted, boundaries)):
        score = block_x.T @ block_r
        meat += np.outer(score, score)
    covariance = xtx_inv @ meat @ xtx_inv
    return beta, np.sqrt(np.diag(covariance))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--types", default="PICK_PHASE")
    parser.add_argument("--names", default="D:/ares/tmp/names_2026-12.json")
    parser.add_argument("--rows", type=int, default=120000)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()
    names = json.load(open(args.names, encoding="utf-8"))

    for decision in [t.strip() for t in args.types.split(",") if t.strip()]:
        data = load(args.pack, names, decision, args.rows, args.seed)
        if data is None:
            print("%s: no rows" % decision)
            continue
        if COUNT not in data["columns"]:
            raise SystemExit("%s: the pack has no %s column - wrong layout?" % (decision, COUNT))
        count = data["columns"][COUNT]
        round_number = data["round"] / 40.0
        y = data["margin"] - data["margin"].mean()
        game = data["game"]

        # game-disjoint halves, so the out-of-sample number is honest
        unique = np.unique(game)
        rng = np.random.default_rng(args.seed)
        # keep the ids as an ARRAY: a list of Python ints above 2^63 is converted to int64 by np.isin and every id misses (the
        # split then looked empty and every number was nan - caught by the empty-train warning, fixed here)
        train_games = rng.choice(unique, len(unique) // 2, replace=False)
        train = np.isin(game, train_games)
        test = ~train
        if train.sum() == 0 or test.sum() == 0:
            raise SystemExit("the game split produced an empty half - refusing to report a number")

        print("\n%s: %d rows, %d games, round %.1f +- %.1f, count %.2f +- %.2f"
              % (decision, data["rows"], len(unique), 40 * round_number.mean(), 40 * round_number.std(),
                 count.mean(), count.std()))
        print("%-42s %9s %7s %10s %10s" % ("engine column", "beta", "t", "MSE out", "vs count"))
        # the SAME information in the count's units: an engine measure per round. The record's sketch asked for a level column
        # "in the count's units"; a per-round normalisation is the one form that is not just the count again.
        derived = {}
        for name in CANDIDATES:
            if name in data["columns"]:
                derived["  " + name + "/(round+1)"] = data["columns"][name] / (data["round"] + 1.0)

        for name in list(CANDIDATES) + list(derived):
            if name in derived:
                engine = derived[name]
            elif name not in data["columns"]:
                print("%-42s (not in this layout)" % name)
                continue
            else:
                engine = data["columns"][name]
            base = design(count, engine, round_number, False, False)
            full = design(count, engine, round_number, True, False)
            interaction = design(count, engine, round_number, True, True)

            def out_of_sample(X):
                beta_fit = np.linalg.lstsq(X[train], y[train], rcond=None)[0]
                return float(np.mean((y[test] - X[test] @ beta_fit) ** 2))

            mse_base = out_of_sample(base)
            beta, se = cluster_fit(full[train], y[train], game[train])
            t_stat = beta[2] / se[2] if se[2] else float("nan")
            mse_full = out_of_sample(full)
            print("%-42s %+9.3f %7.2f %10.4f %10.4f" % (name, beta[2], t_stat, mse_full,
                                                        100 * (mse_base - mse_full) / mse_base))
            beta_i, se_i = cluster_fit(interaction[train], y[train], game[train])
            if se_i[3]:
                mse_interaction = out_of_sample(interaction)
                print("%-42s %+9.3f %7.2f %10.4f %10.4f" % ("  x round", beta_i[3], beta_i[3] / se_i[3],
                                                            mse_interaction,
                                                            100 * (mse_base - mse_interaction) / mse_base))

        print("\nreading (the gate is fixed before the numbers): a column is INFORMATION only if its coefficient is clear of zero")
        print("conditional on the count (|t| > 3) AND it lowers the out-of-sample MSE relative to the count alone. A significant")
        print("coefficient with no out-of-sample gain is the count re-parameterised - close the column and say so.")


if __name__ == "__main__":
    main()
