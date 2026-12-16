"""League-corpus pilot validity filter + cheap offline value pre-screen (COPLAN round 20 / Review 51).

Analysis-only, read-only on packed pilot/full league corpus and cycle8. Verifies expected counts/seats, distribution
shift sanity, all-14-types kept outcome/close-share, and (unless --stats-only) runs a game-disjoint value pre-screen
(M0 / M0_vol / M_pilot, max99 base-train scaling, ValueNet [512,256], 1 epoch seed 1, eval 100k cycle8-val seed+1).

Exit mapping (Review 51):
  * implementation/format/liveness/seat/expected-count/overlap/refusal failures -> VOID (exit 1);
  * only quality failures (outcome/close/shift/league-slice/offline) -> FILTER_REJECT (exit 3);
  * PASS exit 0; --stats-only -> PASS_STATS exit 0 or FILTER_REJECT exit 3 with NO torch/pre-screen.
"""
import argparse
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402
import history_probe as hp  # noqa: E402
import stop_pilot_screen as sps  # noqa: E402
import train_phase  # noqa: E402

FEATURE_NAMES = {87: "mc", 1236: "hand:cards/10", 1255: "hand:affordable_cards/10", 997: "extra:round/40"}
PICK_PHASE_IDS = (1, 2, 3, 4, 5)


def resolve_feature_indices(names):
    if len(names) != 1282:
        raise SystemExit("league_pilot_screen: names must be 1282 long, got %d" % len(names))
    for index, expected in FEATURE_NAMES.items():
        if names[index] != expected:
            raise SystemExit("league_pilot_screen: names[%d]=%r != %r" % (index, names[index], expected))
    return {"mc": 87, "hand": 1236, "affordable": 1255, "round": 997}


def chosen_ids_checked(packed, label="type"):
    """Packed chosen candidate ids via offsets+chosen, unpadded; validates count/chosen/flat bounds."""
    cands = packed["cands"]
    chosen = np.asarray(packed["chosen"], dtype=np.int64)
    count = np.asarray(packed["count"], dtype=np.int64)
    if len(chosen) != len(count):
        raise SystemExit("league_pilot_screen: chosen/count length mismatch in %s" % label)
    if np.any(count <= 0) or np.any(chosen < 0) or np.any(chosen >= count):
        raise SystemExit("league_pilot_screen: invalid count/chosen in %s" % label)
    offsets = np.asarray(cands.offsets, dtype=np.int64)
    if len(offsets) < len(chosen):
        raise SystemExit("league_pilot_screen: offsets shorter than rows in %s" % label)
    flat = offsets[:len(chosen)] + chosen
    ids = np.asarray(cands.ids, dtype=np.int64)
    if flat.min() < 0 or flat.max() >= len(ids):
        raise SystemExit("league_pilot_screen: candidate flat index out of range in %s" % label)
    out = np.asarray(ids[flat], dtype=np.int64)
    if np.any(out < 0):
        raise SystemExit("league_pilot_screen: negative chosen id in %s" % label)
    return out


def histogram(values):
    arr = np.asarray(values, dtype=np.int64)
    if len(arr) == 0:
        return {}
    ids, counts = np.unique(arr, return_counts=True)
    total = float(len(arr))
    return {int(i): float(c) / total for i, c in zip(ids, counts)}


def top_chosen(values, k=5):
    arr = np.asarray(values, dtype=np.int64)
    if len(arr) == 0:
        return []
    ids, counts = np.unique(arr, return_counts=True)
    order = np.lexsort((ids, -counts))
    return [{"id": int(ids[i]), "count": int(counts[i])} for i in order[:k]]


def tvd(p, q):
    keys = sorted(set(p) | set(q))
    return float(0.5 * sum(abs(p.get(k, 0.0) - q.get(k, 0.0)) for k in keys))


def quantile_stats(values):
    arr = np.asarray(values, dtype=np.float64)
    if len(arr) == 0:
        return {"n": 0, "median": None, "p90": None, "mean": None}
    return {"n": int(len(arr)), "median": float(np.median(arr)),
            "p90": float(np.percentile(arr, 90, method="linear")), "mean": float(np.mean(arr))}


def chosen_distribution(pack_dir, decision, manifest):
    d = ares_data.open_packed_type(pack_dir, decision, manifest)
    ids = chosen_ids_checked(d, decision)
    keep = np.asarray(d["keep"], dtype=bool)
    seat = np.asarray(d["seat"], dtype=np.int64)
    games = np.asarray(d["game"], dtype=np.uint64)
    return {"ids": ids, "keep": keep, "seat": seat, "games": games}


def subset_hist(dist, keep=True, seat=None):
    mask = np.ones(len(dist["ids"]), dtype=bool)
    if keep:
        mask &= dist["keep"]
    if seat is not None:
        mask &= dist["seat"] == int(seat)
    return histogram(dist["ids"][mask]), int(mask.sum())


def feature_columns(pack_dir, manifest, indices):
    """Return kept seat-0 and raw seat-0 feature values per feature over all types (kept rows)."""
    kept_vals = {k: [] for k in indices}
    raw_vals = {k: [] for k in indices}
    for typ in sorted(manifest["types"]):
        d = ares_data.open_packed_type(pack_dir, typ, manifest)
        keep = np.asarray(d["keep"], dtype=bool)
        seat = np.asarray(d["seat"], dtype=np.int64)
        seat0 = seat == 0
        kept0 = keep & seat0
        arr = d["obs"].array
        for key, col in indices.items():
            column = np.asarray(arr[:, col], dtype=np.float64)
            if not np.isfinite(column).all():
                raise SystemExit("league_pilot_screen: non-finite feature %s in %s/%s" % (col, pack_dir, typ))
            raw_vals[key].append(column[seat0])
            kept_vals[key].append(column[kept0])
    out = {"kept_seat0": {}, "raw_seat0": {}}
    for group, target in (("kept_seat0", kept_vals), ("raw_seat0", raw_vals)):
        for key in indices:
            vals = np.concatenate(target[key]) if target[key] else np.array([], dtype=np.float64)
            out[group][key] = quantile_stats(vals)
    return out


def label_stats(meta):
    """All-14-types kept label health over metadata rows (already kept across all types)."""
    seat = np.asarray(meta["seat"], dtype=np.int64)
    outcome = np.asarray(meta["outcomes"], dtype=np.float64)
    margin = np.asarray(meta["margins"], dtype=np.float64)
    games = np.asarray(meta["games"], dtype=np.uint64)
    finite = bool(np.isfinite(outcome).all() and np.isfinite(margin).all())
    stats = {"rows": int(len(outcome)), "games": int(len(np.unique(games))),
             "finite": finite,
             "outcome_mean": float(np.mean(outcome)) if len(outcome) else float("nan"),
             "close_share": float(np.mean(np.abs(margin) <= 5.0)) if len(margin) else float("nan"),
             "margin_mean": float(np.mean(margin)) if len(margin) else float("nan"),
             "margin_sd": float(np.std(margin)) if len(margin) else float("nan"),
             "seats": {}}
    for s in sorted(int(x) for x in np.unique(seat)):
        m = seat == s
        stats["seats"][str(s)] = {
            "rows": int(m.sum()),
            "outcome_mean": float(np.mean(outcome[m])) if m.any() else float("nan"),
            "close_share": float(np.mean(np.abs(margin[m]) <= 5.0)) if m.any() else float("nan"),
            "margin_mean": float(np.mean(margin[m])) if m.any() else float("nan"),
            "margin_sd": float(np.std(margin[m])) if m.any() else float("nan"),
        }
    return stats


def raw_label_stats(pack_dir, manifest):
    outm, marm, seatm = [], [], []
    for typ in sorted(manifest["types"]):
        d = ares_data.open_packed_type(pack_dir, typ, manifest)
        outm.append(np.asarray(d["outcome"], dtype=np.float32))
        marm.append(np.asarray(d["margin"], dtype=np.float32))
        seatm.append(np.asarray(d["seat"], dtype=np.int64))
    if not outm:
        return {"rows": 0}
    outcome = np.concatenate(outm).astype(np.float64)
    margin = np.concatenate(marm).astype(np.float64)
    seat = np.concatenate(seatm)
    return {"rows": int(len(outcome)), "outcome_mean": float(np.mean(outcome)),
            "close_share": float(np.mean(np.abs(margin) <= 5.0)),
            "margin_mean": float(np.mean(margin)), "margin_sd": float(np.std(margin)),
            "finite": bool(np.isfinite(outcome).all() and np.isfinite(margin).all()),
            "seats": {str(int(s)): {"rows": int((seat == s).sum()),
                                      "outcome_mean": float(np.mean(outcome[seat == s])),
                                      "close_share": float(np.mean(np.abs(margin[seat == s]) <= 5.0))}
                      for s in sorted(int(x) for x in np.unique(seat))}}


def structure_checks(meta, manifest, cycle8_manifest, expected_games, stats_only):
    total = int(len(meta["games"]))
    games = int(len(np.unique(meta["games"])))
    seat = np.asarray(meta["seat"], dtype=np.int64)
    seat_counts = {int(s): int((seat == s).sum()) for s in np.unique(seat)}
    total_kept = total
    kept_per_game = float(total_kept) / float(max(1, games))
    min_total = 1050000 if stats_only else 55000
    min_seat = 400000 if stats_only else 20000
    min_games = 18000 if stats_only else 1000
    seats_exact = sorted(seat_counts.keys()) == [0, 3]
    shares = {s: float(c) / float(max(1, total_kept)) for s, c in seat_counts.items()}
    share_ok = seats_exact and all(0.35 <= shares[s] <= 0.65 for s in (0, 3))
    per_seat_ok = seats_exact and all(seat_counts[s] >= min_seat for s in (0, 3))
    kept_total_ok = bool((total_kept >= min_total) or (kept_per_game >= 60.0))
    types_ok = bool(len(manifest["types"]) == 14)
    obs_ok = bool(int(manifest["obsSize"]) == 1282 and
                  manifest.get("observationHash") == cycle8_manifest.get("observationHash") == "bb5a02d3f816b7bb")
    return {
        "expected_games": int(games == expected_games),
        "kept_total_or_rate": kept_total_ok,
        "seats_exactly_0_3": bool(seats_exact),
        "seat_shares_0.35_0.65": bool(share_ok),
        "seat_floor": bool(per_seat_ok),
        "types_14": types_ok,
        "obs_1282_hash": obs_ok,
        "rows": int(total_kept), "distinct_games": games, "kept_per_game": kept_per_game,
        "seat_counts": {str(k): v for k, v in seat_counts.items()},
        "seat_shares": {str(k): v for k, v in shares.items()},
        "min_total_threshold": int(min_total), "min_seat_threshold": int(min_seat),
        "expected_games_required": int(expected_games), "min_games_required": int(min_games),
    }


def shift_checks(pilot_manifest, cycle8_manifest, pilot_dist, cycle8_dist, pilot_feat, cycle8_feat):
    pp0, n_pp0 = subset_hist(pilot_dist["pick"], keep=True, seat=0)
    pp3, n_pp3 = subset_hist(pilot_dist["pick"], keep=True, seat=3)
    cp0, n_cp0 = subset_hist(cycle8_dist["pick"], keep=True, seat=0)
    tvd_pp = tvd(pp0, pp3)
    tvd_pc = tvd(pp0, cp0)
    # support union of PICK_PHASE ids observed in compared subsets (phases 1..5); reject ids outside 1..5
    for label, dist in (("pilot", pilot_dist["pick"]), ("cycle8", cycle8_dist["pick"])):
        ids = dist["ids"][dist["keep"]]
        bad = sorted(set(int(x) for x in np.unique(ids)) - set(PICK_PHASE_IDS))
        if bad:
            raise SystemExit("league_pilot_screen: unexpected PICK_PHASE ids in %s: %s" % (label, bad))
    ratios = {}
    feature_ok = False
    for key in ("mc", "hand", "affordable", "round"):
        pm = pilot_feat["kept_seat0"][key]["median"]
        cm = cycle8_feat["kept_seat0"][key]["median"]
        if cm is None or pm is None:
            raise SystemExit("league_pilot_screen: empty feature subset for %s" % key)
        ratio = (pm / cm) if cm != 0 else (1.0 if pm == 0 else float("inf"))
        ratios[key] = {"pilot_median": pm, "cycle8_median": cm, "ratio": ratio}
        if ratio < 0.98 or ratio > 1.02:
            feature_ok = True
    pick_ok = bool(tvd_pp >= 0.02 or tvd_pc >= 0.02)
    bc_p, n_bp = subset_hist(pilot_dist["build"], keep=True, seat=0)
    bc_p3, n_bp3 = subset_hist(pilot_dist["build"], keep=True, seat=3)
    bc_c, n_bc = subset_hist(cycle8_dist["build"], keep=True, seat=0)
    # STOP share per seat for build_card chosen ids
    stop_share = {"pilot": {}, "cycle8": {}}
    for label, dist in (("pilot", pilot_dist["build"]), ("cycle8", cycle8_dist["build"])):
        for s in (0, 3):
            hist, n = subset_hist(dist, keep=True, seat=s)
            stop_share[label][str(s)] = {"rows": n, "stop_share": hist.get(65535, 0.0)}
    out = {
        "pick_phase": {
            "seat0_vs_seat3_tvd": tvd_pp, "seat0_vs_seat3_denominators": [n_pp0, n_pp3],
            "pilot_seat0_vs_cycle8_seat0_tvd": tvd_pc, "pilot_cycle8_denominators": [n_pp0, n_cp0],
            "seat0_vs_seat3_support": sorted(set(pp0) | set(pp3)),
            "pilot_seat0_hist": {str(k): v for k, v in sorted(pp0.items())},
            "pilot_seat3_hist": {str(k): v for k, v in sorted(pp3.items())},
            "cycle8_seat0_hist": {str(k): v for k, v in sorted(cp0.items())},
        },
        "feature_median_ratios": ratios,
        "build_card_readout": {
            "pilot_seat0_top": top_chosen(pilot_dist["build"]["ids"][pilot_dist["build"]["keep"] &
                                                                    (pilot_dist["build"]["seat"] == 0)]),
            "pilot_seat3_top": top_chosen(pilot_dist["build"]["ids"][pilot_dist["build"]["keep"] &
                                                                    (pilot_dist["build"]["seat"] == 3)]),
            "cycle8_seat0_top": top_chosen(cycle8_dist["build"]["ids"][cycle8_dist["build"]["keep"] &
                                                                      (cycle8_dist["build"]["seat"] == 0)]),
            "seat0_vs_seat3_tvd": tvd(bc_p, bc_p3), "pilot_seat0_vs_cycle8_seat0_tvd": tvd(bc_p, bc_c),
            "stop_share": stop_share,
        },
        "shift_ok": bool(feature_ok or pick_ok),
        "feature_median_outside_band": bool(feature_ok),
        "pick_phase_tvd_ge_0.02": bool(pick_ok),
    }
    return out


def run_pre_screen(pilot_pack, cycle8_pack, names, args):
    import torch
    import train_value as tv
    started = time.time()
    pilot_meta = sps.pack_meta(pilot_pack)
    cycle8_meta = sps.pack_meta(cycle8_pack)
    sps.assert_disjoint(pilot_meta["games"], cycle8_meta["games"], "pilot vs cycle8")
    c8_games = cycle8_meta["games"]
    c8_val = train_phase.is_validation_game(c8_games, 0.1)
    if c8_val.dtype != bool:
        c8_val = np.asarray(c8_val, dtype=bool)
    train_pool = np.flatnonzero(~c8_val)
    val_pool = np.flatnonzero(c8_val)
    pilot_eval_row = sps.pilot_split_mask(pilot_meta["games"])
    pilot_train_rows = np.flatnonzero(~pilot_eval_row)
    pilot_eval_rows = np.flatnonzero(pilot_eval_row)
    n_pilot_train = int(len(pilot_train_rows))
    if n_pilot_train <= 0 or len(val_pool) < 50 or len(pilot_eval_rows) < 1000:
        raise SystemExit("league_pilot_screen: too few rows for pre-screen or league slice")
    base_pos, extra_c8_pos = sps.sample_train_pools(train_pool, n_pilot_train, args.base_rows, args.seed)
    base_n = int(len(base_pos))
    if np.any(c8_val[base_pos]) or np.any(c8_val[extra_c8_pos]):
        raise SystemExit("league_pilot_screen: validation row leaked into training arms")
    eval_n = min(100000, len(val_pool))
    eval_pos = np.sort(np.random.RandomState(args.seed + 1).choice(val_pool, size=eval_n, replace=False))
    if np.any(~c8_val[eval_pos]):
        raise SystemExit("league_pilot_screen: eval sample contains a training game")
    sps.assert_disjoint(c8_games[base_pos], c8_games[eval_pos], "base vs eval")
    sps.assert_disjoint(c8_games[extra_c8_pos], c8_games[eval_pos], "extra vs eval")

    print("[LEAGUE-PILOT] loading obs base %d extra_c8 %d pilot_train %d eval_c8 %d league_slice %d" %
          (base_n, n_pilot_train, n_pilot_train, eval_n, len(pilot_eval_rows)), flush=True)
    base_obs = sps.load_selected_obs(cycle8_meta, base_pos)
    base_y = sps.target_margin(cycle8_meta["margins"][base_pos])
    extra_obs = sps.load_selected_obs(cycle8_meta, extra_c8_pos)
    extra_y = sps.target_margin(cycle8_meta["margins"][extra_c8_pos])
    pilot_obs = sps.load_selected_obs(pilot_meta, pilot_train_rows)
    pilot_y = sps.target_margin(pilot_meta["margins"][pilot_train_rows])
    slice_obs = sps.load_selected_obs(pilot_meta, pilot_eval_rows)
    slice_y = sps.target_margin(pilot_meta["margins"][pilot_eval_rows])
    eval_obs = sps.load_selected_obs(cycle8_meta, eval_pos)
    eval_y = sps.target_margin(cycle8_meta["margins"][eval_pos])
    eval_games = c8_games[eval_pos]
    if len(pilot_obs) != len(extra_obs):
        raise SystemExit("league_pilot_screen: volume-matched extra differs from pilot train")
    scale_n = min(200000, len(base_obs))
    scale_idx = np.random.RandomState(args.seed).choice(len(base_obs), size=scale_n, replace=False)
    mean, std = tv.scale_by_max(base_obs, scale_idx, percentile=99.9)
    if not np.isfinite(mean).all() or not np.isfinite(std).all() or np.any(std <= 0):
        raise SystemExit("league_pilot_screen: invalid max99 scaling")
    # pre-screen only: --stats-only never imports torch/trains

    def arm_run(label, x, y):
        model, device, last = sps.train_arm(x, y, mean, std, args.epochs, seed=1, device_arg=args.device)
        pred = sps.predict_model(model, eval_obs, device)
        del model
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        print("[LEAGUE-PILOT] arm %-7s rows %d last_loss %.5f eval_std %.4f" %
              (label, len(x), last, float(np.std(pred))), flush=True)
        return pred, last

    pred0, loss0 = arm_run("M0", base_obs, base_y)
    pred_vol, loss_vol = arm_run("M0_vol", np.concatenate([base_obs, extra_obs]),
                                 np.concatenate([base_y, extra_y]))
    model_pilot, device_p, loss_pilot = sps.train_arm(np.concatenate([base_obs, pilot_obs]),
                                                      np.concatenate([base_y, pilot_y]),
                                                      mean, std, args.epochs, seed=1, device_arg=args.device)
    pred_pilot = sps.predict_model(model_pilot, eval_obs, device_p)
    pred_slice = sps.predict_model(model_pilot, slice_obs, device_p)
    del model_pilot
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    slice_std = float(np.std(pred_slice))
    slice_finite = bool(np.isfinite(pred_slice).all() and np.isfinite(pred_pilot).all())
    mae_eval = float(np.mean(np.abs(eval_y - pred_pilot)))
    mae_slice = float(np.mean(np.abs(slice_y - pred_slice)))
    mae_ratio = mae_slice / mae_eval if mae_eval > 0 else float("inf")
    arms = {}
    for label, pred in (("M0", pred0), ("M0_vol", pred_vol), ("M_pilot", pred_pilot)):
        r2 = hp.r2_score_weighted(eval_y, pred)
        auc = hp.auc_weighted(pred, hp.auc_labels(eval_y))
        if not (np.isfinite(r2) and np.isfinite(auc)):
            raise SystemExit("league_pilot_screen: non-finite pre-screen metric for %s" % label)
        arms[label] = {"r2": float(r2), "auc": float(auc), "pred_std": float(np.std(pred)),
                       "mae": float(np.mean(np.abs(eval_y - pred)))}
    comp_vol = hp.cluster_bootstrap(eval_games, eval_y, pred_pilot, pred_vol, int(args.bootstrap), args.seed)
    comp_m0 = hp.cluster_bootstrap(eval_games, eval_y, pred_pilot, pred0, int(args.bootstrap), args.seed)
    result = {
        "rows": {"base": base_n, "extra_c8": n_pilot_train, "pilot_train": int(len(pilot_obs)),
                 "eval_c8": int(eval_n), "league_slice": int(len(slice_obs)), "scale_rows": int(scale_n)},
        "arm_metrics": arms, "last_loss": {"M0": loss0, "M0_vol": loss_vol, "M_pilot": loss_pilot},
        "comparisons": {"M_pilot_minus_M0_vol": comp_vol, "M_pilot_minus_M0": comp_m0},
        "league_slice": {"rows": int(len(slice_obs)), "finite": slice_finite, "pred_std": slice_std,
                         "mae": mae_slice, "cycle8_val_mae": mae_eval, "mae_ratio": float(mae_ratio),
                         "clipped_target_units": True},
        "seconds": round(time.time() - started, 1),
    }
    checks = {
        "offline_vs_vol_r2_ge_minus_0.002": bool(comp_vol["r2_gain"] >= -0.002),
        "offline_vs_vol_auc_ge_minus_0.001": bool(comp_vol["auc_gain"] >= -0.001),
        "offline_vs_vol_r2_ci_low_ge_minus_0.003": bool(comp_vol["r2_ci_low"] >= -0.003),
        "offline_vs_vol_auc_ci_low_ge_minus_0.002": bool(comp_vol["auc_ci_low"] >= -0.002),
        "league_slice_ge_1000": bool(len(slice_obs) >= 1000),
        "league_slice_finite": slice_finite,
        "league_slice_std_gt_1e-4": bool(slice_std > 1e-4),
        "league_slice_mae_ratio_le_2": bool(np.isfinite(mae_ratio) and mae_ratio <= 2.0),
    }
    return result, checks


def verdict_from_checks(structural, quality, stats_only):
    if not all(structural.values()):
        return "VOID", 1
    if not all(quality.values()):
        return "FILTER_REJECT", 3
    if stats_only:
        return "PASS_STATS", 0
    return "PASS", 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pilot-pack", required=True)
    parser.add_argument("--cycle8-pack", default="C:/ares/pack/cycle8")
    parser.add_argument("--names", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--bootstrap", type=int, default=4000)
    parser.add_argument("--seed", type=int, default=38101)
    parser.add_argument("--base-rows", type=int, default=300000)
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--device", default="auto")
    parser.add_argument("--stats-only", action="store_true")
    parser.add_argument("--expected-games", type=int, default=0)
    args = parser.parse_args()
    if os.path.exists(args.out):
        raise SystemExit("league_pilot_screen: output exists (refusing overwrite): %s" % args.out)
    if not os.path.exists(args.names):
        raise SystemExit("league_pilot_screen: names file not found: %s" % args.names)
    with open(args.names, encoding="utf-8") as handle:
        names = json.load(handle)
    indices = resolve_feature_indices(names)
    pilot_manifest = ares_data.open_pack(args.pilot_pack)
    cycle8_manifest = ares_data.open_pack(args.cycle8_pack)
    pilot_meta = sps.pack_meta(args.pilot_pack)
    cycle8_meta = sps.pack_meta(args.cycle8_pack)
    structural = {}
    structural["obs_1282_hash"] = bool(int(pilot_manifest["obsSize"]) == 1282 and
                                       int(cycle8_manifest["obsSize"]) == 1282 and
                                       pilot_manifest.get("observationHash") ==
                                       cycle8_manifest.get("observationHash") == "bb5a02d3f816b7bb")
    structural["game_ids_disjoint"] = True
    if set(np.unique(pilot_meta["games"]).tolist()) & set(np.unique(cycle8_meta["games"]).tolist()):
        structural["game_ids_disjoint"] = False
    expected_games = args.expected_games or (18000 if args.stats_only else 1000)
    sc = structure_checks(pilot_meta, pilot_manifest, cycle8_manifest, expected_games, args.stats_only)
    for key in ("expected_games", "kept_total_or_rate", "seats_exactly_0_3", "seat_shares_0.35_0.65",
                "seat_floor", "types_14"):
        structural[key] = sc[key]
    pilot_labels = label_stats(pilot_meta)
    cycle8_labels = label_stats(cycle8_meta)
    structural["labels_finite"] = bool(pilot_labels["finite"] and cycle8_labels["finite"])
    pilot_raw_labels = raw_label_stats(args.pilot_pack, pilot_manifest)
    cycle8_raw_labels = raw_label_stats(args.cycle8_pack, cycle8_manifest)
    # Seat-specific outcome means (quality checks)
    pilot_seat0 = pilot_labels["seats"].get("0", {}).get("outcome_mean")
    pilot_seat3 = pilot_labels["seats"].get("3", {}).get("outcome_mean")
    quality = {
        "outcome_seat0_in_0.30_0.70": bool(pilot_seat0 is not None and np.isfinite(pilot_seat0)
                                           and 0.30 <= pilot_seat0 <= 0.70),
        "outcome_seat3_in_0.30_0.70": bool(pilot_seat3 is not None and np.isfinite(pilot_seat3)
                                           and 0.30 <= pilot_seat3 <= 0.70),
        "close_share_ge_half_cycle8": bool(np.isfinite(pilot_labels["close_share"]) and
                                           np.isfinite(cycle8_labels["close_share"]) and
                                           pilot_labels["close_share"] >= 0.5 * cycle8_labels["close_share"]),
    }
    pilot_dist = {"pick": chosen_distribution(args.pilot_pack, "PICK_PHASE", pilot_manifest),
                  "build": chosen_distribution(args.pilot_pack, "BUILD_CARD", pilot_manifest)}
    cycle8_dist = {"pick": chosen_distribution(args.cycle8_pack, "PICK_PHASE", cycle8_manifest),
                   "build": chosen_distribution(args.cycle8_pack, "BUILD_CARD", cycle8_manifest)}
    pilot_feat = feature_columns(args.pilot_pack, pilot_manifest, indices)
    cycle8_feat = feature_columns(args.cycle8_pack, cycle8_manifest, indices)
    shift = shift_checks(pilot_manifest, cycle8_manifest, pilot_dist, cycle8_dist, pilot_feat, cycle8_feat)
    quality["shift_sanity"] = bool(shift["shift_ok"])
    pre = None
    pre_checks = {}
    if not args.stats_only:
        pre, pre_checks = run_pre_screen(args.pilot_pack, args.cycle8_pack, names, args)
        quality.update(pre_checks)
    verdict, code = verdict_from_checks(structural, quality, args.stats_only)
    clean_meta = {"rows": len(pilot_meta["games"])}
    report = {
        "verdict": verdict, "code": int(code), "stats_only": bool(args.stats_only),
        "seed": args.seed, "expected_games": int(expected_games),
        "pilot_pack": args.pilot_pack, "cycle8_pack": args.cycle8_pack,
        "structure_checks": structural, "structure": sc, "meta": clean_meta,
        "quality_checks": quality,
        "pilot_labels": pilot_labels, "cycle8_labels": cycle8_labels,
        "pilot_raw_labels": pilot_raw_labels, "cycle8_raw_labels": cycle8_raw_labels,
        "shift": shift, "pilot_feature_quantiles": pilot_feat, "cycle8_feature_quantiles": cycle8_feat,
        "pre_screen": pre,
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=1)
    print("[LEAGUE-PILOT] verdict %s code %d structural %s quality %s" %
          (verdict, code, json.dumps(structural), json.dumps(quality)), flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
