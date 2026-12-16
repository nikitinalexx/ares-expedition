"""Validity filter and cheap offline value pre-screen for the stop/act boundary exploration pilot
(COPLAN round 19, Review 50).

Packed pilot / full corpus + cycle8 are read read-only. The script:
  1. checks BUILD_CARD boundary STOP liveness/counts (keep & count>=2 & chosen id 65535), kept/all, seats, share,
     games with >=1 boundary row; pilot/cycle8 game-id disjointness;
  2. measures state novelty of boundary STOP rows vs cycle8 kept BUILD_CARD ACT count>=2 rows on named features
     (`mc` 87, `hand:cards/10` 1236, `hand:affordable_cards/10` 1255; `extra:round/40` 997 reported);
  3. checks boundary outcome/margin/close-share vs cycle8 kept BUILD_CARD;
  4. (unless --stats-only) runs a cheap game-disjoint value pre-screen on packed kept rows:
     base 300k cycle8-train rows, M0 / M0_vol (volume-matched disjoint cycle8-train rows) / M_pilot (pilot-train kept
     rows), shared max99 scaling fit on a train-only 200k base sample, ValueNet [512,256], 1 epoch, seed 1, evaluated
     on a fixed held-out cycle8-val sample and held-out pilot boundary rows.

Exit codes: 0 PASS (or PASS_STATS with --stats-only), 3 FILTER_REJECT, 1 error/VOID. Refuses an existing --out.
"""
import argparse
import hashlib
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402
import history_probe as hp  # noqa: E402
import train_phase  # noqa: E402

STOP_ID = 65535
FEATURE_NAMES = {87: "mc", 1236: "hand:cards/10", 1255: "hand:affordable_cards/10", 997: "extra:round/40"}


def resolve_feature_indices(names):
    if len(names) != 1282:
        raise SystemExit("stop_pilot_screen: names must be 1282 long, got %d" % len(names))
    for index, expected in FEATURE_NAMES.items():
        if names[index] != expected:
            raise SystemExit("stop_pilot_screen: names[%d]=%r != expected %r" % (index, names[index], expected))
    return {"mc": 87, "hand": 1236, "affordable": 1255, "round": 997}


def row_chosen_ids(packed):
    """Chosen candidate id per packed row without materialising padded candidate arrays."""
    cands = packed["cands"]
    chosen = np.asarray(packed["chosen"], dtype=np.int64)
    count = np.asarray(packed["count"], dtype=np.int64)
    if np.any(count <= 0) or np.any(chosen < 0) or np.any(chosen >= count):
        raise SystemExit("stop_pilot_screen: invalid chosen/count indices in packed rows")
    flat = np.asarray(cands.offsets, dtype=np.int64)[:len(chosen)] + chosen
    ids = np.asarray(cands.ids, dtype=np.int64)
    if flat.min() < 0 or flat.max() >= len(ids):
        raise SystemExit("stop_pilot_screen: candidate flat index out of range")
    return np.asarray(ids[flat], dtype=np.int64)


def select_boundary(keep, count, chosen_ids):
    """Boundary STOP rows: kept & card-offering (count>=2) & chosen candidate id == 65535."""
    keep = np.asarray(keep, dtype=bool)
    count = np.asarray(count, dtype=np.int64)
    chosen_ids = np.asarray(chosen_ids, dtype=np.int64)
    return keep & (count >= 2) & (chosen_ids == STOP_ID)


def boundary_counts(packed):
    keep = np.asarray(packed["keep"], dtype=bool)
    count = np.asarray(packed["count"], dtype=np.int64)
    chosen_ids = row_chosen_ids(packed)
    card_offer = count >= 2
    stop_chosen = chosen_ids == STOP_ID
    boundary_keep = keep & card_offer & stop_chosen
    boundary_all = card_offer & stop_chosen
    games = np.asarray(packed["game"], dtype=np.uint64)
    seat = np.asarray(packed["seat"], dtype=np.int64)
    kept_games = np.unique(games[keep])
    boundary_games = np.unique(games[boundary_keep])
    seats = sorted(int(s) for s in np.unique(seat[keep]))
    seat_counts = {str(s): int(np.sum(boundary_keep & (seat == s))) for s in seats}
    share = float(boundary_keep.sum()) / float(max(1, int(np.sum(keep & card_offer))))
    games_frac = float(len(np.intersect1d(kept_games, boundary_games))) / float(max(1, len(kept_games)))
    outcome = np.asarray(packed["outcome"], dtype=np.float64)
    margin = np.asarray(packed["margin"], dtype=np.float64)
    b_out = outcome[boundary_keep]
    b_mar = margin[boundary_keep]
    all_out = outcome[keep]
    all_mar = margin[keep]
    return {
        "keep": keep, "count": count, "chosen_ids": chosen_ids, "seat": seat, "games": games,
        "boundary_kept_mask": boundary_keep,
        "kept_rows": int(keep.sum()),
        "kept_count_ge2_rows": int(np.sum(keep & card_offer)),
        "boundary_kept": int(boundary_keep.sum()),
        "boundary_all_raw": int(boundary_all.sum()),
        "boundary_share_of_kept_count_ge2": share,
        "seats": seats,
        "seat_boundary_counts": seat_counts,
        "min_seat_boundary": int(min(seat_counts.values())) if seat_counts else 0,
        "distinct_seats": len(seats),
        "games_kept": int(len(kept_games)),
        "games_with_boundary": int(len(np.intersect1d(kept_games, boundary_games))),
        "games_boundary_fraction": games_frac,
        "boundary_outcome_mean": float(np.mean(b_out)) if len(b_out) else float("nan"),
        "boundary_outcome_finite": bool(np.isfinite(b_out).all()) if len(b_out) else False,
        "boundary_margin_mean": float(np.mean(b_mar)) if len(b_mar) else float("nan"),
        "boundary_margin_sd": float(np.std(b_mar)) if len(b_mar) else float("nan"),
        "boundary_close_share": float(np.mean(np.abs(b_mar) <= 5.0)) if len(b_mar) else float("nan"),
        "kept_outcome_mean": float(np.mean(all_out)) if len(all_out) else float("nan"),
        "kept_close_share": float(np.mean(np.abs(all_mar) <= 5.0)) if len(all_mar) else float("nan"),
    }


def _feature_column(obs_array, col):
    return np.asarray(obs_array[:, col], dtype=np.float32)


def state_novelty(pilot_packed, pilot_counts, cycle8_packed, cycle8_counts, names):
    indices = resolve_feature_indices(names)
    p_obs = pilot_packed["obs"].array
    c_obs = cycle8_packed["obs"].array
    p_idx = np.flatnonzero(pilot_counts["boundary_kept_mask"])
    c_act = np.asarray(cycle8_packed["keep"], dtype=bool) & \
        (np.asarray(cycle8_packed["count"], dtype=np.int64) >= 2) & \
        (cycle8_counts["chosen_ids"] != STOP_ID)
    c_idx = np.flatnonzero(c_act)
    if len(p_idx) == 0 or len(c_idx) == 0:
        raise SystemExit("stop_pilot_screen: missing boundary or cycle8 ACT rows for novelty")
    out = {}
    any_ok = False
    for key in ("mc", "hand", "affordable", "round"):
        col = indices[key]
        b = _feature_column(p_obs, col)[p_idx].astype(np.float64)
        c = _feature_column(c_obs, col)[c_idx].astype(np.float64)
        if not np.isfinite(b).all() or not np.isfinite(c).all():
            raise SystemExit("stop_pilot_screen: non-finite feature values for %s" % key)
        med_b, med_c = float(np.median(b)), float(np.median(c))
        p90_b, p90_c = float(np.percentile(b, 90)), float(np.percentile(c, 90))
        p95_c = float(np.percentile(c, 95))
        mean_b, mean_c = float(np.mean(b)), float(np.mean(c))
        frac_above_p95 = float(np.mean(b > p95_c))
        lo_c, hi_c = float(np.min(c)), float(np.max(c))
        outside_any = (b < lo_c) | (b > hi_c)
        frac_outside = float(np.mean(outside_any))
        median_ok = (med_c == 0.0 and med_b > 0.0) or (med_c > 0.0 and med_b >= 1.10 * med_c)
        criterion = bool(median_ok or frac_above_p95 >= 0.10)
        if key != "round":
            any_ok = any_ok or criterion
        out[key] = {
            "feature_index": col, "name": FEATURE_NAMES[col],
            "boundary_rows": int(len(b)), "cycle8_act_rows": int(len(c)),
            "boundary_median": med_b, "cycle8_median": med_c, "median_ratio": (med_b / med_c) if med_c else None,
            "boundary_p90": p90_b, "cycle8_p90": p90_c, "boundary_mean": mean_b, "cycle8_mean": mean_c,
            "cycle8_p95": p95_c, "fraction_above_cycle8_p95": frac_above_p95,
            "cycle8_min": lo_c, "cycle8_max": hi_c, "fraction_outside_cycle8_box": frac_outside,
            "median_criterion": bool(median_ok), "p95_criterion": bool(frac_above_p95 >= 0.10),
            "criterion": criterion,
        }
    return out, bool(any_ok)


def pack_meta(pack_dir):
    """Labels/metadata of all kept rows of every type (no observations loaded)."""
    manifest = ares_data.open_pack(pack_dir)
    types = sorted(manifest["types"])
    games, outcomes, margins, seats, type_idx, local_idx = [], [], [], [], [], []
    for ti, typ in enumerate(types):
        d = ares_data.open_packed_type(pack_dir, typ, manifest)
        keep = np.asarray(d["keep"], dtype=bool)
        idx = np.flatnonzero(keep)
        if len(idx) == 0:
            continue
        games.append(np.asarray(d["game"], dtype=np.uint64)[idx])
        outcomes.append(np.asarray(d["outcome"], dtype=np.float32)[idx])
        margins.append(np.asarray(d["margin"], dtype=np.float32)[idx])
        seats.append(np.asarray(d["seat"], dtype=np.int64)[idx])
        type_idx.append(np.full(len(idx), ti, dtype=np.int16))
        local_idx.append(idx.astype(np.int32))
    if not games:
        raise SystemExit("stop_pilot_screen: no kept rows in %s" % pack_dir)
    return {
        "dir": pack_dir, "manifest": manifest, "types": types,
        "games": np.concatenate(games), "outcomes": np.concatenate(outcomes),
        "margins": np.concatenate(margins), "seat": np.concatenate(seats),
        "type_idx": np.concatenate(type_idx), "local_idx": np.concatenate(local_idx),
    }


def load_selected_obs(meta, positions):
    positions = np.asarray(positions, dtype=np.int64)
    out = np.empty((len(positions), int(meta["manifest"]["obsSize"])), dtype=np.float32)
    type_idx = meta["type_idx"][positions]
    local_idx = meta["local_idx"][positions]
    for ti, typ in enumerate(meta["types"]):
        sel = np.flatnonzero(type_idx == ti)
        if len(sel) == 0:
            continue
        d = ares_data.open_packed_type(meta["dir"], typ, meta["manifest"])
        rows = np.asarray(d["obs"].take(local_idx[sel]), dtype=np.float32)
        if rows.shape[1] != out.shape[1] or not np.isfinite(rows).all():
            raise SystemExit("stop_pilot_screen: invalid observation rows for type %s" % typ)
        out[sel] = rows
    if not np.isfinite(out).all():
        raise SystemExit("stop_pilot_screen: non-finite selected observations")
    return out


def target_margin(margins):
    return np.clip(np.asarray(margins, dtype=np.float32) / 20.0, -3.0, 3.0).astype(np.float32)


def assert_disjoint(games_a, games_b, what):
    a = set(np.unique(np.asarray(games_a, dtype=np.uint64)).tolist())
    b = set(np.unique(np.asarray(games_b, dtype=np.uint64)).tolist())
    if a & b:
        raise SystemExit("stop_pilot_screen: game ids overlap (%s)" % what)


def sample_train_pools(train_pool, n_pilot_train, base_rows, seed):
    """Deterministic base sample + disjoint volume-matched extra rows from cycle8-train pool."""
    train_pool = np.asarray(train_pool, dtype=np.int64)
    n_pilot_train = int(n_pilot_train)
    if n_pilot_train <= 0:
        raise SystemExit("stop_pilot_screen: pilot train rows must be >0")
    base_n = min(int(base_rows), len(train_pool) - n_pilot_train)
    if base_n < 50:
        raise SystemExit("stop_pilot_screen: base row sample too small")
    rng = np.random.RandomState(seed)
    base_pos = np.sort(rng.choice(train_pool, size=base_n, replace=False))
    remaining = np.setdiff1d(train_pool, base_pos, assume_unique=True)
    if len(remaining) < n_pilot_train:
        raise SystemExit("stop_pilot_screen: not enough cycle8-train rows for volume-matched extra")
    extra_pos = np.sort(rng.choice(remaining, size=n_pilot_train, replace=False))
    if np.intersect1d(base_pos, extra_pos).size:
        raise SystemExit("stop_pilot_screen: base and volume-matched extra overlap")
    return base_pos, extra_pos


def pilot_split_mask(pilot_games):
    bucket = (np.asarray(pilot_games, dtype=np.uint64) * np.uint64(2654435761)) % np.uint64(1000)
    return bucket < np.uint64(200)


def _torch_device(device_arg):
    import torch
    if device_arg == "cpu":
        return torch.device("cpu")
    if device_arg == "cuda":
        if not torch.cuda.is_available():
            raise SystemExit("stop_pilot_screen: --device cuda requested but CUDA is unavailable")
        return torch.device("cuda")
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


def train_arm(obs, y, mean, std, epochs, seed, device_arg):
    import torch
    from torch import nn
    import train_value as tv
    device = _torch_device(device_arg)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False
    model = tv.ValueNet(obs.shape[1], [512, 256], mean, std, clip=1e6).to(device)
    opt = torch.optim.Adam(model.parameters(), lr=1e-3, weight_decay=1e-3)
    loss_fn = nn.MSELoss()
    rng = np.random.RandomState(seed)
    last = float("nan")
    for _ in range(epochs):
        perm = rng.permutation(len(obs))
        model.train()
        for start in range(0, len(perm), 4096):
            take = perm[start:start + 4096]
            if len(take) < 2:
                continue
            xb = torch.from_numpy(np.asarray(obs[take], dtype=np.float32)).to(device)
            yb = torch.from_numpy(np.asarray(y[take], dtype=np.float32)).to(device)
            opt.zero_grad()
            loss = loss_fn(model(xb), yb)
            if not torch.isfinite(loss):
                raise SystemExit("stop_pilot_screen: non-finite training loss in pre-screen")
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            opt.step()
            last = float(loss.detach())
    model.eval()
    return model, device, last


def predict_model(model, obs, device, batch=8192):
    import torch
    out = np.empty(len(obs), dtype=np.float32)
    with torch.no_grad():
        for start in range(0, len(obs), batch):
            xb = torch.from_numpy(np.asarray(obs[start:start + batch], dtype=np.float32)).to(device)
            out[start:start + batch] = model(xb).detach().cpu().numpy()
    if not np.isfinite(out).all():
        raise SystemExit("stop_pilot_screen: non-finite pre-screen predictions")
    return out


def run_pre_screen(pilot_pack, cycle8_pack, names, args, pilot_counts, cycle8_counts):
    import torch
    import train_value as tv
    started = time.time()
    pilot_meta = pack_meta(pilot_pack)
    cycle8_meta = pack_meta(cycle8_pack)
    assert_disjoint(pilot_meta["games"], cycle8_meta["games"], "pilot vs cycle8")
    c8_games = cycle8_meta["games"]
    c8_val = train_phase.is_validation_game(c8_games, 0.1)
    if c8_val.dtype != bool:
        c8_val = np.asarray(c8_val, dtype=bool)
    train_pool = np.flatnonzero(~c8_val)
    val_pool = np.flatnonzero(c8_val)
    pilot_eval_row = pilot_split_mask(pilot_meta["games"])
    pilot_train_rows = np.flatnonzero(~pilot_eval_row)
    n_pilot_train = int(len(pilot_train_rows))
    if n_pilot_train <= 0 or len(train_pool) < n_pilot_train + 50 or len(val_pool) < 50:
        raise SystemExit("stop_pilot_screen: too few rows for pre-screen")
    base_pos, extra_c8_pos = sample_train_pools(train_pool, n_pilot_train, args.base_rows, args.seed)
    base_n = int(len(base_pos))
    if np.any(c8_val[base_pos]) or np.any(c8_val[extra_c8_pos]):
        raise SystemExit("stop_pilot_screen: validation row leaked into training arms")
    eval_n = min(100000, len(val_pool))
    eval_pos = np.sort(np.random.RandomState(args.seed + 1).choice(val_pool, size=eval_n, replace=False))
    if np.any(~c8_val[eval_pos]):
        raise SystemExit("stop_pilot_screen: eval sample contains a training game")
    assert_disjoint(c8_games[base_pos], c8_games[eval_pos], "base vs eval")
    assert_disjoint(c8_games[extra_c8_pos], c8_games[eval_pos], "extra vs eval")

    # Held-out pilot-eval boundary rows (kept BUILD_CARD count>=2 chosen STOP, pilot eval split).
    p_games = np.asarray(pilot_counts["games"], dtype=np.uint64)
    p_eval_mask = pilot_split_mask(p_games)
    p_boundary_eval = pilot_counts["boundary_kept_mask"] & p_eval_mask
    boundary_eval_idx = np.flatnonzero(p_boundary_eval)
    if len(boundary_eval_idx) < 50:
        return {"error": "held-out pilot boundary rows %d < 50" % len(boundary_eval_idx),
                "boundary_eval_rows": int(len(boundary_eval_idx))}, False
    p_packed = ares_data.open_packed_type(pilot_pack, "BUILD_CARD")
    boundary_obs = np.asarray(p_packed["obs"].take(boundary_eval_idx), dtype=np.float32)
    boundary_y = target_margin(np.asarray(p_packed["margin"], dtype=np.float32)[boundary_eval_idx])

    print("[STOP-PILOT] loading pre-screen obs: base %d, extra_c8 %d, pilot_train %d, eval_c8 %d, boundary_eval %d"
          % (len(base_pos), len(extra_c8_pos), n_pilot_train, len(eval_pos), len(boundary_eval_idx)), flush=True)
    base_obs = load_selected_obs(cycle8_meta, base_pos)
    base_y = target_margin(cycle8_meta["margins"][base_pos])
    extra_obs = load_selected_obs(cycle8_meta, extra_c8_pos)
    extra_y = target_margin(cycle8_meta["margins"][extra_c8_pos])
    pilot_obs = load_selected_obs(pilot_meta, pilot_train_rows)
    pilot_y = target_margin(pilot_meta["margins"][pilot_train_rows])
    eval_obs = load_selected_obs(cycle8_meta, eval_pos)
    eval_y = target_margin(cycle8_meta["margins"][eval_pos])
    eval_games = c8_games[eval_pos]
    if len(pilot_obs) != len(extra_obs):
        raise SystemExit("stop_pilot_screen: volume-matched extra rows differ from pilot train rows")
    scale_n = min(200000, len(base_obs))
    scale_idx = np.random.RandomState(args.seed).choice(len(base_obs), size=scale_n, replace=False)
    mean, std = tv.scale_by_max(base_obs, scale_idx, percentile=99.9)
    if not np.isfinite(mean).all() or not np.isfinite(std).all() or np.any(std <= 0):
        raise SystemExit("stop_pilot_screen: invalid max99 scaling")
    print("[STOP-PILOT] scaling max99 on %d base-train rows; mean/std finite" % scale_n, flush=True)

    def arm_run(label, x, y):
        model, device, last = train_arm(x, y, mean, std, args.epochs, seed=1, device_arg=args.device)
        pred = predict_model(model, eval_obs, device)
        del model
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        print("[STOP-PILOT] arm %-7s rows %d last_loss %.5f eval_pred_std %.4f" %
              (label, len(x), last, float(np.std(pred))), flush=True)
        return pred, last, device

    pred0, loss0, _ = arm_run("M0", base_obs, base_y)
    pred_vol, loss_vol, _ = arm_run("M0_vol", np.concatenate([base_obs, extra_obs]),
                                     np.concatenate([base_y, extra_y]))
    model_pilot, device_p, loss_pilot = train_arm(np.concatenate([base_obs, pilot_obs]),
                                                  np.concatenate([base_y, pilot_y]),
                                                  mean, std, args.epochs, seed=1, device_arg=args.device)
    pred_pilot = predict_model(model_pilot, eval_obs, device_p)
    pred_boundary = predict_model(model_pilot, boundary_obs, device_p)
    del model_pilot
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    boundary_pred_std = float(np.std(pred_boundary))
    boundary_finite = bool(np.isfinite(pred_boundary).all() and np.isfinite(pred_pilot).all())
    mae_c8 = float(np.mean(np.abs(eval_y - pred_pilot)))
    mae_boundary = float(np.mean(np.abs(boundary_y - pred_boundary)))
    mae_ratio = mae_boundary / mae_c8 if mae_c8 > 0 else float("inf")
    arm_metrics = {}
    for label, pred in (("M0", pred0), ("M0_vol", pred_vol), ("M_pilot", pred_pilot)):
        r2 = hp.r2_score_weighted(eval_y, pred)
        auc = hp.auc_weighted(pred, hp.auc_labels(eval_y))
        if not (np.isfinite(r2) and np.isfinite(auc)):
            raise SystemExit("stop_pilot_screen: non-finite pre-screen metric for %s" % label)
        arm_metrics[label] = {"r2": float(r2), "auc": float(auc),
                              "pred_std": float(np.std(pred)),
                              "mae": float(np.mean(np.abs(eval_y - pred)))}
    comp_vol = hp.cluster_bootstrap(eval_games, eval_y, pred_pilot, pred_vol, int(args.bootstrap), args.seed)
    comp_m0 = hp.cluster_bootstrap(eval_games, eval_y, pred_pilot, pred0, int(args.bootstrap), args.seed)
    result = {
        "rows": {"base": int(base_n), "extra_c8": int(n_pilot_train), "pilot_train": int(len(pilot_obs)),
                 "eval_c8": int(eval_n), "boundary_eval": int(len(boundary_eval_idx)),
                 "scale_rows": int(scale_n)},
        "arm_metrics": arm_metrics,
        "last_loss": {"M0": loss0, "M0_vol": loss_vol, "M_pilot": loss_pilot},
        "comparisons": {"M_pilot_minus_M0_vol": comp_vol, "M_pilot_minus_M0": comp_m0},
        "boundary_slice": {"rows": int(len(boundary_eval_idx)), "finite": boundary_finite,
                           "pred_std": boundary_pred_std, "mae": float(mae_boundary),
                           "cycle8_val_mae_of_M_pilot": mae_c8, "mae_ratio": float(mae_ratio)},
        "scale_sha256": hashlib.sha256(np.asarray(std, dtype="<f4").tobytes()).hexdigest(),
        "seconds": round(time.time() - started, 1),
    }
    checks = {
        "pre_rows_boundary_ge_50": bool(len(boundary_eval_idx) >= 50),
        "pre_boundary_finite": boundary_finite,
        "pre_boundary_std_gt_1e-4": bool(boundary_pred_std > 1e-4),
        "pre_mae_ratio_le_2": bool(np.isfinite(mae_ratio) and mae_ratio <= 2.0),
        "pre_vs_vol_r2_ge_minus_0.002": bool(comp_vol["r2_gain"] >= -0.002),
        "pre_vs_vol_auc_ge_minus_0.001": bool(comp_vol["auc_gain"] >= -0.001),
        "pre_vs_vol_r2_ci_low_ge_minus_0.003": bool(comp_vol["r2_ci_low"] >= -0.003),
        "pre_vs_vol_auc_ci_low_ge_minus_0.002": bool(comp_vol["auc_ci_low"] >= -0.002),
    }
    return result, checks


def stats_checks(stats, cycle8_stats, novelty, novelty_ok, thresholds):
    seat_counts = list(stats["seat_boundary_counts"].values())
    checks = {
        "boundary_total_ge_min": bool(stats["boundary_kept"] >= thresholds["min_boundary_total"]),
        "each_seat_ge_min": bool(len(seat_counts) >= 2 and all(v >= thresholds["min_boundary_seat"]
                                                               for v in seat_counts)),
        "share_in_0.10_0.20": bool(0.10 <= stats["boundary_share_of_kept_count_ge2"] <= 0.20),
        "games_with_boundary_ge_0.30": bool(stats["games_boundary_fraction"] >= 0.30),
        "state_novelty": bool(novelty_ok),
        "boundary_outcome_finite": bool(stats["boundary_outcome_finite"]),
        "boundary_outcome_mean_in_0.25_0.75": bool(0.25 <= stats["boundary_outcome_mean"] <= 0.75),
        "boundary_close_ge_half_cycle8": bool(np.isfinite(cycle8_stats["kept_close_share"]) and
                                              stats["boundary_close_share"] >= 0.5 * cycle8_stats["kept_close_share"]),
    }
    return checks


def verdict_from_checks(checks, stats_only):
    if checks.get("_implementation_error"):
        return "VOID", 1
    stats_ok = all(v for k, v in checks.items() if not k.startswith("pre_"))
    if not stats_ok:
        return "FILTER_REJECT", 3
    if stats_only:
        return "PASS_STATS", 0
    pre_keys = [k for k in checks if k.startswith("pre_")]
    if not pre_keys:
        return "FILTER_REJECT", 3
    return ("PASS", 0) if all(checks[k] for k in pre_keys) else ("FILTER_REJECT", 3)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pilot-pack", required=True)
    parser.add_argument("--cycle8-pack", default="C:/ares/pack/cycle8")
    parser.add_argument("--names", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--bootstrap", type=int, default=4000)
    parser.add_argument("--seed", type=int, default=37101)
    parser.add_argument("--base-rows", type=int, default=300000)
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--device", default="auto")
    parser.add_argument("--stats-only", action="store_true",
                        help="full-corpus liveness/novelty/label stats only (no offline pre-screen)")
    parser.add_argument("--min-boundary-total", type=int, default=500)
    parser.add_argument("--min-boundary-seat", type=int, default=150)
    args = parser.parse_args()

    if os.path.exists(args.out):
        raise SystemExit("stop_pilot_screen: output exists (refusing overwrite): %s" % args.out)
    if not os.path.exists(args.names):
        raise SystemExit("stop_pilot_screen: names file not found: %s" % args.names)
    with open(args.names, encoding="utf-8") as handle:
        names = json.load(handle)
    resolve_feature_indices(names)
    pilot_manifest = ares_data.open_pack(args.pilot_pack)
    cycle8_manifest = ares_data.open_pack(args.cycle8_pack)
    if int(pilot_manifest["obsSize"]) != 1282 or int(cycle8_manifest["obsSize"]) != 1282:
        raise SystemExit("stop_pilot_screen: packs must have obsSize 1282")
    if pilot_manifest.get("observationHash") != cycle8_manifest.get("observationHash"):
        raise SystemExit("stop_pilot_screen: observationHash mismatch between pilot and cycle8")
    pilot_packed = ares_data.open_packed_type(args.pilot_pack, "BUILD_CARD", pilot_manifest)
    cycle8_packed = ares_data.open_packed_type(args.cycle8_pack, "BUILD_CARD", cycle8_manifest)
    pilot_counts = boundary_counts(pilot_packed)
    cycle8_counts = boundary_counts(cycle8_packed)
    if set(np.unique(pilot_counts["games"]).tolist()) & set(np.unique(cycle8_counts["games"]).tolist()):
        raise SystemExit("stop_pilot_screen: pilot and cycle8 game ids overlap")
    novelty, novelty_ok = state_novelty(pilot_packed, pilot_counts, cycle8_packed, cycle8_counts, names)
    thresholds = {"min_boundary_total": args.min_boundary_total, "min_boundary_seat": args.min_boundary_seat}
    checks = stats_checks(pilot_counts, cycle8_counts, novelty, novelty_ok, thresholds)
    pre = None
    if not args.stats_only:
        pre, pre_checks = run_pre_screen(args.pilot_pack, args.cycle8_pack, names, args, pilot_counts,
                                         cycle8_counts)
        checks.update(pre_checks)
        if "error" in pre:
            checks["_implementation_error"] = True
    verdict, code = verdict_from_checks(checks, args.stats_only)
    report = {
        "verdict": verdict, "checks": checks, "stats_only": bool(args.stats_only),
        "pilot_pack": args.pilot_pack, "cycle8_pack": args.cycle8_pack, "seed": args.seed,
        "thresholds": thresholds,
        "pilot": {k: v for k, v in pilot_counts.items() if k not in ("keep", "count", "chosen_ids", "seat",
                                                                     "games", "boundary_kept_mask")},
        "cycle8": {k: v for k, v in cycle8_counts.items() if k not in ("keep", "count", "chosen_ids", "seat",
                                                                       "games", "boundary_kept_mask")},
        "state_novelty": novelty, "pre_screen": pre,
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=1)
    print("[STOP-PILOT] verdict %s checks %s" % (verdict, json.dumps(checks)), flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
