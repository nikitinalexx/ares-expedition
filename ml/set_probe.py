"""Structured hand/card-token set-encoder pilot on existing `cycle8` (COPLAN round 12 / Review 43).

Offline, zero generation, zero Java. Tests whether a permutation-invariant shared-card-embedding set/attention encoder
over the acting seat's hand identity set H, its public blue-table set MB and the opponent's public blue-table set OB
adds held-out final-margin information beyond the masked snapshot and beyond the raw-unmask control.

Arms (same rows, game-disjoint split, target clip(margin/20,-3,3), max99 train-only, Adam lr 1e-3 wd 1e-3 batch 4096,
epochs 4, FINAL-EPOCH weights - no validation-based epoch selection):
  M0       sliced masked 1014-col snapshot MLP 1014 -> 512 -> 256 -> 1            (651 265 learned params)
  M_hand   full 1282-col unmasked snapshot MLP 1282 -> 512 -> 256 -> 1            (788 481 learned params)
  M0_cap   wider masked 1014-col MLP parameter-matched to M_set (h1=526, 669 059)  (capacity control)
  M_set    masked snapshot branch 512x256 + shared nn.Embedding(268,64) over H/MB/OB (binary presence masks),
           per-role mean pool (64) + single-query masked-attention pool (64), concat 384 with snapshot h(256) ->
           linear 640 -> 1                                                     (668 993 learned params)
  M_perm   same architecture as M_set with each row's (H,MB,OB) set triple taken from another row of the SAME split
           and a DIFFERENT game (cross-row set-triple association control; snapshot branch unchanged)

GO iff ALL: (1) M_set-M0 R2 >= +0.005 and AUC >= +0.002, CI low > 0 both, both game halves positive both;
(2) M_set-M_hand R2 >= +0.002 and AUC >= +0.002, CI low > 0 both, both halves positive both;
(3) M_set-M0_cap R2 > 0 and AUC > 0 with CI low > 0 both AND both halves positive both;
(4) M_perm-M0 R2 <= +0.002 and AUC <= +0.002; (5) integrity checks pass. NO-GO closes this structured encoder design
on `cycle8`, not all card architectures. GO licenses only a separate signed Java model-format design.

Semantics note: identity columns are binary presence flags of card classes (no multiplicity); in the observed pack a
hand's bit count equals its distinct card-class count, so duplicate card classes would collapse to one token here.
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

HAND_PREFIX = "cards:in_my_hand_"
MY_BLUE_PREFIX = "cards:my_blue_"
OPP_BLUE_PREFIX = "cards:opponent_blue_"


def resolve_columns(names):
    if len(names) != 1282:
        raise SystemExit("set probe: names must be 1282 long, got %d" % len(names))
    hand = [i for i, n in enumerate(names) if n.startswith(HAND_PREFIX)]
    my_blue = [i for i, n in enumerate(names) if n.startswith(MY_BLUE_PREFIX)]
    opp_blue = [i for i, n in enumerate(names) if n.startswith(OPP_BLUE_PREFIX)]
    if len(hand) != 268 or hand != list(range(729, 997)):
        raise SystemExit("set probe: hand identity columns are not the contiguous 268 at 729..996 (got %d)" % len(hand))
    if len(my_blue) != 83 or my_blue != list(range(1070, 1153)):
        raise SystemExit("set probe: my-blue identity columns are not contiguous 83 at 1070..1152 (got %d)" % len(my_blue))
    if len(opp_blue) != 83 or opp_blue != list(range(1153, 1236)):
        raise SystemExit("set probe: opp-blue identity columns are not contiguous 83 at 1153..1235 (got %d)" % len(opp_blue))
    hand_suffix = [names[i][len(HAND_PREFIX):] for i in hand]
    if len(set(hand_suffix)) != 268:
        raise SystemExit("set probe: hand identity suffixes are not unique")
    vocab = {s: i for i, s in enumerate(hand_suffix)}
    my_suffix = [names[i][len(MY_BLUE_PREFIX):] for i in my_blue]
    opp_suffix = [names[i][len(OPP_BLUE_PREFIX):] for i in opp_blue]
    if set(my_suffix) != set(opp_suffix):
        raise SystemExit("set probe: my-blue and opponent-blue suffix sets differ")
    missing = [s for s in my_suffix if s not in vocab]
    if missing:
        raise SystemExit("set probe: blue names missing from the 268-card hand vocabulary: %s" % missing[:5])
    if len(set(my_suffix)) != 83:
        raise SystemExit("set probe: duplicate blue suffixes")
    my_idx = np.asarray([vocab[s] for s in my_suffix], dtype=np.int64)
    opp_idx = np.asarray([vocab[s] for s in opp_suffix], dtype=np.int64)
    kept = np.asarray([i for i, n in enumerate(names) if not n.startswith(HAND_PREFIX)], dtype=np.int64)
    if len(kept) != 1014:
        raise SystemExit("set probe: kept columns must be 1014, got %d" % len(kept))
    other_cards = [n for i, n in enumerate(names) if n.startswith("cards:") and i not in hand and i not in my_blue
                   and i not in opp_blue]
    if len(other_cards) != 30:
        raise SystemExit("set probe: expected 30 remaining cards:* columns, got %d" % len(other_cards))
    return {"hand": np.asarray(hand, dtype=np.int64), "my_blue": np.asarray(my_blue, dtype=np.int64),
            "opp_blue": np.asarray(opp_blue, dtype=np.int64), "my_idx": my_idx, "opp_idx": opp_idx,
            "kept": kept, "vocab": vocab, "hand_suffix": hand_suffix, "other_cards": other_cards}


def mlp_params(width, h1, h2):
    return (width * h1 + h1) + (h1 * h2 + h2) + (h2 + 1)


def match_width(target, width, h2=256, lo=128, hi=1600):
    best, gap = lo, float("inf")
    for h1 in range(lo, hi + 1):
        g = abs(mlp_params(width, h1, h2) - target)
        if g < gap:
            gap, best = g, h1
    return best, gap


def set_params(cwidth=1014, vocab=268, emb=64, snap_hidden=(512, 256)):
    snap = (cwidth * snap_hidden[0] + snap_hidden[0]) + (snap_hidden[0] * snap_hidden[1] + snap_hidden[1])
    embedding = vocab * emb
    queries = 3 * emb
    head = (snap_hidden[1] + 3 * 2 * emb) + 1
    return snap + embedding + queries + head


def load_pool(pack, names, cols, games_limit=0, verbose=True):
    manifest = ares_data.open_pack(pack)
    if int(manifest["obsSize"]) != len(names):
        raise SystemExit("set probe: pack obsSize %d != names length %d" % (manifest["obsSize"], len(names)))
    types = sorted(manifest["types"].keys())
    meta = []
    total_kept = 0
    games_union = []
    for t in types:
        d = ares_data.open_packed_type(pack, t, manifest)
        for key in ("obs", "keep", "game", "seat", "round", "step", "margin"):
            if key not in d:
                raise SystemExit("set probe: type %s lacks %r" % (t, key))
        keep = np.asarray(d["keep"], dtype=bool)
        idx = np.flatnonzero(keep)
        if games_limit:
            wanted = np.unique(np.asarray(d["game"])[idx])[:games_limit]
            idx = idx[np.isin(np.asarray(d["game"])[idx], wanted)]
        meta.append((t, d, idx))
        total_kept += len(idx)
        games_union.append(np.asarray(d["game"])[idx])
    if total_kept < (10_000 if not games_limit else 1000):
        raise SystemExit("set probe: too few kept rows: %d" % total_kept)
    full = np.empty((total_kept, len(names)), dtype=np.float16)
    labels = {k: [] for k in ("game", "seat", "round", "step", "margin")}
    type_idx = []
    offset = 0
    # full-pack stats on the bits and sets
    counts = {"H": [], "MB": [], "OB": []}
    coverage = {"train": set(), "val": set()}
    step = 65536
    for ti, (t, d, idx) in enumerate(meta):
        if len(idx) == 0:
            continue
        rows = d["obs"].take(idx)
        if not np.isfinite(rows).all():
            raise SystemExit("set probe: non-finite observation in %s" % t)
        n = len(idx)
        full[offset:offset + n] = rows.astype(np.float16)
        for key in labels:
            labels[key].append(np.asarray(d[key])[idx])
        type_idx.append(np.full(n, ti, dtype=np.int16))
        # set stats and binary checks in chunks
        g_arr = np.asarray(d["game"])[idx]
        is_val_chunk = tv.is_validation_game(g_arr, 0.1)
        for start in range(0, n, step):
            chunk = rows[start:start + step]
            chunk_game = g_arr[start:start + step]
            chunk_val = is_val_chunk[start:start + step]
            for role, sl in (("H", slice(729, 997)), ("MB", slice(1070, 1153)), ("OB", slice(1153, 1236))):
                bits = chunk[:, sl]
                if not np.all((bits == 0.0) | (bits == 1.0)):
                    raise SystemExit("set probe: %s bits are not binary in %s" % (role, t))
                mask = bits > 0.5
                per_row = mask.sum(axis=1)
                counts[role].append(per_row)
                if per_row.max() > 64:
                    raise SystemExit("set probe: %s set size %d exceeds cap 64" % (role, int(per_row.max())))
                # card coverage by split on the shared 268-card vocabulary (blue mapped to hand vocab indices)
                if role == "H":
                    cidx = np.arange(268, dtype=np.int64)
                else:
                    cidx = cols["my_idx"] if role == "MB" else cols["opp_idx"]
                for split_name, sel in (("train", ~chunk_val), ("val", chunk_val)):
                    if sel.any():
                        occupied = mask[sel].any(axis=0)
                        present = np.flatnonzero(occupied)
                        coverage[split_name].update(int(cidx[p]) for p in present)
        offset += n
        del rows
    if offset != total_kept:
        raise SystemExit("set probe: loaded %d rows, expected %d" % (offset, total_kept))
    lab = {k: np.concatenate(v) for k, v in labels.items()}
    game = np.asarray(lab["game"], dtype=np.uint64)
    tag = np.concatenate(type_idx) if type_idx else np.zeros(total_kept, dtype=np.int16)
    stats = {}
    for role in ("H", "MB", "OB"):
        arr = np.concatenate(counts[role])
        stats[role] = {"mean": float(arr.mean()), "min": int(arr.min()), "max": int(arr.max()),
                       "empty_rows": int((arr == 0).sum()), "empty_share": float(np.mean(arr == 0)),
                       "coverage_train": len(coverage["train"]), "coverage_val": len(coverage["val"])}
    if verbose:
        print("[SET] loaded %d kept rows, %d games, full %d cols; hand H mean %.2f max %d empty %d; "
              "MB mean %.2f max %d; OB mean %.2f max %d; card-coverage train %d / val %d"
              % (total_kept, len(np.unique(game)), len(names), stats["H"]["mean"], stats["H"]["max"],
                 stats["H"]["empty_rows"], stats["MB"]["mean"], stats["MB"]["max"], stats["OB"]["mean"],
                 stats["OB"]["max"], stats["H"]["coverage_train"], stats["H"]["coverage_val"]), flush=True)
    data = {"full": full, "game": game, "seat": np.asarray(lab["seat"], dtype=np.int16),
            "round": np.asarray(lab["round"], dtype=np.int16), "step": np.asarray(lab["step"], dtype=np.int32),
            "margin": np.asarray(lab["margin"], dtype=np.float32), "type": tag, "types": types}
    data["y"] = np.clip(data["margin"] / 20.0, -3.0, 3.0).astype(np.float32)
    if not np.isfinite(data["y"]).all() or not np.isfinite(data["margin"]).all():
        raise SystemExit("set probe: non-finite margin labels")
    # trainer's game-hash split, val_fraction 0.1
    validation = tv.is_validation_game(game, 0.1)
    train_idx = np.flatnonzero(~validation)
    val_idx = np.flatnonzero(validation)
    if len(train_idx) < 10_000 or len(val_idx) < 1_000:
        raise SystemExit("set probe: too few rows in split (%d train, %d val)" % (len(train_idx), len(val_idx)))
    if set(int(g) & 0xFFFFFFFFFFFFFFFF for g in game[train_idx]) & set(int(g) & 0xFFFFFFFFFFFFFFFF for g in game[val_idx]):
        raise SystemExit("set probe: game split overlaps")
    stats["split"] = {"rows": int(total_kept), "train_rows": int(len(train_idx)), "val_rows": int(len(val_idx)),
                      "games": int(len(np.unique(game))), "val_games": int(len(np.unique(game[val_idx])))}
    return data, train_idx, val_idx, stats


def build_cross_game_perm(data, train_idx, val_idx, seed):
    """Map each row to a row of the same split and a DIFFERENT game (groups of games rotated cyclically)."""
    rng = np.random.RandomState(seed + 707)
    perm = np.arange(len(data["game"]), dtype=np.int64)
    games = data["game"]
    for part in (train_idx, val_idx):
        idx = np.asarray(part, dtype=np.int64)
        sorted_idx = idx[np.argsort(games[idx], kind="stable")]
        uniq, starts, counts = np.unique(games[sorted_idx], return_index=True, return_counts=True)
        if len(uniq) < 2:
            raise SystemExit("set probe: split has fewer than 2 games for the permutation control")
        shift = int(rng.randint(1, len(uniq)))
        for gi in range(len(uniq)):
            src = sorted_idx[starts[gi]:starts[gi] + counts[gi]]
            target_game = (gi + shift) % len(uniq)
            tgt = sorted_idx[starts[target_game]:starts[target_game] + counts[target_game]]
            # map each source row to a target row (cyclically if group sizes differ)
            perm[src] = tgt[np.arange(len(src)) % len(tgt)]
        if np.any(games[perm[idx]] == games[idx]):
            raise SystemExit("set probe: permutation has same-game rows")
    if np.all(perm == np.arange(len(perm))):
        raise SystemExit("set probe: permutation is identity")
    return perm


def standardize_params(full, kept, train_idx, seed, sample_size=200_000):
    rng = np.random.default_rng(seed + 11)
    pick = rng.choice(train_idx, size=min(sample_size, len(train_idx)), replace=False)
    sample = np.asarray(full[pick], dtype=np.float32)
    vals_masked = np.abs(sample[:, kept])
    std_masked = np.percentile(vals_masked, 99.9, axis=0).astype(np.float32)
    std_masked = np.where(std_masked < 1e-6, 1.0, std_masked).astype(np.float32)
    vals_full = np.abs(sample)
    std_full = np.percentile(vals_full, 99.9, axis=0).astype(np.float32)
    std_full = np.where(std_full < 1e-6, 1.0, std_full).astype(np.float32)
    return std_masked, std_full


def set_pool_torch(emb_weight, q, mask):
    """Mean + single-query masked-attention pool over a B x 268 binary presence mask; empty set -> zero vector."""
    import torch
    w = mask.float()
    count = w.sum(1, keepdim=True)
    present = (count > 0).float()
    mean = (w @ emb_weight) / count.clamp_min(1.0) * present
    class_scores = emb_weight @ q  # 268
    logits = class_scores.unsqueeze(0).expand_as(w).masked_fill(w <= 0, -1e9)
    attn = torch.softmax(logits, dim=1) * present
    pooled = attn @ emb_weight
    return torch.cat([mean, pooled], dim=1)


def extract_masks_torch(rows_t, cols, device):
    """rows_t: float tensor [B,1282]; returns (H, MB, OB) bool masks B x 268 over the hand vocabulary."""
    import torch
    B = rows_t.shape[0]
    h = rows_t[:, 729:997] > 0.5
    mb = torch.zeros((B, 268), dtype=torch.bool, device=device)
    ob = torch.zeros((B, 268), dtype=torch.bool, device=device)
    mb[:, torch.as_tensor(cols["my_idx"], dtype=torch.long, device=device)] = rows_t[:, 1070:1153] > 0.5
    ob[:, torch.as_tensor(cols["opp_idx"], dtype=torch.long, device=device)] = rows_t[:, 1153:1236] > 0.5
    return h, mb, ob


def evaluate_pred(model, x, y, idx, batch, device, cols, kind, std_masked):
    import torch
    preds = np.empty(len(idx), dtype=np.float32)
    vb = np.asarray(idx, dtype=np.int64)
    model.eval()
    with torch.no_grad():
        for s in range(0, len(idx), 8192):
            take = vb[s:s + 8192]
            if kind == "full":
                xb = torch.from_numpy(np.asarray(x[take], dtype=np.float32)).to(device)
                out = model(xb)
            elif kind == "masked":
                xb = torch.from_numpy(np.asarray(x[take][:, cols["kept"]], dtype=np.float32)).to(device)
                out = model(xb)
            else:
                raise SystemExit("evaluate_pred unknown kind")
            preds[s:s + 8192] = out.cpu().numpy()
    if not np.isfinite(preds).all():
        raise SystemExit("set probe: non-finite predictions")
    return preds


def train_arm(arm, data, train_idx, val_idx, cols, std_masked, std_full, args, device, perm_map=None):
    import torch
    import torch.nn as nn
    torch.manual_seed(args.seed)
    torch.cuda.manual_seed_all(args.seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False
    full = data["full"]
    y = data["y"]
    yt = None
    if arm == "M0":
        kind = "masked"
        width = 1014
        h1, h2 = 512, 256
        std = std_masked
    elif arm == "M_hand":
        kind = "full"
        width = 1282
        h1, h2 = 512, 256
        std = std_full
    elif arm == "M0_cap":
        kind = "masked"
        width = 1014
        target = set_params()
        h1, _ = match_width(target, 1014, 256)
        h2 = 256
        std = std_masked
    elif arm in ("M_set", "M_perm"):
        kind = "set"
        width = 1014
        h1, h2 = 512, 256
        std = std_masked
    else:
        raise SystemExit("set probe: unknown arm %s" % arm)
    device_t = torch.device(device)

    if kind in ("masked", "full"):
        class Net(nn.Module):
            def __init__(self):
                super().__init__()
                self.register_buffer("std", torch.as_tensor(std))
                self.w1 = nn.Linear(width, h1)
                self.w2 = nn.Linear(h1, h2)
                self.w3 = nn.Linear(h2, 1)

            def forward(self, x):
                z = x / self.std
                return self.w3(torch.relu(self.w2(torch.relu(self.w1(z))))).squeeze(-1)
    else:
        class SetNet(nn.Module):
            def __init__(self):
                super().__init__()
                self.register_buffer("std", torch.as_tensor(std))
                self.w1 = nn.Linear(1014, 512)
                self.w2 = nn.Linear(512, 256)
                self.emb = nn.Embedding(268, 64)
                self.q = nn.Parameter(torch.randn(3, 64) * 0.02)
                self.head = nn.Linear(256 + 3 * 128, 1)

            def set_pool(self, mask, r):
                return set_pool_torch(self.emb.weight, self.q[r], mask)

            def forward(self, xm, masks=None):
                h = torch.relu(self.w2(torch.relu(self.w1(xm / self.std))))
                h0, h1m, h2m = masks
                s = torch.cat([h, self.set_pool(h0, 0), self.set_pool(h1m, 1), self.set_pool(h2m, 2)], dim=1)
                return self.head(s).squeeze(-1)

    model = Net().to(device_t) if kind in ("masked", "full") else SetNet().to(device_t)
    n_params = sum(p.numel() for p in model.parameters())
    expected = {"M0": 651265, "M_hand": 788481, "M0_cap": 669059, "M_set": 668993, "M_perm": 668993}[arm]
    if n_params != expected:
        raise SystemExit("set probe: %s learned params %d != expected %d" % (arm, n_params, expected))
    # forward wrapper for SetNet: expects raw masked full tensor and builds masks
    if kind == "set":
        def forward_fn(xb, extra=None):
            masks = extra if extra is not None else None
            return model(xb, masks)
    else:
        def forward_fn(xb, extra=None):
            return model(xb)

    # standardisation of masked columns for SetNet: model.std is length 1014, xm = first 1014 of kept vector
    opt = torch.optim.Adam(model.parameters(), lr=1e-3, weight_decay=1e-3)
    loss_fn = nn.MSELoss()
    yt = torch.from_numpy(y)
    epoch_perm_rng = np.random.RandomState(args.seed)  # identical row order across arms
    best_state = None
    last_loss = None
    for epoch in range(1, args.epochs + 1):
        permutation = epoch_perm_rng.permutation(train_idx)
        model.train()
        steps = math.ceil(len(train_idx) / args.batch)
        running = 0.0
        seen = 0
        for b in range(steps):
            take = permutation[b * args.batch:(b + 1) * args.batch]
            if len(take) < 2:
                break
            rows = torch.from_numpy(np.asarray(full[take], dtype=np.float16)).to(device_t).float()
            if kind == "masked":
                xb = rows[:, torch.as_tensor(cols["kept"], dtype=torch.long, device=device_t)]
                extra = None
            elif kind == "full":
                xb = rows
                extra = None
            else:
                snap = rows[:, torch.as_tensor(cols["kept"], dtype=torch.long, device=device_t)]
                if arm == "M_perm":
                    src_take = perm_map[take]
                    src_rows = torch.from_numpy(np.asarray(full[src_take], dtype=np.float16)).to(device_t).float()
                else:
                    src_rows = rows
                masks = extract_masks_torch(src_rows, cols, device_t)
                xb = snap
                extra = masks
            yb = yt[take].to(device_t)
            opt.zero_grad()
            loss = loss_fn(forward_fn(xb, extra), yb)
            if not torch.isfinite(loss):
                raise SystemExit("set probe: non-finite training loss in %s epoch %d" % (arm, epoch))
            loss.backward()
            opt.step()
            running += float(loss.detach()) * len(take)
            seen += len(take)
        last_loss = running / max(seen, 1)
        best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
    # FINAL EPOCH ONLY (no validation-based epoch selection): best_state is the last epoch's state
    model.load_state_dict(best_state)
    model.eval()
    preds = np.empty(len(val_idx), dtype=np.float32)
    vb = np.asarray(val_idx, dtype=np.int64)
    with torch.no_grad():
        for s in range(0, len(val_idx), 4096):
            take = vb[s:s + 4096]
            rows = torch.from_numpy(np.asarray(full[take], dtype=np.float16)).to(device_t).float()
            if kind == "masked":
                xb = rows[:, torch.as_tensor(cols["kept"], dtype=torch.long, device=device_t)]
                extra = None
            elif kind == "full":
                xb = rows
                extra = None
            else:
                snap = rows[:, torch.as_tensor(cols["kept"], dtype=torch.long, device=device_t)]
                if arm == "M_perm":
                    src_rows = torch.from_numpy(np.asarray(full[perm_map[take]], dtype=np.float16)).to(device_t).float()
                else:
                    src_rows = rows
                extra = extract_masks_torch(src_rows, cols, device_t)
                xb = snap
            out = forward_fn(xb, extra)
            preds[s:s + 4096] = out.cpu().numpy()
    if not np.isfinite(preds).all():
        raise SystemExit("set probe: non-finite val predictions in %s" % arm)
    del model
    import torch as _t
    if _t.cuda.is_available():
        _t.cuda.empty_cache()
    return preds, n_params, last_loss


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", default="C:/ares/pack/cycle8")
    parser.add_argument("--names", default="D:/ares/tmp/names_2026-12a.json")
    parser.add_argument("--out", default="C:/ares/tmp/coplan12/set_probe.json")
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--batch", type=int, default=4096)
    parser.add_argument("--seed", type=int, default=33001)
    parser.add_argument("--games-limit", type=int, default=0, help="smoke only: keep the first N games per type")
    parser.add_argument("--overwrite", action="store_true", help="allow overwriting an existing output JSON")
    args = parser.parse_args()
    if os.path.exists(args.out) and not args.overwrite:
        raise SystemExit("set probe: output exists (refusing overwrite): %s" % args.out)
    if not os.path.exists(args.names):
        raise SystemExit("set probe: names file not found: %s" % args.names)
    names = json.load(open(args.names, encoding="utf-8"))
    cols = resolve_columns(names)
    print("[SET] columns: hand 729..996 (268), my-blue 1070..1152 (83), opp-blue 1153..1235 (83); kept 1014; "
          "other cards:* non-set columns %d" % len(cols["other_cards"]), flush=True)
    import torch
    device = "cuda" if torch.cuda.is_available() else "cpu"
    t0 = time.time()
    data, train_idx, val_idx, stats = load_pool(args.pack, names, cols, games_limit=args.games_limit)
    std_masked, std_full = standardize_params(data["full"], cols["kept"], train_idx, args.seed)
    perm_map = build_cross_game_perm(data, train_idx, val_idx, args.seed)
    if np.array_equal(perm_map, np.arange(len(perm_map))):
        raise SystemExit("set probe: permutation control is identity")
    print("[SET] split train %d / val %d rows, val games %d; seeds base %d (identical rows/split/order); "
          "final-epoch weights only; device %s; load %.1fs"
          % (len(train_idx), len(val_idx), stats["split"]["val_games"], args.seed, device, time.time() - t0), flush=True)
    y_val = data["y"][val_idx]
    val_games = data["game"][val_idx]
    arms = ["M0", "M_hand", "M0_cap", "M_set", "M_perm"]
    preds, params, losses = {}, {}, {}
    for arm in arms:
        t1 = time.time()
        pred, npar, loss = train_arm(arm, data, train_idx, val_idx, cols, std_masked, std_full, args, device,
                                     perm_map=perm_map)
        preds[arm] = pred
        params[arm] = npar
        losses[arm] = float(loss)
        print("[SET] %-6s params %d val R2 %.5f AUC %.5f last_train_loss %.4f (%.1fs)"
              % (arm, npar, hp.r2_score_weighted(y_val, pred), hp.auc_weighted(pred, hp.auc_labels(y_val)),
                 loss, time.time() - t1), flush=True)
    base = preds["M0"]
    results = {"pack": args.pack, "names": args.names, "seed": args.seed, "epochs": args.epochs,
               "batch": args.batch, "games_limit": args.games_limit, "stats": stats, "params": params,
               "arms": {}, "seconds": 0.0}
    for arm in arms:
        p = preds[arm]
        m = {"val_r2": hp.r2_score_weighted(y_val, p), "val_auc": hp.auc_weighted(p, hp.auc_labels(y_val)),
             "last_train_loss": losses[arm], "params": params[arm]}
        if arm != "M0":
            m.update(hp.cluster_bootstrap(val_games, y_val, p, base, 200, args.seed + 9000))
            m["halves"] = hp.half_gains(val_games, y_val, p, base, args.seed)
        results["arms"][arm] = m
    for ctrl in ("M_hand", "M0_cap"):
        d = hp.cluster_bootstrap(val_games, y_val, preds["M_set"], preds[ctrl], 200, args.seed + 9100)
        d["halves"] = hp.half_gains(val_games, y_val, preds["M_set"], preds[ctrl], args.seed + 4)
        results["set_vs_" + ctrl] = d
    # diagnostics: per-seat and per-round-band for M0/M_hand/M_set
    diag = {"per_seat": {}, "per_round_band": {}}
    seats_v = data["seat"][val_idx]
    rounds_v = data["round"][val_idx]
    for name, mask in (("seat0", seats_v == 0), ("seat3", seats_v == 3)):
        if mask.sum() < 100:
            continue
        diag["per_seat"][name] = {"rows": int(mask.sum())}
        for arm in ("M0", "M_hand", "M_set"):
            diag["per_seat"][name][arm] = {"r2": hp.r2_score_weighted(y_val[mask], preds[arm][mask]),
                                           "auc": hp.auc_weighted(preds[arm][mask], hp.auc_labels(y_val[mask]))}
    for name, lo, hi in (("r0_4", 0, 4), ("r5_11", 5, 11), ("r12_plus", 12, 10 ** 6)):
        mask = (rounds_v >= lo) & (rounds_v <= hi)
        if mask.sum() < 100:
            continue
        diag["per_round_band"][name] = {"rows": int(mask.sum())}
        for arm in ("M0", "M_hand", "M_set"):
            diag["per_round_band"][name][arm] = {
                "r2": hp.r2_score_weighted(y_val[mask], preds[arm][mask]),
                "auc": hp.auc_weighted(preds[arm][mask], hp.auc_labels(y_val[mask]))}
    results["diagnostics"] = diag

    def halves_pos(d):
        return d["halves"]["a"]["r2_gain"] > 0 and d["halves"]["a"]["auc_gain"] > 0 and \
            d["halves"]["b"]["r2_gain"] > 0 and d["halves"]["b"]["auc_gain"] > 0

    set_m = results["arms"]["M_set"]
    perm_m = results["arms"]["M_perm"]
    vs_hand = results["set_vs_M_hand"]
    vs_cap = results["set_vs_M0_cap"]
    c1 = (set_m["r2_gain"] >= 0.005 and set_m["auc_gain"] >= 0.002 and set_m["r2_ci_low"] > 0
          and set_m["auc_ci_low"] > 0 and halves_pos(set_m))
    c2 = (vs_hand["r2_gain"] >= 0.002 and vs_hand["auc_gain"] >= 0.002 and vs_hand["r2_ci_low"] > 0
          and vs_hand["auc_ci_low"] > 0 and halves_pos(vs_hand))
    c3 = (vs_cap["r2_gain"] > 0 and vs_cap["auc_gain"] > 0 and vs_cap["r2_ci_low"] > 0
          and vs_cap["auc_ci_low"] > 0 and halves_pos(vs_cap))
    c4 = (perm_m["r2_gain"] <= 0.002 and perm_m["auc_gain"] <= 0.002)
    go = bool(c1 and c2 and c3 and c4)
    results["criteria"] = {"vs_M0": c1, "vs_M_hand": c2, "vs_M0_cap": c3, "perm_control": c4}
    results["go"] = go
    results["verdict"] = "GO" if go else "NO-GO"
    results["seconds"] = round(time.time() - t0, 1)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(results, handle, indent=1)
    print("[SET] criteria %s; verdict %s (%.1fs)" % (results["criteria"], results["verdict"], results["seconds"]), flush=True)
    print("[SET] M_set-M0 R2 %+.5f [%+.5f,%+.5f] AUC %+.5f [%+.5f,%+.5f] | M_set-M_hand R2 %+.5f [%+.5f,%+.5f] "
          "AUC %+.5f [%+.5f,%+.5f] | M_set-M0_cap R2 %+.5f AUC %+.5f | M_perm-M0 R2 %+.5f AUC %+.5f"
          % (set_m["r2_gain"], set_m["r2_ci_low"], set_m["r2_ci_high"], set_m["auc_gain"], set_m["auc_ci_low"],
             set_m["auc_ci_high"], vs_hand["r2_gain"], vs_hand["r2_ci_low"], vs_hand["r2_ci_high"],
             vs_hand["auc_gain"], vs_hand["auc_ci_low"], vs_hand["auc_ci_high"], vs_cap["r2_gain"],
             vs_cap["auc_gain"], perm_m["r2_gain"], perm_m["auc_gain"]), flush=True)


if __name__ == "__main__":
    main()
