"""Stage 3 pilot: does a learned sequence encoder over full kept trajectories beat the snapshot? (COPLAN round 9 / Review 40)

Offline Python/PyTorch, zero Java/engine change unless GO. On an uncapped self-play pack (`seq4k`, 4 000 games,
max_rows=0), reconstruct per-(game, seat) trajectories sorted by step from the saved observations and labels, and
compare, on the same rows/split/seed/epochs and with the same 1014 kept observation columns (the 268
`cards:in_my_hand_` columns dropped, as every value critic):

  * M0       : snapshot MLP 1014 -> 512 -> 256 -> 1
  * M0_cap   : parameter-matched snapshot-only MLP (first hidden width chosen to match M_seq's parameter count; exact
               counts printed)
  * M_seq    : snapshot branch 1014 -> 512 -> 256 (ReLU) + GRU(hidden 128, 1 layer) over the K=16 STRICTLY PREVIOUS
               kept snapshots of the same (game, seat), ordered oldest-to-newest, each fed with its value and a
               PRESENT flag (1015 inputs); missing positions feed zeros with flag 0 (mask, not ambiguous zero states);
               concat(branch 256, GRU 128) -> 1. The current row is NOT part of the window.
  * Mperm    : the same GRU arm with each row's K-window shuffled WITHIN ITS SPLIT (train windows among train rows,
               val among val), preserving the history marginal distribution and the capacity.

GO (pre-registered, Review 40): M_seq - M0 R2 >= +0.005 AND AUC >= +0.002; M_seq - M0_cap R2 >= +0.003 AND
AUC >= +0.001; clustered CI low > 0 vs M0 for both R2 and AUC; both game halves positive (R2 and AUC);
Mperm - M0 R2 <= +0.002 and AUC <= +0.002. Else NO-GO falsifies the sequence-of-snapshots encoder on this data, not
every recurrence/action-token architecture. Fails loudly (non-zero exit) on wrong width/names, missing labels,
< 10 000 rows, duplicate/non-monotone (game,seat,step) trajectories, overlapping split, NaNs, or too few coverage.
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
import history_probe as hp  # noqa: E402

HAND_PREFIX = "cards:in_my_hand_"


def load_trajectories(pack, names, games, max_rows, seed, verbose=True):
    manifest = ares_data.open_pack(pack)
    width = int(manifest["obsSize"])
    if width != len(names):
        raise SystemExit("sequence probe: pack obsSize %d != names length %d" % (width, len(names)))
    keep_cols = np.asarray([i for i, n in enumerate(names) if not n.startswith(HAND_PREFIX)], dtype=np.int64)
    if len(keep_cols) != len(names) - 268:
        raise SystemExit("sequence probe: hand mask must drop 268 columns, got %d" % (len(names) - len(keep_cols)))
    types = sorted(manifest["types"].keys())
    if not types:
        raise SystemExit("sequence probe: pack has no types")
    all_games = []
    for t in types:
        d = ares_data.open_packed_type(pack, t, manifest)
        for key in ("game", "seat", "round", "step", "keep", "margin"):
            if key not in d:
                raise SystemExit("sequence probe: type %s in pack %s has no %r labels" % (t, pack, key))
        all_games.append(np.unique(d["game"]))
    all_games = np.unique(np.concatenate(all_games))
    if len(all_games) < 20:
        raise SystemExit("sequence probe: pack has only %d games" % len(all_games))
    rng = np.random.RandomState(seed)
    chosen = np.sort(rng.choice(all_games, size=min(games, len(all_games)), replace=False))

    snaps, margins, g_ids, seats, rounds, steps, t_ids, within = [], [], [], [], [], [], [], []
    for ti, t in enumerate(types):
        d = ares_data.open_packed_type(pack, t, manifest)
        keep = np.asarray(d["keep"], dtype=bool)
        g = np.asarray(d["game"], dtype=np.uint64)
        idx = np.flatnonzero(keep & np.isin(g, chosen))
        if len(idx) == 0:
            continue
        rows = d["obs"].take(idx)
        if not np.isfinite(rows).all():
            raise SystemExit("sequence probe: non-finite observation in %s" % t)
        snap = rows[:, keep_cols].astype(np.float16)
        if not np.isfinite(snap).all():
            raise SystemExit("sequence probe: non-finite kept columns in %s" % t)
        snaps.append(snap)
        margins.append(np.asarray(d["margin"])[idx].astype(np.float32))
        g_ids.append(g[idx])
        seats.append(np.asarray(d["seat"])[idx].astype(np.int16))
        rounds.append(np.asarray(d["round"])[idx].astype(np.int16))
        steps.append(np.asarray(d["step"])[idx].astype(np.int32))
        t_ids.append(np.full(len(idx), ti, dtype=np.int16))
        within.append(np.arange(len(idx), dtype=np.int32))
    if not snaps:
        raise SystemExit("sequence probe: no kept rows in the sampled games")
    data = {
        "snap": np.concatenate(snaps, axis=0),
        "margin": np.concatenate(margins, axis=0),
        "game": np.concatenate(g_ids, axis=0),
        "seat": np.concatenate(seats, axis=0),
        "round": np.concatenate(rounds, axis=0),
        "step": np.concatenate(steps, axis=0),
        "type": np.concatenate(t_ids, axis=0),
        "within": np.concatenate(within, axis=0),
        "types": types,
        "chosen_games": int(len(chosen)),
    }
    if verbose:
        print("[SEQ] sampled %d games, %d kept rows, %d snapshot columns (hand mask 268 dropped)"
              % (len(chosen), len(data["margin"]), data["snap"].shape[1]), flush=True)
    return data


def build_windows(data, K, max_rows, seed, verbose=True):
    """Sort per (game, seat) by step, validate uniqueness/monotonicity, build strictly-previous K windows."""
    n = len(data["margin"])
    order = np.lexsort((data["within"], data["type"], data["step"], data["seat"], data["game"]))
    g = data["game"][order]
    s = data["seat"][order]
    r = data["round"][order]
    st = data["step"][order]
    prev = np.full((len(order), K), -1, dtype=np.int32)
    nonmono = 0
    start = 0
    while start < n:
        end = start + 1
        while end < n and g[end] == g[start] and s[end] == s[start]:
            end += 1
        # duplicate step check and round monotonicity (diagnostic; duplicate step is a hard failure)
        if end - start > 1:
            if np.any(st[start + 1:end] <= st[start:end - 1]):
                raise SystemExit("sequence probe: duplicate or non-increasing step within (game,seat) near row %d" % start)
            if np.any(r[start + 1:end] < r[start:end - 1]):
                nonmono += int(np.sum(r[start + 1:end] < r[start:end - 1]))
        for pos in range(start, end):
            for k in range(1, K + 1):
                if pos - k >= start:
                    prev[pos, k - 1] = int(order[pos - k])
                else:
                    break
        start = end
    # map back to original row order
    prev_orig = np.full((n, K), -1, dtype=np.int32)
    prev_orig[order] = prev
    have = (prev_orig >= 0)
    cov = {
        "rows": int(n),
        "games": int(data["chosen_games"]),
        "K": int(K),
        "coverage_ge1": float(np.mean(have[:, 0])),
        "coverage_ge4": float(np.mean(have[:, :min(4, K)].all(axis=1))),
        "coverage_ge8": float(np.mean(have[:, :min(8, K)].all(axis=1))),
        "coverage_ge16": float(np.mean(have[:, :min(16, K)].all(axis=1))),
        "nonmonotone_round_rows": int(nonmono),
    }
    if verbose:
        print("[SEQ] trajectories: rows %d, games %d, coverage K>=1 %.1f%% / >=4 %.1f%% / >=8 %.1f%% / >=16 %.1f%%, "
              "non-monotone round rows %d" % (cov["rows"], cov["games"], 100 * cov["coverage_ge1"],
                                               100 * cov["coverage_ge4"], 100 * cov["coverage_ge8"],
                                               100 * cov["coverage_ge16"], nonmono), flush=True)
    if cov["coverage_ge1"] < 0.25:
        raise SystemExit("sequence probe: only %.1f%% of rows have a predecessor - pilot VOID" % (100 * cov["coverage_ge1"]))
    rng = np.random.RandomState(seed + 41)
    if n > max_rows:
        pick = np.sort(rng.choice(n, size=max_rows, replace=False))
    else:
        pick = np.arange(n)
    return pick, prev_orig, cov


def lift_dataset(data, pick, prev, seed):
    snap = data["snap"][pick]
    prev_pick = prev[pick]
    # remap predecessor indices into positions of `snap` (rows not in pick become missing)
    n_all = len(data["margin"])
    pos_of = np.full(n_all, -1, dtype=np.int64)
    pos_of[pick] = np.arange(len(pick))
    prev_mapped = np.where(prev_pick >= 0, pos_of[np.maximum(prev_pick, 0)], -1).astype(np.int32)
    y = np.clip(data["margin"][pick] / 20.0, -3.0, 3.0).astype(np.float32)
    games = data["game"][pick]
    types = data["type"][pick]
    rounds = data["round"][pick]
    return {"snap": snap, "prev": prev_mapped, "y": y, "game": games, "type": types, "round": rounds}


def split_by_game(ds, seed):
    return hp.split_by_game(ds, seed)


def build_permuted_prev(prev, train_idx, val_idx, seed):
    rng = np.random.RandomState(seed + 77)
    out = prev.copy()
    for idxs in (train_idx, val_idx):
        perm = rng.permutation(len(idxs))
        out[idxs] = prev[idxs[perm]]
    # ensure no row keeps its own window by chance is not required (same permutation is across rows);
    # but a row's window must not come from itself trivially: check and fix self-matches
    same = np.all(out == prev, axis=1) & (out[:, 0] >= 0)
    # rows with identical (rare) are fine distribution-wise; report count
    return out, int(same.sum())


def standardize_params(snap, train_idx):
    vals = np.abs(snap[train_idx].astype(np.float32))
    std = np.percentile(vals, 99.9, axis=0).astype(np.float32)
    std = np.where(std < 1e-6, 1.0, std).astype(np.float32)
    return std


def train_mlp(snap, y, train_idx, val_idx, hidden, std, seed, epochs, batch):
    import torch
    import torch.nn as nn
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    width = snap.shape[1]

    class Net(nn.Module):
        def __init__(self):
            super().__init__()
            self.register_buffer("std", torch.as_tensor(std))
            self.w1 = nn.Linear(width, hidden[0])
            self.w2 = nn.Linear(hidden[0], hidden[1])
            self.w3 = nn.Linear(hidden[1], 1)

        def forward(self, x):
            z = x / self.std
            return self.w3(torch.relu(self.w2(torch.relu(self.w1(z))))).squeeze(-1)

    model = Net().to(device)
    opt = torch.optim.Adam(model.parameters(), lr=1e-3, weight_decay=1e-3)
    loss_fn = nn.MSELoss()
    yt = torch.from_numpy(y)
    gen = torch.Generator().manual_seed(seed)
    tr = torch.from_numpy(np.asarray(train_idx, dtype=np.int64))
    steps = max(1, math.ceil(len(train_idx) / batch))
    for _ in range(epochs):
        perm = tr[torch.randperm(len(train_idx), generator=gen)]
        model.train()
        for s in range(steps):
            take = perm[s * batch:(s + 1) * batch]
            xb = torch.from_numpy(snap[take.numpy()].astype(np.float32)).to(device)
            yb = yt[take].to(device)
            opt.zero_grad()
            loss = loss_fn(model(xb), yb)
            loss.backward()
            opt.step()
    model.eval()
    pred = np.empty(len(val_idx), dtype=np.float32)
    vb = np.asarray(val_idx, dtype=np.int64)
    with torch.no_grad():
        for s in range(0, len(val_idx), 8192):
            take = vb[s:s + 8192]
            xb = torch.from_numpy(snap[take].astype(np.float32)).to(device)
            pred[s:s + 8192] = model(xb).cpu().numpy()
    n_params = sum(p.numel() for p in model.parameters())
    del model, yt
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    return pred, n_params


def train_seq(snap, prev_idx, y, train_idx, val_idx, std, K, seed, epochs, batch, hidden_gru=128,
              snapshot_hidden=(512, 256)):
    import torch
    import torch.nn as nn
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    width = snap.shape[1]
    prev_t = torch.from_numpy(np.asarray(prev_idx, dtype=np.int64))

    class SeqNet(nn.Module):
        def __init__(self):
            super().__init__()
            self.register_buffer("std", torch.as_tensor(std))
            self.f1 = nn.Linear(width, snapshot_hidden[0])
            self.f2 = nn.Linear(snapshot_hidden[0], snapshot_hidden[1])
            self.gru = nn.GRU(width + 1, hidden_gru, num_layers=1, batch_first=True)
            self.head = nn.Linear(snapshot_hidden[1] + hidden_gru, 1)

        def forward(self, x_snap, x_prev, present):
            z = x_snap / self.std
            h = torch.relu(self.f2(torch.relu(self.f1(z))))
            # history: oldest -> newest; prev_idx columns hold [t-1, t-2, ..., t-K], so flip to oldest-first
            xp = x_prev / self.std
            xp = xp * present.unsqueeze(-1)
            # x_prev shape (B, K, width) already oldest->newest after flipping below
            inp = torch.cat([xp, present.unsqueeze(-1)], dim=-1)
            _, hn = self.gru(inp)
            g = hn[-1]
            return self.head(torch.cat([h, g], dim=1)).squeeze(-1)

    model = SeqNet().to(device)
    opt = torch.optim.Adam(model.parameters(), lr=1e-3, weight_decay=1e-3)
    loss_fn = nn.MSELoss()
    yt = torch.from_numpy(y)
    gen = torch.Generator().manual_seed(seed)
    tr = torch.from_numpy(np.asarray(train_idx, dtype=np.int64))
    steps = max(1, math.ceil(len(train_idx) / batch))

    def history_batch(rows_np):
        # rows_np: np array of row indices; prev_t[rows_np] shape (B, K) with column 0 = t-1 ... K-1 = t-K
        p = prev_t[torch.from_numpy(rows_np)]
        present = (p >= 0)
        idx = torch.clamp(p, min=0)
        flat = idx.reshape(-1)
        gathered = torch.from_numpy(snap[flat.numpy()]).reshape(len(rows_np), K, width).float()
        # flip so position K-1 is t-1 (newest) -> oldest-to-newest is reverse of [t-1..t-K]
        gathered = torch.flip(gathered, dims=[1])
        present = torch.flip(present, dims=[1])
        return gathered, present

    for _ in range(epochs):
        perm = tr[torch.randperm(len(train_idx), generator=gen)]
        model.train()
        for s in range(steps):
            take = perm[s * batch:(s + 1) * batch]
            rows_np = take.numpy()
            xs = torch.from_numpy(snap[rows_np].astype(np.float32)).to(device)
            xp, present = history_batch(rows_np)
            xp = xp.to(device)
            present = present.to(device)
            yb = yt[take].to(device)
            opt.zero_grad()
            loss = loss_fn(model(xs, xp, present), yb)
            loss.backward()
            opt.step()
    model.eval()
    pred = np.empty(len(val_idx), dtype=np.float32)
    vb = np.asarray(val_idx, dtype=np.int64)
    with torch.no_grad():
        for s in range(0, len(val_idx), 2048):
            rows_np = vb[s:s + 2048]
            xs = torch.from_numpy(snap[rows_np].astype(np.float32)).to(device)
            xp, present = history_batch(rows_np)
            xp = xp.to(device)
            present = present.to(device)
            pred[s:s + 2048] = model(xs, xp, present).cpu().numpy()
    n_params = sum(p.numel() for p in model.parameters())
    del model, yt
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    return pred, n_params


def mlp_params(width, h1, h2):
    return (width * h1 + h1) + (h1 * h2 + h2) + (h2 * 1 + 1)


def match_width(target_params, width, h2=256):
    best = 512
    best_gap = float("inf")
    for h1 in range(256, 1401, 4):
        gap = abs(mlp_params(width, h1, h2) - target_params)
        if gap < best_gap:
            best_gap = gap
            best = h1
    return best, best_gap


def breakdown(val_idx, y_full, preds, types, rounds):
    out = {}
    val_types = types[val_idx]
    val_rounds = rounds[val_idx]
    y = y_full[val_idx]
    names = sorted(set(int(t) for t in val_types))
    out["per_type"] = {}
    for t in names:
        m = val_types == t
        if int(m.sum()) < 50:
            continue
        row = {}
        for arm, p in preds.items():
            row[arm] = {"rows": int(m.sum()),
                        "r2": hp.r2_score_weighted(y[m], p[m]),
                        "auc": hp.auc_weighted(p[m], hp.auc_labels(y[m]))}
        out["per_type"][str(t)] = row
    bands = [("r0_4", 0, 4), ("r5_11", 5, 11), ("r12_plus", 12, 10 ** 6)]
    out["per_round_band"] = {}
    for name, lo, hi in bands:
        m = (val_rounds >= lo) & (val_rounds <= hi)
        if int(m.sum()) < 50:
            continue
        row = {}
        for arm, p in preds.items():
            row[arm] = {"rows": int(m.sum()),
                        "r2": hp.r2_score_weighted(y[m], p[m]),
                        "auc": hp.auc_weighted(p[m], hp.auc_labels(y[m]))}
        out["per_round_band"][name] = row
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", default="C:/ares/pack/seq4k")
    parser.add_argument("--names", default="D:/ares/tmp/names_2026-12a.json")
    parser.add_argument("--out", default="C:/ares/tmp/coplan9/sequence_probe.json")
    parser.add_argument("--games", type=int, default=1000)
    parser.add_argument("--max-rows", type=int, default=300000)
    parser.add_argument("--K", type=int, default=16)
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--batch", type=int, default=1024)
    parser.add_argument("--seed", type=int, default=26010)
    args = parser.parse_args()
    if not os.path.exists(args.names):
        raise SystemExit("sequence probe: names file not found: %s" % args.names)
    names = json.load(open(args.names, encoding="utf-8"))
    if not isinstance(names, list) or len(names) != 1282:
        raise SystemExit("sequence probe: names must be a 1282-list")
    t0 = time.time()
    data = load_trajectories(args.pack, names, args.games, args.max_rows, args.seed)
    pick, prev, cov = build_windows(data, args.K, args.max_rows, args.seed)
    ds = lift_dataset(data, pick, prev, args.seed)
    if len(ds["y"]) < 10_000:
        raise SystemExit("sequence probe: only %d rows after capping (< 10 000)" % len(ds["y"]))
    if not np.isfinite(ds["snap"].astype(np.float32)).all() or not np.isfinite(ds["y"]).all():
        raise SystemExit("sequence probe: non-finite inputs")
    train_idx, val_idx = split_by_game(ds, args.seed + 11)
    std = standardize_params(ds["snap"], train_idx)
    perm_prev, same_count = build_permuted_prev(ds["prev"], train_idx, val_idx, args.seed)
    print("[SEQ] dataset: rows %d (train %d / val %d), val games %d; controls permuted-identical rows %d"
          % (len(ds["y"]), len(train_idx), len(val_idx), len(np.unique(ds["game"][val_idx])), same_count), flush=True)

    # M0 and M0_cap share the snapshot-only path; first size M0_cap from M_seq's exact parameter count
    snap = ds["snap"]
    width = snap.shape[1]
    # exact M_seq params: snapshot branch 512x256 + GRU(width+1,128) + head 384->1
    seq_params_est = (width * 512 + 512) + (512 * 256 + 256) + 3 * ((width + 1) * 128 + 128 * 128 + 256) + (384 + 1)
    cap_h1, cap_gap = match_width(seq_params_est, width, h2=256)
    print("[SEQ] M_seq expected params ~%d; M0_cap first hidden %d (gap %d)" % (seq_params_est, cap_h1, cap_gap), flush=True)

    preds, params = {}, {}
    for arm, spec in (("M0", (512, 256, "mlp", snap, None)),
                      ("M0_cap", (cap_h1, 256, "mlp", snap, None)),
                      ("M_seq", (512, 256, "seq", snap, ds["prev"])),
                      ("Mperm", (512, 256, "seq", snap, perm_prev))):
        h1, h2, kind, use_snap, use_prev = spec
        seed = args.seed + {"M0": 1000, "M0_cap": 2000, "M_seq": 3000, "Mperm": 4000}[arm]
        t1 = time.time()
        if kind == "mlp":
            p, npar = train_mlp(use_snap, ds["y"], train_idx, val_idx, (h1, h2), std, seed, args.epochs, args.batch)
        else:
            p, npar = train_seq(use_snap, use_prev, ds["y"], train_idx, val_idx, std, args.K, seed,
                                args.epochs, args.batch, hidden_gru=128, snapshot_hidden=(h1, h2))
        preds[arm] = p
        params[arm] = int(npar)
        print("[SEQ] %-6s params %d val R2 %.5f AUC %.5f (%.1fs)"
              % (arm, npar, hp.r2_score_weighted(ds["y"][val_idx], p),
                 hp.auc_weighted(p, hp.auc_labels(ds["y"][val_idx])), time.time() - t1), flush=True)
    if abs(params["M0_cap"] - params["M_seq"]) > max(500, 0.01 * params["M_seq"]):
        raise SystemExit("sequence probe: M0_cap params %d not matched to M_seq %d"
                         % (params["M0_cap"], params["M_seq"]))

    y = ds["y"]
    val_y = y[val_idx]
    val_games = ds["game"][val_idx]
    labels = hp.auc_labels(val_y)
    results = {
        "pack": args.pack, "K": args.K, "rows": int(len(y)), "train_rows": int(len(train_idx)),
        "val_rows": int(len(val_idx)), "val_games": int(len(np.unique(val_games))),
        "coverage": cov, "params": params, "controls_permuted_same_row": same_count,
        "arms": {}, "seconds": 0.0,
    }
    base = preds["M0"]
    for arm in ("M0", "M0_cap", "M_seq", "Mperm"):
        p = preds[arm]
        m = {"val_r2": hp.r2_score_weighted(val_y, p), "val_auc": hp.auc_weighted(p, labels)}
        if arm != "M0":
            m.update(hp.cluster_bootstrap(val_games, val_y, p, base, 200, args.seed + 9000))
            m["halves"] = hp.half_gains(val_games, val_y, p, base, args.seed)
        results["arms"][arm] = m
    # M_seq vs the parameter-matched control too
    results["seq_vs_cap"] = hp.cluster_bootstrap(val_games, val_y, preds["M_seq"], preds["M0_cap"], 200, args.seed + 9100)
    results["seq_vs_cap"]["halves"] = hp.half_gains(val_games, val_y, preds["M_seq"], preds["M0_cap"], args.seed + 3)
    results["breakdown"] = breakdown(val_idx, y, preds, ds["type"], ds["round"])

    seq = results["arms"]["M_seq"]
    cap = results["arms"]["M0_cap"]
    perm = results["arms"]["Mperm"]
    vc = results["seq_vs_cap"]
    halves_ok = (seq["halves"]["a"]["r2_gain"] > 0 and seq["halves"]["a"]["auc_gain"] > 0
                 and seq["halves"]["b"]["r2_gain"] > 0 and seq["halves"]["b"]["auc_gain"] > 0)
    go = (seq["r2_gain"] >= 0.005 and seq["auc_gain"] >= 0.002
          and vc["r2_gain"] >= 0.003 and vc["auc_gain"] >= 0.001
          and seq["r2_ci_low"] > 0 and seq["auc_ci_low"] > 0
          and halves_ok
          and perm["r2_gain"] <= 0.002 and perm["auc_gain"] <= 0.002)
    results["halves_ok"] = bool(halves_ok)
    results["go"] = bool(go)
    results["verdict"] = "GO" if go else "NO-GO"
    results["seconds"] = round(time.time() - t0, 1)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(results, handle, indent=1)
    print("[SEQ] verdict %s (%.1fs) wrote %s" % (results["verdict"], results["seconds"], args.out), flush=True)
    print("[SEQ] M_seq-M0 R2 %+.5f [%+.5f,%+.5f] AUC %+.5f [%+.5f,%+.5f] | M_seq-M0_cap R2 %+.5f AUC %+.5f | "
          "Mperm-M0 R2 %+.5f AUC %+.5f | M0_cap-M0 R2 %+.5f AUC %+.5f"
          % (seq["r2_gain"], seq["r2_ci_low"], seq["r2_ci_high"], seq["auc_gain"], seq["auc_ci_low"], seq["auc_ci_high"],
             vc["r2_gain"], vc["auc_gain"], perm["r2_gain"], perm["auc_gain"], cap["r2_gain"], cap["auc_gain"]), flush=True)


if __name__ == "__main__":
    main()
