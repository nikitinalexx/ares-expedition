"""Round 28 torch-free held-out screen for the residual-target value trio."""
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
import residual_common as rc  # noqa: E402
import cue_twin_screen as tscr  # noqa: E402
import decision_audit_common as audit  # noqa: E402

RUN_DIR = "C:/ares/tmp/coplan28"
PARENT_MODELS = rc.PARENT_MODELS
PACK_NAMES = rc.PACK_NAMES
PACKS = rc.PACKS
NAMES = rc.NAMES
SLOTS = ("value_1", "value_2", "value_3")
SERIES = ("parent_value_1", "parent_value_2", "parent_value_3", "parent_trio",
          "candidate_value_1", "candidate_value_2", "candidate_value_3", "candidate_trio")


class ScreenVoid(Exception):
    def __init__(self, condition, message):
        super().__init__(message)
        self.condition = condition


def _void(condition, message):
    raise ScreenVoid(condition, message)


def _norm(p):
    return os.path.normpath(p).replace("\\", "/")


def validate_cli_args(args):
    try:
        out = rc.check_coplan28_out(args.out)
    except SystemExit as e:
        raise ScreenVoid("V_cli_args_paths_out", str(e))
    cands = [_norm(p) for p in str(args.candidates).split(",")]
    if cands != [rc.RUN_DIRS[s] for s in SLOTS]:
        raise ScreenVoid("V_cli_args_paths_out", "candidate order/paths must be %s" % [rc.RUN_DIRS[s] for s in SLOTS])
    if _norm(args.parent_models).lower() != _norm(PARENT_MODELS).lower():
        raise ScreenVoid("V_cli_args_paths_out", "parent-models must be %s" % PARENT_MODELS)
    if [_norm(p).lower() for p in str(args.packs).split(",")] != [_norm(p).lower() for p in PACKS]:
        raise ScreenVoid("V_cli_args_paths_out", "packs must be %s,%s" % PACKS)
    if _norm(args.names).lower() != _norm(NAMES).lower():
        raise ScreenVoid("V_cli_args_paths_out", "names must be %s" % NAMES)
    if int(args.rows_per_type) != rc.ROWS_PER_TYPE or int(args.seed) != rc.SEED \
            or int(args.boot_seed) != rc.CUE_BOOT_SEED:
        raise ScreenVoid("V_cli_args_paths_out", "locked values rows-per-type=400 seed=48110 boot-seed=48120")
    for p in (out, out + ".log", out + ".log.meta.json"):
        if os.path.exists(p):
            raise ScreenVoid("V_cli_args_paths_out", "output/log/meta exists: %s" % p)
    return out, out + ".log", out + ".log.meta.json"


def _forward_abs_units(meta, params, obs):
    out = rc.forward_absolute(meta, params, rc.VALUE_CLIP, obs)
    arr = np.asarray(out, dtype=np.float64)
    if arr.shape != (len(obs),) or not np.isfinite(arr).all():
        _void("V_internal_bootstrap", "non-finite/wrong-shape absolute prediction")
    return arr


def _base_preds(models, obs):
    p_abs = {("parent", s): _forward_abs_units(models[("parent", s)]["meta"], models[("parent", s)]["params"], obs)
             for s in SLOTS}
    c_abs = {("candidate", s): _forward_abs_units(models[("candidate", s)]["meta"], models[("candidate", s)]["params"], obs)
             for s in SLOTS}
    out = {}
    for s in SLOTS:
        out["parent_" + s] = p_abs[("parent", s)]
        out["candidate_" + s] = c_abs[("candidate", s)]
    out["parent_trio"] = (out["parent_value_1"] + out["parent_value_2"] + out["parent_value_3"]) / 3.0
    out["candidate_trio"] = (out["candidate_value_1"] + out["candidate_value_2"] + out["candidate_value_3"]) / 3.0
    return out


def _ratio_bootstrap(sums_list, counts, idx):
    out = []
    for sums in sums_list:
        vals = np.empty(len(idx), dtype=np.float64)
        for start in range(0, len(idx), 100):
            ii = idx[start:start + 100]
            denom = np.sum(counts[ii], axis=1)
            if np.any(denom <= 0):
                _void("V_internal_bootstrap", "zero cue bootstrap denominator")
            vals[start:start + 100] = np.sum(sums[ii], axis=1) / denom
        if not np.isfinite(vals).all():
            _void("V_internal_bootstrap", "non-finite cue bootstrap")
        out.append((float(np.sum(sums) / np.sum(counts)),
                    float(np.percentile(vals, 2.5, method="linear")),
                    float(np.percentile(vals, 97.5, method="linear"))))
    return out


def cue_audit(pack_bases, models):
    cues = rc.cue_table()
    rng = np.random.default_rng(rc.CUE_BOOT_SEED)
    results = {}
    expected = {}
    for pn in PACK_NAMES:
        m = pack_bases[pn]["margin"]
        expected[pn] = {
            "own_mean": float(np.mean(np.clip(m + 1.0, -60.0, 60.0) - np.clip(m, -60.0, 60.0))),
            "op_mean": float(np.mean(np.clip(m - 1.0, -60.0, 60.0) - np.clip(m, -60.0, 60.0))),
            "saturated_fraction": float(np.mean(np.abs(m) >= 60.0)), "rows": int(len(m)),
        }
    for cue in cues:
        cid = cue["id"]
        results[cid] = {}
        idx_col = int(cue["idx"])
        for pn in PACK_NAMES:
            base = pack_bases[pn]
            obs, games = base["obs"], base["game"]
            mask = obs[:, idx_col] < 0.5 if cue.get("eligible") == "base_lt_0.5" else np.ones(len(obs), dtype=bool)
            n_rows = int(mask.sum())
            n_games = int(len(np.unique(games[mask]))) if n_rows else 0
            if n_rows < 100 or n_games < 20:
                results[cid][pn] = {"n_rows": n_rows, "n_games": n_games, "clusters_G": n_games,
                                    "status": "insufficient_rows", "series": None}
                continue
            pert = obs[mask].copy()
            pert[:, idx_col] += np.float32(cue["delta_obs"])
            # margin-point absolute predictions: *20
            pert_pred = _base_preds(models, pert)
            deltas = {}
            for s in SERIES:
                base_mp = base["preds"][s] * 20.0
                deltas[s] = pert_pred[s] * 20.0 - base_mp[mask]
                if not np.isfinite(deltas[s]).all():
                    _void("V_internal_bootstrap", "non-finite cue delta")
            gsub = games[mask]
            uniq, inv = np.unique(gsub, return_inverse=True)
            counts = np.bincount(inv, minlength=len(uniq)).astype(np.float64)
            sums = [np.bincount(inv, weights=deltas[s], minlength=len(uniq)).astype(np.float64) for s in SERIES]
            idx_boot = rng.integers(0, len(uniq), size=(rc.BOOT_N, len(uniq)))
            stats = _ratio_bootstrap(sums, counts, idx_boot)
            results[cid][pn] = {
                "n_rows": n_rows, "n_games": n_games, "clusters_G": int(len(uniq)),
                "status": "ok",
                "series": {s: {"mean": float(me), "ci_low": float(lo), "ci_high": float(hi)}
                           for s, (me, lo, hi) in zip(SERIES, stats)},
            }
    return {"step_table": {c["id"]: dict(c) for c in cues},
            "expected_clipped_target_derivative": expected,
            "saturated_split_definition": "abs_margin: |margin|>=60; residual: |margin-score_diff|>=60",
            "cues": results}


def _metric(pred, y, outcome):
    pred = np.asarray(pred, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    outcome = np.asarray(outcome, dtype=np.float64)
    if len(pred) == 0 or not (np.isfinite(pred).all() and np.isfinite(y).all()):
        return {"r2": None, "auc": None, "slope": None, "rmse": None}
    sse = float(np.sum((y - pred) ** 2))
    mean_y = float(np.mean(y))
    sst = float(np.sum((y - mean_y) ** 2))
    r2 = float(1.0 - sse / sst) if sst > 1e-12 else None
    pos = outcome > 0.5
    auc = None
    if pos.any() and (~pos).any():
        ranks = tscr._ranks(pred)
        npos = int(pos.sum()); nneg = len(pred) - npos
        auc = float((np.sum(ranks[pos]) - npos * (npos + 1) / 2.0) / (npos * nneg))
    vp = float(np.var(pred))
    slope = float(np.mean((pred - np.mean(pred)) * (y - mean_y)) / vp) if vp > 0 else None
    return {"r2": r2, "auc": auc, "slope": slope,
            "rmse": float(np.sqrt(np.mean((y - pred) ** 2)))}


def _suff(games, y, pred_parent, pred_cand):
    uniq, inv = np.unique(games, return_inverse=True)
    g = len(uniq)
    if g == 0:
        _void("V_internal_bootstrap", "no clusters")
    n = np.bincount(inv, minlength=g).astype(np.float64)
    sy = np.bincount(inv, weights=y, minlength=g).astype(np.float64)
    sy2 = np.bincount(inv, weights=y * y, minlength=g).astype(np.float64)
    ep = np.bincount(inv, weights=(y - pred_parent) ** 2, minlength=g).astype(np.float64)
    ec = np.bincount(inv, weights=(y - pred_cand) ** 2, minlength=g).astype(np.float64)
    return n, sy, sy2, ep, ec


def _boot_delta_r2(suff, idx):
    n, sy, sy2, ep, ec = suff
    vals = np.empty(len(idx), dtype=np.float64)
    for start in range(0, len(idx), 100):
        ii = idx[start:start + 100]
        N = np.sum(n[ii], axis=1)
        Sy = np.sum(sy[ii], axis=1)
        Sy2 = np.sum(sy2[ii], axis=1)
        sst = Sy2 - Sy * Sy / N
        if np.any(N <= 0) or np.any(~np.isfinite(sst)) or np.any(sst <= 1e-12):
            _void("V_internal_bootstrap", "degenerate fit bootstrap SST")
        rp = 1.0 - np.sum(ep[ii], axis=1) / sst
        cc = 1.0 - np.sum(ec[ii], axis=1) / sst
        vals[start:start + 100] = cc - rp
    if not np.isfinite(vals).all():
        _void("V_internal_bootstrap", "non-finite delta-R2 bootstrap")
    return vals


def _split_block(mask, y, p_pred, c_pred, outcome, p_parent_pred, p_cand_pred, at_abs=True):
    out = {}
    for key, sel in (("saturated", mask), ("unsaturated", ~mask)):
        rows = int(sel.sum())
        if rows == 0:
            out[key] = {"rows": 0, "parent_trio_r2": None, "candidate_trio_r2": None,
                        "parent_trio_auc": None, "candidate_trio_auc": None}
        else:
            pt = _metric(p_pred[sel], y[sel], outcome[sel])
            ct = _metric(c_pred[sel], y[sel], outcome[sel])
            out[key] = {"rows": rows, "parent_trio_r2": pt["r2"], "candidate_trio_r2": ct["r2"],
                        "parent_trio_auc": pt["auc"], "candidate_trio_auc": ct["auc"]}
    return out


def fit_evaluation(pack_bases, models):
    fit_rng = np.random.default_rng(rc.FIT_BOOT_SEED)
    datasets = []
    for pn in rc.PACK_NAMES:
        base = pack_bases[pn]
        datasets.append((pn, base["obs"], base["margin"], base["outcome"], base["game"], base["preds"]))
    obs_all = np.concatenate([pack_bases[pn]["obs"] for pn in rc.PACK_NAMES], axis=0)
    margin_all = np.concatenate([pack_bases[pn]["margin"] for pn in rc.PACK_NAMES], axis=0)
    outcome_all = np.concatenate([pack_bases[pn]["outcome"] for pn in rc.PACK_NAMES], axis=0)
    game_all = np.concatenate([pack_bases[pn]["game"] for pn in rc.PACK_NAMES], axis=0)
    preds_all = {s: np.concatenate([pack_bases[pn]["preds"][s] for pn in rc.PACK_NAMES]) for s in SERIES}
    datasets.append(("pooled", obs_all, margin_all, outcome_all, game_all, preds_all))
    out = {}
    for pn, obs, margin, outcome, game, preds in datasets:
        y_abs = np.clip(margin.astype(np.float64) / 20.0, -3.0, 3.0)
        score_diff = (obs[:, rc.OWN_COL].astype(np.float64) - obs[:, rc.OP_COL].astype(np.float64))
        y_res = np.clip((margin.astype(np.float64) - score_diff) / 20.0, -3.0, 3.0)
        parent_members = {s: _metric(preds["parent_" + s], y_abs, outcome) for s in SLOTS}
        cand_members = {s: _metric(preds["candidate_" + s], y_abs, outcome) for s in SLOTS}
        p_trio = _metric(preds["parent_trio"], y_abs, outcome)
        c_trio = _metric(preds["candidate_trio"], y_abs, outcome)
        p_res = preds["parent_trio"] - score_diff / 20.0
        c_res = preds["candidate_trio"] - score_diff / 20.0
        # Explicit raw residual forward check: pred_res == raw network forward of candidate member average.
        raw_c = np.mean([np.asarray(audit.forward_value_raw(models[("candidate", s)]["params"], rc.VALUE_CLIP, obs),
                                    dtype=np.float64) for s in SLOTS], axis=0)
        if np.max(np.abs(c_res - raw_c)) > 1e-5:
            _void("V_internal_bootstrap", "residual raw forward mismatch (>1e-5)")
        if not (np.isfinite(c_res).all() and np.isfinite(p_res).all()):
            _void("V_internal_bootstrap", "non-finite residual prediction")
        p_res_m = _metric(p_res, y_res, outcome)
        c_res_m = _metric(c_res, y_res, outcome)
        uniq, inv = np.unique(game, return_inverse=True)
        g = len(uniq)
        if g <= 0:
            _void("V_internal_bootstrap", "empty game clusters")
        idx = fit_rng.integers(0, g, size=(rc.BOOT_N, g))
        bt = _boot_delta_r2(_suff(game, y_abs, preds["parent_trio"], preds["candidate_trio"]), idx)
        br = _boot_delta_r2(_suff(game, y_res, p_res, c_res), idx)
        def ci(a):
            return [float(np.percentile(a, 2.5, method="linear")), float(np.percentile(a, 97.5, method="linear"))]
        abs_sat_mask = np.abs(margin) >= 60.0
        res_sat_mask = np.abs(margin - score_diff) >= 60.0
        saturated_split = {
            "abs_margin": _split_block(abs_sat_mask, y_abs, preds["parent_trio"], preds["candidate_trio"],
                                       outcome, None, None),
            "residual": _split_block(res_sat_mask, y_res, p_res, c_res, outcome, None, None),
        }
        delta_trio = {"r2": (None if p_trio["r2"] is None or c_trio["r2"] is None else c_trio["r2"] - p_trio["r2"]),
                      "auc": (None if p_trio["auc"] is None or c_trio["auc"] is None else c_trio["auc"] - p_trio["auc"])}
        delta_members = {s: {"r2": (None if parent_members[s]["r2"] is None or cand_members[s]["r2"] is None
                                    else cand_members[s]["r2"] - parent_members[s]["r2"]),
                             "auc": (None if parent_members[s]["auc"] is None or cand_members[s]["auc"] is None
                                     else cand_members[s]["auc"] - parent_members[s]["auc"])} for s in SLOTS}
        block = {
            "rows": int(len(margin)), "games": int(g), "clusters_G": int(g),
            "parent_trio": p_trio, "candidate_trio": c_trio,
            "parent_members": parent_members, "candidate_members": cand_members,
            "delta_trio": delta_trio, "delta_members": delta_members,
            "residual": {"target_policy": "clip((final_margin - (own_points - opp_points))/20, -3, 3)",
                         "parent_res_r2": p_res_m["r2"], "candidate_res_r2": c_res_m["r2"],
                         "delta_r2": (None if p_res_m["r2"] is None or c_res_m["r2"] is None
                                      else c_res_m["r2"] - p_res_m["r2"]),
                         "bootstrap_ci": ci(br)},
            "saturated_split": saturated_split,
        }
        if pn == "pooled":
            block["bootstrap_delta_trio_r2_ci"] = ci(bt)
            block["bootstrap_delta_residual_r2_ci"] = ci(br)
        out[pn] = block
    return out

def _a2_violates(cue, stat):
    if stat is None:
        return False
    e = int(cue["expected_sign"]); mean = float(stat["mean"])
    if e * mean > -0.25:
        return False
    return float(stat["ci_high"]) < 0.0 if e == 1 else float(stat["ci_low"]) > 0.0


def a2_safety(cue_res):
    per_pack_cues = {}
    series_map = {pn: {} for pn in rc.PACK_NAMES}
    for cue in rc.A2_CUES:
        cid = cue["id"]
        for pn in rc.PACK_NAMES:
            e = cue_res["cues"][cid][pn]
            series_map[pn][cid] = {s: {"mean": e["series"][s]["mean"], "ci_low": e["series"][s]["ci_low"],
                                       "ci_high": e["series"][s]["ci_high"]} for s in SERIES}
    for pn in rc.PACK_NAMES:
        per_pack_cues[pn] = series_map[pn]
    def fires(series_name):
        out = []
        for cue in rc.A2_CUES:
            cid = cue["id"]
            ok = True
            for pn in rc.PACK_NAMES:
                e = cue_res["cues"][cid][pn]
                if e["status"] != "ok" or not _a2_violates(cue, e["series"][series_name]):
                    ok = False
                    break
            if ok:
                out.append(cid)
        return out
    parent_member_fires = {s: fires("parent_" + s) for s in SLOTS}
    cand_member_fires = {s: fires("candidate_" + s) for s in SLOTS}
    parent_trio_fires = fires("parent_trio")
    cand_trio_fires = fires("candidate_trio")
    mdp = {}
    for pn in rc.PACK_NAMES:
        per_slot = {s: {} for s in SLOTS}
        per_trio = {}
        max_slot = {}
        for s in SLOTS:
            max_abs, arg = -1.0, None
            for cue in rc.A2_CUES:
                cid = cue["id"]; e = cue_res["cues"][cid][pn]
                pm = e["series"]["parent_" + s]["mean"]; cm = e["series"]["candidate_" + s]["mean"]
                d = cm - pm
                per_slot[s][cid] = {"parent_mean": float(pm), "candidate_mean": float(cm), "delta": float(d),
                                    "abs_delta": abs(float(d)), "n_rows": int(e["n_rows"]),
                                    "n_games": int(e["n_games"])}
                if abs(d) > max_abs:
                    max_abs, arg = abs(d), cid
            max_slot[s] = {"max_abs_delta": float(max_abs), "argmax": arg}
        max_abs, arg = -1.0, None
        for cue in rc.A2_CUES:
            cid = cue["id"]; e = cue_res["cues"][cid][pn]
            pm = e["series"]["parent_trio"]["mean"]; cm = e["series"]["candidate_trio"]["mean"]
            d = cm - pm
            per_trio[cid] = {"parent_mean": float(pm), "candidate_mean": float(cm), "delta": float(d),
                             "abs_delta": abs(float(d)), "n_rows": int(e["n_rows"]),
                             "n_games": int(e["n_games"])}
            if abs(d) > max_abs:
                max_abs, arg = abs(d), cid
        mdp[pn] = {"per_slot": per_slot, "per_trio": per_trio,
                   "max_abs_delta_member_by_slot": max_slot,
                   "max_abs_delta_trio": {"max_abs_delta": float(max_abs), "argmax": arg}}
    return {
        "parent_member_fires": parent_member_fires,
        "candidate_member_fires": cand_member_fires,
        "parent_trio_fires": parent_trio_fires,
        "candidate_trio_fires": cand_trio_fires,
        "series_means_cis": series_map,
        "member_delta_vs_parent": mdp,
    }


def derivative_errors(pack_bases, models):
    """max abs derivative error (own/op) per candidate member and trio, per pack."""
    out = {}
    for pn in rc.PACK_NAMES:
        base = pack_bases[pn]
        obs = base["obs"]
        base_abs = {s: _forward_abs_units(models[("candidate", s)]["meta"], models[("candidate", s)]["params"], obs)
                    for s in SLOTS}
        base_trio = (base_abs["value_1"] + base_abs["value_2"] + base_abs["value_3"]) / 3.0
        pn_out = {}
        for key, col in (("own", 727), ("op", 728)):
            pert = obs.copy()
            pert[:, col] += 1.0
            pert_abs = {s: _forward_abs_units(models[("candidate", s)]["meta"], models[("candidate", s)]["params"], pert)
                        for s in SLOTS}
            vals = {}
            for s in SLOTS:
                deriv = 20.0 * (pert_abs[s] - base_abs[s])
                vals[s] = {"max_error": float(np.max(np.abs(deriv - (1.0 if key == "own" else -1.0)))),
                           "mean_error": float(np.mean(np.abs(deriv - (1.0 if key == "own" else -1.0))))}
            tri_deriv = 20.0 * (((pert_abs["value_1"] + pert_abs["value_2"] + pert_abs["value_3"]) / 3.0) - base_trio)
            target = 1.0 if key == "own" else -1.0
            vals["trio"] = {"max_error": float(np.max(np.abs(tri_deriv - target))),
                            "mean_error": float(np.mean(np.abs(tri_deriv - target)))}
            pn_out[key] = vals
        out[pn] = pn_out
    return out


def build_conditions(max_diff, deriv, fit, a2, cue_res, diff_map=None):
    conds = []
    def add(cid, passed, value, bar):
        conds.append({"id": cid, "passed": bool(passed), "value": value, "bar": bar})
    diff_value = {"max_abs_diff": float(max_diff)}
    if diff_map is not None:
        diff_value["per_slot_max_abs_diff"] = {s: float(diff_map[s]) for s in SLOTS}
    add("S_candidate_predictions_differ", math.isfinite(max_diff) and max_diff > 0.0,
        diff_value, "max_abs_diff > 0")
    for key in ("own", "op"):
        for pn in rc.PACK_NAMES:
            vals = deriv[pn][key]
            max_all = max(float(vals[s]["max_error"]) for s in SLOTS + ("trio",))
            add("S_derivative_%s_%s" % (key, pn), max_all <= 1e-4,
                {"max_error": max_all, "members": vals},
                "every candidate member and trio derivative within 1e-4 of %s" % ("+1" if key == "own" else "-1"))
    for pn in rc.PACK_NAMES:
        d = fit[pn]["delta_trio"]
        add("S_fit_trio_r2_%s" % pn, d["r2"] is not None and float(d["r2"]) >= -0.005,
            {"dR2": d["r2"]}, "trio dR2 >= -0.005")
        add("S_fit_trio_auc_%s" % pn, d["auc"] is not None and float(d["auc"]) >= -0.002,
            {"dAUC": d["auc"]}, "trio dAUC >= -0.002")
    ft = fit["pooled"]
    add("S_fit_trio_pooled",
        ft["delta_trio"]["r2"] is not None and float(ft["delta_trio"]["r2"]) >= -0.005
        and float(ft["bootstrap_delta_trio_r2_ci"][0]) >= -0.015,
        {"dR2": ft["delta_trio"]["r2"], "ci_low": ft["bootstrap_delta_trio_r2_ci"][0]},
        "pooled trio dR2 >= -0.005 and bootstrap CI low >= -0.015")
    add("S_fit_residual_pooled",
        ft["residual"]["delta_r2"] is not None and float(ft["residual"]["delta_r2"]) >= -0.005,
        {"delta_r2": ft["residual"]["delta_r2"], "ci_low": ft["bootstrap_delta_residual_r2_ci"][0]},
        "pooled residual-target R2 delta >= -0.005 (clip((margin-score_diff)/20, +/-3))")
    member_r2 = {s: ft["delta_members"][s]["r2"] for s in SLOTS}
    add("S_fit_members_pooled_r2",
        all(v is not None and float(v) >= -0.010 for v in member_r2.values()),
        member_r2, "all three slot pooled dR2 >= -0.010")
    member_auc = {s: ft["delta_members"][s]["auc"] for s in SLOTS}
    add("S_fit_members_pooled_auc",
        all(v is not None and float(v) >= -0.005 for v in member_auc.values()),
        member_auc, "all three slot pooled dAUC >= -0.005")
    new_member = {s: sorted(set(a2["candidate_member_fires"][s]) - set(a2["parent_member_fires"][s])) for s in SLOTS}
    add("S_collateral_A2_member", all(not v for v in new_member.values()), {"new_fires": new_member},
        "each candidate member A2 fires subset of same-slot parent fires")
    new_trio = sorted(set(a2["candidate_trio_fires"]) - set(a2["parent_trio_fires"]))
    add("S_collateral_A2_trio", not new_trio, {"new_fires": new_trio},
        "candidate trio A2 fires subset of parent trio fires")
    for pn in rc.PACK_NAMES:
        block = a2["member_delta_vs_parent"][pn]["max_abs_delta_trio"]
        val = float(block["max_abs_delta"])
        add("S_preserve_A2_trio_delta_%s" % pn, val <= 0.50,
            {"max_abs_delta": val, "argmax": block["argmax"]},
            "max over 30 A2 cues |candidate_trio_mean - parent_trio_mean| <= 0.50 margin pts")
    if [c["id"] for c in conds] != list(rc.CONDITION_IDS):
        _void("V_internal_bootstrap", "condition order mismatch")
    return conds


def _parent_metadata_sha(parents):
    payload = {name: {"weightsSha256": parents[name]["meta"].get("weightsSha256"),
                      "tree_sha256": str(parents[name]["meta"].get("tree_sha256"))[:16]}
               for name in ("value_1", "value_2", "value_3")}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _source_diff_sha():
    files = ["ml/train_value.py", "ml/residual_common.py", "ml/residual_screen.py",
             "ml/residual_liveness.py", "ml/tests/test_residual_common.py",
             "ml/tests/test_residual_screen.py", "ml/tests/test_residual_train.py",
             "ml/tests/test_residual_liveness.py"]
    try:
        raw = subprocess.check_output(["git", "diff", "HEAD", "--"] + files, cwd=os.path.dirname(HERE),
                                      text=True, errors="replace")
    except Exception:
        raw = ""
    return hashlib.sha256(raw.encode("utf-8", errors="replace")).hexdigest()


def write_report_atomic(out, report):
    parent_dir = os.path.dirname(out)
    if parent_dir and not os.path.isdir(parent_dir):
        os.makedirs(parent_dir, exist_ok=True)
    tmp = out + ".tmp"
    if os.path.exists(tmp):
        _void("V_output_atomic", "temp exists: %s" % tmp)
    try:
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(report, handle, indent=1, allow_nan=False)
        if os.path.exists(out):
            _void("V_output_atomic", "output exists: %s" % out)
        os.replace(tmp, out)
    except ScreenVoid:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
    except Exception as e:
        if os.path.exists(tmp):
            os.remove(tmp)
        _void("V_output_atomic", "atomic write failed: %s" % e)


def run_screen(args, expected_heldout=None, expected_rowval=None):
    out, log_path, meta_path = validate_cli_args(args)
    if expected_heldout is None:
        expected_heldout = dict(rc.EXPECTED_HELDOUT_COUNTS)
    if expected_rowval is None:
        expected_rowval = rc.EXPECTED_HELDOUT_TOTAL
    if not os.path.exists(args.names):
        _void("V_names_scales", "names missing")
    try:
        with open(args.names, encoding="utf-8") as f:
            names = json.load(f)
        rc.validate_names_scales(names)
    except (ValueError, OSError, rc.ValidationError) as e:
        _void("V_names_scales", str(e))
    # candidates
    cand_specs = [p.strip() for p in args.candidates.split(",")]
    metas = {}
    cand_models = {}
    for s, d in zip(SLOTS, cand_specs):
        try:
            meta, params = rc.load_model_absolute(d)
            rc.validate_residual_metadata(meta, require_kind=True)
            rc.validate_candidate_model_meta(meta)
            rc.validate_reference_absolute(d, meta, params)
            metrics = rc.validate_candidate_metrics(d, meta)
        except rc.ValidationError as e:
            msg = str(e)
            if "excluded" in msg or ("weightsSha" in msg and "known" in msg) or "tree_sha256" in msg:
                _void("V_candidate_weights_distinct_known", msg)
            if any(k in msg for k in ("metrics", "config", "residual_score", "history", "export",
                                      "dropped", "rows", "cue_twins", "masked_gain")):
                _void("V_candidate_train_metrics", msg)
            _void("V_candidate_model", msg)
        metas[s] = meta
        cand_models[("candidate", s)] = {"meta": meta, "params": params, "metrics": metrics}
    shas = [metas[s]["weightsSha256"] for s in SLOTS]
    if len(set(shas)) != 3 or any(sha in rc.KNOWN_WEIGHTS_SHA for sha in shas):
        _void("V_candidate_weights_distinct_known", "candidate slot hashes collide with each other or excluded hashes")
    try:
        parents = rc.validate_parent_models(args.parent_models)
    except rc.ValidationError as e:
        _void("V_parent_models", str(e))
    models = {}
    for s in SLOTS:
        models[("parent", s)] = {"meta": parents[s]["meta"], "params": parents[s]["params"]}
        models[("candidate", s)] = {"meta": metas[s], "params": cand_models[("candidate", s)]["params"]}
    # packs sampling
    rng = np.random.default_rng(rc.SEED)
    pack_data = {}
    pack_hashes = {}
    for pn, pack_path in zip(rc.PACK_NAMES, args.packs.split(",")):
        try:
            data = tscr.sample_pack_data(_norm(pack_path), pn, rng, expected_heldout.get(pn))
        except tscr.ScreenVoid as e:
            _void(e.condition, str(e))
        pack_data[pn] = data
        pack_hashes[pn] = data["manifest_sha256"]
    if sum(pack_data[pn]["heldout_rows"] for pn in rc.PACK_NAMES) != int(expected_rowval):
        _void("V_heldout_split_proof", "total heldout mismatch")
    if pack_data["cycle8"]["heldout_games"] & pack_data["world_ps0"]["heldout_games"]:
        _void("V_heldout_split_proof", "cross-pack heldout game ids overlap")
    pack_bases = {}
    sampled_games = {}
    for pn in rc.PACK_NAMES:
        obs, margin, outcome, game = tscr._concat_pack(pack_data[pn])
        if not (np.isfinite(obs).all() and np.isfinite(margin).all() and np.isfinite(outcome).all()):
            _void("V_finite_inputs", "non-finite sampled inputs")
        preds = _base_preds(models, obs)
        pack_bases[pn] = {"obs": obs, "margin": margin, "outcome": outcome, "game": game, "preds": preds}
        sampled_games[pn] = int(len(np.unique(game)))
    max_diff = 0.0
    diff_map = {s: 0.0 for s in SLOTS}
    for pn in rc.PACK_NAMES:
        diff = np.max(np.abs(pack_bases[pn]["preds"]["candidate_trio"] - pack_bases[pn]["preds"]["parent_trio"]))
        max_diff = max(max_diff, float(diff))
        for s in SLOTS:
            dslot = float(np.max(np.abs(pack_bases[pn]["preds"]["candidate_" + s]
                                           - pack_bases[pn]["preds"]["parent_" + s])))
            diff_map[s] = max(diff_map[s], dslot)
    if not math.isfinite(max_diff):
        _void("V_internal_bootstrap", "non-finite prediction diff")
    cue_res = cue_audit(pack_bases, models)
    for cue in rc.cue_table():
        for pn in rc.PACK_NAMES:
            if cue_res["cues"][cue["id"]][pn].get("status") != "ok":
                _void("V_internal_bootstrap", "cue %s/%s status not ok -> VOID" % (cue["id"], pn))
    deriv = derivative_errors(pack_bases, models)
    fit = fit_evaluation(pack_bases, models)
    a2 = a2_safety(cue_res)
    conds = build_conditions(max_diff, deriv, fit, a2, cue_res, diff_map=diff_map)
    fires = any(not c["passed"] for c in conds)
    verdict = "RESIDUAL_FILTER_REJECT" if fires else "RESIDUAL_GO"
    code = 3 if fires else 0
    candidate_slots = []
    for s in SLOTS:
        m = cand_models[("candidate", s)]["metrics"]
        candidate_slots.append({
            "slot": s, "path": rc.RUN_DIRS[s], "weightsSha256": metas[s]["weightsSha256"],
            "tree_sha256": str(metas[s]["tree_sha256"])[:16], "data": m["data"],
            "rows_train": m["rows_train"], "rows_val": m["rows_val"], "games": m["games"],
            "kind": metas[s]["kind"], "residual": metas[s]["residual"], "metrics_valid": True,
        })
    excluded = {
        "parent_value_1": rc.PARENT_WEIGHTS["value_1"], "parent_value_2": rc.PARENT_WEIGHTS["value_2"],
        "parent_value_3": rc.PARENT_WEIGHTS["value_3"], "round26_candidate": rc.ROUND26_CANDIDATE_SHA,
        "round27_candidate": rc.ROUND27_CANDIDATE_SHA, "candidate_slots": shas,
        "all_distinct": True,
    }
    report = {
        "type": "residual_screen", "schema": "residual_screen_v1", "verdict": verdict, "code": code,
        "heldout_disclosure": rc.HELDOUT_DISCLOSURE,
        "in_sample_disclosure": rc.IN_SAMPLE_DISCLOSURE,
        "offline_mechanism_disclosure": rc.OFFLINE_DISCLOSURE,
        "liveness": {vid: True for vid in rc.LIVENESS_IDS},
        "candidate": {"slots": candidate_slots, "weights_distinct_known": True,
                      "excluded_hashes": excluded},
        "parent_models": {s: {"path": _norm(os.path.join(args.parent_models, s)),
                              "weightsSha256": parents[s]["meta"]["weightsSha256"],
                              "tree_sha256": str(parents[s]["meta"]["tree_sha256"])[:16]} for s in SLOTS},
        "sampling": {
            "packs": list(rc.PACKS), "rows_per_type": rc.ROWS_PER_TYPE, "seed": rc.SEED,
            "types": list(rc.CUE_TYPES),
            "rows_per_pack": {pn: int(pack_data[pn]["rows"]) for pn in rc.PACK_NAMES},
            "heldout_fraction": rc.HELDOUT_FRACTION, "games_per_pack": sampled_games,
            "per_type_heldout_counts": {pn: pack_data[pn]["per_type_heldout_counts"] for pn in rc.PACK_NAMES},
        },
        "fit_scope": rc.FIT_SCOPE_TEXT,
        "cue_audit": cue_res,
        "fit": fit,
        "a2_safety": a2,
        "gates": {"conditions": conds, "condition_order": list(rc.CONDITION_IDS), "fires": fires},
        "bootstrap": {
            "cue_seed": 48120, "fit_seed": 48121, "n_resamples": 4000, "cluster": "game",
            "percentile": [2.5, 97.5], "insufficient_consumes_draw": False,
            "rng_order": "locked pack/cue ok-only; fit pack then pooled",
        },
        "power_disclosure": dict(rc.POWER_DISCLOSURE),
        "hashes": {
            "candidate_train_metrics_sha256": {s: rc.file_sha256(os.path.join(rc.RUN_DIRS[s], "train_metrics.json"))
                                               for s in SLOTS},
            "candidate_model_json_sha256": {s: rc.file_sha256(os.path.join(rc.RUN_DIRS[s], "model.json")) for s in SLOTS},
            "candidate_weights_sha256": {s: rc.file_sha256(os.path.join(rc.RUN_DIRS[s], "weights.bin")) for s in SLOTS},
            "parent_metadata_sha256": _parent_metadata_sha(parents),
            "packs_manifest_sha256": pack_hashes,
            "names_sha256": rc.file_sha256(args.names),
        },
    }
    try:
        rc.validate_screen_report(report)
    except rc.ValidationError as e:
        _void("V_internal_bootstrap", "report self-check failed: %s" % e)
    write_report_atomic(out, report)
    return report, code, out, log_path, meta_path


def main(argv=None):
    started = time.time()
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidates", required=True)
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
    except ScreenVoid as e:
        print("[RESIDUAL-SCREEN] VOID condition=%s code=1 message=%s" % (e.condition, str(e)[:400]), flush=True)
        return 1
    except (rc.ValidationError, ValueError, KeyError, TypeError, OSError, tscr.ScreenVoid) as e:
        print("[RESIDUAL-SCREEN] VOID condition=V_internal_bootstrap code=1 message=%s" % str(e)[:400], flush=True)
        return 1
    failed = [c["id"] for c in report["gates"]["conditions"] if not c["passed"]]
    line = ("[RESIDUAL-SCREEN] verdict=%s code=%d failed=%s rows=%d elapsed=%.1fs"
            % (report["verdict"], code, json.dumps(failed),
               report["sampling"]["rows_per_pack"]["cycle8"] + report["sampling"]["rows_per_pack"]["world_ps0"],
               time.time() - started))
    def write_text_atomic(path, text):
        tmp = path + ".tmp"
        if os.path.exists(path) or os.path.exists(tmp):
            _void("V_output_atomic", "refusing overwrite/existing temp: %s" % path)
        try:
            with open(tmp, "w", encoding="utf-8") as handle:
                handle.write(text)
            os.replace(tmp, path)
        except Exception as e:
            if os.path.exists(tmp):
                os.remove(tmp)
            _void("V_output_atomic", "atomic text write failed: %s" % e)
    write_text_atomic(log_path, line + "\n")
    try:
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=os.path.dirname(HERE), text=True).strip()
    except Exception:
        head = "unknown"
    meta = {"command": sys.argv if argv is None else [sys.argv[0]] + list(argv),
            "elapsed": time.time() - started, "candidates": args.candidates,
            "parent_models": _norm(args.parent_models), "packs": [p.strip() for p in args.packs.split(",")],
            "names": _norm(args.names), "report_sha256": rc.file_sha256(out),
            "candidate_weights_sha256": report["hashes"]["candidate_weights_sha256"],
            "parent_metadata_sha256": report["hashes"]["parent_metadata_sha256"],
            "source_diff_sha256": _source_diff_sha(), "engine_base_commit": head,
            "zero_world_stored_commit": "fb944acb"}
    write_text_atomic(meta_path, json.dumps(meta, indent=1))
    print(line, flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
