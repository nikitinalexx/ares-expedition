"""Round 26 torch-free held-out game-disjoint pilot screen for the clip-aware score-twin value member.

Valid report written for CUE_TWIN_GO (exit 0) or CUE_TWIN_FILTER_REJECT (exit 3); any validity/hash/schema/sampling/internal
failure is VOID (exit 1, no valid report, no temp left, existing sentinel untouched).
"""
import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cue_twin_common as common  # noqa: E402
import decision_audit_common as audit  # noqa: E402

RUN_DIR = common.RUN_DIR
PARENT_MODELS = common.PARENT_MODELS
PACKS = common.PACKS
NAMES = common.NAMES
ROWS_PER_TYPE = common.ROWS_PER_TYPE
SEED = common.SEED
CUE_BOOT_SEED = common.CUE_BOOT_SEED
FIT_BOOT_SEED = common.FIT_BOOT_SEED
BOOT_N = common.BOOT_N
HELDOUT_FRACTION = common.HELDOUT_FRACTION
SERIES_NAMES = ("parent_value_1", "parent_value_2", "parent_value_3", "candidate_value_3",
                "parent_trio", "candidate_trio")
FIT_SERIES = ("parent_value_3", "candidate_value_3", "parent_trio", "candidate_trio")
FIT_SCOPE_TEXT = (
    "10 cue types (%s); PICK_PHASE/MULLIGAN excluded dedicated critics; "
    "SELL_CARDS absent under sell=false; 400 rows/type = 4000 rows/pack, 8000 rows pooled"
    % ",".join(common.CUE_TYPES))


class ScreenVoid(Exception):
    def __init__(self, condition, message):
        super().__init__(message)
        self.condition = condition


def _void(condition, message):
    raise ScreenVoid(condition, message)


def _norm(value):
    return os.path.normpath(value).replace("\\", "/")


def validate_cli_args(args):
    try:
        out = common.check_coplan26_out(args.out)
    except SystemExit as error:
        raise ScreenVoid("V_cli_args_paths_out", str(error))
    if _norm(args.candidate).lower() != _norm(RUN_DIR).lower():
        raise ScreenVoid("V_cli_args_paths_out", "candidate must be %s, got %s" % (RUN_DIR, args.candidate))
    if _norm(args.parent_models).lower() != _norm(PARENT_MODELS).lower():
        raise ScreenVoid("V_cli_args_paths_out", "parent-models must be %s" % PARENT_MODELS)
    packs = [p.strip() for p in str(args.packs).split(",")]
    if [ _norm(p).lower() for p in packs ] != [ _norm(p).lower() for p in PACKS ]:
        raise ScreenVoid("V_cli_args_paths_out", "packs must be exactly %s,%s" % PACKS)
    if _norm(args.names).lower() != _norm(NAMES).lower():
        raise ScreenVoid("V_cli_args_paths_out", "names must be %s" % NAMES)
    if int(args.rows_per_type) != ROWS_PER_TYPE or int(args.seed) != SEED \
            or int(args.boot_seed) != CUE_BOOT_SEED:
        raise ScreenVoid("V_cli_args_paths_out", "locked values rows-per-type=400 seed=46110 boot-seed=46120")
    for path in (out, out + ".log", out + ".log.meta.json"):
        if os.path.exists(path):
            raise ScreenVoid("V_cli_args_paths_out", "output/log/meta exists (refusing overwrite): %s" % path)
    return out, out + ".log", out + ".log.meta.json"


def _load_npz_lab(pack, t):
    path = os.path.join(pack, t + ".lab.npz")
    if not os.path.exists(path):
        _void("V_packs_manifest", "missing lab file %s" % path)
    try:
        with np.load(path, mmap_mode="r") as lab:
            for key in ("keep", "margin", "outcome", "game"):
                if key not in lab.files:
                    _void("V_packs_manifest", "lab %s lacks %s" % (path, key))
            keep = np.asarray(lab["keep"], dtype=bool)
            margin = np.asarray(lab["margin"], dtype=np.float64)
            outcome = np.asarray(lab["outcome"], dtype=np.float64)
            game = np.asarray(lab["game"], dtype=np.uint64)
    except ScreenVoid:
        raise
    except Exception as error:
        _void("V_packs_manifest", "cannot read lab %s: %s" % (path, error))
    return keep, margin, outcome, game


def sample_pack_data(pack_path, pack_name, rng, expected_per_type_heldout=None):
    try:
        manifest = common.validate_pack_manifest(pack_path)
        heldout_info = common.heldout_counts_from_pack(pack_path)
    except common.ValidationError as error:
        _void("V_packs_manifest", "%s: %s" % (pack_name, error))
    total_heldout = int(heldout_info["heldout_rows"])
    if expected_per_type_heldout is not None and total_heldout != int(expected_per_type_heldout):
        _void("V_heldout_split_proof", "pack %s heldout rows %d != expected %r"
              % (pack_name, total_heldout, expected_per_type_heldout))
    types_data = {}
    for t in common.CUE_TYPES:
        info = manifest.get("types", {}).get(t)
        if not isinstance(info, dict) or int(info.get("rows", 0)) <= 0:
            _void("V_packs_manifest", "missing/empty cue type %s in %s" % (t, pack_name))
        keep, margin, outcome, game = _load_npz_lab(pack_path, t)
        if len(keep) != int(info["rows"]) or len(game) != len(keep) or len(margin) != len(keep) \
                or len(outcome) != len(keep):
            _void("V_packs_manifest", "lab length mismatch %s/%s" % (pack_name, t))
        eligible = np.flatnonzero(keep & common.heldout_mask(game, HELDOUT_FRACTION))
        if len(eligible) < ROWS_PER_TYPE:
            _void("V_sampling", "heldout eligible %s/%s %d < 400" % (pack_name, t, len(eligible)))
        if len(eligible) > ROWS_PER_TYPE:
            chosen = np.sort(rng.choice(eligible, size=ROWS_PER_TYPE, replace=False))
        else:
            chosen = eligible
        if len(chosen) != ROWS_PER_TYPE:
            _void("V_sampling", "sampled %s/%s %d != 400" % (pack_name, t, len(chosen)))
        if not np.all(common.heldout_mask(game[chosen], HELDOUT_FRACTION)):
            _void("V_sampling", "sampled non-heldout row %s/%s" % (pack_name, t))
        obs_path = os.path.join(pack_path, t + ".obs.f16")
        if not os.path.exists(obs_path):
            _void("V_packs_manifest", "missing obs file %s" % obs_path)
        try:
            obs_mem = np.memmap(obs_path, dtype="<f2", mode="r", shape=(int(info["rows"]), common.OBS_SIZE))
            obs_sel = np.asarray(obs_mem[chosen], dtype=np.float32)
            del obs_mem
        except Exception as error:
            _void("V_finite_inputs", "cannot read obs %s/%s: %s" % (pack_name, t, error))
        if not np.isfinite(obs_sel).all():
            _void("V_finite_inputs", "non-finite obs in %s/%s" % (pack_name, t))
        m_val = np.asarray(margin[chosen], dtype=np.float64)
        o_val = np.asarray(outcome[chosen], dtype=np.float64)
        g_val = np.asarray(game[chosen], dtype=np.uint64)
        if not (np.isfinite(m_val).all() and np.isfinite(o_val).all()):
            _void("V_finite_inputs", "non-finite margin/outcome in %s/%s" % (pack_name, t))
        if not np.all(g_val > 0):
            _void("V_sampling", "non-positive game id in %s/%s" % (pack_name, t))
        types_data[t] = {"obs": obs_sel, "margin": m_val, "outcome": o_val, "game": g_val}
    total = sum(len(types_data[t]["obs"]) for t in common.CUE_TYPES)
    if total != len(common.CUE_TYPES) * ROWS_PER_TYPE:
        _void("V_sampling", "pack %s rows %d != 4000" % (pack_name, total))
    if expected_per_type_heldout is None:
        pass
    for t in common.CUE_TYPES:
        if int(heldout_info["per_type"].get(t, -1)) < ROWS_PER_TYPE:
            _void("V_heldout_split_proof", "per-type heldout %s/%s < 400" % (pack_name, t))
    if expected_per_type_heldout is not None:
        pass
    return {
        "manifest": manifest,
        "manifest_sha256": common.file_sha256(os.path.join(pack_path, "manifest.json")),
        "types": types_data,
        "per_type_heldout_counts": heldout_info["per_type"],
        "heldout_rows": total_heldout,
        "heldout_games": heldout_info["heldout_games"],
        "rows": total,
    }


def _concat_pack(pack_data):
    obs = np.concatenate([pack_data["types"][t]["obs"] for t in common.CUE_TYPES], axis=0)
    margin = np.concatenate([pack_data["types"][t]["margin"] for t in common.CUE_TYPES], axis=0)
    outcome = np.concatenate([pack_data["types"][t]["outcome"] for t in common.CUE_TYPES], axis=0)
    game = np.concatenate([pack_data["types"][t]["game"] for t in common.CUE_TYPES], axis=0)
    return obs, margin, outcome, game


def _forward(params, obs):
    pred = audit.forward_value(params, audit.VALUE_CLIP, obs) * 20.0
    pred = np.asarray(pred, dtype=np.float64)
    if pred.shape != (len(obs),) or not np.isfinite(pred).all():
        _void("V_internal_bootstrap", "non-finite/wrong-shape critic prediction")
    return pred


def base_predictions(models, obs):
    p1 = _forward(models["parent_value_1"]["params"], obs)
    p2 = _forward(models["parent_value_2"]["params"], obs)
    p3 = _forward(models["parent_value_3"]["params"], obs)
    c3 = _forward(models["candidate_value_3"]["params"], obs)
    return {
        "parent_value_1": p1, "parent_value_2": p2, "parent_value_3": p3,
        "candidate_value_3": c3,
        "parent_trio": (p1 + p2 + p3) / 3.0,
        "candidate_trio": (p1 + p2 + c3) / 3.0,
    }


def _ratio_bootstrap_from_idx(sums_list, counts, idx):
    out = []
    for sums in sums_list:
        vals = np.empty(len(idx), dtype=np.float64)
        for start in range(0, len(idx), 100):
            ii = idx[start:start + 100]
            denom = np.sum(counts[ii], axis=1)
            if np.any(denom <= 0):
                _void("V_internal_bootstrap", "zero bootstrap denominator")
            vals[start:start + 100] = np.sum(sums[ii], axis=1) / denom
        if not np.isfinite(vals).all():
            _void("V_internal_bootstrap", "non-finite cue bootstrap")
        out.append((float(np.sum(sums) / np.sum(counts)),
                    float(np.percentile(vals, 2.5, method="linear")),
                    float(np.percentile(vals, 97.5, method="linear"))))
    return out


def cue_audit(pack_bases, models):
    cues = common.cue_table()
    cue_rng = np.random.default_rng(CUE_BOOT_SEED)
    results = {}
    expected = {}
    pack_names = list(common.PACK_NAMES)
    for pn in pack_names:
        base = pack_bases[pn]
        obs, margin, games = base["obs"], base["margin"], base["game"]
        pred = base["preds"]
        expected[pn] = {
            "own_mean": float(np.mean(np.clip(margin + 1.0, -common.CLIP_BOUNDS, common.CLIP_BOUNDS)
                                       - np.clip(margin, -common.CLIP_BOUNDS, common.CLIP_BOUNDS))),
            "op_mean": float(np.mean(np.clip(margin - 1.0, -common.CLIP_BOUNDS, common.CLIP_BOUNDS)
                                      - np.clip(margin, -common.CLIP_BOUNDS, common.CLIP_BOUNDS))),
            "saturated_fraction": float(np.mean(np.abs(margin) >= common.CLIP_BOUNDS)),
            "rows": len(margin),
        }
    for cue in cues:
        cid = cue["id"]
        results[cid] = {}
        idx = cue["idx"]
        for pn in pack_names:
            base = pack_bases[pn]
            obs, games = base["obs"], base["game"]
            if cue.get("eligible") == "base_lt_0.5":
                mask = obs[:, idx] < 0.5
            else:
                mask = np.ones(len(obs), dtype=bool)
            n_rows = int(mask.sum())
            n_games = int(len(np.unique(games[mask]))) if n_rows else 0
            if n_rows < 100 or n_games < 20:
                results[cid][pn] = {"n_rows": n_rows, "n_games": n_games, "clusters_G": n_games,
                                    "status": "insufficient_rows", "series": None}
                continue
            pert = obs[mask].copy()
            pert[:, idx] += np.float32(cue["delta_obs"])
            pred_pert = {
                "parent_value_1": _forward(models["parent_value_1"]["params"], pert),
                "parent_value_2": _forward(models["parent_value_2"]["params"], pert),
                "parent_value_3": _forward(models["parent_value_3"]["params"], pert),
                "candidate_value_3": _forward(models["candidate_value_3"]["params"], pert),
            }
            pred_pert["parent_trio"] = (pred_pert["parent_value_1"] + pred_pert["parent_value_2"]
                                        + pred_pert["parent_value_3"]) / 3.0
            pred_pert["candidate_trio"] = (pred_pert["parent_value_1"] + pred_pert["parent_value_2"]
                                           + pred_pert["candidate_value_3"]) / 3.0
            deltas = {name: pred_pert[name] - base["preds"][name][mask] for name in SERIES_NAMES}
            for name in SERIES_NAMES:
                if not np.isfinite(deltas[name]).all():
                    _void("V_internal_bootstrap", "non-finite cue delta")
            gsub = games[mask]
            uniq, inv = np.unique(gsub, return_inverse=True)
            counts = np.bincount(inv, minlength=len(uniq)).astype(np.float64)
            sums_list = [np.bincount(inv, weights=deltas[name], minlength=len(uniq)).astype(np.float64)
                         for name in SERIES_NAMES]
            idx_boot = cue_rng.integers(0, len(uniq), size=(BOOT_N, len(uniq)))
            stats = _ratio_bootstrap_from_idx(sums_list, counts, idx_boot)
            series = {}
            for name, (mean, lo, hi) in zip(SERIES_NAMES, stats):
                series[name] = {"mean": mean, "ci_low": lo, "ci_high": hi}
            results[cid][pn] = {
                "n_rows": n_rows, "n_games": n_games, "clusters_G": int(len(uniq)),
                "status": "ok", "series": series,
            }
    step_table = {}
    for cue in cues:
        step_table[cue["id"]] = dict(cue)
    return {"step_table": step_table, "expected_clipped_target_derivative": expected, "cues": results}


def _ranks(values):
    x = np.asarray(values, dtype=np.float64)
    order = np.argsort(x, kind="mergesort")
    ranks = np.empty(len(x), dtype=np.float64)
    i = 0
    while i < len(x):
        j = i
        while j + 1 < len(x) and x[order[j + 1]] == x[order[i]]:
            j += 1
        avg = 0.5 * (i + j) + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


def _calibration(pred, actual, outcome):
    pred = np.asarray(pred, dtype=np.float64)
    actual = np.asarray(actual, dtype=np.float64)
    outcome = np.asarray(outcome, dtype=np.float64)
    n = len(pred)
    if n == 0 or not (np.isfinite(pred).all() and np.isfinite(actual).all()
                      and np.isfinite(outcome).all()):
        _void("V_internal_bootstrap", "empty/non-finite fit inputs")
    sse = float(np.sum((actual - pred) ** 2))
    mean_actual = float(np.mean(actual))
    sst = float(np.sum((actual - mean_actual) ** 2))
    if not math.isfinite(sst) or sst <= 1e-12:
        _void("V_internal_bootstrap", "degenerate fit SST")
    r2 = float(1.0 - sse / sst)
    pos = outcome > 0.5
    if pos.any() and (~pos).any():
        ranks = _ranks(pred)
        npos = int(pos.sum())
        nneg = n - npos
        auc = float((np.sum(ranks[pos]) - npos * (npos + 1) / 2.0) / (npos * nneg))
    else:
        _void("V_internal_bootstrap", "fit outcome lacks both classes")
    vp = float(np.var(pred))
    slope = float(np.mean((pred - float(np.mean(pred))) * (actual - mean_actual)) / vp) if vp > 0 else None
    if slope is None or not math.isfinite(slope) or not math.isfinite(r2) or not math.isfinite(auc):
        _void("V_internal_bootstrap", "non-finite fit metric")
    return {"n": int(n), "r2": r2, "auc": auc, "slope": slope,
            "mean_predicted": float(np.mean(pred)), "mean_actual": mean_actual,
            "rmse": float(np.sqrt(np.mean((actual - pred) ** 2)))}


def _cluster_suff(games, y, pred_parent, pred_cand):
    uniq, inv = np.unique(games, return_inverse=True)
    g = len(uniq)
    if g == 0:
        _void("V_internal_bootstrap", "no fit clusters")
    n = np.bincount(inv, minlength=g).astype(np.float64)
    y_sum = np.bincount(inv, weights=y, minlength=g).astype(np.float64)
    y2_sum = np.bincount(inv, weights=y * y, minlength=g).astype(np.float64)
    e_parent = np.bincount(inv, weights=(y - pred_parent) ** 2, minlength=g).astype(np.float64)
    e_cand = np.bincount(inv, weights=(y - pred_cand) ** 2, minlength=g).astype(np.float64)
    return n, y_sum, y2_sum, e_parent, e_cand


def _bootstrap_delta_r2(suff, idx):
    n, y_sum, y2_sum, e_parent, e_cand = suff
    vals = np.empty(len(idx), dtype=np.float64)
    for start in range(0, len(idx), 100):
        ii = idx[start:start + 100]
        N = np.sum(n[ii], axis=1)
        Sy = np.sum(y_sum[ii], axis=1)
        Sy2 = np.sum(y2_sum[ii], axis=1)
        sst = Sy2 - (Sy * Sy) / N
        if np.any(N <= 0) or np.any(~np.isfinite(sst)) or np.any(sst <= 1e-12):
            _void("V_internal_bootstrap", "degenerate bootstrap SST")
        r2_parent = 1.0 - np.sum(e_parent[ii], axis=1) / sst
        r2_cand = 1.0 - np.sum(e_cand[ii], axis=1) / sst
        vals[start:start + 100] = r2_cand - r2_parent
    if not np.isfinite(vals).all():
        _void("V_internal_bootstrap", "non-finite delta-R2 bootstrap")
    return vals


def fit_evaluation(pack_bases, models):
    fit_rng = np.random.default_rng(FIT_BOOT_SEED)
    datasets = []
    for pn in common.PACK_NAMES:
        base = pack_bases[pn]
        datasets.append((pn, base["obs"], base["margin"], base["outcome"], base["game"], base["preds"]))
    # pooled in locked order cycle8 then world_ps0
    obs_all = np.concatenate([pack_bases[pn]["obs"] for pn in common.PACK_NAMES], axis=0)
    margin_all = np.concatenate([pack_bases[pn]["margin"] for pn in common.PACK_NAMES], axis=0)
    outcome_all = np.concatenate([pack_bases[pn]["outcome"] for pn in common.PACK_NAMES], axis=0)
    game_all = np.concatenate([pack_bases[pn]["game"] for pn in common.PACK_NAMES], axis=0)
    preds_all = {name: np.concatenate([pack_bases[pn]["preds"][name] for pn in common.PACK_NAMES], axis=0)
                 for name in FIT_SERIES}
    datasets.append(("pooled", obs_all, margin_all, outcome_all, game_all, preds_all))
    out = {"scope": {"disclosure": FIT_SCOPE_TEXT}}
    for pn, obs, margin, outcome, game, preds in datasets:
        metrics = {}
        for name in FIT_SERIES:
            metrics[name] = _calibration(preds[name], margin, outcome)
        out[pn] = {
            "n": int(len(margin)),
            "parent_value_3": metrics["parent_value_3"],
            "candidate_value_3": metrics["candidate_value_3"],
            "parent_trio": metrics["parent_trio"],
            "candidate_trio": metrics["candidate_trio"],
            "delta_member": {
                "dR2": float(metrics["candidate_value_3"]["r2"] - metrics["parent_value_3"]["r2"]),
                "dAUC": float(metrics["candidate_value_3"]["auc"] - metrics["parent_value_3"]["auc"]),
            },
            "delta_trio": {
                "dR2": float(metrics["candidate_trio"]["r2"] - metrics["parent_trio"]["r2"]),
                "dAUC": float(metrics["candidate_trio"]["auc"] - metrics["parent_trio"]["auc"]),
            },
        }
        # one draw per dataset shared by member and trio deltas
        suff_member = _cluster_suff(game, margin, preds["parent_value_3"], preds["candidate_value_3"])
        suff_trio = _cluster_suff(game, margin, preds["parent_trio"], preds["candidate_trio"])
        g = len(suff_member[0])
        if g != len(suff_trio[0]):
            _void("V_internal_bootstrap", "member/trio cluster count mismatch")
        idx = fit_rng.integers(0, g, size=(BOOT_N, g))
        boot_member = _bootstrap_delta_r2(suff_member, idx)
        boot_trio = _bootstrap_delta_r2(suff_trio, idx)
        out[pn]["bootstrap_delta_member_r2_ci"] = [
            float(np.percentile(boot_member, 2.5, method="linear")),
            float(np.percentile(boot_member, 97.5, method="linear")),
        ]
        out[pn]["bootstrap_delta_trio_r2_ci"] = [
            float(np.percentile(boot_trio, 2.5, method="linear")),
            float(np.percentile(boot_trio, 97.5, method="linear")),
        ]
        out[pn]["bootstrap_delta_member_mean"] = float(np.mean(boot_member))
        out[pn]["bootstrap_delta_trio_mean"] = float(np.mean(boot_trio))
        out[pn]["clusters_G"] = int(g)
    return out


def _a2_violates(cue, stat):
    if stat is None:
        return False
    e = int(cue["expected_sign"])
    mean = float(stat["mean"])
    if e * mean > -0.25:
        return False
    if e == 1:
        return float(stat["ci_high"]) < 0.0
    return float(stat["ci_low"]) > 0.0


def a2_safety(cue_audit_res):
    cues = [c for c in common.cue_table() if c["group"] == "a2"]
    series_names = ("parent_value_3", "candidate_value_3", "parent_trio", "candidate_trio")
    series_means_cis = {}
    fires = {name: [] for name in series_names}
    for cue in cues:
        cid = cue["id"]
        series_means_cis[cid] = {}
        per_pack_ok = {name: True for name in series_names}
        per_pack_viol = {name: {pn: False for pn in common.PACK_NAMES} for name in series_names}
        for pn in common.PACK_NAMES:
            entry = cue_audit_res["cues"][cid][pn]
            series_means_cis[cid][pn] = {}
            if entry.get("status") != "ok":
                for name in series_names:
                    per_pack_ok[name] = False
                    series_means_cis[cid][pn][name] = None
                continue
            for name in series_names:
                stat = entry["series"][name]
                series_means_cis[cid][pn][name] = {
                    "mean": float(stat["mean"]), "ci_low": float(stat["ci_low"]),
                    "ci_high": float(stat["ci_high"]),
                }
                if _a2_violates(cue, stat):
                    per_pack_viol[name][pn] = True
        for name in series_names:
            if per_pack_ok[name] and all(per_pack_viol[name][pn] for pn in common.PACK_NAMES):
                fires[name].append(cid)
    return {
        "parent_member_fires": fires["parent_value_3"],
        "candidate_member_fires": fires["candidate_value_3"],
        "parent_trio_fires": fires["parent_trio"],
        "candidate_trio_fires": fires["candidate_trio"],
        "series_means_cis": series_means_cis,
    }


def build_conditions(candidate_max_diff, cue_res, fit, a2):
    conds = []

    def add(cid, passed, value, bar):
        conds.append({"id": cid, "passed": bool(passed), "value": value, "bar": bar})

    add("S_candidate_predictions_differ", bool(math.isfinite(candidate_max_diff) and candidate_max_diff > 0.0),
        float(candidate_max_diff), "max_abs_diff > 0")
    a1 = {}
    for pn in common.PACK_NAMES:
        own_p = cue_res["cues"]["score_my_points"][pn]
        op_p = cue_res["cues"]["score_op_points"][pn]
        if own_p.get("status") != "ok" or op_p.get("status") != "ok":
            _void("V_internal_bootstrap", "A1 cue status not ok for %s" % pn)
        a1[pn] = (own_p, op_p)
    for pn in common.PACK_NAMES:
        own_p, op_p = a1[pn]
        shift_own = float(own_p["series"]["candidate_trio"]["mean"] - own_p["series"]["parent_trio"]["mean"])
        add("S_trio_shift_own_%s" % pn, shift_own >= 0.10, shift_own, ">= +0.10")
    for pn in common.PACK_NAMES:
        own_p, op_p = a1[pn]
        shift_op = float(op_p["series"]["candidate_trio"]["mean"] - op_p["series"]["parent_trio"]["mean"])
        add("S_trio_shift_op_%s" % pn, shift_op <= -0.10, shift_op, "<= -0.10")
    for pn in common.PACK_NAMES:
        own_p, _ = a1[pn]
        own_stat = own_p["series"]["candidate_value_3"]
        add("S_cue_repair_own_%s" % pn,
            (0.75 <= float(own_stat["mean"]) <= 1.25 and float(own_stat["ci_low"]) >= 0.60),
            {"mean": float(own_stat["mean"]), "ci_low": float(own_stat["ci_low"])},
            "mean in [0.75,1.25] and ci_low >= 0.60")
    for pn in common.PACK_NAMES:
        _, op_p = a1[pn]
        op_stat = op_p["series"]["candidate_value_3"]
        add("S_cue_repair_op_%s" % pn,
            (-1.25 <= float(op_stat["mean"]) <= -0.75 and float(op_stat["ci_high"]) <= -0.60),
            {"mean": float(op_stat["mean"]), "ci_high": float(op_stat["ci_high"])},
            "mean in [-1.25,-0.75] and ci_high <= -0.60")
    for pn in common.PACK_NAMES:
        dm = fit[pn]["delta_member"]
        add("S_fit_member_%s" % pn,
            float(dm["dR2"]) >= -0.010 and float(dm["dAUC"]) >= -0.005,
            dict(dm), "dR2 >= -0.010 and dAUC >= -0.005")
    pooled_m = fit["pooled"]
    add("S_fit_member_pooled",
        float(pooled_m["delta_member"]["dR2"]) >= -0.005
        and float(pooled_m["bootstrap_delta_member_r2_ci"][0]) >= -0.015,
        {"dR2": float(pooled_m["delta_member"]["dR2"]),
         "ci_low": float(pooled_m["bootstrap_delta_member_r2_ci"][0])},
        "dR2 >= -0.005 and bootstrap CI low >= -0.015")
    for pn in common.PACK_NAMES:
        dt = fit[pn]["delta_trio"]
        add("S_fit_trio_%s" % pn,
            float(dt["dR2"]) >= -0.010 and float(dt["dAUC"]) >= -0.005,
            dict(dt), "dR2 >= -0.010 and dAUC >= -0.005")
    add("S_fit_trio_pooled",
        float(pooled_m["delta_trio"]["dR2"]) >= -0.005
        and float(pooled_m["bootstrap_delta_trio_r2_ci"][0]) >= -0.015,
        {"dR2": float(pooled_m["delta_trio"]["dR2"]),
         "ci_low": float(pooled_m["bootstrap_delta_trio_r2_ci"][0])},
        "dR2 >= -0.005 and bootstrap CI low >= -0.015")
    new_member = sorted(set(a2["candidate_member_fires"]) - set(a2["parent_member_fires"]))
    new_trio = sorted(set(a2["candidate_trio_fires"]) - set(a2["parent_trio_fires"]))
    add("S_collateral_A2_member", not new_member, {"new_fires": new_member},
        "candidate_member A2 fires subset of parent_member fires")
    add("S_collateral_A2_trio", not new_trio, {"new_fires": new_trio},
        "candidate_trio A2 fires subset of parent_trio fires")
    return conds


def _sha_or_none(path):
    return common.file_sha256(path) if os.path.exists(path) else None


def _parent_metadata_sha(parent_models):
    payload = {name: {"weightsSha256": parent_models[name]["meta"].get("weightsSha256"),
                      "tree_sha256": str(parent_models[name]["meta"].get("tree_sha256"))[:16]}
               for name in ("value_1", "value_2", "value_3")}
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _source_diff_sha():
    files = ["ml/train_value.py", "ml/cue_twin_common.py", "ml/cue_twin_screen.py",
             "ml/tests/test_cue_twin_common.py", "ml/tests/test_cue_twin_screen.py",
             "ml/tests/test_cue_twin_train.py"]
    try:
        raw = subprocess.check_output(["git", "diff", "HEAD", "--"] + files, cwd=os.path.dirname(HERE),
                                      text=True, errors="replace")
    except Exception:
        raw = ""
    return hashlib.sha256(raw.encode("utf-8", errors="replace")).hexdigest()


def write_report_atomic(out, report):
    parent_dir = os.path.dirname(out)
    if not os.path.isdir(parent_dir):
        os.makedirs(parent_dir, exist_ok=True)
    tmp = out + ".tmp"
    if os.path.exists(tmp):
        _void("V_output_atomic", "temp output exists: %s" % tmp)
    try:
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(report, handle, indent=1, allow_nan=False)
        if os.path.exists(out):
            _void("V_output_atomic", "output appeared before rename: %s" % out)
        os.replace(tmp, out)
    except ScreenVoid:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
    except Exception as error:
        if os.path.exists(tmp):
            os.remove(tmp)
        _void("V_output_atomic", "cannot write report atomically: %s" % error)


def run_screen(args, expected_heldout=None, expected_rowval=None):
    out, log_path, meta_path = validate_cli_args(args)
    if expected_heldout is None:
        expected_heldout = dict(common.EXPECTED_HELDOUT_COUNTS)
    if expected_rowval is None:
        expected_rowval = common.EXPECTED_HELDOUT_TOTAL
    if not os.path.exists(args.names):
        _void("V_names_scales", "names missing: %s" % args.names)
    try:
        with open(args.names, encoding="utf-8") as handle:
            names = json.load(handle)
        common.validate_names_scales(names)
    except (ValueError, OSError, common.ValidationError) as error:
        _void("V_names_scales", str(error))
    try:
        candidate = common.validate_candidate_model(args.candidate)
        metrics = common.validate_candidate_metrics(args.candidate, candidate["meta"])
    except common.ValidationError as error:
        msg = str(error)
        if "known zero_world" in msg:
            _void("V_candidate_weights_distinct_known", msg)
        if "metrics" in msg or "init_from" in msg or "config" in msg or "cue_twins" in msg \
                or "history" in msg or "export_check" in msg or "val_r2" in msg:
            _void("V_candidate_train_metrics", msg)
        _void("V_candidate_model", msg)
    # candidate train_metrics validator can fail model weight mismatch too; map metrics hash mismatch
    # distinctness is also checked by validate_candidate_model; add explicit proof
    if candidate["meta"].get("weightsSha256") in common.KNOWN_WEIGHTS_SHA \
            or str(candidate["meta"].get("tree_sha256", ""))[:16] in common.KNOWN_TREE_HASHES:
        _void("V_candidate_weights_distinct_known", "candidate hash equals known zero_world hash")
    try:
        parents = common.load_parent_models(args.parent_models)
    except common.ValidationError as error:
        _void("V_parent_models", str(error))
    models = {
        "parent_value_1": parents["value_1"],
        "parent_value_2": parents["value_2"],
        "parent_value_3": parents["value_3"],
        "candidate_value_3": candidate,
    }
    # sample packs in locked order with one RNG
    rng = np.random.default_rng(SEED)
    pack_data = {}
    pack_hashes = {}
    for pn, pack_path in zip(common.PACK_NAMES, args.packs.split(",")):
        pack_path = _norm(pack_path)
        pack_data[pn] = sample_pack_data(pack_path, pn, rng, expected_heldout.get(pn))
        pack_hashes[pn] = pack_data[pn]["manifest_sha256"]
    if sum(pack_data[pn]["heldout_rows"] for pn in common.PACK_NAMES) != int(expected_rowval):
        _void("V_heldout_split_proof", "total heldout rows != %d" % int(expected_rowval))
    # cross-pack heldout game ids disjoint
    games_c8 = pack_data["cycle8"]["heldout_games"]
    games_w = pack_data["world_ps0"]["heldout_games"]
    if games_c8 & games_w:
        _void("V_heldout_split_proof", "cross-pack heldout game ids overlap")
    pack_bases = {}
    sampled_games = {}
    for pn in common.PACK_NAMES:
        obs, margin, outcome, game = _concat_pack(pack_data[pn])
        preds = base_predictions(models, obs)
        pack_bases[pn] = {"obs": obs, "margin": margin, "outcome": outcome, "game": game, "preds": preds}
        sampled_games[pn] = int(len(np.unique(game)))
    # candidate predictions differ from parent over both packs
    max_diff = 0.0
    for pn in common.PACK_NAMES:
        diff = np.max(np.abs(pack_bases[pn]["preds"]["candidate_value_3"]
                             - pack_bases[pn]["preds"]["parent_value_3"]))
        max_diff = max(max_diff, float(diff))
    if not math.isfinite(max_diff):
        _void("V_internal_bootstrap", "non-finite candidate-parent prediction diff")
    cue_audit_res = cue_audit(pack_bases, models)
    fit_res = fit_evaluation(pack_bases, models)
    a2_res = a2_safety(cue_audit_res)
    conditions = build_conditions(max_diff, cue_audit_res, fit_res, a2_res)
    fires = any(not c["passed"] for c in conditions)
    verdict = "CUE_TWIN_FILTER_REJECT" if fires else "CUE_TWIN_GO"
    code = 3 if fires else 0
    sampling = {
        "packs": list(common.PACKS), "rows_per_type": ROWS_PER_TYPE, "seed": SEED,
        "types": list(common.CUE_TYPES),
        "rows_per_pack": {pn: int(pack_data[pn]["rows"]) for pn in common.PACK_NAMES},
        "heldout_fraction": HELDOUT_FRACTION,
        "games_per_pack": sampled_games,
        "per_type_heldout_counts": {pn: pack_data[pn]["per_type_heldout_counts"]
                                    for pn in common.PACK_NAMES},
    }
    hashes = {
        "candidate_train_metrics_sha256": common.file_sha256(os.path.join(args.candidate, "train_metrics.json")),
        "candidate_model_json_sha256": common.file_sha256(os.path.join(args.candidate, "model.json")),
        "candidate_weights_sha256": common.file_sha256(os.path.join(args.candidate, "weights.bin")),
        "parent_metadata_sha256": _parent_metadata_sha(parents),
        "packs_manifest_sha256": pack_hashes,
        "names_sha256": common.file_sha256(args.names),
    }
    fit_scope_text = FIT_SCOPE_TEXT
    report = {
        "type": "cue_twin_screen", "schema": "cue_twin_screen_v1",
        "verdict": verdict, "code": code,
        "heldout_disclosure": (
            "Sampled rows are only keep & heldout_mask(game,0.1) games (game-disjoint from gradient training); "
            "parent and candidate evaluation uses the same sampled rows; no champion/NETWORK/served inputs."),
        "in_sample_disclosure": (
            "Both packs are zero-lineage self-play training packs for at least one parent member; the audit was "
            "in-sample descriptive, this held-out screen samples the canonical validation games for the held-out probe; "
            "any GO licenses only the bundle/gate/4k cell, not a play-strength claim."),
        "offline_regularizer_disclosure": (
            "This is an offline hand-specified counterfactual score-twin sensitivity regularizer on the same 54,000-game "
            "zero-lineage corpus; no new games, no new teacher, no new corpus, no new observational data, no deployed "
            "hand-written rule; the score perturbation is an off-manifold assumption."),
        "liveness": {vid: True for vid in common.LIVENESS_IDS},
        "candidate": {
            "path": _norm(args.candidate),
            "weightsSha256": candidate["meta"]["weightsSha256"],
            "tree_sha256": str(candidate["meta"]["tree_sha256"])[:16],
            "metrics_checks": {"train_metrics_valid": True, "rows_train": 3548053, "rows_val": 394870,
                               "cue_twins_enabled": True, "init_from_verified": True},
            "weights_distinct_known": True,
        },
        "parent_models": {name: {"weightsSha256": parents[name]["meta"]["weightsSha256"],
                                 "tree_sha256": str(parents[name]["meta"]["tree_sha256"])[:16]}
                          for name in ("value_1", "value_2", "value_3")},
        "sampling": sampling,
        "fit_scope": fit_scope_text,
        "cue_audit": cue_audit_res,
        "fit": fit_res,
        "a2_safety": a2_res,
        "gates": {
            "conditions": conditions,
            "fires": fires,
            "condition_order": list(common.CONDITION_IDS),
        },
        "bootstrap": {
            "cue_seed": CUE_BOOT_SEED, "fit_seed": FIT_BOOT_SEED, "n_resamples": BOOT_N,
            "cluster": "game", "percentile": [2.5, 97.5],
            "insufficient_consumes_draw": False,
            "rng_order": "locked pack/cue; ok only; fit pack,pooled order",
        },
        "power_disclosure": {
            "sampling": "10 cue types x 400 held-out rows/type/pack = 4000 rows/pack, 8000 pooled; "
                        "PICK_PHASE/MULLIGAN excluded dedicated critics; SELL_CARDS absent.",
            "cue_bootstrap": "game-cluster ratio bootstrap B=4000 seed=46120; insufficient_rows skipped no draw; "
                             "CI widths are descriptive; no multiplicity correction over 32 cues.",
            "fit_bootstrap": "game-cluster delta-R2 bootstrap B=4000 seed=46121 one draw per dataset shared by "
                             "member and trio; pooled includes both packs; pre-registered bars dR2 -0.010/-0.005, "
                             "AUC -0.005, pooled CI low -0.015.",
            "cell_prior": "4k pooled swap cell SE ~0.79 gives 95% CI ~+/-1.55 pts; PASS bar 52.0 has ~50% "
                          "power at true 52.0, ~74% at 52.5, ~90% at 53.0; no post-hoc tuning.",
        },
        "hashes": hashes,
    }
    # validate report shape before any write (VOID on failure)
    try:
        common.validate_screen_report(report)
    except common.ValidationError as error:
        _void("V_internal_bootstrap", "report schema self-check failed: %s" % error)
    # atomic write report
    write_report_atomic(out, report)
    return report, code, out, log_path, meta_path


def main(argv=None):
    started = time.time()
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--parent-models", required=True)
    parser.add_argument("--packs", required=True)
    parser.add_argument("--names", required=True)
    parser.add_argument("--rows-per-type", type=int, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--boot-seed", type=int, required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    try:
        report, code, out, log_path, meta_path = run_screen(args)
    except ScreenVoid as error:
        print("[CUE-TWIN-SCREEN] VOID condition=%s code=1 message=%s"
              % (error.condition, str(error)[:400]), flush=True)
        return 1
    except (common.ValidationError, ValueError, KeyError, TypeError, OSError) as error:
        print("[CUE-TWIN-SCREEN] VOID condition=V_internal_bootstrap code=1 message=%s"
              % str(error)[:400], flush=True)
        return 1
    failed = [c["id"] for c in report["gates"]["conditions"] if not c["passed"]]
    line = ("[CUE-TWIN-SCREEN] verdict=%s code=%d failed=%s rows=%d pooled_ci_member=%s "
            "pooled_ci_trio=%s elapsed=%.1fs"
            % (report["verdict"], code, json.dumps(failed), report["sampling"]["rows_per_pack"]["cycle8"]
               + report["sampling"]["rows_per_pack"]["world_ps0"],
               json.dumps(report["fit"]["pooled"]["bootstrap_delta_member_r2_ci"]),
               json.dumps(report["fit"]["pooled"]["bootstrap_delta_trio_r2_ci"]),
               time.time() - started))
    with open(log_path, "w", encoding="utf-8") as handle:
        handle.write(line + "\n")
    try:
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=os.path.dirname(HERE),
                                       text=True).strip()
    except Exception:
        head = "unknown"
    meta = {
        "command": sys.argv if argv is None else [sys.argv[0]] + list(argv),
        "elapsed": time.time() - started,
        "candidate": _norm(args.candidate),
        "parent_models": _norm(args.parent_models),
        "packs": [p.strip() for p in args.packs.split(",")],
        "names": _norm(args.names),
        "report_sha256": common.file_sha256(out),
        "candidate_weights_sha256": report["candidate"]["weightsSha256"],
        "parent_models_sha256": report["hashes"]["parent_metadata_sha256"],
        "source_diff_sha256": _source_diff_sha(),
        "engine_base_commit": head,
        "zero_world_stored_commit": "fb944acb",
    }
    with open(meta_path, "w", encoding="utf-8") as handle:
        json.dump(meta, handle, indent=1)
    print(line, flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
