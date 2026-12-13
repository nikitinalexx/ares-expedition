"""The end-game per-game margin decomposition (the critic's condition 4) and, later, the margin-ruler validation.

    py -3 ml/margin_ruler.py --forward C:/ares/tmp/treat_endgame_window/treat-vs-champion.json \
                             --reverse C:/ares/tmp/treat_endgame_window/champion-vs-treat.json

The forward JSON's `margins` are `treat - champion` per game; the reverse's are `champion - treat`, so the treat's
reverse margins are negated. The pooled mean must equal the average difference (the hard check), and the winsorised-5 %
+ the tail are what a ship proposal must use instead of the raw mean.
"""
import argparse
import json

import numpy as np


def load(path):
    d = json.load(open(path, encoding="utf-8"))
    margins = [m for m in (d.get("margins") or []) if m is not None]
    return d, np.asarray(margins, dtype=float)


def report(tag, v):
    if len(v) == 0:
        print(tag + ": empty")
        return
    win = float(np.clip(v, *np.percentile(v, [5, 95])).mean())
    drop5 = float(v[np.argsort(v)[:-5]].mean()) if len(v) > 10 else float("nan")
    print("%-22s n=%4d mean %+6.2f wins5 %+6.2f drop5 %+6.2f median %+6.2f pos %4.1f%%"
          % (tag, len(v), v.mean(), win, drop5, np.median(v), 100 * (v > 0).mean()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--forward", required=True)
    parser.add_argument("--reverse", required=True)
    args = parser.parse_args()
    f, fm = load(args.forward)
    r, rm = load(args.reverse)
    # the hard identity: the mean of the per-game margins equals the averages' difference
    ok_f = abs(fm.mean() - (f["aAvgWinPoints"] - f["bAvgWinPoints"])) < 1e-6 if len(fm) else False
    ok_r = abs(rm.mean() - (r["aAvgWinPoints"] - r["bAvgWinPoints"])) < 1e-6 if len(rm) else False
    print("identity check: forward %s, reverse %s (mean(margins) == aAvg - bAvg)" % (ok_f, ok_r))
    if not (ok_f and ok_r):
        raise SystemExit("the per-game margins do not match the averages - the instrument is not air-tight")
    report("forward treat-champion", fm)
    report("reverse champion-treat", rm)
    treat = np.concatenate([fm, -rm])
    report("pooled treat margin", treat)
    print("win rate: forward %.4f, reverse treat %.4f, pooled %.4f"
          % (f["aScore"], 1.0 - r["aScore"], (f["aScore"] + (1.0 - r["aScore"])) / 2.0))
    rng = np.random.default_rng(7)
    boots = [float(np.mean(treat[rng.integers(0, len(treat), len(treat))])) for _ in range(5000)]
    print("pooled margin mean CI: [%+.2f, %+.2f]" % tuple(np.percentile(boots, [2.5, 97.5])))


if __name__ == "__main__":
    main()
