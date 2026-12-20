"""Does a column set add predictive power beyond the rest of the vector? The kill test for any layout bump.

Why (12/12, L691 + review 31): two information bumps were shipped as correctness and read as strength at 0/2 (BUILDER +0.5,
achievements -0.24). A third bump has to be argued as a GAIN with an instrument before a corpus is generated - and the
instrument must answer "does the value function get anything the other 1282 columns do not already say", on held-out GAMES,
not rows. The probe fits the same family the critic is (a linear logit on the margin's sign), compares the base vector with
the base + the candidate columns, and bootstraps over games so a 0.003 AUC wobble is not read as a signal.

    py -3 ml/column_probe.py --pack C:/ares/pack/served_net1282 --names D:/ares/tmp/names_2026-12a.json \
        --add milestone_BUILDER_achievedByMe,milestone_BUILDER_achievedByOpponent --rows 20000

Exit 0 always; the NUMBER is the readout: held-out AUC diff and its game-level 95 % interval, and the log-loss delta.
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))


def load_rows(pack, names, types, limit, seed):
    manifest = json.load(open(os.path.join(pack, "manifest.json"), encoding="utf-8"))
    rng = np.random.default_rng(seed)
    xs, ys, gs = [], [], []
    for decision in types:
        info = manifest["types"].get(decision)
        path = os.path.join(pack, decision + ".obs.f16")
        if not info or not os.path.exists(path) or not info.get("rows"):
            continue
        obs = np.memmap(path, dtype=np.float16, mode="r").reshape(int(info["rows"]), len(names))
        with np.load(os.path.join(pack, decision + ".lab.npz")) as labels:
            margin = labels["margin"]
            game = labels["game"]
        take = np.arange(info["rows"]) if (not limit or info["rows"] <= limit) else \
            rng.choice(info["rows"], limit, replace=False)
        xs.append(np.asarray(obs[take], dtype=np.float32))
        ys.append(np.where(margin[take] > 0, 1.0, np.where(margin[take] < 0, 0.0, 0.5)))
        gs.append(np.asarray(game[take]))
        del obs
    if not xs:
        raise SystemExit("no rows in " + pack)
    return np.concatenate(xs), np.concatenate(ys), np.concatenate(gs)


def auc(scores, labels):
    order = np.argsort(scores)
    ranks = np.empty(len(scores))
    ranks[order] = np.arange(1, len(scores) + 1)
    positive = labels > 0.5
    n_pos, n_neg = int(positive.sum()), int((~positive & (labels < 0.5)).sum())
    if not n_pos or not n_neg:
        return float("nan")
    return float((ranks[positive].sum() - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg))


def fit_logit(x_train, y_train, epochs=60, lr=0.05, l2=1e-3, seed=0):
    """A torch-free logistic fit by full-batch Adam on a standardised matrix (the probe is not a model - it is a ruler)."""
    import torch  # noqa: F401 - present in this environment; the probe must not add a dependency to ares
    mean = x_train.mean(axis=0)
    std = x_train.std(axis=0)
    std[std < 1e-6] = 1.0
    xs = (x_train - mean) / std
    weights = torch.zeros(xs.shape[1], dtype=torch.float32, requires_grad=True)
    bias = torch.zeros(1, dtype=torch.float32, requires_grad=True)
    x = torch.as_tensor(xs, dtype=torch.float32)
    y = torch.as_tensor(y_train, dtype=torch.float32)
    optimiser = torch.optim.Adam([weights, bias], lr=lr)
    loss_fn = torch.nn.BCEWithLogitsLoss()
    for _ in range(epochs):
        optimiser.zero_grad()
        loss = loss_fn(x @ weights + bias, y) + l2 * (weights * weights).sum()
        loss.backward()
        optimiser.step()
    return {"mean": mean, "std": std, "w": weights.detach().numpy(), "b": float(bias.detach().numpy())}


def score(model, x):
    z = ((x - model["mean"]) / model["std"]) @ model["w"] + model["b"]
    return z


def logloss(scores, labels):
    p = 1.0 / (1.0 + np.exp(-scores))
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-np.mean(labels * np.log(p) + (1 - labels) * np.log(1 - p)))


def evaluate(x_base, x_add, y, game, test_share=0.25, seed=3, bootstrap=200):
    """Held-out-by-game comparison of the base vector against the base + the candidate columns."""
    rng = np.random.default_rng(seed)
    games = np.unique(game)
    rng.shuffle(games)
    # Keep the game ids in their own integer dtype: Python ints above 2**53 become float64 in np.isin and collapse
    # many distinct uint64 game ids into one value (the L1027 split-corruption bug).
    test_games = games[:max(1, int(len(games) * test_share))]
    is_test = np.isin(game, test_games)
    train, test = ~is_test, is_test
    base = fit_logit(x_base[train], y[train], seed=seed)
    both = fit_logit(np.hstack([x_base, x_add])[train], y[train], seed=seed)
    scenario = {
        "base_auc": auc(score(base, x_base[test]), y[test]),
        "both_auc": auc(score(both, np.hstack([x_base, x_add])[test]), y[test]),
        "base_loss": logloss(score(base, x_base[test]), y[test]),
        "both_loss": logloss(score(both, np.hstack([x_base, x_add])[test]), y[test]),
    }
    # Game-level bootstrap: the rows of one game are not independent, so the unit is the game.
    gains = []
    for _ in range(bootstrap):
        pick = rng.choice(test_games, size=len(test_games), replace=True)
        mask = np.isin(game, pick) & is_test
        if mask.sum() < 100:
            continue
        gains.append(auc(score(both, np.hstack([x_base, x_add])[mask]), y[mask])
                     - auc(score(base, x_base[mask]), y[mask]))
    gains = np.array([value for value in gains if not np.isnan(value)])
    scenario["delta_auc"] = scenario["both_auc"] - scenario["base_auc"]
    scenario["delta_loss"] = scenario["both_loss"] - scenario["base_loss"]
    scenario["ci_low"] = float(np.percentile(gains, 2.5)) if len(gains) else float("nan")
    scenario["ci_high"] = float(np.percentile(gains, 97.5)) if len(gains) else float("nan")
    scenario["rows_train"] = int(train.sum())
    scenario["rows_test"] = int(test.sum())
    scenario["games_test"] = len(test_games)
    return scenario


def adds_evidence(scenario):
    """The pre-registered rule (L691): a real gain must clear +0.005 AUC with a game-level interval above 0 and no log-loss
    regression. Anything less is a wobble dressed as an improvement - the base rate of information bumps is 0/2."""
    return scenario["ci_low"] > 0 and scenario["delta_auc"] >= 0.005 and scenario["delta_loss"] <= 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--names", required=True)
    parser.add_argument("--add", required=True, help="comma-separated observation column names to test")
    parser.add_argument("--types", default="BUILD_CARD,PICK_PHASE,DRAFT_CARDS")
    parser.add_argument("--rows", type=int, default=20000, help="per decision type")
    parser.add_argument("--seed", type=int, default=3)
    args = parser.parse_args()

    names = json.load(open(args.names, encoding="utf-8"))
    add = [name.strip() for name in args.add.split(",") if name.strip()]
    missing = [name for name in add if name not in names]
    if missing:
        raise SystemExit("the names file has no " + str(missing))
    add_index = [names.index(name) for name in add]
    keep = [index for index in range(len(names)) if index not in add_index]
    obs, y, game = load_rows(args.pack, names, [t.strip() for t in args.types.split(",") if t.strip()],
                             args.rows, args.seed)
    scenario = evaluate(obs[:, keep], obs[:, add_index], y, game)
    print(json.dumps({"pack": args.pack, "columns": add, **scenario}, indent=1))
    verdict = "ADDS" if adds_evidence(scenario) else "NO EVIDENCE"
    print("[PROBE] " + verdict + ": held-out AUC %+.4f [%+.4f, %+.4f], log-loss %+.4f over %d test games"
          % (scenario["delta_auc"], scenario["ci_low"], scenario["ci_high"], scenario["delta_loss"],
             scenario["games_test"]))


if __name__ == "__main__":
    main()
