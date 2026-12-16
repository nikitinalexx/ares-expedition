"""Stage 3 offline pilot: candidate-token action-conditioned value representation (COPLAN round 11 / Review 42).

On the existing `cycle8` pack (BUILD_CARD primary, PERFORM_BLUE_ACTION replication), ask whether the feature vector of
the CHOSEN candidate action adds held-out final-margin information beyond the state snapshot, AFTER controlling for the
leakage the critic identified: BUILD_CARD's chosen candidate is the one-hot identity (268 bits + STOP, 269 features) of a
card from the player's private hand, which the 1014-column masked snapshot deliberately drops (268 `cards:in_my_hand_`
columns). Arms share the same rows, game split, seed, target clip(margin/20,-3,3), max99 train-only scaling, hidden
512x256 snapshot branch, Adam 1e-3 wd 1e-3 batch 4096 epochs 4:

  M0        masked snapshot (1014 kept cols) MLP 1014 -> 512 -> 256 -> 1
  M_hand    UNMASKED snapshot (all 1282 cols, including the 268 hand-identity bits) MLP -> 512 -> 256 -> 1
  M0_cap    wider masked snapshot MLP parameter-matched to M_act (first hidden width chosen; exact counts printed)
  M_act     masked snapshot branch 512 -> 256 + candidate branch 269 -> 128 -> 64 (chosen candidate, train-only max99)
            concat(256+64) -> 1
  M_rand    same as M_act but the candidate token is a uniformly random candidate from the SAME menu (within-menu
            random-token control; same state, not the chosen action)
  M_perm    same as M_act with chosen-candidate feature vectors shuffled across rows WITHIN THE SPLIT (marginal/capacity
            control)

Observation semantics (Review 42): cycle8 rows are DECISION states (`Decision.observation()` before the action); M_act is
a decision-state Q(s, a_chosen) augmentation, not the deployed afterstate V(s'). A chosen-action-only pilot cannot prove
counterfactual ranking of unchosen candidates; a GO licenses only a separately signed decision-level ranking pre-screen,
not a Java/engine/layout build.

GO (pre-registered): on BUILD_CARD, `M_act - M0` R2 >= +0.005 AND AUC >= +0.002, both clustered CI lows > 0, both game
halves positive for both metrics, `M_perm - M0` <= +0.002 both, `M_act` beats `M0_cap` on both metrics, AND `M_act`
beats BOTH leakage controls `M_hand` and `M_rand` on both metrics with clustered CI low > 0 vs each; plus the
PERFORM_BLUE_ACTION replication must not contradict (not both R2 gain <= 0 and AUC gain <= 0). Otherwise NO-GO (no
Java/engine/layout change). Fails non-zero on missing candidate features/chosen/keep/labels, invalid chosen indices,
width mismatch, NaN, split overlap, <10 000 rows.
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


def mlp_params(width, h1, h2):
    return (width * h1 + h1) + (h1 * h2 + h2) + (h2 + 1)


def match_width(target, width, h2=256, lo=128, hi=1600):
    best, gap = lo, float("inf")
    for h1 in range(lo, hi + 1):
        g = abs(mlp_params(width, h1, h2) - target)
        if g < gap:
            gap = g
            best = h1
    return best, gap


def load_menu(pack, names, menu, max_rows, seed):
    manifest = ares_data.open_pack(pack)
    width = int(manifest["obsSize"])
    if width != len(names):
        raise SystemExit("action probe: pack obsSize %d != names length %d" % (width, len(names)))
    if menu not in manifest["types"]:
        raise SystemExit("action probe: pack has no menu %s" % menu)
    drop = [i for i, n in enumerate(names) if n.startswith(HAND_PREFIX)]
    if len(drop) != 268:
        raise SystemExit("action probe: expected 268 hand-identity columns, got %d" % len(drop))
    kept = np.asarray([i for i in range(len(names)) if not names[i].startswith(HAND_PREFIX)], dtype=np.int64)
    d = ares_data.open_packed_type(pack, menu, manifest)
    for key in ("obs", "keep", "game", "seat", "round", "step", "margin", "count", "chosen", "cands"):
        if key not in d:
            raise SystemExit("action probe: %s lacks %r - cannot run" % (menu, key))
    keep = np.asarray(d["keep"], dtype=bool)
    idx = np.flatnonzero(keep)
    if len(idx) == 0:
        raise SystemExit("action probe: %s has no kept rows" % menu)
    cands = d["cands"]
    chosen = np.asarray(d["chosen"], dtype=np.int64)
    counts = np.asarray(d["count"], dtype=np.int64)
    if len(chosen) < len(np.asarray(d["game"])):
        raise SystemExit("action probe: %s chosen array shorter than rows" % menu)
    if np.any(chosen[idx] < 0) or np.any(chosen[idx] >= counts[idx]):
        raise SystemExit("action probe: %s has chosen index outside [0, count)" % menu)
    rng = np.random.RandomState(seed + 33)
    if len(idx) > max_rows:
        idx = np.sort(rng.choice(idx, size=max_rows, replace=False))
    # random within-menu candidate index for the M_rand control (deterministic)
    rand_choice = np.asarray([rng.randint(0, int(counts[i])) for i in idx], dtype=np.int64)
    offs = np.asarray(cands.offsets, dtype=np.int64)
    flat = cands.flat
    chosen_feats = np.asarray(flat[offs[idx] + chosen[idx]], dtype=np.float16)
    rand_feats = np.asarray(flat[offs[idx] + rand_choice], dtype=np.float16)
    if not np.isfinite(chosen_feats.astype(np.float32)).all() or not np.isfinite(rand_feats.astype(np.float32)).all():
        raise SystemExit("action probe: non-finite candidate features in %s" % menu)
    rows = d["obs"].take(idx)
    if not np.isfinite(rows).all():
        raise SystemExit("action probe: non-finite observations in %s" % menu)
    full_snap = rows.astype(np.float16)
    masked_snap = np.ascontiguousarray(full_snap[:, kept])
    margin = np.asarray(d["margin"])[idx].astype(np.float32)
    if not np.isfinite(margin).all():
        raise SystemExit("action probe: non-finite margin in %s" % menu)
    data = {
        "menu": menu, "masked": masked_snap, "full": full_snap, "chosen": chosen_feats, "rand": rand_feats,
        "cand_width": int(cands.features),
        "y": np.clip(margin / 20.0, -3.0, 3.0).astype(np.float32),
        "game": np.asarray(d["game"], dtype=np.uint64)[idx],
        "row_index": idx,
        "stop_share": float(np.mean(chosen_feats[:, -1].astype(np.float32) > 0.5)),
        "chosen_identity_counts": chosen_feats[:, :268].astype(np.float32).argmax(axis=1),
    }
    print("[ACT] %s: rows %d, kept rows used %d, masked %d cols, full %d cols, candidate width %d, STOP share %.3f"
          % (menu, len(np.asarray(d["game"])), len(idx), masked_snap.shape[1], full_snap.shape[1], data["cand_width"],
             data["stop_share"]), flush=True)
    return data


def split_by_game(data, seed, val_fraction=0.2):
    games = np.unique(data["game"])
    rng = np.random.RandomState(seed + 7)
    shuffled = games.copy()
    rng.shuffle(shuffled)
    n_val = max(1, int(round(val_fraction * len(shuffled))))
    val_set = set(int(g) & 0xFFFFFFFFFFFFFFFF for g in shuffled[:n_val])
    is_val = np.asarray([(int(g) & 0xFFFFFFFFFFFFFFFF) in val_set for g in data["game"]], dtype=bool)
    train_idx = np.flatnonzero(~is_val)
    val_idx = np.flatnonzero(is_val)
    if len(train_idx) < 10_000 or len(val_idx) < 100:
        raise SystemExit("action probe: too few rows in split (%d train, %d val) - need >=10k train" % (len(train_idx), len(val_idx)))
    overlap = set(int(g) & 0xFFFFFFFFFFFFFFFF for g in data["game"][train_idx]) & val_set
    if overlap:
        raise SystemExit("action probe: split overlaps on %d games" % len(overlap))
    return train_idx, val_idx


def scale_params(x, train_idx):
    vals = np.abs(x[train_idx].astype(np.float32))
    std = np.percentile(vals, 99.9, axis=0).astype(np.float32)
    std = np.where(std < 1e-6, 1.0, std).astype(np.float32)
    return std


def train_model(kind, x_snap, x_cand, y, train_idx, val_idx, std_snap, std_cand, hidden, cand_hidden, seed, epochs, batch):
    import torch
    import torch.nn as nn
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    width = x_snap.shape[1]
    cwidth = 0 if x_cand is None else x_cand.shape[1]

    class Net(nn.Module):
        def __init__(self):
            super().__init__()
            self.register_buffer("std", torch.as_tensor(std_snap))
            self.w1 = nn.Linear(width, hidden[0])
            self.w2 = nn.Linear(hidden[0], hidden[1])
            if x_cand is not None:
                self.register_buffer("cstd", torch.as_tensor(std_cand))
                self.c1 = nn.Linear(cwidth, cand_hidden[0])
                self.c2 = nn.Linear(cand_hidden[0], cand_hidden[1])
                self.head = nn.Linear(hidden[1] + cand_hidden[1], 1)
            else:
                self.head = nn.Linear(hidden[1], 1)

        def forward(self, xs, xc=None):
            z = xs / self.std
            h = torch.relu(self.w2(torch.relu(self.w1(z))))
            if xc is not None:
                c = torch.relu(self.c2(torch.relu(self.c1(xc / self.cstd))))
                h = torch.cat([h, c], dim=1)
            return self.head(h).squeeze(-1)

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
            take = perm[s * batch:(s + 1) * batch].numpy()
            xb = torch.from_numpy(x_snap[take].astype(np.float32)).to(device)
            cb = None if x_cand is None else torch.from_numpy(x_cand[take].astype(np.float32)).to(device)
            yb = yt[take].to(device)
            opt.zero_grad()
            loss = loss_fn(model(xb, cb), yb)
            loss.backward()
            opt.step()
    model.eval()
    pred = np.empty(len(val_idx), dtype=np.float32)
    vb = np.asarray(val_idx, dtype=np.int64)
    with torch.no_grad():
        for s in range(0, len(val_idx), 8192):
            take = vb[s:s + 8192]
            xb = torch.from_numpy(x_snap[take].astype(np.float32)).to(device)
            cb = None if x_cand is None else torch.from_numpy(x_cand[take].astype(np.float32)).to(device)
            pred[s:s + 8192] = model(xb, cb).cpu().numpy()
    n_params = sum(p.numel() for p in model.parameters())
    del model, yt
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    return pred, int(n_params)


def run_menu(data, args, names):
    t0 = time.time()
    train_idx, val_idx = split_by_game(data, args.seed)
    std_masked = scale_params(data["masked"], train_idx)
    std_full = scale_params(data["full"], train_idx)
    std_cand_masked = scale_params(data["chosen"], train_idx)
    std_cand_rand = scale_params(data["rand"], train_idx)
    # parameter matching for M0_cap from M_act's exact count
    width = data["masked"].shape[1]
    cwidth = data["chosen"].shape[1]
    act_params = (mlp_params(width, 512, 256) + (cwidth * 128 + 128) + (128 * 64 + 64)
                  + ((256 + 64) + 1))
    cap_h1, cap_gap = match_width(act_params, width, 256)
    print("[ACT] %s: M_act expected params ~%d; M0_cap hidden %d (gap %d); train %d / val %d rows"
          % (data["menu"], act_params, cap_h1, cap_gap, len(train_idx), len(val_idx)), flush=True)
    y = data["y"]
    rng_perm = np.random.RandomState(args.seed + 505)
    perm_idx = np.arange(len(y))
    for part in (train_idx, val_idx):
        perm_idx[part] = part[rng_perm.permutation(len(part))]
    chosen_perm = data["chosen"][perm_idx]
    preds = {}
    params = {}
    arms = [
        ("M0", data["masked"], None, (512, 256), std_masked, None),
        ("M_hand", data["full"], None, (512, 256), std_full, None),
        ("M0_cap", data["masked"], None, (cap_h1, 256), std_masked, None),
        ("M_act", data["masked"], data["chosen"], (512, 256), std_masked, std_cand_masked),
        ("M_rand", data["masked"], data["rand"], (512, 256), std_masked, std_cand_rand),
        ("M_perm", data["masked"], chosen_perm, (512, 256), std_masked, std_cand_masked),
    ]
    for i, (arm, snap, cand, hid, s_snap, s_cand) in enumerate(arms):
        t1 = time.time()
        pred, npar = train_model(arm, snap, cand, y, train_idx, val_idx, s_snap, s_cand, hid, (128, 64),
                                 seed=args.seed + 1000 + i * 101, epochs=args.epochs, batch=args.batch)
        preds[arm] = pred
        params[arm] = npar
        print("[ACT] %s %-6s params %d val R2 %.5f AUC %.5f (%.1fs)"
              % (data["menu"], arm, npar, hp.r2_score_weighted(y[val_idx], pred),
                 hp.auc_weighted(pred, hp.auc_labels(y[val_idx])), time.time() - t1), flush=True)
    if abs(params["M0_cap"] - params["M_act"]) > max(500, 0.01 * params["M_act"]):
        raise SystemExit("action probe: M0_cap params %d not matched to M_act %d" % (params["M0_cap"], params["M_act"]))
    val_y = y[val_idx]
    val_games = data["game"][val_idx]
    base = preds["M0"]
    results = {"menu": data["menu"], "rows": int(len(y)), "train_rows": int(len(train_idx)),
               "val_rows": int(len(val_idx)), "val_games": int(len(np.unique(val_games))),
               "cand_width": int(cwidth), "stop_share": float(data["stop_share"]),
               "params": params, "arms": {}, "seconds": 0.0}
    for arm in ("M0", "M_hand", "M0_cap", "M_act", "M_rand", "M_perm"):
        p = preds[arm]
        m = {"val_r2": hp.r2_score_weighted(val_y, p), "val_auc": hp.auc_weighted(p, hp.auc_labels(val_y))}
        if arm != "M0":
            m.update(hp.cluster_bootstrap(val_games, val_y, p, base, 200, args.seed + 9000))
            m["halves"] = hp.half_gains(val_games, val_y, p, base, args.seed)
        results["arms"][arm] = m
    # M_act vs leakage controls and cap
    for ctrl in ("M_hand", "M_rand", "M0_cap"):
        d = hp.cluster_bootstrap(val_games, val_y, preds["M_act"], preds[ctrl], 200, args.seed + 9100)
        d["halves"] = hp.half_gains(val_games, val_y, preds["M_act"], preds[ctrl], args.seed + 2)
        results["act_vs_" + ctrl] = d
    results["seconds"] = round(time.time() - t0, 1)
    # per-identity breakdown for the most frequent chosen identities (compact)
    identities = data["chosen_identity_counts"][val_idx]
    top_ids = np.argsort(-np.bincount(identities, minlength=268))[:5]
    per_id = {}
    for ident in top_ids:
        mask = identities == int(ident)
        if int(mask.sum()) < 50:
            continue
        per_id[str(int(ident))] = {"rows": int(mask.sum()),
                                   "M0_r2": hp.r2_score_weighted(val_y[mask], preds["M0"][mask]),
                                   "M_act_r2": hp.r2_score_weighted(val_y[mask], preds["M_act"][mask]),
                                   "M0_auc": hp.auc_weighted(preds["M0"][mask], hp.auc_labels(val_y[mask])),
                                   "M_act_auc": hp.auc_weighted(preds["M_act"][mask], hp.auc_labels(val_y[mask]))}
    results["top_identity_breakdown"] = per_id
    return results, preds


def verdict_build(results):
    act = results["arms"]["M_act"]
    perm = results["arms"]["M_perm"]
    halves_ok = (act["halves"]["a"]["r2_gain"] > 0 and act["halves"]["a"]["auc_gain"] > 0
                 and act["halves"]["b"]["r2_gain"] > 0 and act["halves"]["b"]["auc_gain"] > 0)
    vs_cap = results["act_vs_M0_cap"]
    vs_hand = results["act_vs_M_hand"]
    vs_rand = results["act_vs_M_rand"]
    controls_ok = (vs_cap["r2_gain"] > 0 and vs_cap["auc_gain"] > 0
                   and vs_hand["r2_gain"] > 0 and vs_hand["auc_gain"] > 0
                   and vs_hand["r2_ci_low"] > 0 and vs_hand["auc_ci_low"] > 0
                   and vs_rand["r2_gain"] > 0 and vs_rand["auc_gain"] > 0
                   and vs_rand["r2_ci_low"] > 0 and vs_rand["auc_ci_low"] > 0)
    go = bool(act["r2_gain"] >= 0.005 and act["auc_gain"] >= 0.002 and act["r2_ci_low"] > 0
              and act["auc_ci_low"] > 0 and halves_ok and perm["r2_gain"] <= 0.002
              and perm["auc_gain"] <= 0.002 and controls_ok)
    return go, halves_ok, controls_ok


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", default="C:/ares/pack/cycle8")
    parser.add_argument("--names", default="D:/ares/tmp/names_2026-12a.json")
    parser.add_argument("--out", default="C:/ares/tmp/coplan11/action_token_probe.json")
    parser.add_argument("--menus", default="BUILD_CARD,PERFORM_BLUE_ACTION")
    parser.add_argument("--max-rows", type=int, default=300000)
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--batch", type=int, default=4096)
    parser.add_argument("--seed", type=int, default=26010)
    args = parser.parse_args()
    names = json.load(open(args.names, encoding="utf-8"))
    if not isinstance(names, list) or len(names) != 1282:
        raise SystemExit("action probe: names must be a 1282-list")
    t0 = time.time()
    report = {"pack": args.pack, "names": args.names, "seed": args.seed, "menus": {}, "verdict": "NO-GO"}
    order = [m.strip() for m in args.menus.split(",") if m.strip()]
    for menu in order:
        data = load_menu(args.pack, names, menu, args.max_rows, args.seed)
        res, _ = run_menu(data, args, names)
        report["menus"][menu] = res
    primary = report["menus"].get("BUILD_CARD")
    go = False
    if primary is not None:
        go, halves_ok, controls_ok = verdict_build(primary)
        primary["go"] = bool(go)
        primary["halves_ok"] = bool(halves_ok)
        primary["controls_ok"] = bool(controls_ok)
        if "PERFORM_BLUE_ACTION" in report["menus"]:
            rep = report["menus"]["PERFORM_BLUE_ACTION"]
            act = rep["arms"]["M_act"]
            contradict = (act["r2_gain"] <= 0 and act["auc_gain"] <= 0)
            rep["contradicts_primary"] = bool(contradict)
            if contradict:
                go = False
            print("[ACT] replication PERFORM_BLUE_ACTION: M_act-M0 R2 %+.5f AUC %+.5f -> %s"
                  % (act["r2_gain"], act["auc_gain"], "CONTRADICTS" if contradict else "ok"), flush=True)
    report["go"] = bool(go)
    report["verdict"] = "GO" if go else "NO-GO"
    report["seconds"] = round(time.time() - t0, 1)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=1)
    print("[ACT] verdict %s (%.1fs) wrote %s" % (report["verdict"], report["seconds"], args.out), flush=True)
    for menu, res in report["menus"].items():
        a = res["arms"]["M_act"]
        b = res["arms"]["M_hand"]
        r = res["arms"]["M_rand"]
        print("[ACT] %s M_act-M0 R2 %+.5f [%+.5f,%+.5f] AUC %+.5f [%+.5f,%+.5f] | M_act-M_hand R2 %+.5f AUC %+.5f | "
              "M_act-M_rand R2 %+.5f AUC %+.5f | M_hand-M0 R2 %+.5f AUC %+.5f | M_rand-M0 R2 %+.5f AUC %+.5f"
              % (menu, a["r2_gain"], a["r2_ci_low"], a["r2_ci_high"], a["auc_gain"], a["auc_ci_low"],
                 a["auc_ci_high"], res["act_vs_M_hand"]["r2_gain"], res["act_vs_M_hand"]["auc_gain"],
                 res["act_vs_M_rand"]["r2_gain"], res["act_vs_M_rand"]["auc_gain"], b["r2_gain"], b["auc_gain"],
                 r["r2_gain"], r["auc_gain"]), flush=True)


if __name__ == "__main__":
    main()
