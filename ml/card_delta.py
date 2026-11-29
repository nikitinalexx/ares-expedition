"""Does the value move with what a card IMMEDIATELY does? (engine-exact deltas, no playout noise)

`RelabelQ` records, per arm, the state -> afterstate difference of a build: TR, money, every production, cards, forests,
extra points, and the resources the card starts with. Those are facts of the engine, not a noisy outcome, so a value that
understands cards must move with them: within one state, a card that adds 2 TR and 1 money production has to be worth more
than one that changes nothing (at the same price).

The check: within each state, demean both the value's dV and the delta vector, then regress. A near-zero R2 says the value
does not read the card's immediate content at all - the hand-blindness finding, now measured on the card's own effects
instead of on a card swap.

    py -3 ml/card_delta.py --rows C:/ares/tmp/pairs_delta100.json --model C:/ares/runs/value/gate_off_s1
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import value_oracle  # noqa: E402

NAMES = ["TR", "mc", "mc_income", "card_income", "heat", "heat_income", "plants", "plants_income",
         "steel_income", "titanium_income", "forests", "extra_points", "cards", "resources"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rows", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    rows = json.load(open(args.rows, encoding="utf-8"))
    rows = [r for r in rows if "delta" in r]
    if not rows:
        raise SystemExit("no rows with a `delta` field: re-run RelabelQ with the current build")
    model = value_oracle.load(args.model)
    print(f"{args.rows}: {len(rows)} rows; model self-check {model.check()}")

    states = {}
    for row in rows:
        states.setdefault(int(row["state"]), []).append(row)

    deltas = []
    values = []
    weights = []
    nonzero = np.zeros(len(NAMES))
    for state, arms in states.items():
        if len(arms) < 2:
            continue
        obs = np.asarray([a["observation"] for a in arms], dtype=np.float64)
        v = model(obs)
        d = np.asarray([a["delta"] for a in arms], dtype=np.float64)
        v = v - v.mean()
        d = d - d.mean(axis=0)
        deltas.append(d)
        values.append(v)
        weights.append(len(arms))
        nonzero += (np.abs(d).sum(axis=0) > 0)

    X = np.vstack(deltas)
    y = np.concatenate(values)
    keep = X.std(axis=0) > 1e-9
    X = X[:, keep]
    if X.shape[1] == 0:
        raise SystemExit("every delta is constant within its state: nothing to regress")
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    pred = X @ beta
    ss_res = float(((y - pred) ** 2).sum())
    ss_tot = float((y * y).sum())  # y is already demeaned within state
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan")
    print(f"within-state regression of dV on the engine deltas: R2 {r2:.3f} over {len(values)} states "
          f"({len(y)} arms)")
    print(f"  dV SD within state: {y.std():.4f}; residual SD: {np.sqrt(ss_res / len(y)):.4f}")
    order = np.argsort(-np.abs(beta))
    print("  largest coefficients (dV per unit):")
    columns = [NAMES[i] for i in np.where(keep)[0]]
    for i in order[:8]:
        print(f"    {columns[i]:<16} {beta[i]:+.5f}")
    share = nonzero / max(1, len(values))
    print("  dims that ever move inside a state: " +
          " ".join(f"{NAMES[i]}:{share[i] * 100:.0f}%" for i in range(len(NAMES)) if share[i] > 0))
    if args.out:
        json.dump({"r2": r2, "states": len(values), "arms": len(y),
                   "coefficients": {columns[i]: float(beta[i]) for i in range(len(columns))}},
                  open(args.out, "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main()
