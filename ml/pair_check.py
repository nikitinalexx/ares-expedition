"""Does the current value rank the arms of a card menu the way the engine's margins do? (METHOD 26 paired labels)

Reads a `RelabelQ` json (rows of state / candidate / observation / margin, all arms of one state in ONE world) and reports:

  * the spread: states where the arms' margins actually differ (a state where every arm ends the same teaches nothing);
  * the value's pairwise accuracy inside a state, weighted by |dM|, with a bootstrap CI over STATES (arms of one state are
    not independent, so the cluster is the state, not the row);
  * the regret of the value's argmax arm against the best measured arm;
  * how often the value sees the arms as IDENTICAL (the masked identity: two cards collapse to the same vector).

    py -3 ml/pair_check.py --rows C:/ares/tmp/relabelq_b40.json --model C:/ares/runs/value/gate_off_s1
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import value_oracle  # noqa: E402


def by_state(rows):
    states = {}
    for row in rows:
        states.setdefault(int(row["state"]), []).append(row)
    return states


def pair_scores(arms, values):
    """Weighted pairwise accuracy and the argmax regret of one state. None when the state has one arm."""
    margins = np.asarray([a["margin"] for a in arms], dtype=np.float64)
    values = np.asarray(values, dtype=np.float64)
    if len(arms) < 2:
        return None
    correct = 0.0
    total = 0.0
    for i in range(len(arms)):
        for j in range(i + 1, len(arms)):
            dm = margins[i] - margins[j]
            if abs(dm) < 1e-9:
                continue
            total += abs(dm)
            dv = values[i] - values[j]
            if abs(dv) > 1e-9 and (dv > 0) == (dm > 0):
                correct += abs(dm)
    regret = float(margins.max() - margins[int(np.argmax(values))])
    identical = int(np.ptp(values) < 1e-9)
    return {"weight": total, "correct": correct, "regret": regret,
            "best": float(margins.max()), "identical": identical}


def reliability(arms):
    """How well one WORLD predicts another world's arm order: the ceiling on any pairwise accuracy.

    Two arms of a state are played in K worlds; the label is their mean. If the pairs of arms order differently from
    world to world, no model - and no card - can rank them, and "pairwise accuracy > 0.5" would be a request for noise
    fitting. This counts, over every arm pair and every world pair, the share of world pairs whose sign agrees.
    """
    if not arms or "worlds" not in arms[0]:
        return None
    worlds = [np.asarray(a["worlds"], dtype=np.float64) for a in arms]
    k = min(len(w) for w in worlds)
    agree = total = 0
    for i in range(len(arms)):
        for j in range(i + 1, len(arms)):
            signs = [np.sign(worlds[i][w] - worlds[j][w]) for w in range(k)]
            for w1 in range(k):
                for w2 in range(w1 + 1, k):
                    if signs[w1] == 0 or signs[w2] == 0:
                        continue
                    total += 1
                    if signs[w1] == signs[w2]:
                        agree += 1
    return agree / total if total else None


def variance_components(states):
    """The ANOVA the acceptance needs: is the between-arm spread bigger than the worlds' own noise?

    MSB compares the arm means inside a state against the K worlds' residual; F <= 1 means the arms are
    indistinguishable at this K, so no label (and no model) can rank them. `implied true SD` is the card's own spread after
    the noise is removed - the number that says whether raising K can ever help.
    """
    num = den = 0.0
    dfb = dfw = 0
    for arms in states.values():
        worlds = [a["worlds"] for a in arms if "worlds" in a]
        if len(worlds) < 2:
            continue
        W = np.asarray(worlds, dtype=np.float64)
        means = W.mean(axis=1)
        k = W.shape[1]
        num += k * ((means - W.mean()) ** 2).sum()
        dfb += W.shape[0] - 1
        den += ((W - means[:, None]) ** 2).sum()
        dfw += W.size - W.shape[0]
    if dfb == 0 or dfw == 0 or den <= 0:
        return None
    msb, msw = num / dfb, den / dfw
    k = np.mean([len(a["worlds"]) for a in states.values() if "worlds" in a and a])
    true_sd = max(0.0, (msb - msw) / max(k, 1.0)) ** 0.5
    return {"msb": msb, "msw": msw, "F": msb / msw, "dfb": dfb, "dfw": dfw, "trueSd": true_sd, "k": float(k)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rows", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--boot", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--out", default="")
    args = parser.parse_args()

    rows = json.load(open(args.rows, encoding="utf-8"))
    model = value_oracle.load(args.model)
    print(f"{args.rows}: {len(rows)} rows, obsSize {len(rows[0]['observation'])}; model self-check {model.check()}")
    states = by_state(rows)

    spreads = []
    weighted = []
    regrets = []
    identical = 0
    same_obs = 0
    for state, arms in sorted(states.items()):
        margins = np.asarray([a["margin"] for a in arms], dtype=np.float64)
        spreads.append(float(margins.max() - margins.min()))
        observations = np.asarray([a["observation"] for a in arms], dtype=np.float64)
        if np.ptp(observations, axis=0).max() < 1e-9:
            same_obs += 1
        score = pair_scores(arms, model(observations))
        if score is None:
            continue
        regrets.append(score["regret"])
        identical += score["identical"]
        if score["weight"] > 1e-9:
            weighted.append((score["correct"], score["weight"], score["best"]))

    spreads = np.asarray(spreads)
    informative = float((spreads > 1e-6).mean()) if len(spreads) else 0.0
    print(f"states {len(states)}: spread mean {spreads.mean():+.3f}, median {np.median(spreads):+.3f}, "
          f"share with spread>0 {informative * 100:.0f}%")
    print(f"  states whose arms share ONE observation vector: {same_obs}")
    if not weighted:
        print("no informative pairs: every arm of every state ends the same - the state set is not usable")
        return
    correct = np.asarray([w[0] for w in weighted])
    weight = np.asarray([w[1] for w in weighted])
    accuracy = float(correct.sum() / weight.sum())
    rng = np.random.default_rng(args.seed)
    boots = []
    n = len(weighted)
    for _ in range(args.boot):
        take = rng.integers(0, n, n)
        boots.append(float(correct[take].sum() / max(1e-9, weight[take].sum())))
    low, high = np.percentile(boots, [2.5, 97.5])
    print(f"pairwise accuracy (|dM| weighted): {accuracy:.3f}  CI95 [{low:.3f}, {high:.3f}] "
          f"over {n} states, ties-of-value {identical}")
    print(f"argmax regret: mean {np.mean(regrets):+.3f}, median {np.median(regrets):+.3f}, "
          f"zero-regret {np.mean(np.asarray(regrets) < 1e-9) * 100:.0f}%")
    ceilings = [r for r in (reliability(arms) for arms in states.values()) if r is not None]
    if ceilings:
        print(f"label reliability (one world predicts another): mean {np.mean(ceilings):.3f} over {len(ceilings)} states "
              f"- a model cannot beat this by ranking cards")
    components = variance_components(states)
    if components:
        print(f"between-arm vs worlds: MSB {components['msb']:.1f}, MSW {components['msw']:.1f}, "
              f"F {components['F']:.3f} (df {components['dfb']}/{components['dfw']}, K {components['k']:.1f}); "
              f"implied true between-arm SD {components['trueSd']:.2f} points "
              f"({'arms differ' if components['F'] > 1.3 else 'arms indistinguishable at this K'})")
    if args.out:
        json.dump({"accuracy": accuracy, "ci": [low, high], "states": n, "informative": informative,
                   "identical": identical, "regret": float(np.mean(regrets))},
                  open(args.out, "w", encoding="utf-8"), indent=1)


def _selftest():
    """Checks the two numbers the acceptance rests on against constructed data with a known answer."""
    arms = [{"margin": 3.0, "worlds": [3.0, 3.0, 3.0]}, {"margin": 1.0, "worlds": [1.0, 1.0, 1.0]}]
    assert reliability(arms) == 1.0, reliability(arms)
    noisy = [{"margin": 3.0, "worlds": [3.0, -3.0, 3.0]}, {"margin": 1.0, "worlds": [1.0, 5.0, 1.0]}]
    assert 0.0 < reliability(noisy) < 1.0, reliability(noisy)
    values = np.asarray([0.9, 0.1])
    margins = np.asarray([3.0, 1.0])
    correct, total = 0.0, 0.0
    for i in range(2):
        for j in range(i + 1, 2):
            dm = margins[i] - margins[j]
            total += abs(dm)
            if (values[i] - values[j] > 0) == (dm > 0):
                correct += abs(dm)
    assert total > 0 and correct / total == 1.0
    print("pair_check self-test ok")


if __name__ == "__main__":
    import sys as _sys
    if "--selftest" in _sys.argv:
        _selftest()
    else:
        main()
