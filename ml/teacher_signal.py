"""Stage 0 of the hand-visible value: is there a per-card signal in the corpus at all?

Before training a hand-visible value, check that the data can teach a card's value. For every `cards:in_my_hand_*` bit
this computes the point-biserial correlation with the final margin, its game-clustered t, and the train/test stability
(games split by parity). A max |t| inside the null, or a train-test correlation at zero, means the corpus - not the
mask - is the blocker.

    py -3 ml/teacher_signal.py --pack C:/ares/pack/rand20k --names C:/ares/tmp/obs_names.json --rows 160000
"""
import argparse
import json
import os

import numpy as np


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", required=True)
    parser.add_argument("--type", default="PICK_PHASE")
    parser.add_argument("--names", required=True)
    parser.add_argument("--rows", type=int, default=160000)
    parser.add_argument("--min-uses", type=int, default=50)
    args = parser.parse_args()

    names = json.load(open(args.names, encoding="utf-8"))
    hand = [i for i, n in enumerate(names) if str(n).startswith("cards:in_my_hand_")]
    manifest = json.load(open(os.path.join(args.pack, "manifest.json"), encoding="utf-8"))
    total = int(manifest["types"][args.type]["rows"])
    obs_size = int(manifest["obsSize"])
    take = min(args.rows, total)
    sample = np.linspace(0, total - 1, take).astype(np.int64)
    obs = np.memmap(os.path.join(args.pack, f"{args.type}.obs.f16"), dtype="<f2", mode="r",
                    shape=(total, obs_size))
    labels = np.load(os.path.join(args.pack, f"{args.type}.lab.npz"))
    margin = np.asarray(labels["margin"][sample], dtype=np.float32)
    game = np.asarray(labels["game"][sample], dtype=np.int64)

    x = np.asarray(obs[np.ix_(sample, hand)], dtype=np.float32)
    if float(x.sum()) == 0:
        raise SystemExit("the sampled hand block is empty")

    xc = x - x.mean(axis=0)
    yc = margin - margin.mean()
    sxx = (xc * xc).sum(axis=0)
    syy = float((yc * yc).sum())
    r = (xc * yc[:, None]).sum(axis=0) / np.sqrt(np.maximum(sxx, 1e-9) * syy)

    # Game-clustered standard error of each correlation: the cluster sums of the influence term.
    uniq, inv = np.unique(game, return_inverse=True)
    cluster = np.zeros((len(uniq), len(hand)), dtype=np.float32)
    np.add.at(cluster, inv, xc * yc[:, None])
    se = np.sqrt((cluster * cluster).sum(axis=0)) / np.sqrt(np.maximum(sxx, 1e-9) * syy)
    t = r / np.maximum(se, 1e-9)
    uses = x.sum(axis=0)
    valid = uses >= args.min_uses

    # Train/test by game parity: does a card's r on half the games predict the other half?
    train = (game % 2 == 0)
    test = ~train
    def corr(mask):
        xx = x[mask] - x[mask].mean(axis=0)
        yy = margin[mask] - margin[mask].mean()
        s = (xx * xx).sum(axis=0)
        d = float((yy * yy).sum())
        return (xx * yy[:, None]).sum(axis=0) / np.sqrt(np.maximum(s, 1e-9) * d)
    r_train = corr(train)
    r_test = corr(test)
    stable = np.corrcoef(r_train[valid], r_test[valid])[0, 1]

    order = np.argsort(-np.abs(t))
    print(f"{args.pack}: {take} rows, {len(uniq)} games, {int(valid.sum())} cards with >= {args.min_uses} uses")
    print(f"  |t| > 3: {int((np.abs(t[valid]) > 3).sum())} of {int(valid.sum())} "
          f"(null expectation ~0.3 %); max |t| {np.nanmax(np.abs(t[valid])):.2f}")
    print(f"  train/test correlation of the per-card r: {stable:+.3f}")
    print("  top cards by |t|:")
    for i in order[:10]:
        if not valid[i]:
            continue
        print(f"    {names[hand[i]]:<48} uses {int(uses[i]):>5}  r {r[i]:+.3f}  t {t[i]:+.2f}  "
              f"train {r_train[i]:+.3f}  test {r_test[i]:+.3f}")


if __name__ == "__main__":
    main()
