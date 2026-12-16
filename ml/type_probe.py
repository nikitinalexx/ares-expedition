"""Per-type dedicated value critic pre-screen on existing `cycle8` (COPLAN round 14 / Review 45).

Offline, zero generation, zero Java. Asks whether a masked 1014-column MLP trained ONLY on one menu's rows beats the
generalist trained on all kept rows, on the SAME held-out menu rows, with controls for capacity, total-step budget,
data composition, label validity, and diagnostics for under-training and warm-start fine-tuning.

Locked design (both seeds 34001, 34002; menus PERFORM_BLUE_ACTION, BUILD_CARD):
  G          all kept train rows, 512x256 (651 265 params), 4 epochs, trained ONCE per seed and evaluated on both menus
  G_cap      all kept train rows, 1024x256 (1 302 017 params), 4 epochs, once per seed, evaluated on both menus
  G_short    all kept train rows, 512x256, exactly S's total optimizer steps (blue 240 / build 252) on G's deterministic
             order prefix - the total-update/schedule control (Review 45 change 2)
  S          menu-only train rows, 512x256, 4 epochs (blue 244 632 / build 255 006 rows; steps 240 / 252)
  G_matched  equal-total-budget random-mix composition control: fixed random subset of ALL train rows of size N_M,
             512x256, 4 epochs (S has ~9.6x / ~9.2x MORE menu rows than this control - it is NOT a volume control)
  S_yperm    S's rows/arch/seed with y permuted across the menu's TRAIN rows only (val labels untouched) - label-validity
             control. Its absolute AUC is NOT ~0.5 +- 0.003: predictions from a model fitted to shuffled labels are a
             random smooth function of the 1014 features, which itself correlates with the outcome on validation (our
             BUILD_CARD null arms read AUC 0.55-0.56 with R2 ~0.001, far below G/S). The validity gate is therefore
             relative: absolute R2 <= 0.005; S_yperm - G R2 and AUC <= -0.05 (leakage would be near G); S - S_yperm
             R2 and AUC >= +0.01 with both 99.5% game-clustered CI lows > 0 (permuted labels must destroy S's signal).
             Else VOID (pipeline defect), never GO/NO-GO. The game-clustered null SE/CI is recorded in JSON for audit.
  S_steps    diagnostic only: S's menu rows, 512x256, exactly 2304 optimizer steps (same as G 4 epochs; epochs loop
             with deterministic reshuffling until step 2304) - identifies under-training
  S_ft       diagnostic only: G's final-epoch state (deep copy) warm-started, fresh Adam, 1 epoch on M's train rows with
             S's epoch-1 order - identifies whether fine-tuning the generalist works where from-scratch S does not

Shared recipe: masked 1014-column slice (NOT zeroed 1282), game-disjoint split via
train_phase.is_validation_game(game, 0.1), target clip(margin/20,-3,3), ONE shared max99 vector fitted on a deterministic
200k train-row sample (rng 34001+11), Adam lr 1e-3 wd 1e-3 batch 4096, gradient clip 5.0 (identical all arms), FINAL-EPOCH
weights only (no validation-based model/epoch selection), deterministic epoch permutations, cuda if available else cpu.

GO per menu M independently iff on BOTH seeds: S-G R2 >= +0.005 & AUC >= +0.002, CI low > 0 both, both halves positive
both; S-G_cap, S-G_matched, S-G_short R2 > 0 & AUC > 0, CI low > 0 both, both halves positive both; S_yperm validity clean;
integrity. A NO-GO closes the from-scratch 512x256 masked per-type MLP for that menu on cycle8 (METHOD 12); a GO licenses
only a separate signed one-brick/member/gate/4k-cell design. Diagnostic clean gain for D in {S_steps, S_ft}: D beats G,
G_cap, G_matched, G_short on both metrics with CI low > 0 and both halves positive on both seeds; otherwise not promoted.
"""
import argparse
import copy
import json
import math
import os
import sys
import time
from statistics import NormalDist

import numpy as np

_NORMAL = NormalDist()

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402
import history_probe as hp  # noqa: E402
import train_phase as tp  # noqa: E402

HAND_PREFIX = "cards:in_my_hand_"
MENUS = ["PERFORM_BLUE_ACTION", "BUILD_CARD"]
EXPECTED = {
    "total_rows": 2619207, "games": 36000, "train_rows": 2356780, "val_rows": 262427, "val_games": 3600,
    "PERFORM_BLUE_ACTION": {"kept": 271793, "train": 244632, "val": 27161, "val_games": 3600},
    "BUILD_CARD": {"kept": 283311, "train": 255006, "val": 28305, "val_games": 3600},
}
YPERM_REL_MAX = 0.002
YPERM_CI_LEVEL = 0.999  # two-sided game-clustered bootstrap CI; Bonferroni over 2 seeds x 2 menus (Review 45)


def resolve_columns(names):
    if len(names) != 1282:
        raise SystemExit("type probe: names must be 1282 long, got %d" % len(names))
    hand = [i for i, n in enumerate(names) if n.startswith(HAND_PREFIX)]
    if len(hand) != 268 or hand != list(range(729, 997)):
        raise SystemExit("type probe: hand identity columns are not the contiguous 268 at 729..996 (got %d)" % len(hand))
    kept = np.asarray([i for i, n in enumerate(names) if not n.startswith(HAND_PREFIX)], dtype=np.int64)
    if len(kept) != 1014:
        raise SystemExit("type probe: masked slice must be 1014 columns, got %d" % len(kept))
    return np.asarray(hand, dtype=np.int64), kept


def ensure_output_available(path, overwrite):
    if os.path.exists(path) and not overwrite:
        raise SystemExit("type probe: output exists (refusing overwrite): %s" % path)


def require_type_keys(d, type_name, keys=("obs", "keep", "game", "seat", "round", "step", "margin")):
    for key in keys:
        if key not in d:
            raise SystemExit("type probe: type %s lacks %r" % (type_name, key))


def check_split_overlap(game, train_idx, val_idx):
    train_games = set(int(g) & 0xFFFFFFFFFFFFFFFF for g in game[train_idx])
    val_games = set(int(g) & 0xFFFFFFFFFFFFFFFF for g in game[val_idx])
    if train_games & val_games:
        raise SystemExit("type probe: game split overlaps")


def validate_locked_counts(total, games, train_n, val_n, games_limit):
    if games_limit:
        return
    if total != EXPECTED["total_rows"] or games != EXPECTED["games"]:
        raise SystemExit("type probe: full counts %d rows/%d games != locked %d/%d"
                         % (total, games, EXPECTED["total_rows"], EXPECTED["games"]))
    if train_n != EXPECTED["train_rows"] or val_n != EXPECTED["val_rows"]:
        raise SystemExit("type probe: split %d/%d != locked %d/%d"
                         % (train_n, val_n, EXPECTED["train_rows"], EXPECTED["val_rows"]))


def matched_subset_rows(all_train, validation, size, seed):
    """Equal-total-budget random-mix composition control: TRAIN-only fixed subset of exactly `size` rows."""
    all_train = np.asarray(all_train, dtype=np.int64)
    if size <= 0 or size > len(all_train):
        raise SystemExit("type probe: G_matched size %d outside train rows %d" % (size, len(all_train)))
    rng = np.random.RandomState(seed)
    rows = np.sort(rng.choice(all_train, size=size, replace=False))
    if len(rows) != size or len(np.unique(rows)) != size:
        raise SystemExit("type probe: G_matched subset size/duplicates invalid")
    if np.any(validation[rows]):
        raise SystemExit("type probe: G_matched subset contains validation rows")
    return rows


def permute_train_labels(y, m_train, m_val, seed):
    """S_yperm control: permute labels across the menu's TRAIN rows only, leaving val labels untouched."""
    y_perm = np.asarray(y).copy()
    perm = np.random.RandomState(seed).permutation(len(m_train))
    if len(m_train) > 1 and np.array_equal(perm, np.arange(len(m_train))):
        raise SystemExit("type probe: S_yperm permutation is identity")
    y_perm[m_train] = y[m_train][perm]
    if not np.array_equal(y_perm[m_val], y[m_val]):
        raise SystemExit("type probe: S_yperm changed validation targets")
    return y_perm, perm


def absolute_cluster_ci(val_games, y, pred, n_boot=1000, seed=34000):
    """Game-clustered bootstrap normal-approx CI of the ABSOLUTE AUC and R2 of one prediction (S_yperm null check).

    The null AUC sampling SD on these val rows is cluster-dominated (3600 games, both seat perspectives per game),
    not the independent-row ~0.003 value; a raw +0.002/+0.005 point cutoff false-VOIDs a clean pipeline (Review 45
    change 1). We estimate the game-clustered SE by resampling game clusters and form a 99.9% two-sided normal-approx
    bound (point +/- z * SE). We VOID only if the 99.9% bound excludes chance (AUC low > 0.5 or R2 low > 0); the 99.9%
    level Bonferroni-corrects for two seeds x two menus. A percentile at 0.05% is NOT estimated from a few hundred
    resamples (its quantile is just the sample minimum and badly under-covers).
    """
    rng = np.random.RandomState(seed)
    unique = np.unique(val_games)
    game_to_pos = {int(g) & 0xFFFFFFFFFFFFFFFF: i for i, g in enumerate(unique)}
    row_game = np.asarray([game_to_pos[int(g) & 0xFFFFFFFFFFFFFFFF] for g in val_games], dtype=np.int64)
    labels = hp.auc_labels(y)
    point_auc = hp.auc_weighted(pred, labels)
    point_r2 = hp.r2_score_weighted(y, pred)
    aucs, r2s = [], []
    for _ in range(n_boot):
        counts = np.bincount(rng.choice(len(unique), size=len(unique), replace=True), minlength=len(unique))
        w = counts[row_game].astype(np.float64)
        if w.sum() <= 0:
            continue
        a = hp.auc_weighted(pred, labels, w)
        r = hp.r2_score_weighted(y, pred, w)
        if np.isfinite(a) and np.isfinite(r):
            aucs.append(a)
            r2s.append(r)
    if len(aucs) < 20:
        raise SystemExit("type probe: absolute clustered CI has too few finite resamples")
    auc_sd = float(np.std(np.asarray(aucs), ddof=1))
    r2_sd = float(np.std(np.asarray(r2s), ddof=1))
    z_crit = float(_NORMAL.inv_cdf(1.0 - (1.0 - YPERM_CI_LEVEL) / 2.0))
    return {
        "n_boot": int(len(aucs)), "ci_level": YPERM_CI_LEVEL, "method": "game-clustered bootstrap SE normal approx",
        "z_critical": z_crit,
        "auc_point": float(point_auc), "auc_sd": auc_sd,
        "auc_ci_low": float(point_auc - z_crit * auc_sd), "auc_ci_high": float(point_auc + z_crit * auc_sd),
        "r2_point": float(point_r2), "r2_sd": r2_sd,
        "r2_ci_low": float(point_r2 - z_crit * r2_sd), "r2_ci_high": float(point_r2 + z_crit * r2_sd),
    }


def yperm_valid_gate(metric, relative_to_g, s_vs_yperm):
    """Relative label-validity gate: permuted labels must be far below G and destroy S's signal (Review 45 change 1).

    An absolute AUC point/CI gate is invalid for a model-based permutation control because a random smooth function of
    the 1014 features itself correlates with the outcome on validation; only the gap to G and to S distinguishes real
    label leakage from a random-feature null fit.
    """
    far_below_g = bool(relative_to_g["r2_gain"] <= -0.05 and relative_to_g["auc_gain"] <= -0.05)
    signal_destroyed = bool(s_vs_yperm["r2_gain"] >= 0.01 and s_vs_yperm["auc_gain"] >= 0.01
                             and s_vs_yperm["r2_ci_low"] > 0 and s_vs_yperm["auc_ci_low"] > 0)
    return bool(metric["val_r2"] <= 0.005 and far_below_g and signal_destroyed)


def initial_epoch_permutation(train_idx, seed):
    """The epoch-1 deterministic row order shared by S and S_ft (RandomState(seed).permutation(train_idx))."""
    return np.random.RandomState(seed).permutation(train_idx)


def mlp_params(width, h1, h2=256):
    return (width * h1 + h1) + (h1 * h2 + h2) + (h2 + 1)


def peak_rss_mb():
    try:
        import ctypes
        from ctypes import wintypes
        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
        counters = PROCESS_MEMORY_COUNTERS()
        counters.cb = ctypes.sizeof(counters)
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        fn = psapi.GetProcessMemoryInfo if hasattr(psapi, "GetProcessMemoryInfo") else kernel.K32GetProcessMemoryInfo
        fn.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESS_MEMORY_COUNTERS), wintypes.DWORD]
        fn.restype = wintypes.BOOL
        if not fn(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
            return None
        return counters.PeakWorkingSetSize / 2 ** 20
    except Exception:
        return None


def load_pool(pack, names, kept_cols, games_limit=0, verbose=True):
    manifest = ares_data.open_pack(pack)
    if int(manifest["obsSize"]) != len(names):
        raise SystemExit("type probe: pack obsSize %d != names length %d" % (manifest["obsSize"], len(names)))
    types = sorted(manifest["types"].keys())
    meta = []
    for t in types:
        d = ares_data.open_packed_type(pack, t, manifest)
        require_type_keys(d, t)
        keep = np.asarray(d["keep"], dtype=bool)
        idx = np.flatnonzero(keep)
        meta.append([t, d, idx])
    if games_limit:
        all_games = np.unique(np.concatenate([np.asarray(d["game"])[idx] for _, d, idx in meta]))
        wanted = np.sort(all_games)[:games_limit]
        for item in meta:
            t, d, idx = item
            item[2] = idx[np.isin(np.asarray(d["game"])[idx], wanted)]
    total = int(sum(len(idx) for _, _, idx in meta))
    if total == 0:
        raise SystemExit("type probe: no kept rows after filtering")
    if verbose:
        print("[TYPE] loading %d kept rows across %d types into masked 1014-col float16" % (total, len(types)), flush=True)
    masked = np.empty((total, len(kept_cols)), dtype=np.float16)
    labels = {k: [] for k in ("game", "seat", "round", "step", "margin")}
    type_idx = []
    offset = 0
    for ti, (t, d, idx) in enumerate(meta):
        if len(idx) == 0:
            continue
        rows = d["obs"].take(idx)
        if not np.isfinite(rows).all():
            raise SystemExit("type probe: non-finite observation in %s" % t)
        chunk = rows[:, kept_cols].astype(np.float16)
        masked[offset:offset + len(idx)] = chunk
        offset += len(idx)
        for key in labels:
            labels[key].append(np.asarray(d[key])[idx])
        type_idx.append(np.full(len(idx), ti, dtype=np.int16))
        del rows, chunk
    if offset != total:
        raise SystemExit("type probe: loaded %d rows, expected %d" % (offset, total))
    lab = {k: np.concatenate(v) for k, v in labels.items()}
    game = np.asarray(lab["game"], dtype=np.uint64)
    if not np.isfinite(lab["margin"]).all():
        raise SystemExit("type probe: non-finite margin labels")
    y = np.clip(np.asarray(lab["margin"], dtype=np.float32) / 20.0, -3.0, 3.0).astype(np.float32)
    data = {"masked": masked, "y": y, "game": game, "seat": np.asarray(lab["seat"], dtype=np.int16),
            "round": np.asarray(lab["round"], dtype=np.int16), "step": np.asarray(lab["step"], dtype=np.int32),
            "type": np.concatenate(type_idx), "types": types, "total": total}
    validation = tp.is_validation_game(game, 0.1)
    train_idx = np.flatnonzero(~validation)
    val_idx = np.flatnonzero(validation)
    check_split_overlap(game, train_idx, val_idx)
    validate_locked_counts(total, int(len(np.unique(game))), len(train_idx), len(val_idx), games_limit)
    data["validation"] = validation
    data["train_idx"] = train_idx
    data["val_idx"] = val_idx
    data["type_index"] = {name: i for i, name in enumerate(types)}
    return data


def scale_vector(masked, train_idx, seed=34001):
    rng = np.random.default_rng(seed + 11)
    pick = rng.choice(train_idx, size=min(200_000, len(train_idx)), replace=False)
    train_mask = np.zeros(len(masked), dtype=bool)
    train_mask[np.asarray(train_idx, dtype=np.int64)] = True
    if not train_mask[pick].all():
        raise SystemExit("type probe: max99 sample is not train-only")
    sample = masked[pick].astype(np.float32)
    vals = np.abs(sample)
    std = np.percentile(vals, 99.9, axis=0).astype(np.float32)
    std = np.where(std < 1e-6, 1.0, std).astype(np.float32)
    if not np.isfinite(std).all() or np.any(std <= 0):
        raise SystemExit("type probe: invalid max99 std vector")
    return std


def make_model(width, h1, seed, device, init_state=None):
    import torch
    import torch.nn as nn
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)

    class Net(nn.Module):
        def __init__(self):
            super().__init__()
            self.w1 = nn.Linear(width, h1)
            self.w2 = nn.Linear(h1, 256)
            self.w3 = nn.Linear(256, 1)

        def forward(self, x):
            return self.w3(torch.relu(self.w2(torch.relu(self.w1(x))))).squeeze(-1)

    model = Net().to(device)
    if init_state is not None:
        model.load_state_dict({k: v.clone() for k, v in init_state.items()})
    return model


def predict_all(model, x, idx, batch, device, std):
    import torch
    model.eval()
    blk = 1 << 14
    out = np.empty(len(idx), dtype=np.float32)
    vb = np.asarray(idx, dtype=np.int64)
    with torch.no_grad():
        for s in range(0, len(idx), blk):
            take = vb[s:s + blk]
            xb = torch.from_numpy(np.asarray(x[take], dtype=np.float32) / std).to(device)
            out[s:s + blk] = model(xb).cpu().numpy()
    if not np.isfinite(out).all():
        raise SystemExit("type probe: non-finite predictions")
    return out


def train_arm(masked, y, train_idx, hidden, seed, device, batch=4096, epochs=4, max_steps=None,
              init_state=None, final_only=True):
    """Final-epoch weights only (no validation selection); deterministic epoch permutations; grad clip 5.0."""
    import torch
    import torch.nn as nn
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False
    model = make_model(masked.shape[1], hidden[0], seed, device, init_state=init_state).to(device)
    n_params = int(sum(p.numel() for p in model.parameters()))
    expected = 1_302_017 if hidden[0] == 1024 else 651_265
    if n_params != expected:
        raise SystemExit("type probe: params %d != expected %d" % (n_params, expected))
    if init_state is not None:
        state0 = model.state_dict()
        for key, value in init_state.items():
            if not torch.equal(state0[key], value.to(device)):
                raise SystemExit("type probe: S_ft initial weights differ from G final state on %s" % key)
    opt = torch.optim.Adam(model.parameters(), lr=1e-3, weight_decay=1e-3)
    loss_fn = nn.MSELoss()
    yt = torch.from_numpy(np.asarray(y, dtype=np.float32))
    order_rng = np.random.RandomState(seed)
    steps_total = 0
    last_loss = None
    n_epochs = epochs if max_steps is None else max(epochs, 1000)
    for epoch in range(n_epochs):
        perm = order_rng.permutation(train_idx)
        model.train()
        steps = math.ceil(len(train_idx) / batch)
        for b in range(steps):
            if max_steps is not None and steps_total >= max_steps:
                break
            take = perm[b * batch:(b + 1) * batch]
            if len(take) < 2:
                break
            xb = torch.from_numpy(np.asarray(masked[take], dtype=np.float32)).to(device)
            yb = yt[take].to(device)
            opt.zero_grad()
            loss = loss_fn(model(xb), yb)
            if not torch.isfinite(loss):
                raise SystemExit("type probe: non-finite training loss")
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            opt.step()
            last_loss = float(loss.detach())
            steps_total += 1
        if max_steps is not None and steps_total >= max_steps:
            break
    if max_steps is not None and steps_total != max_steps:
        raise SystemExit("type probe: max_steps %d reached only %d steps" % (max_steps, steps_total))
    state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
    return model, state, n_params, steps_total, last_loss


def metrics_pair(val_games, y_val, pred, base, base_seed):
    boot = hp.cluster_bootstrap(val_games, y_val, pred, base, 200, base_seed + 9000)
    boot["halves"] = hp.half_gains(val_games, y_val, pred, base, base_seed)
    for key in ("r2_gain", "r2_ci_low", "r2_ci_high", "auc_gain", "auc_ci_low", "auc_ci_high"):
        if not np.isfinite(boot[key]):
            raise SystemExit("type probe: non-finite bootstrap metric %s" % key)
    for half in ("a", "b"):
        if not np.isfinite(boot["halves"][half]["r2_gain"]) or not np.isfinite(boot["halves"][half]["auc_gain"]):
            raise SystemExit("type probe: non-finite half metric")
    return boot


def positive_gain(g, primary=False):
    if primary:
        base = g["r2_gain"] >= 0.005 and g["auc_gain"] >= 0.002
    else:
        base = g["r2_gain"] > 0 and g["auc_gain"] > 0
    halves = all(g["halves"][h]["r2_gain"] > 0 and g["halves"][h]["auc_gain"] > 0 for h in ("a", "b"))
    return bool(base and g["r2_ci_low"] > 0 and g["auc_ci_low"] > 0 and halves)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", default="C:/ares/pack/cycle8")
    parser.add_argument("--names", default="D:/ares/tmp/names_2026-12a.json")
    parser.add_argument("--out", default="C:/ares/tmp/coplan14/type_probe.json")
    parser.add_argument("--menus", default="PERFORM_BLUE_ACTION,BUILD_CARD")
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--batch", type=int, default=4096)
    parser.add_argument("--seeds", default="34001,34002")
    parser.add_argument("--games-limit", type=int, default=0, help="smoke only")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    smoke = args.games_limit > 0
    ensure_output_available(args.out, args.overwrite)
    if not os.path.exists(args.names):
        raise SystemExit("type probe: names file not found")
    names = json.load(open(args.names, encoding="utf-8"))
    hand_cols, kept_cols = resolve_columns(names)
    seeds = [int(s) for s in args.seeds.split(",") if s.strip()]
    menus = [m.strip() for m in args.menus.split(",") if m.strip()]
    for m in menus:
        if m not in MENUS:
            raise SystemExit("type probe: unknown menu %s" % m)
    import torch
    device_name = "cuda" if torch.cuda.is_available() else "cpu"
    device = torch.device(device_name)
    t0 = time.time()
    data = load_pool(args.pack, names, kept_cols, games_limit=args.games_limit)
    std = scale_vector(data["masked"], data["train_idx"], seed=34001)
    masked = data["masked"]
    y = data["y"]
    all_train = np.asarray(data["train_idx"], dtype=np.int64)
    menu_rows = {}
    for m in menus:
        tix = data["type_index"][m]
        m_train = np.flatnonzero((data["type"] == tix) & (~data["validation"]))
        m_val = np.flatnonzero((data["type"] == tix) & data["validation"])
        if len(m_train) == 0 or len(m_val) == 0:
            raise SystemExit("type probe: menu %s has no rows" % m)
        if not smoke:
            exp = EXPECTED[m]
            if len(m_train) + len(m_val) != exp["kept"] or len(m_train) != exp["train"] or len(m_val) != exp["val"]:
                raise SystemExit("type probe: %s counts train %d val %d != locked %d/%d"
                                 % (m, len(m_train), len(m_val), exp["train"], exp["val"]))
            if len(np.unique(data["game"][m_val])) != exp["val_games"]:
                raise SystemExit("type probe: %s val games mismatch" % m)
        menu_rows[m] = {"train": m_train, "val": m_val}
    if not smoke and (len(all_train) < 10_000 or len(data["val_idx"]) < 1_000):
        raise SystemExit("type probe: too few rows")
    print("[TYPE] loaded %d rows / %d games; masked 1014 cols; split train %d / val %d; device %s; load+scale %.1fs; "
          "peak RSS %.0f MB" % (data["total"], len(np.unique(data["game"])), len(all_train), len(data["val_idx"]),
                                device_name, time.time() - t0, peak_rss_mb() or 0), flush=True)
    steps_all_epoch = math.ceil(len(all_train) / args.batch)
    total_steps_G = args.epochs * steps_all_epoch
    results = {
        "pack": args.pack, "smoke": smoke, "seeds": seeds, "epochs": args.epochs, "batch": args.batch,
        "rows": int(data["total"]), "train_rows": int(len(all_train)), "val_rows": int(len(data["val_idx"])),
        "games": int(len(np.unique(data["game"]))), "device": device_name,
        "shared_scale_std_sha": None, "menus": {},
    }
    # Train menu-independent G / G_cap ONCE per seed, evaluate both menus; store final G state for S_ft.
    g_preds = {s: {} for s in seeds}
    gcap_preds = {s: {} for s in seeds}
    g_states = {}
    for seed in seeds:
        for arm, hidden in (("G", (512, 256)), ("G_cap", (1024, 256))):
            t1 = time.time()
            model, state, nparams, steps_done, loss = train_arm(masked, y, all_train, hidden, seed, device,
                                                                batch=args.batch, epochs=args.epochs)
            per_menu = {}
            for m in menus:
                pv = predict_all(model, masked, menu_rows[m]["val"], args.batch, device, std)
                per_menu[m] = pv
            if arm == "G":
                g_states[seed] = state
                for m in menus:
                    g_preds[seed][m] = per_menu[m]
            else:
                for m in menus:
                    gcap_preds[seed][m] = per_menu[m]
            results["menus"].setdefault("_shared", {})[f"{arm}_{seed}"] = {
                "params": nparams, "steps": steps_done, "last_train_loss": loss, "seconds": round(time.time() - t1, 1)}
            print("[TYPE] %-7s seed %d params %d steps %d val eval both menus (%.1fs)"
                  % (arm, seed, nparams, steps_done, time.time() - t1), flush=True)
        del model
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    # per-menu arms
    for order, m in enumerate(menus):
        m_train = menu_rows[m]["train"]
        m_val = menu_rows[m]["val"]
        y_val = y[m_val]
        val_games = data["game"][m_val]
        menu_result = {"train_rows": int(len(m_train)), "val_rows": int(len(m_val)),
                       "val_games": int(len(np.unique(val_games))), "seeds": {}}
        steps_M = math.ceil(len(m_train) / args.batch)
        steps_S = args.epochs * steps_M
        for seed in seeds:
            base_seed = 34000 + order * 10 + (seed % 100)
            preds = {"G": g_preds[seed][m], "G_cap": gcap_preds[seed][m]}

            # S specialist, 4 epochs
            t1 = time.time()
            model_s, state_s, n_s, steps_s, loss_s = train_arm(
                masked, y, m_train, (512, 256), seed, device, batch=args.batch, epochs=args.epochs)
            preds["S"] = predict_all(model_s, masked, m_val, args.batch, device, std)
            # G_matched equal-total-budget random-mix composition control
            g_matched_rows = matched_subset_rows(all_train, data["validation"], len(m_train), 34078 + order)
            model_m, _, n_m, _, loss_m = train_arm(
                masked, y, g_matched_rows, (512, 256), seed, device, batch=args.batch, epochs=args.epochs)
            preds["G_matched"] = predict_all(model_m, masked, m_val, args.batch, device, std)
            mix_types = {}
            for tname, tidx in data["type_index"].items():
                cnt = int(np.sum(data["type"][g_matched_rows] == tidx))
                if cnt:
                    mix_types[tname] = cnt
            # S_yperm label validity control
            y_perm, _ = permute_train_labels(y, m_train, m_val, 34778 + order)
            model_y, _, _, _, loss_y = train_arm(
                masked, y_perm, m_train, (512, 256), seed, device, batch=args.batch, epochs=args.epochs)
            preds["S_yperm"] = predict_all(model_y, masked, m_val, args.batch, device, std)
            # S_steps exact total_steps_G steps on menu rows
            model_st, _, _, steps_st, loss_st = train_arm(
                masked, y, m_train, (512, 256), seed, device, batch=args.batch, epochs=args.epochs,
                max_steps=total_steps_G)
            preds["S_steps"] = predict_all(model_st, masked, m_val, args.batch, device, std)
            # S_ft warm start from G's final state (deep copy), fresh Adam, 1 epoch in S's epoch-1 order
            g_state_copy = {k: v.clone() for k, v in g_states[seed].items()}
            model_ft, _, _, steps_ft, loss_ft = train_arm(
                masked, y, m_train, (512, 256), seed, device, batch=args.batch, epochs=1,
                init_state=g_state_copy)
            # G state untouched check
            for key, value in g_states[seed].items():
                if not torch.equal(value, g_state_copy[key]):
                    raise SystemExit("type probe: S_ft mutated the saved G state")
            preds["S_ft"] = predict_all(model_ft, masked, m_val, args.batch, device, std)
            # G_short: all rows, same total steps as S (from G's deterministic first-epoch order prefix)
            model_sh, _, n_sh, steps_sh, loss_sh = train_arm(
                masked, y, all_train, (512, 256), seed, device, batch=args.batch, epochs=1,
                max_steps=steps_S)
            preds["G_short"] = predict_all(model_sh, masked, m_val, args.batch, device, std)

            arm_metrics = {}
            param_table = {"G": 651265, "G_cap": 1302017, "G_matched": 651265, "S": 651265,
                           "S_yperm": 651265, "S_steps": 651265, "S_ft": 651265, "G_short": 651265}
            for arm, pred in preds.items():
                arm_metrics[arm] = {"params": param_table[arm],
                                    "val_r2": hp.r2_score_weighted(y_val, pred),
                                    "val_auc": hp.auc_weighted(pred, hp.auc_labels(y_val))}
                for v in (arm_metrics[arm]["val_r2"], arm_metrics[arm]["val_auc"]):
                    if not np.isfinite(v):
                        raise SystemExit("type probe: non-finite metric for %s" % arm)
            comps = {}
            for ctrl in ("G_cap", "G_matched", "G_short"):
                comps["S_vs_" + ctrl] = metrics_pair(val_games, y_val, preds["S"], preds[ctrl], base_seed)
            comps["S_vs_G"] = metrics_pair(val_games, y_val, preds["S"], preds["G"], base_seed)
            comps["S_yperm_vs_G"] = metrics_pair(val_games, y_val, preds["S_yperm"], preds["G"], base_seed)
            comps["S_vs_S_yperm"] = metrics_pair(val_games, y_val, preds["S"], preds["S_yperm"], base_seed)
            # diagnostics vs G and vs controls
            diag = {}
            for arm in ("S_steps", "S_ft"):
                diag[arm] = {
                    "vs_G": metrics_pair(val_games, y_val, preds[arm], preds["G"], base_seed),
                    "vs_G_cap": metrics_pair(val_games, y_val, preds[arm], preds["G_cap"], base_seed),
                    "vs_G_matched": metrics_pair(val_games, y_val, preds[arm], preds["G_matched"], base_seed),
                    "vs_G_short": metrics_pair(val_games, y_val, preds[arm], preds["G_short"], base_seed),
                }
                diag[arm]["clean_gain"] = all(positive_gain(diag[arm]["vs_" + c]) for c in ("G", "G_cap", "G_matched", "G_short"))
            yperm_metric = arm_metrics["S_yperm"]
            yperm_relative = comps["S_yperm_vs_G"]
            yperm_null_ci = absolute_cluster_ci(val_games, y_val, preds["S_yperm"], 200, base_seed + 7000)
            yperm_valid = yperm_valid_gate(yperm_metric, yperm_relative, comps["S_vs_S_yperm"])
            criteria = {
                "S_vs_G": positive_gain(comps["S_vs_G"], primary=True),
                "S_vs_G_cap": positive_gain(comps["S_vs_G_cap"]),
                "S_vs_G_matched": positive_gain(comps["S_vs_G_matched"]),
                "S_vs_G_short": positive_gain(comps["S_vs_G_short"]),
                "S_yperm_valid": yperm_valid,
            }
            go = bool(all(criteria.values()))
            seed_result = {
                "arms": arm_metrics, "comparisons": comps, "criteria": criteria, "go": go,
                "yperm_thresholds": {"abs_r2_max": 0.005, "vs_g_max": -0.05, "s_minus_yperm_min": 0.01,
                                     "invalid_if": "R2>0.005 or S_yperm-G>-0.05 on either metric or S-S_yperm<+0.01 "
                                                   "or S-S_yperm CI low<=0 (relative label-validity gate)"},
                "yperm_null_ci": yperm_null_ci,
                "diagnostics": diag,
                "steps": {"S": int(steps_s), "G_short": int(steps_sh), "S_steps": int(steps_st), "S_ft": int(steps_ft),
                          "G_4epoch": int(total_steps_G)},
                "G_matched_composition": mix_types,
                "G_matched_menu_rows": int(int(mix_types.get(m, 0))),
                "seconds": round(time.time() - t1, 1),
            }
            menu_result["seeds"][str(seed)] = seed_result
            print("[TYPE] %s seed %d: G R2 %.5f AUC %.5f | S R2 %.5f AUC %.5f | S-G R2 %+.5f [%+.5f,%+.5f] AUC %+.5f "
                  "[%+.5f,%+.5f] | S-G_cap R2 %+.5f | S-G_matched R2 %+.5f | S-G_short R2 %+.5f | S_yperm AUC %.5f "
                  "nullCI [%.4f,%.4f] S-S_yperm R2 %+.5f AUC %+.5f valid %s | GO %s"
                  % (m, seed, arm_metrics["G"]["val_r2"], arm_metrics["G"]["val_auc"],
                     arm_metrics["S"]["val_r2"], arm_metrics["S"]["val_auc"],
                     comps["S_vs_G"]["r2_gain"], comps["S_vs_G"]["r2_ci_low"], comps["S_vs_G"]["r2_ci_high"],
                     comps["S_vs_G"]["auc_gain"], comps["S_vs_G"]["auc_ci_low"], comps["S_vs_G"]["auc_ci_high"],
                     comps["S_vs_G_cap"]["r2_gain"], comps["S_vs_G_matched"]["r2_gain"],
                     comps["S_vs_G_short"]["r2_gain"], arm_metrics["S_yperm"]["val_auc"],
                     yperm_null_ci["auc_ci_low"], yperm_null_ci["auc_ci_high"],
                     comps["S_vs_S_yperm"]["r2_gain"], comps["S_vs_S_yperm"]["auc_gain"], yperm_valid, go), flush=True)
            del model_s, model_m, model_y, model_st, model_ft, model_sh
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        # validity void check (full run)
        if not smoke:
            if any(not menu_result["seeds"][str(s)]["criteria"]["S_yperm_valid"] for s in seeds):
                results["menus"][m] = menu_result
                results["verdict"] = "VOID"
                results["void_reason"] = "S_yperm validity failed (label/pipeline defect)"
                results["seconds"] = round(time.time() - t0, 1)
                os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
                with open(args.out, "w", encoding="utf-8") as handle:
                    json.dump(results, handle, indent=1)
                print("[TYPE] VOID: S_yperm validity failed on %s" % m, flush=True)
                raise SystemExit(2)
        menu_go = all(menu_result["seeds"][str(s)]["go"] for s in seeds) if not smoke else None
        menu_result["go"] = menu_go
        results["menus"][m] = menu_result
    report = results
    report["smoke"] = smoke
    if smoke:
        report["verdict"] = "SMOKE"
    else:
        any_go = any(results["menus"][m].get("go") for m in menus)
        report["verdict"] = "GO" if any_go else "NO-GO"
    report["peak_rss_mb"] = peak_rss_mb()
    report["cuda_peak_mb"] = (torch.cuda.max_memory_allocated() / 2 ** 20) if torch.cuda.is_available() else 0.0
    report["seconds"] = round(time.time() - t0, 1)
    import hashlib
    report["shared_scale_std_sha"] = hashlib.sha256(std.astype(np.float32).tobytes()).hexdigest()[:16]
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=1)
    print("[TYPE] verdict %s; per-menu GO %s; seconds %.1f; peak RSS %.0f MB; cuda peak %.0f MB"
          % (report["verdict"], {m: results["menus"][m].get("go") for m in menus}, report["seconds"],
             report["peak_rss_mb"] or 0, report["cuda_peak_mb"]), flush=True)


if __name__ == "__main__":
    main()
