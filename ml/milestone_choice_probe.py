"""Can the value critic CHOOSE the milestone for Austellar? Ask it about all of them on the same position.

The corporation's milestone is chosen once a game and matters for the +3 TR: the cube pays only if that milestone is claimed by
us. `CorporationDecisions` already enumerates every legal (tag, milestone) pair and `OnePlySearch.chooseCorporation` scores each
option by V of the afterstate, so the choice IS the value's - the question is whether the value says anything. This zeroes every
`milestone_*_isAustellarPick` column and sets exactly one at a time, so the only difference between the options is which milestone
carries the cube (and its own progress features, which are part of the position).

    py -3 ml/milestone_choice_probe.py --models <trio> --pack C:/ares/pack/fresh20k --rows 800

Reported, per model and for the deployed aggregate (the per-row median the pick reads):
  * the SPREAD of the options (max - min) - zero means the choice is arbitrary;
  * whether the highest-V option is the milestone this seat can claim FIRST (highest myProgress - opponentProgress), which is
    the only thing that makes a milestone easier to take;
  * the correlation between an option's dV and that difference in progress.
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from critic_probe import forward, load_model  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", required=True)
    parser.add_argument("--pack", required=True)
    parser.add_argument("--names", default="D:/ares/tmp/names_now.json")
    parser.add_argument("--types", default="PICK_PHASE,BUILD_CARD,DRAFT_CARDS")
    parser.add_argument("--rows", type=int, default=800)
    parser.add_argument("--max-round", type=int, default=0,
                        help="keep only rows up to this round (0 = all); round 0-2 is the state a corporation pick sees")
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()

    names = json.load(open(args.names, encoding="utf-8"))
    milestone = [i for i, name in enumerate(names) if name.startswith("milestone_")]
    tokens = [i for i in milestone if names[i].endswith("_isAustellarPick")]
    progress = [i for i in milestone if names[i].endswith("_myProgress")]
    opponent = [i for i in milestone if names[i].endswith("_opponentProgress")]
    in_game = [i for i in milestone if names[i].endswith("_isInGame")]
    round_index = names.index("extra:round/40") if "extra:round/40" in names else None
    if not (len(tokens) == len(progress) == len(opponent) == len(in_game)):
        raise SystemExit("the milestone blocks do not line up in --names")

    manifest = json.load(open(os.path.join(args.pack, "manifest.json"), encoding="utf-8"))
    rng = np.random.default_rng(args.seed)
    rows = []
    for decision_type in [t.strip() for t in args.types.split(",") if t.strip()]:
        info = manifest["types"].get(decision_type)
        path = os.path.join(args.pack, decision_type + ".obs.f16")
        if not info or not os.path.exists(path):
            continue
        obs = np.memmap(path, dtype=np.float16, mode="r").reshape(int(info["rows"]), len(names))
        # rows where at least two milestones are in play: the choice exists
        live = (np.asarray(obs[:, in_game], dtype=np.float32) > 0).sum(axis=1)
        hits = np.flatnonzero(live >= 2)
        if hits.size:
            take = hits if hits.size <= args.rows else rng.choice(hits, args.rows, replace=False)
            rows.append(np.asarray(obs[take, :], dtype=np.float32))
        del obs
    if not rows:
        raise SystemExit("no row has two milestones in play")
    obs = np.concatenate(rows, axis=0)
    if args.max_round and round_index is not None:
        rounds = np.rint(obs[:, round_index] * 40.0)
        obs = obs[rounds <= args.max_round]
        print("kept rounds 0-%d: %d positions" % (args.max_round, obs.shape[0]))
    print("%d positions with at least two milestones in play" % obs.shape[0])

    live = (obs[:, in_game] > 0)
    gains = np.full((obs.shape[0], len(tokens)), -9.0)
    for position in range(len(tokens)):
        gains[:, position] = obs[:, progress[position]] - obs[:, opponent[position]]
    gains = np.where(live, gains, -np.inf)

    readings = {}
    for directory in [d.strip() for d in args.models.split(",") if d.strip()]:
        meta, params = load_model(directory)
        base = obs.copy()
        base[:, tokens] = 0.0
        values = forward(params, base, meta["clip"])  # value with no cue at all
        options = np.full((obs.shape[0], len(tokens)), np.nan)
        for position in range(len(tokens)):
            probe = base.copy()
            probe[:, tokens[position]] = np.where(live[:, position], 1.0, 0.0)
            options[:, position] = forward(params, probe, meta["clip"])
        mask = live.any(axis=1)
        spreads = np.nanmax(options, axis=1) - np.nanmin(options, axis=1)
        best = np.nanargmax(np.where(live, options, -np.inf), axis=1)
        chosen_gain = gains[np.arange(obs.shape[0]), best]
        # correlation between an option's V and its progress advantage, over every (row, milestone) pair in play
        xs, ys, mine, theirs, kinds = [], [], [], [], []
        for position in range(len(tokens)):
            keep = live[:, position]
            xs.append(obs[keep, progress[position]] - obs[keep, opponent[position]])
            mine.append(obs[keep, progress[position]])
            theirs.append(obs[keep, opponent[position]])
            ys.append(options[keep, position] - values[keep])
            kinds.append(np.full(int(keep.sum()), position))
        xs, ys = np.concatenate(xs), np.concatenate(ys)
        mine, theirs, kinds = np.concatenate(mine), np.concatenate(theirs), np.concatenate(kinds)
        corr = float(np.corrcoef(xs, ys)[0, 1]) if xs.size > 2 else float("nan")
        corr_mine = float(np.corrcoef(mine, ys)[0, 1]) if ys.size > 2 else float("nan")
        corr_theirs = float(np.corrcoef(theirs, ys)[0, 1]) if ys.size > 2 else float("nan")
        # how much of dV is the milestone's IDENTITY rather than its progress: between-type share of the variance
        between = 0.0
        for position in np.unique(kinds):
            part = ys[kinds == position]
            if part.size:
                between += part.size * (part.mean() - ys.mean()) ** 2
        share_type = between / max(float(((ys - ys.mean()) ** 2).sum()), 1e-9)
        picks = np.nanargmax(np.where(live, options, -np.inf), axis=1)
        # only positions where the milestones actually DIFFER in progress: with equal progress the argmax is a tie broken by
        # the column order, which says nothing about the value
        spread_progress = np.where(live, obs[:, progress], -np.inf).max(axis=1) \
            - np.where(live, obs[:, progress], np.inf).min(axis=1)
        informative = spread_progress > 0.05
        agreement_mine = 100.0 * np.mean(picks[informative] == np.nanargmax(np.where(live, obs[:, progress], -np.inf),
                                                                           axis=1)[informative]) \
            if informative.any() else float("nan")
        signed = obs[:, progress] - obs[:, opponent]
        agreement_race = 100.0 * np.mean(picks[informative] == np.nanargmax(np.where(live, signed, -np.inf),
                                                                          axis=1)[informative]) \
            if informative.any() else float("nan")
        print("\n%s" % directory)
        print("  spread over the options: mean %.4f, median %.4f, 90th pct %.4f (%s)"
              % (np.nanmean(spreads), np.nanmedian(spreads), np.nanpercentile(spreads, 90),
                 "points: %.2f" % (20.0 * np.nanmedian(spreads))))
        print("  the argmax agrees with 'the milestone I can claim first' in %.1f %% of positions"
              % (100.0 * np.mean(chosen_gain >= np.nanmax(gains, axis=1) - 1e-6)))
        print("  correlation dV vs myProgress-opponentProgress: %+.3f, vs myProgress alone %+.3f, vs opponentProgress %+.3f"
              % (corr, corr_mine, corr_theirs))
        print("  share of dV's variance that is the milestone's IDENTITY: %.1f %% (the rest is progress)"
              % (100.0 * share_type))
        print("  on the %d positions where progress differs by >0.05: argmax agrees with 'my highest progress' %.1f %%, "
              "with 'my lead' %.1f %%" % (int(informative.sum()), agreement_mine, agreement_race))
        counts = np.bincount(picks, minlength=len(tokens))
        order = np.argsort(-counts)
        print("  which milestone type the value picks: " + ", ".join(
            "type %d %.0f %%" % (int(k), 100.0 * counts[k] / len(picks)) for k in order[:4] if counts[k] > 0))
        print("  the most common type covers %.1f %% of positions (a constant prior would be ~100 %%)"
              % (100.0 * counts.max() / len(picks)))
        means = []
        for position in range(len(tokens)):
            keep = live[:, position]
            if keep.sum() >= 20:
                means.append((float(np.mean(options[keep, position] - values[keep])), position))
        means.sort(reverse=True)
        print("  mean dV by type (top/bottom): " + ", ".join("%d: %+.3f" % (k, v) for v, k in means[:3])
              + " ... " + ", ".join("%d: %+.3f" % (k, v) for v, k in means[-2:]))
        readings[directory] = options

    if len(readings) > 1:
        options = np.median(np.stack(list(readings.values())), axis=0)
        spreads = np.nanmax(options, axis=1) - np.nanmin(options, axis=1)
        best = np.nanargmax(np.where(live, options, -np.inf), axis=1)
        chosen_gain = gains[np.arange(obs.shape[0]), best]
        print("\nENSEMBLE (per-row median of %d models - what the corporation pick reads)" % len(readings))
        print("  spread: mean %.4f, median %.4f (%.2f points), 90th pct %.4f"
              % (np.nanmean(spreads), np.nanmedian(spreads), 20.0 * np.nanmedian(spreads),
                 np.nanpercentile(spreads, 90)))
        print("  agreement with 'claim first': %.1f %%" % (100.0 * np.mean(chosen_gain >= np.nanmax(gains, axis=1) - 1e-6)))
    print("\nreading: a spread near zero says the value cannot tell the milestones apart and the choice is order, not judgement;")
    print("a positive correlation with the progress advantage says the value's preference is the one that can be converted.")


if __name__ == "__main__":
    main()
