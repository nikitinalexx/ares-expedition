"""True hand-identity mask pilot on existing cycle8 (COPLAN round 15 / Review 46).

Zero generation, zero Java. The deployed `--drop-prefix cards:in_my_hand_` removed only the appended copy of the
268 hand card-presence bits; the V2 `hand:<Card>_hand` copy at columns 421..688 stayed alive with nonzero w1 in every
deployed brick. This probe compares the deployed 1014-column masked recipe (V2 hand identity visible) with the TRUE
536-column identity mask (both copies dropped; 746 columns) on cycle8, with capacity/permutation controls and a
read-only deployed-brick public-view mismatch diagnostic.

Trained arms (5 x 2 seeds 35001/35002; game-disjoint split; target clip(margin/20,-3,3); ONE shared max99 std on the
1014 visible columns fit on train only; Adam lr1e-3 wd1e-3 batch 4096 epochs 4; final-epoch weights; grad clip 5.0):
  M_visible      1014 cols (V2 hand bits kept): 512x256, 651 265 params (deployed-mask baseline)
  M_trueid       746 cols (both identity copies dropped): 512x256, 514 049 params (primary true mask)
  M_trueid_cap   746 cols, first hidden 649: 651 460 params (+195 vs M_visible) capacity control
  M_truehand     726 cols (both identity copies + 20 hand summary cols dropped): 503 809 params (diagnostic)
  M_idperm       1014 cols with the V2 identity block (positions 421..688) replaced by another row's block from the
                 SAME split (row-level block permutation; 651 265 params) pairing control
Diagnostic (full run): zero_world value_1..3 and phase exported bricks evaluated on held-out rows intact vs identity
zeroed vs buildPublic-like zeroed; reports mean absolute logit shift and R2/AUC change (no training).

STOP/NO-GO rule: probe is validity/mechanism screen, not a play gate. STOP without cell if M_trueid AUC is >0.050 below
M_visible on both seeds; degenerate collapse (M_trueid AUC <=0.70 or R2 <=0 on both seeds) is a scientific NO-GO; all
pipeline/width/param/finite errors are VOID (fix/rerun identical config). Otherwise GO to Stage 3 one-brick cell.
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
import train_value as tv  # noqa: E402
import type_probe as tp  # noqa: E402

HAND_PREFIX = "cards:in_my_hand_"
ARMS = ("M_visible", "M_trueid", "M_trueid_cap", "M_truehand", "M_idperm")
EXPECTED_PARAMS = {"M_visible": 651265, "M_trueid": 514049, "M_trueid_cap": 651460,
                   "M_truehand": 503809, "M_idperm": 651265}


def expected_params(width, h1, h2=256):
    return (width * h1 + h1) + (h1 * h2 + h2) + (h2 + 1)


def column_positions(names, kept_cols):
    """Positions within the 1014 visible slice: V2 identity 421..688, summary 968..987, trueid 746, truehand 726."""
    if len(kept_cols) != 1014:
        raise SystemExit("hand mask probe: visible slice is %d columns, expected 1014" % len(kept_cols))
    pos = {int(orig): i for i, orig in enumerate(kept_cols)}
    if any(i not in pos for i in range(421, 689)) or any(i not in pos for i in range(1236, 1256)):
        raise SystemExit("hand mask probe: V2 identity/summary columns missing from visible slice")
    v2 = np.asarray([pos[i] for i in range(421, 689)], dtype=np.int64)
    summary = np.asarray([pos[i] for i in range(1236, 1256)], dtype=np.int64)
    if not np.array_equal(v2, np.arange(421, 689)):
        raise SystemExit("hand mask probe: V2 identity positions changed: %d..%d" % (v2[0], v2[-1]))
    trueid = np.asarray([i for i in range(1014) if i not in set(v2.tolist())], dtype=np.int64)
    truehand = np.asarray([i for i in trueid if i not in set(summary.tolist())], dtype=np.int64)
    if len(trueid) != 746 or len(truehand) != 726:
        raise SystemExit("hand mask probe: trueid/truehand widths %d/%d != 746/726" % (len(trueid), len(truehand)))
    return {"v2": v2, "summary": summary, "trueid": trueid, "truehand": truehand,
            "app_orig": np.arange(729, 997, dtype=np.int64),
            "identity_orig": np.concatenate([np.arange(421, 689), np.arange(729, 997)]),
            "summary_orig": np.arange(1236, 1256), "plan_orig": np.arange(1256, 1260)}


def build_idperm(n, train_idx, val_idx, seed):
    """Row-level permutation map within each split: perm[i] is another row of the same split (no fixed points)."""
    perm = np.arange(n, dtype=np.int64)
    rng = np.random.RandomState(seed)
    for part in (train_idx, val_idx):
        part = np.asarray(part, dtype=np.int64)
        values = rng.permutation(part)
        for _ in range(100):
            if not np.any(values == part):
                break
            values = rng.permutation(part)
        if np.any(values == part):
            raise SystemExit("hand mask probe: could not build a no-fixed-point split permutation")
        perm[part] = values
    if np.array_equal(perm, np.arange(n)):
        raise SystemExit("hand mask probe: idperm is identity")
    if np.any(perm[train_idx] >= n) or set(np.asarray(perm[train_idx]).tolist()) - set(np.asarray(train_idx).tolist()):
        raise SystemExit("hand mask probe: idperm maps train row outside train split")
    if set(np.asarray(perm[val_idx]).tolist()) - set(np.asarray(val_idx).tolist()):
        raise SystemExit("hand mask probe: idperm maps val row outside val split")
    return perm


def arm_inputs(arm, visible, take, perm_map, maps):
    rows = visible[take].astype(np.float32)
    if arm == "M_idperm":
        src = visible[perm_map[take]].astype(np.float32)
        rows[:, maps["v2"]] = src[:, maps["v2"]]
        return rows
    if arm in ("M_visible", "M_trueid", "M_trueid_cap", "M_truehand"):
        cols = {"M_visible": None, "M_trueid": maps["trueid"], "M_trueid_cap": maps["trueid"],
                "M_truehand": maps["truehand"]}[arm]
        if cols is not None:
            rows = rows[:, cols]
        return rows
    raise SystemExit("hand mask probe: unknown arm %s" % arm)


def arm_std(arm, std_visible, maps):
    if arm in ("M_visible", "M_idperm"):
        return std_visible
    if arm in ("M_trueid", "M_trueid_cap"):
        return std_visible[maps["trueid"]]
    if arm == "M_truehand":
        return std_visible[maps["truehand"]]
    raise SystemExit("hand mask probe: unknown arm %s" % arm)


def train_arm(arm, visible, y, train_idx, val_idx, perm_map, maps, std_visible, seed, epochs, batch,
              device, verbose=True):
    import torch
    import torch.nn as nn
    hidden = {"M_visible": 512, "M_trueid": 512, "M_trueid_cap": 649, "M_truehand": 512, "M_idperm": 512}[arm]
    width = {"M_visible": 1014, "M_trueid": 746, "M_trueid_cap": 746, "M_truehand": 726, "M_idperm": 1014}[arm]
    expected = EXPECTED_PARAMS[arm]
    std = arm_std(arm, std_visible, maps).astype(np.float32)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False

    class Net(nn.Module):
        def __init__(self):
            super().__init__()
            self.register_buffer("std", torch.from_numpy(std))
            self.w1 = nn.Linear(width, hidden)
            self.w2 = nn.Linear(hidden, 256)
            self.w3 = nn.Linear(256, 1)

        def forward(self, x):
            z = x / self.std
            return self.w3(torch.relu(self.w2(torch.relu(self.w1(z))))).squeeze(-1)

    model = Net().to(device)
    n_params = int(sum(p.numel() for p in model.parameters()))
    if n_params != expected or n_params != expected_params(width, hidden, 256):
        raise SystemExit("hand mask probe: %s params %d != expected %d" % (arm, n_params, expected))
    opt = torch.optim.Adam(model.parameters(), lr=1e-3, weight_decay=1e-3)
    loss_fn = nn.MSELoss()
    yt = torch.from_numpy(np.asarray(y, dtype=np.float32))
    order_rng = np.random.RandomState(seed)
    last_loss = None
    for _ in range(epochs):
        perm = order_rng.permutation(train_idx)
        model.train()
        steps = math.ceil(len(train_idx) / batch)
        for b in range(steps):
            take = perm[b * batch:(b + 1) * batch]
            if len(take) < 2:
                break
            xb = torch.from_numpy(arm_inputs(arm, visible, take, perm_map, maps)).to(device)
            yb = yt[take].to(device)
            opt.zero_grad()
            loss = loss_fn(model(xb), yb)
            if not torch.isfinite(loss):
                raise SystemExit("hand mask probe: non-finite training loss in %s" % arm)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            opt.step()
            last_loss = float(loss.detach())
    model.eval()
    out = np.empty(len(val_idx), dtype=np.float32)
    vb = np.asarray(val_idx, dtype=np.int64)
    with torch.no_grad():
        for s in range(0, len(val_idx), 4096):
            take = vb[s:s + 4096]
            xb = torch.from_numpy(arm_inputs(arm, visible, take, perm_map, maps)).to(device)
            out[s:s + 4096] = model(xb).cpu().numpy()
    if not np.isfinite(out).all():
        raise SystemExit("hand mask probe: non-finite val predictions in %s" % arm)
    del model
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    return out, n_params, last_loss


def read_full_rows(pack, data, idx):
    """Read full 1282-wide rows for sorted global row indices in the visible pool (full run only)."""
    idx = np.asarray(sorted(set(int(i) for i in idx)), dtype=np.int64)
    types = data["types"]
    counts = np.bincount(np.asarray(data["type"], dtype=np.int64), minlength=len(types))
    starts = np.concatenate([[0], np.cumsum(counts)[:-1]])
    manifest = ares_data.open_pack(pack)
    out = np.empty((len(idx), 1282), dtype=np.float16)
    for ti, t in enumerate(types):
        lo, hi = int(starts[ti]), int(starts[ti] + counts[ti])
        if counts[ti] == 0:
            continue
        seg = idx[(idx >= lo) & (idx < hi)]
        if len(seg) == 0:
            continue
        local = seg - lo
        d = ares_data.open_packed_type(pack, t, manifest)
        keep_idx = np.flatnonzero(np.asarray(d["keep"], dtype=bool))
        if int(local.max()) >= len(keep_idx):
            raise SystemExit("hand mask probe: diagnostic local index out of range in %s" % t)
        rows = d["obs"].take(keep_idx[local])
        if not np.isfinite(rows).all():
            raise SystemExit("hand mask probe: non-finite diagnostic rows in %s" % t)
        out[np.searchsorted(idx, seg)] = rows
    return out


def torch_logits(params, rows, device, batch=4096, clip=40.0):
    import torch
    mean = torch.from_numpy(np.asarray(params["mean"], dtype=np.float32)).to(device)
    std = torch.from_numpy(np.asarray(params["std"], dtype=np.float32)).to(device)
    w1 = torch.from_numpy(np.asarray(params["w1"], dtype=np.float32)).to(device)
    b1 = torch.from_numpy(np.asarray(params["b1"], dtype=np.float32)).to(device)
    w2 = torch.from_numpy(np.asarray(params["w2"], dtype=np.float32)).to(device)
    b2 = torch.from_numpy(np.asarray(params["b2"], dtype=np.float32)).to(device)
    w3 = torch.from_numpy(np.asarray(params["w3"], dtype=np.float32)).to(device)
    b3 = torch.from_numpy(np.asarray(params["b3"], dtype=np.float32)).to(device)
    out = np.empty(len(rows), dtype=np.float32)
    with torch.no_grad():
        for s in range(0, len(rows), batch):
            xb = torch.from_numpy(np.asarray(rows[s:s + batch], dtype=np.float32)).to(device)
            z = (xb - mean) / std
            if clip > 0:
                z = torch.clamp(z, -clip, clip)
            h1 = torch.relu(z @ w1.T + b1)
            h2 = torch.relu(h1 @ w2.T + b2)
            raw = (h2 @ w3.T + b3).squeeze(-1)
            out[s:s + batch] = raw.cpu().numpy()
    if not np.isfinite(out).all():
        raise SystemExit("hand mask probe: non-finite diagnostic logits")
    return out


def deployed_public_view_diagnostic(pack, data, device, maps):
    """Read-only mismatch diagnostic on zero_world value_1..3 and phase: intact vs identity/public-zeroed inputs."""
    rng = np.random.RandomState(35001 + 99)
    val_idx = np.asarray(data["val_idx"], dtype=np.int64)
    value_sample = np.sort(rng.choice(val_idx, size=min(20000, len(val_idx)), replace=False))
    phase_t = data["type_index"].get("PICK_PHASE")
    if phase_t is None:
        phase_sample = value_sample
    else:
        phase_val = val_idx[np.asarray(data["type"][val_idx] == phase_t)]
        if len(phase_val) == 0:
            phase_sample = value_sample
        else:
            phase_sample = np.sort(rng.choice(phase_val, size=min(20000, len(phase_val)), replace=False))
    samples = {"value": value_sample, "phase": phase_sample}
    full = {k: read_full_rows(pack, data, v) for k, v in samples.items()}
    out = {}
    paths = {
        "value": [("value_1", "C:/ares/bundles/zero_world/models/value_1"),
                  ("value_2", "C:/ares/bundles/zero_world/models/value_2"),
                  ("value_3", "C:/ares/bundles/zero_world/models/value_3")],
        "phase": [("phase", "C:/ares/bundles/zero_world/models/phase")],
    }
    for group, entries in paths.items():
        rows = full[group].astype(np.float32)
        identity_zero = rows.copy()
        identity_zero[:, maps["identity_orig"]] = 0.0
        public_zero = identity_zero.copy()
        public_zero[:, maps["summary_orig"]] = 0.0
        public_zero[:, maps["plan_orig"]] = 0.0
        y = np.asarray(data["y"][samples[group]], dtype=np.float32)
        labels = hp.auc_labels(y)
        out[group] = {"rows": int(len(rows)), "bricks": {}}
        for name, path in entries:
            if not os.path.exists(os.path.join(path, "model.json")):
                raise SystemExit("hand mask probe: deployed brick missing: %s" % path)
            params, _meta = tv.load_exported_value(path)
            logits = [torch_logits(params, variant, device) for variant in (rows, identity_zero, public_zero)]
            bricks = out[group]["bricks"][name] = {}
            for label, lg in zip(("intact", "identity_zero", "public_zero"), logits):
                bricks[label] = {"r2": float(hp.r2_score_weighted(y, lg)),
                                 "auc": float(hp.auc_weighted(lg, labels)),
                                 "mean": float(np.mean(lg))}
            for label, lg in zip(("identity_zero", "public_zero"), logits[1:]):
                bricks[label]["mean_abs_logit_shift"] = float(np.mean(np.abs(lg - logits[0])))
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", default="C:/ares/pack/cycle8")
    parser.add_argument("--names", default="D:/ares/tmp/names_2026-12a.json")
    parser.add_argument("--out", default="C:/ares/tmp/coplan15/hand_mask_probe.json")
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--batch", type=int, default=4096)
    parser.add_argument("--seeds", default="35001,35002")
    parser.add_argument("--games-limit", type=int, default=0, help="smoke only")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    smoke = args.games_limit > 0
    if os.path.exists(args.out) and not args.overwrite:
        raise SystemExit("hand mask probe: output exists (refusing overwrite): %s" % args.out)
    if not os.path.exists(args.names):
        raise SystemExit("hand mask probe: names file not found: %s" % args.names)
    with open(args.names, encoding="utf-8") as handle:
        names = json.load(handle)
    if not isinstance(names, list) or len(names) != 1282:
        raise SystemExit("hand mask probe: names must be a 1282 list")
    kept_cols = np.asarray([i for i, n in enumerate(names) if not n.startswith(HAND_PREFIX)], dtype=np.int64)
    maps = column_positions(names, kept_cols)
    seeds = [int(s) for s in args.seeds.split(",") if s.strip()]
    import torch
    device_name = "cuda" if torch.cuda.is_available() else "cpu"
    device = torch.device(device_name)
    t0 = time.time()
    data = tp.load_pool(args.pack, names, kept_cols, games_limit=args.games_limit, verbose=True)
    visible = data["masked"]
    if visible.shape[1] != 1014:
        raise SystemExit("hand mask probe: visible width %d != 1014" % visible.shape[1])
    y = data["y"]
    train_idx = np.asarray(data["train_idx"], dtype=np.int64)
    val_idx = np.asarray(data["val_idx"], dtype=np.int64)
    if set(int(g) & 0xFFFFFFFFFFFFFFFF for g in data["game"][train_idx]) & \
       set(int(g) & 0xFFFFFFFFFFFFFFFF for g in data["game"][val_idx]):
        raise SystemExit("hand mask probe: game split overlaps")
    std_visible = tp.scale_vector(visible, train_idx, seed=35001)
    idperm_seed = 35001 + 300
    perm_map = build_idperm(len(visible), train_idx, val_idx, idperm_seed)
    if np.array_equal(visible[perm_map[val_idx]][:, maps["v2"]], visible[val_idx][:, maps["v2"]]):
        raise SystemExit("hand mask probe: idperm val identity block identical to M_visible")
    print("[HM] loaded %d rows / %d games; visible 1014, trueid 746, truehand 726; split %d/%d; device %s; "
          "idperm differs; max99 train sample sha ok" %
          (len(visible), len(np.unique(data["game"])), len(train_idx), len(val_idx), device_name), flush=True)
    predictions = {seed: {} for seed in seeds}
    arm_meta = {seed: {} for seed in seeds}
    for seed in seeds:
        for arm in ARMS:
            t1 = time.time()
            pred, npar, loss = train_arm(arm, visible, y, train_idx, val_idx, perm_map, maps, std_visible,
                                         seed, args.epochs, args.batch, device)
            predictions[seed][arm] = pred
            arm_meta[seed][arm] = {"params": npar, "last_train_loss": loss,
                                   "seconds": round(time.time() - t1, 1)}
            print("[HM] seed %d %-12s params %d train_loss %.4f (%.1fs)"
                  % (seed, arm, npar, loss if loss is not None else float("nan"), time.time() - t1), flush=True)
    results = {
        "pack": args.pack, "names": args.names, "smoke": smoke, "seeds": seeds, "epochs": args.epochs,
        "batch": args.batch, "games_limit": args.games_limit, "device": device_name,
        "rows": int(len(visible)), "train_rows": int(len(train_idx)), "val_rows": int(len(val_idx)),
        "val_games": int(len(np.unique(data["game"][val_idx]))), "visible_width": 1014,
        "trueid_width": 746, "truehand_width": 726, "idperm_seed": idperm_seed,
        "seeds_results": {}, "seconds": 0.0,
    }
    y_val = y[val_idx]
    val_games = data["game"][val_idx]
    for seed in seeds:
        preds = predictions[seed]
        base = preds["M_visible"]
        arm_rows = {}
        for arm in ARMS:
            m = {"val_r2": float(hp.r2_score_weighted(y_val, preds[arm])),
                 "val_auc": float(hp.auc_weighted(preds[arm], hp.auc_labels(y_val))),
                 "params": arm_meta[seed][arm]["params"],
                 "last_train_loss": arm_meta[seed][arm]["last_train_loss"],
                 "seconds": arm_meta[seed][arm]["seconds"]}
            if not np.isfinite(m["val_r2"]) or not np.isfinite(m["val_auc"]):
                raise SystemExit("hand mask probe: non-finite metric for %s" % arm)
            if arm != "M_visible":
                d = hp.cluster_bootstrap(val_games, y_val, preds[arm], base, 200, 35000 + (seed % 100) + 9000)
                d["halves"] = hp.half_gains(val_games, y_val, preds[arm], base, seed)
                for key in ("r2_gain", "r2_ci_low", "r2_ci_high", "auc_gain", "auc_ci_low", "auc_ci_high"):
                    if not np.isfinite(d[key]):
                        raise SystemExit("hand mask probe: non-finite bootstrap %s for %s" % (key, arm))
                m.update(d)
            arm_rows[arm] = m
        results["seeds_results"][str(seed)] = {"arms": arm_rows}
    # decision rule (full run only)
    collapse_both = all(results["seeds_results"][str(s)]["arms"]["M_trueid"]["val_auc"] <= 0.70 or
                        results["seeds_results"][str(s)]["arms"]["M_trueid"]["val_r2"] <= 0
                        for s in seeds)
    stop_both = all((results["seeds_results"][str(s)]["arms"]["M_visible"]["val_auc"] -
                     results["seeds_results"][str(s)]["arms"]["M_trueid"]["val_auc"]) > 0.050 for s in seeds)
    results["m_trueid_degenerate_both"] = bool(collapse_both)
    results["stop_both_auc_drop_gt_0.05"] = bool(stop_both)
    if smoke:
        results["verdict"] = "SMOKE"
        results["diagnostic"] = {"skipped": "smoke"}
    else:
        results["diagnostic"] = deployed_public_view_diagnostic(args.pack, data, device, maps)
        results["verdict"] = "STOP" if stop_both else ("NO-GO" if collapse_both else "GO")
    results["seconds"] = round(time.time() - t0, 1)
    results["peak_rss_mb"] = tp.peak_rss_mb()
    results["cuda_peak_mb"] = (torch.cuda.max_memory_allocated() / 2 ** 20) if torch.cuda.is_available() else 0.0
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(results, handle, indent=1)
    print("[HM] verdict %s; seconds %.1f; peak RSS %.0f MB; cuda peak %.0f MB"
          % (results["verdict"], results["seconds"], results["peak_rss_mb"] or 0, results["cuda_peak_mb"]),
          flush=True)
    for seed in seeds:
        a = results["seeds_results"][str(seed)]["arms"]
        print("[HM] seed %d: visible R2 %.5f AUC %.5f | trueid R2 %.5f AUC %.5f | "
              "trueid-visible R2 %+.5f AUC %+.5f | truehand R2 %.5f AUC %.5f | idperm R2 %.5f AUC %.5f"
              % (seed, a["M_visible"]["val_r2"], a["M_visible"]["val_auc"], a["M_trueid"]["val_r2"],
                 a["M_trueid"]["val_auc"], a["M_trueid"]["r2_gain"], a["M_trueid"]["auc_gain"],
                 a["M_truehand"]["val_r2"], a["M_truehand"]["val_auc"], a["M_idperm"]["val_r2"],
                 a["M_idperm"]["val_auc"]), flush=True)


if __name__ == "__main__":
    main()
