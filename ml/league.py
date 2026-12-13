"""Bradley-Terry fit from the compare cells of a league ring (tools/league.ps1).

Reads `<a>-vs-<b>.json` (the CompareResult the runner writes) and fits strengths by maximum likelihood with a
gradient/Newton step, seats already swapped by the runner. Reports the rating, its standard error from the Fisher
information, and the style table if a scorecard file is present next to the cells.

The honest caveat this script prints: cells are NOT block-paired (a game cannot be replayed from a seed yet, L336), so
the standard errors are from independent games, and a 400-game cell resolves ~+/-5 points of win rate, not 1.

    py -3 ml/league.py --dir C:/ares/tmp/league_v0
"""
import argparse
import glob
import json
import os

import numpy as np


def read_cells(directory):
    cells = []
    for path in sorted(glob.glob(os.path.join(directory, "*-vs-*.json"))):
        name = os.path.basename(path)[:-5]
        a, b = name.split("-vs-")
        result = None
        with open(path, encoding="utf-8") as handle:
            result = json.load(handle)
        if "games" not in result:
            # `members-<a>-vs-<b>.json` is the per-member run of the same cell, not a cell result (13/12: the report died
            # on it after a successful cell, `KeyError: games`). It carries the member names and the seed, nothing to read.
            continue
        if result.get("failedGames", 0) > max(5, result["games"] // 20):
            print(f"  skip {name}: {result['failedGames']} failed of {result['games']}")
            continue
        cells.append({"a": a, "b": b,
                      "games": result["games"] - result["draws"],
                      "aWins": result["aWins"], "bWins": result["bWins"], "draws": result["draws"],
                      "aScore": result["aScore"], "ci": [result["aScoreCi95Low"], result["aScoreCi95High"]],
                      "aPoints": result["aAvgWinPoints"], "bPoints": result["bAvgWinPoints"]})
    return cells


def fit_full(cells):
    """(members, theta, cov). The covariance matters because a GAP's error is not a member's error: on 02/12 the
    two-generation gap read 42.4 +-6.96 while the members read 2.3/3.7, and the gap is the number anyone quotes."""
    members, theta, cov = _fit(cells)
    return members, theta, cov


def fit(cells):
    members, theta, cov = _fit(cells)
    return members, theta, np.sqrt(np.maximum(np.diag(cov), 0))


def _fit(cells):
    """Bradley-Terry by damped Newton (no scipy on this box).

    The step is capped and the objective is ridged, so a member with a single cell (a rank-deficient column) cannot send
    the fit to infinity - it is shrunk toward the field mean and its standard error says so.
    """
    members = sorted({c["a"] for c in cells} | {c["b"] for c in cells})
    index = {m: i for i, m in enumerate(members)}
    n = len(members)
    wins = np.zeros(n)
    played = np.zeros((n, n))
    for c in cells:
        i, j = index[c["a"]], index[c["b"]]
        # The BT gradient needs the ACTUAL wins; a draw is half a win for each side.
        games = c["aWins"] + c["bWins"] + c["draws"]
        wins[i] += c["aWins"] + 0.5 * c["draws"]
        wins[j] += c["bWins"] + 0.5 * c["draws"]
        played[i, j] += games
        played[j, i] += games
    theta = np.zeros(n)
    ridge = 1e-3
    for _ in range(20000):
        z = np.clip(theta[:, None] - theta[None, :], -30, 30)
        p = 1.0 / (1.0 + np.exp(-z))
        weight = played * p * (1 - p)
        np.fill_diagonal(weight, 0.0)
        gradient = wins - (played * p).sum(axis=1) - ridge * theta
        hessian = -weight
        hessian[np.diag_indices(n)] = weight.sum(axis=1) + ridge
        step = np.linalg.lstsq(hessian, gradient, rcond=None)[0]
        step -= step.mean()
        norm = np.linalg.norm(step)
        if norm > 0.5:
            step *= 0.5 / norm
        theta += step
        if norm < 1e-8:
            break
    z = np.clip(theta[:, None] - theta[None, :], -30, 30)
    p = 1.0 / (1.0 + np.exp(-z))
    weight = played * p * (1 - p)
    # The Fisher information is the NEGATIVE of the off-diagonal weights (the Hessian of the negative log-likelihood is a
    # Laplacian). Building it from `weight` with positive off-diagonals - the sign this code had until 02/12 - makes it
    # invertible for the wrong reason and reports +-3171 on every member, i.e. "we know nothing" about cells that are
    # actually tight (a 5 000-game pair resolves +-2.5).
    info = -weight.copy()
    np.fill_diagonal(info, weight.sum(axis=1) + ridge)
    cov = np.linalg.pinv(info)
    # Only DIFFERENCES of strengths are identified: the fit subtracts the mean every step, so the all-ones direction is the
    # null space of the information and the ridge put 1/ridge of variance into it. Without this projection the script
    # reported +/- 3171 on every member (the ridge's null-space variance, ~sqrt(1/1e-3) logits), which reads as "we know
    # nothing" even when the cells are tight. Project the covariance onto the subspace orthogonal to the constant.
    n_members = len(members)
    projector = np.eye(n_members) - np.ones((n_members, n_members)) / n_members
    cov = projector @ cov @ projector
    return members, theta, cov


def _logistic(value):
    return 1.0 / (1.0 + np.exp(-value))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dir", required=True)
    parser.add_argument("--scale", type=float, default=None,
                        help="multiply the ratings so that 1 point = a fixed number of win-percent; default 400/ln(10)")
    args = parser.parse_args()

    cells = read_cells(args.dir)
    if not cells:
        raise SystemExit(f"no usable cells in {args.dir}")
    print(f"{args.dir}: {len(cells)} cells")
    print(f"{'cell':34s} {'games':>6s} {'a score':>8s} {'CI95':>16s} {'points a/b':>14s}")
    for c in cells:
        print(f"{c['a'] + ' vs ' + c['b']:34s} {c['games']:6d} {c['aScore'] * 100:7.1f}% "
              f"[{c['ci'][0] * 100:5.1f},{c['ci'][1] * 100:5.1f}] {c['aPoints']:6.1f}/{c['bPoints']:.1f}")
    members, theta, cov = fit_full(cells)
    se = np.sqrt(np.maximum(np.diag(cov), 0))
    scale = args.scale if args.scale is not None else 400.0 / np.log(10)
    order = np.argsort(-theta)
    print(f"\nBradley-Terry ratings (scale {scale:.0f}; 0 = the field mean; +/- is 1 SE):")
    for i in order:
        print(f"  {members[i]:14s} {theta[i] * scale:+7.1f}  +/- {se[i] * scale:5.1f}")
    print("\npairwise gaps (the number anyone quotes is a GAP, and its error is not a member's error):")
    for left in order:
        for right in order:
            if left >= right:
                continue
            gap = theta[left] - theta[right]
            variance = cov[left, left] + cov[right, right] - 2 * cov[left, right]
            error = np.sqrt(max(variance, 0.0))
            win = 1.0 / (1.0 + np.exp(-gap))
            print(f"  {members[left]:14s} - {members[right]:14s} {gap * scale:+7.1f} +/- {error * scale:5.1f} "
                  f"-> {win * 100:5.1f} % [{_logistic(gap - 1.96 * error) * 100:.1f}, "
                  f"{_logistic(gap + 1.96 * error) * 100:.1f}]")
    print("\ncaveat: cells are NOT block-paired (no game seed, L336) - the SEs assume independent games; "
          "a 400-game cell resolves ~+/-5 points of win rate.")
    for c in cells:
        width = (c["ci"][1] - c["ci"][0]) * 100
        if width > 8:
            print(f"  wide cell: {c['a']} vs {c['b']} +/- {width / 2:.1f} points - not enough games to rank them")
    json.dump({"cells": cells, "ratings": {members[i]: {"theta": float(theta[i]), "se": float(se[i])}
                                           for i in range(len(members))}},
              open(os.path.join(args.dir, "league.json"), "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
