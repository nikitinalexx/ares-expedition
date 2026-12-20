"""The two-head probe: does a win-probability head disagree with the margin head on the served player's own states?

Review 39 signed this as the pre-screen of the one unmeasured FUNCTIONAL class: the search maximises E[margin] while the
league counts WINS, and the two differ exactly when candidates differ in spread. The record closed the SOLE outcome target
(L88: 35.80 % vs 40.51 % in play - a 1-0 and a 40-0 win are one label) and the card-value question (L614), but never the
joint: one trunk, two heads.

Readout (pre-registered by the critic): on held-out GAMES of `champ1282sp`,
  * Spearman rho between the margin head and the win head;
  * SIGN-DISAGREEMENT share: m > 0 and p < 0.5, or m < 0 and p > 0.5 (the margin says ahead, the outcome says likely to lose);
  * the win head's Brier against the ISOTONIC map of the margin head (if it cannot beat a monotone transform, the head is
    a re-parameterisation and the class is a no-op by another name).
Rule: disagreement < 2 % -> close; >= 5 % -> licensed; 2-5 % -> the decision-level divergence on the player's menus.

    py -3 ml/twohead_probe.py --pack C:/ares/pack/champ1282sp --names D:/ares/tmp/names_2026-12a.json
"""
import argparse
import json
import os

import numpy as np
import torch
from torch import nn


def load(pack, names, types, limit, seed):
    manifest = json.load(open(os.path.join(pack, "manifest.json"), encoding="utf-8"))
    rng = np.random.default_rng(seed)
    keep = [i for i, name in enumerate(names) if not name.startswith("cards:in_my_hand_")]
    xs, margins, outcomes, games = [], [], [], []
    for decision in types:
        info = manifest["types"].get(decision)
        path = os.path.join(pack, decision + ".obs.f16")
        if not info or not os.path.exists(path) or not info.get("rows"):
            continue
        obs = np.memmap(path, dtype=np.float16, mode="r").reshape(int(info["rows"]), len(names))
        with np.load(os.path.join(pack, decision + ".lab.npz")) as labels:
            margin = labels["margin"].astype(np.float32)
            game = labels["game"]
        take = np.arange(info["rows"]) if (not limit or info["rows"] <= limit) else \
            rng.choice(info["rows"], limit, replace=False)
        xs.append(np.asarray(obs[take][:, keep], dtype=np.float32))
        margins.append(margin[take])
        outcomes.append(np.where(margin[take] > 0, 1.0, np.where(margin[take] < 0, 0.0, 0.5)))
        games.append(np.asarray(game[take]))
        del obs
    if not xs:
        raise SystemExit("no rows")
    return (np.concatenate(xs), np.concatenate(margins), np.concatenate(outcomes), np.concatenate(games))


def isotonic(x, y, bins=80):
    """PAVA on binned x: the best monotone map x -> P(outcome), then interpolated - the margin's own ceiling."""
    edges = np.quantile(x, np.linspace(0, 1, bins + 1))
    centres, means, weights = [], [], []
    for low, high in zip(edges[:-1], edges[1:]):
        mask = (x >= low) & (x <= high)
        if mask.sum() == 0:
            continue
        centres.append(float(x[mask].mean()))
        means.append(float(y[mask].mean()))
        weights.append(float(mask.sum()))
    # pool adjacent violators
    blocks = [[c, m, w] for c, m, w in zip(centres, means, weights)]
    i = 0
    while i < len(blocks) - 1:
        if blocks[i][1] > blocks[i + 1][1]:
            c1, m1, w1 = blocks[i]
            c2, m2, w2 = blocks[i + 1]
            blocks[i:i + 2] = [[(c1 * w1 + c2 * w2) / (w1 + w2), (m1 * w1 + m2 * w2) / (w1 + w2), w1 + w2]]
            i = max(0, i - 1)
        else:
            i += 1
    grid = np.array([b[0] for b in blocks])
    values = np.array([b[1] for b in blocks])
    return lambda z: np.clip(np.interp(z, grid, values), 1e-6, 1 - 1e-6)


def spearman(a, b):
    ra = np.argsort(np.argsort(a)).astype(np.float64)
    rb = np.argsort(np.argsort(b)).astype(np.float64)
    ra -= ra.mean()
    rb -= rb.mean()
    return float((ra @ rb) / (np.sqrt((ra @ ra) * (rb @ rb)) + 1e-12))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--names", required=True)
    parser.add_argument("--types", default="BUILD_CARD,PICK_PHASE,DRAFT_CARDS")
    parser.add_argument("--rows", type=int, default=60000, help="per decision type")
    parser.add_argument("--epochs", type=int, default=6)
    parser.add_argument("--weight", type=float, default=0.5, help="the win head's weight against the margin's MSE")
    parser.add_argument("--seed", type=int, default=11)
    args = parser.parse_args()

    names = json.load(open(args.names, encoding="utf-8"))
    x, margin, outcome, game = load(args.pack, names, [t.strip() for t in args.types.split(",") if t.strip()],
                                     args.rows, args.seed)
    print("rows", len(x), "games", len(np.unique(game)), "features", x.shape[1])

    rng = np.random.default_rng(args.seed)
    unique = np.unique(game)
    rng.shuffle(unique)
    test_games = unique[:max(1, len(unique) // 4)]  # keep the game dtype (L1027 uint64/float64 split class)
    test = np.isin(game, test_games)
    train = ~test
    mean = x[train].mean(axis=0)
    std = x[train].std(axis=0)
    std[std < 1e-6] = 1.0
    xt = torch.as_tensor((x - mean) / std, dtype=torch.float32)
    target = torch.as_tensor(np.clip(margin / 20.0, -3, 3), dtype=torch.float32)
    win = torch.as_tensor(outcome, dtype=torch.float32)

    class TwoHead(nn.Module):
        def __init__(self, features):
            super().__init__()
            self.trunk = nn.Sequential(nn.Linear(features, 512), nn.ReLU(), nn.Linear(512, 256), nn.ReLU())
            self.margin = nn.Linear(256, 1)
            self.win = nn.Linear(256, 1)

        def forward(self, value):
            hidden = self.trunk(value)
            return self.margin(hidden).squeeze(-1), self.win(hidden).squeeze(-1)

    model = TwoHead(x.shape[1])
    optimiser = torch.optim.Adam(model.parameters(), lr=1e-3, weight_decay=1e-3)
    for epoch in range(args.epochs):
        model.train()
        perm = torch.randperm(int(train.sum()))
        total = 0.0
        for start in range(0, len(perm), 4096):
            index = perm[start:start + 4096]
            optimiser.zero_grad()
            m, w = model(xt[train][index])
            loss = torch.nn.functional.mse_loss(m, target[train][index]) \
                + args.weight * torch.nn.functional.binary_cross_entropy_with_logits(w, win[train][index])
            loss.backward()
            optimiser.step()
            total += float(loss) * len(index)
        print("epoch", epoch + 1, "loss", round(total / int(train.sum()), 4))

    model.eval()
    with torch.no_grad():
        m_pred, w_logit = model(xt[test])
    m_pred = m_pred.numpy()
    p_pred = 1.0 / (1.0 + np.exp(-w_logit.numpy()))
    y = outcome[test]

    rho = spearman(m_pred, p_pred)
    disagree = int(((m_pred > 0) & (p_pred < 0.5)).sum() + ((m_pred < 0) & (p_pred > 0.5)).sum())
    share = 100.0 * disagree / len(y)
    monotone = isotonic(m_pred, y)
    iso = monotone(m_pred)
    brier_win = float(np.mean((p_pred - y) ** 2))
    brier_iso = float(np.mean((iso - y) ** 2))
    print(json.dumps({
        "rows_test": int(test.sum()), "games_test": len(test_games), "spearman": round(rho, 4),
        "sign_disagreement_pct": round(share, 2), "brier_win": round(brier_win, 4), "brier_isotonic": round(brier_iso, 4),
    }, indent=1))
    verdict = "CLOSE (the heads are one function)" if share < 2 else (
        "LICENSED to the decision-level divergence and then the cells" if share >= 5 else
        "2-5 %: decision-level divergence needed before any cell")
    print("[TWOHEAD] %.2f %% sign disagreement -> %s" % (share, verdict))


if __name__ == "__main__":
    main()
