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
        result = json.load(open(path, encoding="utf-8"))
        if result.get("failedGames", 0) > max(5, result["games"] // 20):
            print(f"  skip {name}: {result['failedGames']} failed of {result['games']}")
            continue
        cells.append({"a": a, "b": b,
                      "games": result["games"] - result["draws"],
                      "aWins": result["aWins"], "bWins": result["bWins"], "draws": result["draws"],
                      "aScore": result["aScore"], "ci": [result["aScoreCi95Low"], result["aScoreCi95High"]],
                      "aPoints": result["aAvgWinPoints"], "bPoints": result["bAvgWinPoints"]})
    return cells


def fit(cells):
    members = sorted({c["a"] for c in cells} | {c["b"] for c in cells})
    index = {m: i for i, m in enumerate(members)}
    n = len(members)
    wins = np.zeros(n)
    played = np.zeros((n, n))
    for c in cells:
        i, j = index[c["a"]], index[c["b"]]
        won = c["aWins"] - c["bWins"]  # draws are half-wins on both sides and cancel in the gradient
        wins[i] += won / 2.0
        wins[j] -= won / 2.0
        played[i, j] += c["games"] / 2.0
        played[j, i] += c["games"] / 2.0
    theta = np.zeros(n)
    ridge = 0.01  # a two-member field with one cell has no finite MLE; the ridge bounds it and shrinks tiny fields
    for _ in range(200):  # Newton on the logistic model, theta[0] pinned by centring
        p = 1.0 / (1.0 + np.exp(-(theta[:, None] - theta[None, :])))
        weight = played * p * (1 - p)
        np.fill_diagonal(weight, 0.0)
        gradient = wins - (weight + played * p * p).sum(axis=1) + np.diag(played * p * p) - ridge * theta
        hessian = -weight
        hessian[np.diag_indices(n)] = weight.sum(axis=1) + ridge
        step = np.linalg.lstsq(hessian, gradient, rcond=None)[0]
        step -= step.mean()
        theta += step
        if np.abs(step).max() < 1e-9:
            break
    # Fisher information for the standard errors
    p = 1.0 / (1.0 + np.exp(-(theta[:, None] - theta[None, :])))
    weight = played * p * (1 - p)
    info = weight.copy()
    np.fill_diagonal(info, weight.sum(axis=1))
    cov = np.linalg.pinv(info)
    se = np.sqrt(np.maximum(np.diag(cov), 0))
    return members, theta, se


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
    members, theta, se = fit(cells)
    scale = args.scale if args.scale is not None else 400.0 / np.log(10)
    order = np.argsort(-theta)
    print(f"\nBradley-Terry ratings (scale {scale:.0f}; 0 = the field mean; +/- is 1 SE):")
    for i in order:
        print(f"  {members[i]:14s} {theta[i] * scale:+7.1f}  +/- {se[i] * scale:5.1f}")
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
