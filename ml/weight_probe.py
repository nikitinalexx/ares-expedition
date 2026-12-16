"""Offline pilot for row-distribution weighted value training (COPLAN round 11 / Review 42).

Question: does equalising the contribution of games or (game, round)/(game, seat, round) cells in the value loss add
held-out margin prediction over the deployed uniform-row recipe, on the existing `cycle8` pack?

Reuses the exact trainer (`train_value.load_packed` + `fit_value`): same kept rows, same game-hash split (val_fraction
0.1), same max99 train-side scaling, target clip(margin/20, -3, 3), hidden 512x256, Adam lr 1e-3 wd 1e-3 batch 4096
epochs 4, same seed and the same per-arm init/row order. Weights are computed from TRAINING rows only and normalised to
mean 1; validation R2/AUC is unweighted on the same held-out games.

Arms:
  M0            uniform rows (deployed recipe)
  M_game        weight 1 / rows_in_game
  M_round       weight 1 / rows_in_(game, round)
  M_round_seat  weight 1 / rows_in_(game, seat, round)
  M_perm_round  M_round weights permuted across training rows within the training split (control)
  M_perm_rs     M_round_seat weights permuted within the training split (control)

GO (pre-registered): one of M_game/M_round/M_round_seat vs M0 has held-out R2 >= +0.005 AND AUC >= +0.002, both
game-clustered 95% bootstrap CI lows > 0, both disjoint game halves positive for both metrics, AND both permutation
controls vs M0 are <= +0.002 on both metrics. Else NO-GO. The cell (one-brick swap against zero_world) is the verdict;
offline R2/AUC is only a screen. Fails loudly (non-zero) on wrong width/names, missing labels, NaN, overlapping split,
< 10 000 rows, or identical permuted weights.
"""
import argparse
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import history_probe as hp  # noqa: E402
import train_value as tv  # noqa: E402


def make_permuted_weights(weights, train_idx, seed):
    rng = np.random.RandomState(seed)
    out = weights.copy()
    perm = rng.permutation(len(train_idx))
    out[train_idx] = weights[train_idx][perm]
    if np.array_equal(out[train_idx], weights[train_idx]):
        raise SystemExit("weight probe: permuted weights are identical to the real arm - control is void")
    return out


def breakdown(val_idx, y_val, preds, games, rounds, total_rows_by_game):
    out = {"per_game_row_tercile": {}, "per_round_band": {}}
    val_games = games[val_idx]
    unique_games = np.unique(val_games)
    counts = np.asarray([total_rows_by_game.get(int(g) & 0xFFFFFFFFFFFFFFFF, 0) for g in unique_games], dtype=np.float64)
    if len(unique_games) >= 3:
        q1, q2 = np.percentile(counts, [33.333, 66.666])
        terc = np.where(counts <= q1, 0, np.where(counts <= q2, 1, 2))
        tmap = {int(g) & 0xFFFFFFFFFFFFFFFF: int(t) for g, t in zip(unique_games, terc)}
        g_t = np.asarray([tmap[int(g) & 0xFFFFFFFFFFFFFFFF] for g in val_games], dtype=np.int32)
        for t in (0, 1, 2):
            mask = g_t == t
            if mask.sum() < 50:
                continue
            row = {}
            for arm, pred in preds.items():
                row[arm] = {"rows": int(mask.sum()), "r2": hp.r2_score_weighted(y_val[mask], pred[mask]),
                            "auc": hp.auc_weighted(pred[mask], hp.auc_labels(y_val[mask]))}
            out["per_game_row_tercile"]["t%d" % t] = row
    val_rounds = rounds[val_idx]
    for name, lo, hi in (("r0_4", 0, 4), ("r5_11", 5, 11), ("r12_plus", 12, 10 ** 6)):
        mask = (val_rounds >= lo) & (val_rounds <= hi)
        if mask.sum() < 50:
            continue
        row = {}
        for arm, pred in preds.items():
            row[arm] = {"rows": int(mask.sum()), "r2": hp.r2_score_weighted(y_val[mask], pred[mask]),
                        "auc": hp.auc_weighted(pred[mask], hp.auc_labels(y_val[mask]))}
        out["per_round_band"][name] = row
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", default="C:/ares/pack/cycle8")
    parser.add_argument("--names", default="D:/ares/tmp/names_2026-12a.json")
    parser.add_argument("--out", default="C:/ares/tmp/coplan11/weight_probe.json")
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--val-fraction", type=float, default=0.1)
    parser.add_argument("--hidden", default="512,256")
    parser.add_argument("--batch", type=int, default=4096)
    parser.add_argument("--games-limit", type=int, default=0)
    parser.add_argument("--arms", default="M0,M_game,M_round,M_round_seat,M_perm_round,M_perm_rs")
    args = parser.parse_args()
    if not os.path.exists(args.names):
        raise SystemExit("weight probe: names file not found: %s" % args.names)
    names = json.load(open(args.names, encoding="utf-8"))
    if not isinstance(names, list) or len(names) != 1282:
        raise SystemExit("weight probe: names must be a 1282-list")
    hidden = [int(x) for x in args.hidden.split(",")]
    drop = tv.dropped_columns(args.names, "cards:in_my_hand_")
    if len(drop) != 268:
        raise SystemExit("weight probe: expected 268 dropped hand columns, got %d" % len(drop))
    tv.TYPES_FILTER = set()
    rng = np.random.default_rng(args.seed)
    device = "cuda" if __import__("torch").cuda.is_available() else "cpu"
    print("[WEIGHT] device %s; loading pack %s (rows_per_game=0, val_fraction=%.2f, seed=%d)"
          % (device, args.pack, args.val_fraction, args.seed), flush=True)
    pool = tv.load_packed(args.pack, 0, rng, args.val_fraction, drop_columns=drop, score_columns=None,
                          include_afterstates=False, with_breakdown=False, games_limit=args.games_limit,
                          seat_filter=-1)
    if int(pool["obsSize"]) != len(names):
        raise SystemExit("weight probe: pack obsSize %d != names length %d" % (pool["obsSize"], len(names)))
    total = len(pool["game"])
    split = pool["validation"]
    train_idx = np.flatnonzero(~split)
    val_idx = np.flatnonzero(split)
    if len(train_idx) < 10_000 or len(val_idx) < 1_000:
        raise SystemExit("weight probe: too few rows (%d train, %d val)" % (len(train_idx), len(val_idx)))
    train_games = set(int(g) & 0xFFFFFFFFFFFFFFFF for g in np.unique(pool["game"][train_idx]))
    val_games_set = set(int(g) & 0xFFFFFFFFFFFFFFFF for g in np.unique(pool["game"][val_idx]))
    if train_games & val_games_set:
        raise SystemExit("weight probe: game split overlaps")
    if not np.isfinite(pool["margin"][train_idx]).all() or not np.isfinite(pool["margin"][val_idx]).all():
        raise SystemExit("weight probe: non-finite margin labels")
    target = np.clip(pool["margin"] / 20.0, -3.0, 3.0).astype(np.float32)
    y_val = target[val_idx]
    game_codes = {int(g) & 0xFFFFFFFFFFFFFFFF: int(c) for g, c in zip(*np.unique(pool["game"], return_counts=True))}
    print("[WEIGHT] rows %d (train %d / val %d), games %d (val games %d), target margin clip(. /20, -3, 3)"
          % (total, len(train_idx), len(val_idx), len(np.unique(pool["game"])), len(val_games_set)), flush=True)

    train_mask = ~split
    weights = {"M0": None}
    stats = {"M0": None}
    for mode, arm in (("game", "M_game"), ("round", "M_round"), ("round_seat", "M_round_seat")):
        w, st = tv.row_weights_for(pool["game"], pool["seat"], pool["round"], train_mask, mode)
        weights[arm] = w
        stats[arm] = st
        print("[WEIGHT] %-10s groups %d weights mean %.4f min %.4f max %.4f"
              % (arm, st["groups"], st["mean"], st["min"], st["max"]), flush=True)
    weights["M_perm_round"] = make_permuted_weights(weights["M_round"], train_idx, args.seed + 501)
    weights["M_perm_rs"] = make_permuted_weights(weights["M_round_seat"], train_idx, args.seed + 502)
    stats["M_perm_round"] = stats["M_round"]
    stats["M_perm_rs"] = stats["M_round_seat"]
    arms = [a.strip() for a in args.arms.split(",") if a.strip()]
    unknown = [a for a in arms if a not in weights]
    if unknown:
        raise SystemExit("weight probe: unknown arms %s" % unknown)
    if "M0" not in arms:
        raise SystemExit("weight probe: M0 is the reference arm and must be included")

    preds, results, params_count = {}, {}, {}
    val_games = pool["game"][val_idx]
    stats_idx = np.random.default_rng(args.seed + 11).choice(train_idx, size=min(200_000, len(train_idx)),
                                                             replace=False) if True else None
    for arm in arms:
        t0 = time.time()
        sw = weights[arm]
        fitted = tv.fit_value(pool["obs"], pool["outcome"], hidden=hidden, epochs=args.epochs, lr=1e-3,
                              weight_decay=1e-3, batch=args.batch, seed=args.seed, device=device,
                              train_idx=train_idx, val_idx=val_idx, target=target, target_kind="margin",
                              stats_idx=stats_idx, clip=40.0, scale="max99", optimizer="adam", momentum=0.9,
                              game=pool["game"], shuffle=True, verbose=False, label_mean=None,
                              sample_weights=sw)
        pred = tv.predict(fitted["params"], pool["obs"][val_idx], squash=False, clip=1e6).astype(np.float32)
        if not np.isfinite(pred).all():
            raise SystemExit("weight probe: non-finite predictions for arm %s" % arm)
        preds[arm] = pred
        n_params = int(sum(np.asarray(v).size for v in fitted["params"].values()))
        params_count[arm] = n_params
        r2 = hp.r2_score_weighted(y_val, pred)
        auc_v = hp.auc_weighted(pred, hp.auc_labels(y_val))
        results[arm] = {"val_r2": r2, "val_auc": auc_v, "params": n_params, "seconds": round(time.time() - t0, 1)}
        print("[WEIGHT] %-10s val R2 %.5f AUC %.5f params %d (%.1fs)"
              % (arm, r2, auc_v, n_params, time.time() - t0), flush=True)

    base = preds["M0"]
    for arm in arms:
        if arm == "M0":
            continue
        boot = hp.cluster_bootstrap(val_games, y_val, preds[arm], base, 200, args.seed + 9000)
        boot["halves"] = hp.half_gains(val_games, y_val, preds[arm], base, args.seed)
        results[arm].update(boot)
    results["breakdown"] = breakdown(val_idx, y_val, preds, pool["game"], pool["round"], game_codes)

    def passes(arm):
        if arm not in results:
            return False
        r = results[arm]
        halves_ok = (r["halves"]["a"]["r2_gain"] > 0 and r["halves"]["a"]["auc_gain"] > 0
                     and r["halves"]["b"]["r2_gain"] > 0 and r["halves"]["b"]["auc_gain"] > 0)
        return bool(r["r2_gain"] >= 0.005 and r["auc_gain"] >= 0.002 and r["r2_ci_low"] > 0
                    and r["auc_ci_low"] > 0 and halves_ok)

    controls_ok = True
    for ctrl in ("M_perm_round", "M_perm_rs"):
        if ctrl in results:
            if results[ctrl]["r2_gain"] > 0.002 or results[ctrl]["auc_gain"] > 0.002:
                controls_ok = False
    go_arms = [a for a in ("M_game", "M_round", "M_round_seat") if a in results and passes(a)]
    go = bool(go_arms and controls_ok)
    report = {
        "pack": args.pack, "names": args.names, "seed": args.seed, "val_fraction": args.val_fraction,
        "rows": int(total), "train_rows": int(len(train_idx)), "val_rows": int(len(val_idx)),
        "val_games": int(len(val_games_set)), "games": int(len(np.unique(pool["game"]))),
        "arms": results, "weight_stats": stats, "params": params_count,
        "controls_ok": bool(controls_ok), "go_arms": go_arms, "go": go,
        "verdict": "GO" if go else "NO-GO",
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=1)
    print("[WEIGHT] verdict %s; go_arms %s; controls_ok %s" % (report["verdict"], go_arms, controls_ok), flush=True)
    for arm in ("M_game", "M_round", "M_round_seat", "M_perm_round", "M_perm_rs"):
        if arm in results:
            r = results[arm]
            print("[WEIGHT] %-10s R2 %+.5f [%+.5f,%+.5f] AUC %+.5f [%+.5f,%+.5f] halves a(%+.4f,%+.4f) b(%+.4f,%+.4f)"
                  % (arm, r["r2_gain"], r["r2_ci_low"], r["r2_ci_high"], r["auc_gain"], r["auc_ci_low"],
                     r["auc_ci_high"], r["halves"]["a"]["r2_gain"], r["halves"]["a"]["auc_gain"],
                     r["halves"]["b"]["r2_gain"], r["halves"]["b"]["auc_gain"]), flush=True)


if __name__ == "__main__":
    main()
