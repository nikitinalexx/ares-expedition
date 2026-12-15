"""Offline pilot for the compact 40-column history-delta block (COPLAN round 8, Review 39).

The question: does adding the previous-round delta of 20 public fields per seat (40 columns; `history:delta_*`)
to the snapshot observation add held-out information about the final margin, over the snapshot alone and over a
capacity-matched / delta-permuted control?

This is a ZERO-GENERATION, zero-engine-change test on an existing packed corpus (`cycle8` by default):
  * the 40 fields are the EXACT public columns the engine history block would expose (own + opponent seats):
    forests, mc_income (includes TR in the observation's own unit), the six incomes, mc/plants/heat, the four
    card/context counts, tags space/earth/science/building (/5), winning points, activated blue cards;
  * H_round: the latest recorded row of the same (game, seat) in the EXACT previous round (round == r-1);
  * H_step: the immediately preceding recorded row of the same (game, seat) in the same round;
  * arms: M0 snapshot (1014 kept cols), M0_cap snapshot + 40 zeros (parameter-matched), M_real snapshot + 40 real
    deltas, Mperm snapshot + 40 deltas permuted across rows (distribution-preserving control);
  * same rows, split by GAME (80/20), same seed, target = clip(margin/20, -3, 3), max99 scaling fitted on train
    only, hidden 512x256, Adam lr 1e-3 wd 1e-3 batch 4096 epochs 4;
  * readout: held-out R2 (margin) and AUC (sign of margin, draws 0.5), game-clustered bootstrap 95% CI on the
    paired difference vs M0, two disjoint halves of held-out games, per-type breakdown.

GO (pre-registered in COPLAN round 8 + Review 39): one of the exact 40-col delta arms (round or step) has
R2 gain >= +0.005 AND AUC gain >= +0.002, clustered CI low > 0 for both, positive gain in BOTH game halves for
both metrics, AND the controls (M0_cap and Mperm) gain <= +0.002 on both metrics. A NO-GO falsifies the compact
delta block on this data, not every recurrent encoder. Failures (wrong width/names, missing labels, too few
paired rows, <25% coverage, overlapping game split, NaNs) exit non-zero.

    py -3 ml/history_probe.py --pack C:/ares/pack/cycle8 --out C:/ares/tmp/coplan8/history_probe.json
"""
import argparse
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402

# (label, my column name in the 2026-12a observation, opponent column name)
HIST_FIELDS = [
    ("forests", "forests", "op_forests"),
    ("mc_income", "mc_income", "op_mc_income"),
    ("steel_income", "steel_income", "op_steel_income"),
    ("titanium_income", "titanium_income", "op_titanium_income"),
    ("plants_income", "plants_income", "op_plants_income"),
    ("heat_income", "heat_income", "op_heat_income"),
    ("card_income", "card_income", "op_card_income"),
    ("mc", "mc", "op_mc"),
    ("plants", "plants", "op_plants"),
    ("heat", "heat", "op_heat"),
    ("played_cards_count", "played_cards_count", "op_played_cards_count"),
    ("blue_cards_count", "blue_cards_count", "op_blue_cards_count"),
    ("green_cards_count", "green_cards_count", "op_green_cards_count"),
    ("hand_cards_count", "hand_cards_count", "op_hand_cards_count"),
    ("tags_space", "tags:my_space/5", "tags:op_space/5"),
    ("tags_earth", "tags:my_earth/5", "tags:op_earth/5"),
    ("tags_science", "tags:my_science/5", "tags:op_science/5"),
    ("tags_building", "tags:my_building/5", "tags:op_building/5"),
    ("winning_points", "score:my_winning_points", "score:opponent_winning_points"),
    ("activated_blue_cards", "ctx:my_activated_blue_cards", "ctx:opponent_activated_blue_cards"),
]
HIST_NAMES = (["history:delta_me_" + f[0] for f in HIST_FIELDS]
              + ["history:delta_opp_" + f[0] for f in HIST_FIELDS])
HAND_PREFIX = "cards:in_my_hand_"


def resolve_columns(names):
    index = {name: i for i, name in enumerate(names)}
    missing = [n for _, my, op in HIST_FIELDS for n in (my, op) if n not in index]
    if missing:
        raise SystemExit("history probe: observation names are missing history fields: %s" % missing[:8])
    my_cols = [index[my] for _, my, _ in HIST_FIELDS]
    op_cols = [index[op] for _, _, op in HIST_FIELDS]
    hist_cols = np.asarray(my_cols + op_cols, dtype=np.int64)
    if len(hist_cols) != 40 or len(set(hist_cols.tolist())) != 40:
        raise SystemExit("history probe: the 40 history columns are not 40 distinct observation columns")
    keep_cols = np.asarray([i for i, name in enumerate(names) if not name.startswith(HAND_PREFIX)], dtype=np.int64)
    if len(keep_cols) != len(names) - 268:
        raise SystemExit("history probe: expected 268 dropped hand columns, got %d (kept %d of %d)"
                         % (len(names) - len(keep_cols), len(keep_cols), len(names)))
    return keep_cols, hist_cols


def load_sample(pack, names, games, max_rows, seed, verbose=True):
    """Load the sampled games' kept rows: snapshot kept columns (f16), 40 hist raw columns (f16), labels, keys."""
    manifest = ares_data.open_pack(pack)
    width = int(manifest["obsSize"])
    if width != len(names):
        raise SystemExit("history probe: pack obsSize %d != names length %d" % (width, len(names)))
    keep_cols, hist_cols = resolve_columns(names)
    types = sorted(manifest["types"].keys())
    if not types:
        raise SystemExit("history probe: pack has no decision types")

    # labels first: sample from the union of game ids
    labels = {}
    all_games = []
    for t in types:
        d = ares_data.open_packed_type(pack, t, manifest)
        for key in ("game", "seat", "round", "step", "keep", "margin"):
            if key not in d:
                raise SystemExit("history probe: %s in pack %s has no %r labels" % (t, pack, key))
        labels[t] = d
        all_games.append(np.unique(d["game"]))
    all_games = np.unique(np.concatenate(all_games))
    rng = np.random.RandomState(seed)
    if len(all_games) < 50:
        raise SystemExit("history probe: pack has only %d games" % len(all_games))
    chosen = np.sort(rng.choice(all_games, size=min(games, len(all_games)), replace=False))
    chosen_set = set(int(g) & 0xFFFFFFFFFFFFFFFF for g in chosen)

    snaps, hists, margins, g_arr, s_arr, r_arr, st_arr, t_arr, w_arr = [], [], [], [], [], [], [], [], []
    total_kept = 0
    for ti, t in enumerate(types):
        d = labels[t]
        keep = np.asarray(d["keep"], dtype=bool)
        g = np.asarray(d["game"], dtype=np.uint64)
        mask = keep & np.isin(g, chosen)
        idx = np.flatnonzero(mask)
        total_kept += int(keep.sum())
        if len(idx) == 0:
            continue
        rows = d["obs"].take(idx)  # float32 (n, width)
        if not np.isfinite(rows).all():
            raise SystemExit("history probe: non-finite observation in %s" % t)
        snap = rows[:, keep_cols].astype(np.float16)
        hist = rows[:, hist_cols].astype(np.float16)
        if not np.isfinite(snap).all() or not np.isfinite(hist).all():
            raise SystemExit("history probe: non-finite kept/history columns in %s" % t)
        snaps.append(snap)
        hists.append(hist)
        margins.append(np.asarray(d["margin"])[idx].astype(np.float32))
        g_arr.append(g[idx])
        s_arr.append(np.asarray(d["seat"])[idx].astype(np.int16))
        r_arr.append(np.asarray(d["round"])[idx].astype(np.int16))
        st_arr.append(np.asarray(d["step"])[idx].astype(np.int32))
        t_arr.append(np.full(len(idx), ti, dtype=np.int16))
        w_arr.append(np.arange(len(idx), dtype=np.int32))
    if not snaps:
        raise SystemExit("history probe: no kept rows in the sampled games")
    data = {
        "snap": np.concatenate(snaps, axis=0),
        "hist": np.concatenate(hists, axis=0),
        "margin": np.concatenate(margins, axis=0),
        "game": np.concatenate(g_arr, axis=0),
        "seat": np.concatenate(s_arr, axis=0),
        "round": np.concatenate(r_arr, axis=0),
        "step": np.concatenate(st_arr, axis=0),
        "type": np.concatenate(t_arr, axis=0),
        "within": np.concatenate(w_arr, axis=0),
        "types": types,
        "chosen_games": len(chosen),
        "total_kept_rows_pack": total_kept,
        "sampled_games": chosen,
    }
    if verbose:
        print("[PROBE] sampled %d games, %d kept rows (snapshot %d cols + hist raw 40)"
              % (len(chosen), len(data["margin"]), data["snap"].shape[1]))
    return data


def pair_rows(data, kind, verbose=True):
    """Return (row_index, prev_index) pairs for `round` (exact previous round) or `step` (previous same-round row)."""
    n = len(data["margin"])
    order = np.lexsort((data["within"], data["type"], data["step"], data["seat"], data["game"]))
    g = data["game"][order]
    s = data["seat"][order]
    r = data["round"][order]
    out_idx = []
    prev_idx = []
    nonmono = 0
    if kind == "step":
        for pos in range(1, n):
            if g[pos] == g[pos - 1] and s[pos] == s[pos - 1] and r[pos] == r[pos - 1]:
                out_idx.append(int(order[pos]))
                prev_idx.append(int(order[pos - 1]))
    elif kind == "round":
        # scan each (game, seat) group; last index of each round
        start = 0
        while start < n:
            end = start + 1
            while end < n and g[end] == g[start] and s[end] == s[start]:
                end += 1
            last_by_round = {}
            max_round = -1
            for pos in range(start, end):
                rr = int(r[pos])
                if rr < max_round:
                    nonmono += 1
                max_round = max(max_round, rr)
                prev_pos = last_by_round.get(rr - 1)
                if prev_pos is not None:
                    out_idx.append(int(order[pos]))
                    prev_idx.append(prev_pos)
                last_by_round[rr] = int(order[pos])
            start = end
    else:
        raise SystemExit("history probe: unknown pair kind %r" % kind)
    out_idx = np.asarray(out_idx, dtype=np.int64)
    prev_idx = np.asarray(prev_idx, dtype=np.int64)
    if verbose:
        print("[PROBE] %-5s pairs: %d rows (of %d sampled kept rows, %.1f%%), non-monotone round rows %d"
              % (kind, len(out_idx), n, 100.0 * len(out_idx) / max(1, n), nonmono))
    return out_idx, prev_idx


def make_dataset(data, out_idx, prev_idx, kind, max_rows, seed):
    delta = (data["hist"][out_idx].astype(np.float32) - data["hist"][prev_idx].astype(np.float32))
    if not np.isfinite(delta).all():
        raise SystemExit("history probe: non-finite delta")
    y = np.clip(data["margin"][out_idx] / 20.0, -3.0, 3.0).astype(np.float32)
    games = data["game"][out_idx]
    rows_type = data["type"][out_idx]
    n = len(y)
    rng = np.random.RandomState(seed + (101 if kind == "round" else 202))
    if n > max_rows:
        pick = np.sort(rng.choice(n, size=max_rows, replace=False))
        out_idx = out_idx[pick]
        delta = delta[pick]
        y = y[pick]
        games = games[pick]
        rows_type = rows_type[pick]
        n = len(y)
    return {
        "snap": data["snap"][out_idx],
        "delta": delta.astype(np.float16),
        "y": y,
        "game": games,
        "type": rows_type,
    }


def split_by_game(ds, seed):
    games = np.unique(ds["game"])
    rng = np.random.RandomState(seed + 7)
    shuffled = games.copy()
    rng.shuffle(shuffled)
    n_val = max(1, int(round(0.2 * len(shuffled))))
    val_games = set(int(g) & 0xFFFFFFFFFFFFFFFF for g in shuffled[:n_val])
    is_val = np.asarray([(int(g) & 0xFFFFFFFFFFFFFFFF) in val_games for g in ds["game"]], dtype=bool)
    train_idx = np.flatnonzero(~is_val)
    val_idx = np.flatnonzero(is_val)
    if len(val_idx) < 10 or len(train_idx) < 10:
        raise SystemExit("history probe: too few rows in split (%d train, %d val)" % (len(train_idx), len(val_idx)))
    overlap = set(int(g) & 0xFFFFFFFFFFFFFFFF for g in ds["game"][train_idx]) & val_games
    if overlap:
        raise SystemExit("history probe: game split overlaps (%d games)" % len(overlap))
    return train_idx, val_idx


def fit_scale(x, idx, seed):
    """max99 scaling: mean 0, std = 99.9th percentile of |x| on training rows (never 0)."""
    values = np.abs(x[idx].astype(np.float32))
    std = np.percentile(values, 99.9, axis=0).astype(np.float32)
    std = np.where(std < 1e-6, 1.0, std).astype(np.float32)
    return np.zeros(x.shape[1], dtype=np.float32), std


def train_arm(x_snap, x_extra, y, train_idx, val_idx, seed, epochs, hidden, batch):
    import torch
    import torch.nn as nn
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    np.random.seed(seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    x_all = x_snap if x_extra is None else np.concatenate([x_snap, x_extra], axis=1)
    width = x_all.shape[1]
    mean = np.zeros(width, dtype=np.float32)
    std = np.zeros(width, dtype=np.float32)
    if x_extra is None:
        _, std = fit_scale(x_snap, train_idx, seed)
    else:
        _, std_s = fit_scale(x_snap, train_idx, seed)
        std[:x_snap.shape[1]] = std_s
        std[x_snap.shape[1]:] = 1.0
        # the extra columns: scale by the train percentile of the real delta columns if they vary
        extra_train = x_extra[train_idx]
        if np.any(extra_train):
            _, std_e = fit_scale(x_extra, train_idx, seed)
            std[x_snap.shape[1]:] = std_e

    class Net(nn.Module):
        def __init__(self):
            super().__init__()
            self.register_buffer("mean", torch.as_tensor(mean))
            self.register_buffer("std", torch.as_tensor(std))
            self.w1 = nn.Linear(width, hidden[0])
            self.w2 = nn.Linear(hidden[0], hidden[1])
            self.w3 = nn.Linear(hidden[1], 1)

        def forward(self, x):
            z = (x - self.mean) / self.std
            return self.w3(torch.relu(self.w2(torch.relu(self.w1(z))))).squeeze(-1)

    model = Net().to(device)
    opt = torch.optim.Adam(model.parameters(), lr=1e-3, weight_decay=1e-3)
    loss_fn = nn.MSELoss()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    xt = torch.from_numpy(np.asarray(x_all, dtype=np.float32))
    yt = torch.from_numpy(np.asarray(y, dtype=np.float32))
    tr = torch.from_numpy(np.asarray(train_idx, dtype=np.int64))
    gen = torch.Generator().manual_seed(seed)
    n_train = len(train_idx)
    steps = max(1, math.ceil(n_train / batch))
    for epoch in range(epochs):
        perm = tr[torch.randperm(n_train, generator=gen)]
        model.train()
        for s in range(steps):
            take = perm[s * batch:(s + 1) * batch]
            xb = xt[take].to(device)
            yb = yt[take].to(device)
            opt.zero_grad()
            loss = loss_fn(model(xb), yb)
            loss.backward()
            opt.step()
    model.eval()
    preds = np.empty(len(val_idx), dtype=np.float32)
    with torch.no_grad():
        vb = torch.from_numpy(np.asarray(val_idx, dtype=np.int64))
        for s in range(0, len(val_idx), 8192):
            take = vb[s:s + 8192]
            preds[s:s + 8192] = model(xt[take].to(device)).cpu().numpy()
    del model, xt, yt
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    return preds


def r2_score_weighted(y, pred, w=None):
    if w is None:
        w = np.ones(len(y), dtype=np.float64)
    w = np.asarray(w, dtype=np.float64)
    total = w.sum()
    mean = float(np.sum(w * y) / total)
    sse = float(np.sum(w * (y - pred) ** 2))
    sst = float(np.sum(w * (y - mean) ** 2))
    return 1.0 - sse / sst if sst > 0 else float("nan")


def auc_labels(y):
    labels = np.where(y > 0, 1.0, np.where(y < 0, 0.0, 0.5)).astype(np.float64)
    return labels


def auc_weighted(pred, labels, w=None):
    if w is None:
        w = np.ones(len(pred), dtype=np.float64)
    order = np.argsort(pred)
    pos = labels > 0.5
    w_pos = w[pos]
    w_neg = w[~pos]
    total_pos = float(w_pos.sum())
    total_neg = float(w_neg.sum())
    if total_pos <= 0 or total_neg <= 0:
        return float("nan")
    # cumulative negative weight in sorted score order
    w_sorted = w[order]
    is_neg_sorted = (~pos)[order]
    cum_neg = np.cumsum(is_neg_sorted * w_sorted)
    # for each positive row subtract its own weight if it were negative (it is positive, so no self)
    ranks = np.empty(len(pred), dtype=np.float64)
    ranks[order] = cum_neg
    numerator = float(np.sum(w[pos] * ranks[pos]))
    return numerator / (total_pos * total_neg)


def cluster_bootstrap(val_games, y, pred_arm, pred_base, n_boot, seed):
    """Paired game-clustered bootstrap for R2 and AUC differences."""
    rng = np.random.RandomState(seed)
    unique = np.unique(val_games)
    game_to_pos = {int(g) & 0xFFFFFFFFFFFFFFFF: i for i, g in enumerate(unique)}
    row_game = np.asarray([game_to_pos[int(g) & 0xFFFFFFFFFFFFFFFF] for g in val_games], dtype=np.int64)
    labels = auc_labels(y)
    base_r2 = r2_score_weighted(y, pred_base)
    arm_r2 = r2_score_weighted(y, pred_arm)
    base_auc = auc_weighted(pred_base, labels)
    arm_auc = auc_weighted(pred_arm, labels)
    dr2, dauc = [], []
    for _ in range(n_boot):
        counts = np.bincount(rng.choice(len(unique), size=len(unique), replace=True), minlength=len(unique))
        w = counts[row_game].astype(np.float64)
        if w.sum() <= 0:
            continue
        dr2.append(r2_score_weighted(y, pred_arm, w) - r2_score_weighted(y, pred_base, w))
        dauc.append(auc_weighted(pred_arm, labels, w) - auc_weighted(pred_base, labels, w))
    dr2 = np.asarray(dr2)
    dauc = np.asarray(dauc)
    return {
        "r2_gain": float(arm_r2 - base_r2),
        "r2_ci_low": float(np.percentile(dr2, 2.5)),
        "r2_ci_high": float(np.percentile(dr2, 97.5)),
        "auc_gain": float(arm_auc - base_auc),
        "auc_ci_low": float(np.percentile(dauc, 2.5)),
        "auc_ci_high": float(np.percentile(dauc, 97.5)),
    }


def half_gains(val_games, y, pred_arm, pred_base, seed):
    unique = np.sort(np.unique(val_games))
    rng = np.random.RandomState(seed + 31)
    perm = rng.permutation(len(unique))
    half_a = set(int(unique[i]) & 0xFFFFFFFFFFFFFFFF for i in perm[:len(unique) // 2])
    mask_a = np.asarray([(int(g) & 0xFFFFFFFFFFFFFFFF) in half_a for g in val_games], dtype=bool)
    mask_b = ~mask_a
    out = {}
    for name, mask in (("a", mask_a), ("b", mask_b)):
        if mask.sum() < 10:
            out[name] = {"r2_gain": float("nan"), "auc_gain": float("nan")}
            continue
        out[name] = {
            "r2_gain": float(r2_score_weighted(y[mask], pred_arm[mask]) - r2_score_weighted(y[mask], pred_base[mask])),
            "auc_gain": float(auc_weighted(pred_arm[mask], auc_labels(y[mask]))
                              - auc_weighted(pred_base[mask], auc_labels(y[mask]))),
        }
    return out


def run_dataset(data, kind, args, names):
    t0 = time.time()
    out_idx, prev_idx = pair_rows(data, kind)
    if len(out_idx) < 10_000:
        raise SystemExit("history probe: %s pairing gave only %d rows (< 10 000) - pilot VOID (implementation)"
                         % (kind, len(out_idx)))
    coverage = 100.0 * len(out_idx) / max(1, len(data["margin"]))
    if coverage < 25.0:
        raise SystemExit("history probe: %s coverage %.1f%% < 25%% - pilot VOID (implementation)" % (kind, coverage))
    ds = make_dataset(data, out_idx, prev_idx, kind, args.max_rows, args.seed)
    train_idx, val_idx = split_by_game(ds, args.seed + (11 if kind == "round" else 22))
    print("[PROBE] %s dataset: rows %d (train %d / val %d), coverage %.1f%%, delta nonzero %.3f"
          % (kind, len(ds["y"]), len(train_idx), len(val_idx), coverage, float(np.mean(np.abs(ds["delta"]) > 0))))
    snap = ds["snap"]
    delta = ds["delta"].astype(np.float32)
    y = ds["y"]
    zeros = np.zeros_like(delta)
    rng_perm = np.random.RandomState(args.seed + (303 if kind == "round" else 404))
    permuted_delta = delta[rng_perm.permutation(len(delta))]

    preds = {}
    arms = [("M0", None), ("M0_cap", zeros), ("M_real", delta), ("Mperm", permuted_delta)]
    for arm_name, extra in arms:
        seed = args.seed + 1000 + (0 if kind == "round" else 5000) + len(arm_name) * 17
        t1 = time.time()
        preds[arm_name] = train_arm(snap, extra, y, train_idx, val_idx, seed=seed, epochs=args.epochs,
                                    hidden=(512, 256), batch=4096)
        # quick readout for the log
        r2 = r2_score_weighted(y[val_idx], preds[arm_name])
        auc = auc_weighted(preds[arm_name], auc_labels(y[val_idx]))
        print("[PROBE] %s %-6s val R2 %.5f AUC %.5f (%.1fs)"
              % (kind, arm_name, r2, auc, time.time() - t1), flush=True)

    val_games = ds["game"][val_idx]
    base = preds["M0"]
    results = {
        "kind": kind,
        "paired_rows": int(len(out_idx)),
        "coverage_pct": coverage,
        "rows_used": int(len(y)),
        "train_rows": int(len(train_idx)),
        "val_rows": int(len(val_idx)),
        "val_games": int(len(np.unique(val_games))),
        "arms": {},
        "seconds": round(time.time() - t0, 1),
    }
    for arm_name in ("M0", "M0_cap", "M_real", "Mperm"):
        p = preds[arm_name]
        metrics = {
            "val_r2": r2_score_weighted(y[val_idx], p),
            "val_auc": auc_weighted(p, auc_labels(y[val_idx])),
        }
        if arm_name != "M0":
            boot = cluster_bootstrap(val_games, y[val_idx], p, base, 200, args.seed + 9000)
            metrics.update(boot)
            metrics["halves"] = half_gains(val_games, y[val_idx], p, base, args.seed)
        results["arms"][arm_name] = metrics

    real = results["arms"]["M_real"]
    cap = results["arms"]["M0_cap"]
    perm = results["arms"]["Mperm"]
    halves_ok = (real["halves"]["a"]["r2_gain"] > 0 and real["halves"]["a"]["auc_gain"] > 0
                 and real["halves"]["b"]["r2_gain"] > 0 and real["halves"]["b"]["auc_gain"] > 0)
    controls_ok = (max(cap["r2_gain"], cap["auc_gain"], perm["r2_gain"], perm["auc_gain"]) <= 0.002)
    go = (real["r2_gain"] >= 0.005 and real["auc_gain"] >= 0.002
          and real["r2_ci_low"] > 0 and real["auc_ci_low"] > 0
          and halves_ok and controls_ok)
    results["halves_ok"] = bool(halves_ok)
    results["controls_ok"] = bool(controls_ok)
    results["go"] = bool(go)
    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", default="C:/ares/pack/cycle8")
    parser.add_argument("--names", default="D:/ares/tmp/names_2026-12a.json")
    parser.add_argument("--out", default="C:/ares/tmp/coplan8/history_probe.json")
    parser.add_argument("--games", type=int, default=6000)
    parser.add_argument("--max-rows", type=int, default=300000)
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--seed", type=int, default=24120)
    parser.add_argument("--kinds", default="round,step")
    args = parser.parse_args()
    if not os.path.exists(args.names):
        raise SystemExit("history probe: names file not found: %s" % args.names)
    names = json.load(open(args.names, encoding="utf-8"))
    if not isinstance(names, list) or len(names) != 1282:
        raise SystemExit("history probe: names file must be a 1282-name list, got %d" % (len(names) if isinstance(names, list) else -1))
    t0 = time.time()
    data = load_sample(args.pack, names, args.games, args.max_rows, args.seed)
    report = {
        "pack": args.pack,
        "names": args.names,
        "hist_fields": [list(f) for f in HIST_FIELDS],
        "hist_names": HIST_NAMES,
        "seed": args.seed,
        "games_sampled": int(data["chosen_games"]),
        "sampled_rows": int(len(data["margin"])),
        "datasets": {},
    }
    for kind in [k.strip() for k in args.kinds.split(",") if k.strip()]:
        report["datasets"][kind] = run_dataset(data, kind, args, names)
    go = any(report["datasets"][k]["go"] for k in report["datasets"])
    report["go"] = bool(go)
    report["verdict"] = "GO" if go else "NO-GO"
    report["seconds"] = round(time.time() - t0, 1)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=1)
    print("[PROBE] verdict: %s (wrote %s, %.1fs)" % (report["verdict"], args.out, report["seconds"]))
    for kind, res in report["datasets"].items():
        r = res["arms"]["M_real"]
        print("[PROBE] %s: real R2 gain %+.5f [%+.5f, %+.5f] AUC gain %+.5f [%+.5f, %+.5f] "
              "cap R2 %+.5f perm R2 %+.5f cap AUC %+.5f perm AUC %+.5f -> GO=%s"
              % (kind, r["r2_gain"], r["r2_ci_low"], r["r2_ci_high"], r["auc_gain"], r["auc_ci_low"],
                 r["auc_ci_high"], res["arms"]["M0_cap"]["r2_gain"], res["arms"]["Mperm"]["r2_gain"],
                 res["arms"]["M0_cap"]["auc_gain"], res["arms"]["Mperm"]["auc_gain"], res["go"]))


if __name__ == "__main__":
    main()
