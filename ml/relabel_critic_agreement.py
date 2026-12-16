"""Does the critic RANK the opening builds correctly in the worlds? - the test the owner's question needs.

The relabel pilot (L583) showed the opening's counterfactual signal is small against the world noise. That is a statement about the
LABEL, not about the choice: the owner is right that the opening is skilled. The sharp question is whether the deployed critic
orders the early candidates the way the worlds do - if it does, the skill exists and the critic knows it (the noise is the world);
if it does not, the critic is blind exactly where the game's trajectory is set, and an opening/draft critic has a mechanism.

For every state of a relabel file: score each candidate's observation with the deployed trio (mean), rank by that score, rank by the
mean counterfactual margin over the K worlds, and compare the two orders pairwise. No games, no corpus - the file already holds the
worlds.

    py -3 ml/relabel_critic_agreement.py --rows C:/ares/tmp/relabelq_early.json --models <champion>/models/value_1,...
"""
import argparse
import itertools
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from train_value import load_value_params, predict  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rows", required=True)
    parser.add_argument("--models", required=True)
    parser.add_argument("--out", default="")
    args = parser.parse_args()
    models = [load_value_params(part.strip()) for part in args.models.split(",") if part.strip()]
    rows = json.load(open(args.rows, encoding="utf-8"))
    states = {}
    for row in rows:
        states.setdefault(row["state"], []).append(row)

    agree = disagree = 0
    per_state = []
    for state, arms in states.items():
        if len(arms) < 2:
            continue
        scores = []
        for arm in arms:
            obs = np.asarray([arm["observation"]], dtype=np.float32)
            scores.append(float(np.mean([predict(model, obs, meta=model.get("meta"))[0] for model in models])))
        means = [float(np.mean(arm["worlds"])) for arm in arms]
        state_agree = state_disagree = 0
        for left, right in itertools.combinations(range(len(arms)), 2):
            if means[left] == means[right]:
                continue
            if (scores[left] - scores[right]) * (means[left] - means[right]) > 0:
                state_agree += 1
            else:
                state_disagree += 1
        agree += state_agree
        disagree += state_disagree
        per_state.append((state_agree, state_disagree))

    total = agree + disagree
    payload = {"rows": len(rows), "states": len(per_state), "pairs": total,
               "agreement": round(agree / total, 4) if total else None,
               "reading": ("the critic orders the candidates the way the worlds do"
                           if total and agree / total >= 0.6 else
                           "the critic does NOT order them better than chance")}
    if args.out:
        json.dump(payload, open(args.out, "w", encoding="utf-8"), indent=1)
    print(json.dumps(payload, indent=1))


if __name__ == "__main__":
    main()
