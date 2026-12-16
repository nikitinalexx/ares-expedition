"""Round 25 offline decision-value audit: live profile summary + standalone critic cue audit + gates."""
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
import decision_audit_common as common  # noqa: E402

ROWS_PER_TYPE = 400
SEED = 45110
BOOT_SEED = 45120
BOOT_N = 4000
MIN_BOOT_ROWS = 100
MIN_BOOT_GAMES = 20
CUE_TYPES = tuple(t for t in common.PROFILE_TYPES if t not in ("PICK_PHASE", "MULLIGAN", "SELL_CARDS"))
PRESENT_TYPES = tuple(t for t in common.PROFILE_TYPES if t != "SELL_CARDS")


def cue_table():
    cues = []
    cues.append({"id": "score_my_points", "group": "a1", "idx": 727, "step_real": 1.0, "scale": 1.0,
                 "delta_obs": 1.0, "expected_sign": 1})
    cues.append({"id": "score_op_points", "group": "a1", "idx": 728, "step_real": 1.0, "scale": 1.0,
                 "delta_obs": 1.0, "expected_sign": -1})
    res = [
        ("mc_own", 87, 1.0, 393.0, 1), ("mc_op", 265, 1.0, 393.0, -1),
        ("plants_own", 88, 1.0, 83.0, 1), ("plants_op", 266, 1.0, 83.0, -1),
        ("heat_own", 89, 1.0, 200.0, 1), ("heat_op", 267, 1.0, 200.0, -1),
        ("mc_income_plus_tr_own", 81, 1.0, 121.0, 1), ("mc_income_plus_tr_op", 259, 1.0, 121.0, -1),
    ]
    for cid, idx, step, scale, sign in res:
        cues.append({"id": cid, "group": "a2", "idx": idx, "step_real": step, "scale": scale,
                     "delta_obs": step / scale, "expected_sign": sign, "kind": "resource_income"})
    for i, m in enumerate(common.MILESTONE_NAMES):
        cues.append({"id": "milestone_%s_me" % m, "group": "a2", "idx": 1260 + 2 * i, "step_real": 1.0,
                     "scale": 1.0, "delta_obs": 1.0, "expected_sign": 1, "kind": "milestone",
                     "eligible": "base_lt_0.5"})
        cues.append({"id": "milestone_%s_op" % m, "group": "a2", "idx": 1261 + 2 * i, "step_real": 1.0,
                     "scale": 1.0, "delta_obs": 1.0, "expected_sign": -1, "kind": "milestone",
                     "eligible": "base_lt_0.5"})
    return cues


def file_sha(path):
    return common.file_sha256(path)


def validate_args(args):
    if int(args.rows_per_type) != ROWS_PER_TYPE:
        raise common.ValidationError("rows-per-type locked to 400")
    if int(args.seed) != SEED:
        raise common.ValidationError("seed locked to 45110")
    packs = args.packs.split(",")
    if packs != list(common.PACKS):
        raise common.ValidationError("packs must be exactly C:/ares/pack/cycle8,C:/ares/pack/world_ps0")
    if os.path.normpath(args.models).replace("\\", "/").lower() != common.MODEL_DIR.lower():
        raise common.ValidationError("models must be %s" % common.MODEL_DIR)
    return packs


def sample_pack(pack, names_len, rng):
    if not os.path.isdir(pack):
        raise common.ValidationError("pack missing: %s" % pack)
    manifest_path = os.path.join(pack, "manifest.json")
    if not os.path.exists(manifest_path):
        raise common.ValidationError("manifest missing in %s" % pack)
    with open(manifest_path, encoding="utf-8") as handle:
        manifest = json.load(handle)
    if int(manifest.get("obsSize", -1)) != common.OBS_SIZE \
            or manifest.get("observationHash") != common.OBSERVATION_HASH \
            or "2026-12a" not in str(manifest.get("observationLayout", "")) \
            or not str(manifest.get("source", "")).upper().startswith("C:/ARES/SPL/"):
        raise common.ValidationError("pack manifest metadata mismatch in %s" % pack)
    types = manifest.get("types", {})
    if "SELL_CARDS" in types:
        raise common.ValidationError("SELL_CARDS must be absent from pack %s" % pack)
    for t in PRESENT_TYPES:
        if t not in types:
            raise common.ValidationError("pack %s lacks type %s" % (pack, t))
    out = {"manifest": manifest, "manifest_sha256": file_sha(manifest_path), "types": {}, "missing": ["SELL_CARDS"]}
    total_rows = 0
    for t in common.PROFILE_TYPES:
        if t == "SELL_CARDS":
            continue
        obs_path = os.path.join(pack, t + ".obs.f16")
        lab_path = os.path.join(pack, t + ".lab.npz")
        if not os.path.exists(obs_path) or not os.path.exists(lab_path):
            raise common.ValidationError("pack %s missing files for %s" % (pack, t))
        lab = np.load(lab_path, mmap_mode="r")
        needed = ("keep", "margin", "outcome", "game", "round", "seat")
        for k in needed:
            if k not in lab:
                raise common.ValidationError("lab %s/%s lacks %s" % (pack, t, k))
        keep = np.asarray(lab["keep"], dtype=bool)
        kept = np.flatnonzero(keep)
        if len(kept) > ROWS_PER_TYPE:
            chosen = rng.choice(kept, size=ROWS_PER_TYPE, replace=False)
            chosen = np.sort(chosen)
        else:
            chosen = kept
        if len(chosen) < 100:
            raise common.ValidationError("sampled type %s/%s rows %d < 100" % (pack, t, len(chosen)))
        obs = np.memmap(obs_path, dtype="<f2", mode="r", shape=(len(keep), common.OBS_SIZE))
        obs_sel = np.asarray(obs[chosen], dtype=np.float32)
        if not np.isfinite(obs_sel).all():
            raise common.ValidationError("non-finite sampled obs %s/%s" % (pack, t))
        margin = np.asarray(lab["margin"][chosen], dtype=np.float64)
        outcome = np.asarray(lab["outcome"][chosen], dtype=np.float64)
        game = np.asarray(lab["game"][chosen], dtype=np.int64)
        rnd = np.asarray(lab["round"][chosen], dtype=np.int64)
        seat = np.asarray(lab["seat"][chosen], dtype=np.int64)
        if not (np.isfinite(margin).all() and np.isfinite(outcome).all()):
            raise common.ValidationError("non-finite labels %s/%s" % (pack, t))
        out["types"][t] = {"obs": obs_sel, "margin": margin, "outcome": outcome, "game": game,
                           "round": rnd, "seat": seat}
        total_rows += len(chosen)
    if total_rows < 4000:
        raise common.ValidationError("sampled total rows %d < 4000 in %s" % (total_rows, pack))
    out["total_rows"] = total_rows
    return out


def cue_rows(pack_data):
    obs = np.concatenate([pack_data["types"][t]["obs"] for t in CUE_TYPES], axis=0)
    games = np.concatenate([pack_data["types"][t]["game"] for t in CUE_TYPES], axis=0)
    if len(obs) < 3500:
        raise common.ValidationError("cue rows %d < 3500" % len(obs))
    if sum(1 for t in CUE_TYPES if len(pack_data["types"][t]["obs"]) >= 100) < 10:
        raise common.ValidationError("fewer than 10 cue types >=100 rows")
    return obs, games


def critic_for_type(t, models):
    if t == "PICK_PHASE":
        return [models["phase"]]
    if t == "MULLIGAN":
        return [models["mulligan"]]
    return [models["value_1"], models["value_2"], models["value_3"]]


def forward_critic(critics, clip, obs):
    outs = [common.forward_value(m["params"], clip, obs) * 20.0 for m in critics]
    return np.asarray(outs, dtype=np.float64), np.mean(outs, axis=0)


def calibration_metrics(pred, actual, outcome):
    pred = np.asarray(pred, dtype=np.float64)
    actual = np.asarray(actual, dtype=np.float64)
    outcome = np.asarray(outcome, dtype=np.float64)
    n = len(pred)
    if n == 0:
        return {"n": 0}
    sse = float(np.sum((actual - pred) ** 2))
    sst = float(np.sum((actual - np.mean(actual)) ** 2))
    r2 = float(1.0 - sse / sst) if sst > 0 else None
    pos = outcome > 0.5
    auc = None
    if pos.any() and (~pos).any():
        ranks = _ranks(pred)
        npos = int(pos.sum())
        nneg = n - npos
        auc = float((np.sum(ranks[pos]) - npos * (npos + 1) / 2.0) / (npos * nneg))
    vp = float(np.var(pred))
    slope = float(np.mean((pred - np.mean(pred)) * (actual - np.mean(actual))) / vp) if vp > 0 else None
    return {"n": int(n), "r2": r2, "auc": auc, "slope": slope,
            "mean_predicted": float(np.mean(pred)), "mean_actual": float(np.mean(actual)),
            "rmse": float(np.sqrt(np.mean((actual - pred) ** 2)))}


def _ranks(x):
    x = np.asarray(x, dtype=np.float64)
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


def bootstrap_ratio(cluster_sums_by_model, cluster_counts, n_boot=BOOT_N, rng=None):
    # cluster_sums_by_model: list of arrays [G] (model 0 ensemble?); returns list of (mean, ci_low, ci_high)
    sums = np.asarray(cluster_sums_by_model, dtype=np.float64)
    counts = np.asarray(cluster_counts, dtype=np.float64)
    g = len(counts)
    idx = rng.integers(0, g, size=(n_boot, g))
    denom = np.sum(counts[idx], axis=1)
    out = []
    for s in sums:
        ratio = np.sum(s[idx], axis=1) / denom
        out.append((float(np.mean(s) / max(1e-12, np.mean(counts)) if False else np.sum(s) / np.sum(counts)),
                    float(np.percentile(ratio, 2.5, method="linear")),
                    float(np.percentile(ratio, 97.5, method="linear"))))
    return out


def cue_violates(cue, ens):
    if cue["group"] == "a1":
        if cue["id"] == "score_my_points":
            return bool(ens["mean"] < 0.25 and ens["ci_high"] < 0.50)
        return bool(ens["mean"] > -0.25 and ens["ci_low"] > -0.50)
    e = cue["expected_sign"]
    return bool(e * ens["mean"] <= -0.25
                and ((e == 1 and ens["ci_high"] < 0.0) or (e == -1 and ens["ci_low"] > 0.0)))


def audit_cues(pack_datas, models, clip):
    cues = cue_table()
    # precompute base predictions on cue rows
    base = {}
    for pname in common.PACKS_PLAIN if hasattr(common, "PACKS_PLAIN") else ("cycle8", "world_ps0"):
        pass
    pack_names = ("cycle8", "world_ps0")
    for pn, pack in zip(pack_names, pack_datas):
        obs, games = cue_rows(pack)
        base[pn] = {"obs": obs, "games": games}
        for mname in ("value_1", "value_2", "value_3"):
            base[pn][mname] = common.forward_value(models[mname]["params"], clip, obs) * 20.0
        base[pn]["ensemble"] = (base[pn]["value_1"] + base[pn]["value_2"] + base[pn]["value_3"]) / 3.0
        if len(obs) < 3500:
            raise common.ValidationError("cue rows < 3500")
    rng = np.random.default_rng(BOOT_SEED)
    result = {}
    for pn in pack_names:
        result[pn] = {}
        obs = base[pn]["obs"]
        games = base[pn]["games"]
        for cue in cues:
            idx = cue["idx"]
            delta_obs = cue["delta_obs"]
            if cue.get("eligible") == "base_lt_0.5":
                mask = obs[:, idx] < 0.5
            else:
                mask = np.ones(len(obs), dtype=bool)
            n_rows = int(mask.sum())
            if n_rows < MIN_BOOT_ROWS or len(np.unique(games[mask])) < MIN_BOOT_GAMES:
                result[pn][cue["id"]] = {"n_rows": n_rows, "n_games": int(len(np.unique(games[mask]))),
                                         "status": "insufficient_rows", "violates_pack": False}
                continue
            pert = obs[mask].copy()
            pert[:, idx] += np.float32(delta_obs)
            deltas = {}
            for mname in ("value_1", "value_2", "value_3"):
                p = common.forward_value(models[mname]["params"], clip, pert) * 20.0
                deltas[mname] = p - base[pn][mname][mask]
            deltas["ensemble"] = (deltas["value_1"] + deltas["value_2"] + deltas["value_3"]) / 3.0
            gsub = games[mask]
            uniq = np.unique(gsub)
            cluster_counts = np.asarray([np.sum(gsub == g) for g in uniq], dtype=np.float64)
            model_sums = []
            model_order = ("ensemble", "value_1", "value_2", "value_3")
            for mname in model_order:
                arr = deltas[mname]
                model_sums.append(np.asarray([np.sum(arr[gsub == g]) for g in uniq], dtype=np.float64))
            stats = bootstrap_ratio(model_sums, cluster_counts, BOOT_N, rng)
            per_model = {}
            for m_i, mname in enumerate(model_order):
                pt, lo, hi = stats[m_i]
                per_model[mname] = {"mean": pt, "ci_low": lo, "ci_high": hi}
            ens = per_model["ensemble"]
            violates = cue_violates(cue, ens)
            result[pn][cue["id"]] = {
                "n_rows": n_rows, "n_games": int(len(uniq)), "clusters_G": int(len(uniq)),
                "status": "ok", "ensemble": ens, "per_model": per_model,
                "violates_pack": violates,
            }
    return cues, result


def gate_a(cues, cue_results):
    firing = []
    by_pack_names = ("cycle8", "world_ps0")
    def valid_cue(cid):
        return all(cue_results[pn][cid].get("status") == "ok" for pn in by_pack_names)
    a1_order = ["score_my_points", "score_op_points"]
    a1_fire = []
    for cid in a1_order:
        if valid_cue(cid) and all(cue_results[pn][cid]["violates_pack"] for pn in by_pack_names):
            a1_fire.append(cid)
    a2_fire = []
    for cue in cues:
        if cue["group"] != "a2":
            continue
        cid = cue["id"]
        if valid_cue(cid) and all(cue_results[pn][cid]["violates_pack"] for pn in by_pack_names):
            a2_fire.append(cid)
    firing = a1_fire + a2_fire
    target = None
    if a1_fire:
        target = a1_fire[0]
    elif a2_fire:
        cue_order = {c["id"]: i for i, c in enumerate(cues)}
        target = sorted(a2_fire, key=lambda cid: (-abs(cue_results["cycle8"][cid]["ensemble"]["mean"]),
                                                  cue_order[cid]))[0]
    return {
        "a1_fires": bool(a1_fire), "a1_firing_cues": a1_fire,
        "a2_fires": bool(a2_fire), "a2_firing_cues": a2_fire,
        "fires": bool(firing), "firing_cues": firing, "target_cue": target,
    }


def gate_b(live_profile, profile_games):
    candidates = []
    for t in common.PROFILE_TYPES:
        if t in common.DIRECT_PATH_TYPES or t == "SELL_CARDS":
            continue
        m = live_profile[t]
        if m["countGe2Menus"] < 100 or m["rankedMenus"] < 100:
            continue
        freq = m["freq"]
        low_conf_rate = m["lowConfRate"]
        if freq < 0.50 or low_conf_rate < 0.50:
            continue
        headroom = freq * low_conf_rate
        candidates.append({"type": t, "freq": freq, "lowConfRate": low_conf_rate, "headroom": headroom})
    candidates.sort(key=lambda x: (-x["headroom"], common.PROFILE_TYPES.index(x["type"])))
    top5 = candidates[:5]
    fires = bool(top5 and top5[0]["headroom"] >= 0.50)
    return {"fires": fires, "candidates": candidates, "top5": top5,
            "target_type": top5[0]["type"] if fires else None}


def gate_c(live_profile):
    defects = []
    for t in common.PROFILE_TYPES:
        if t == "SELL_CARDS":
            continue
        m = live_profile[t]
        if m["menus"] < 100:
            defects.append({"type": t, "reason": "dead_type"})
        if t in common.SEARCH_PATH_TYPES and t != "SELL_CARDS":
            if m["rankedMenus"] == 0 and (m["menus"] >= 100 or m["countGe2Menus"] >= 100):
                defects.append({"type": t, "reason": "search_path_no_ranked"})
    return {"fires": bool(defects), "defects": defects, "defect_types": sorted({d["type"] for d in defects}),
            "direct_path_note": "direct-path types excluded from ranked==0 coverage defect; fallback-only scores reported"}


def verdict_from_gates(gate_c_res, gate_a_res, gate_b_res):
    if gate_c_res["fires"]:
        return "AUDIT_COVERAGE_DEFECT", 0
    if gate_a_res["fires"]:
        return "AUDIT_TARGET_CUE", 0
    if gate_b_res["fires"]:
        return "AUDIT_TARGET_TYPE", 0
    return "AUDIT_NO_TARGET", 3


def live_profile_metrics(profile):
    games = int(profile["games"])
    out = {}
    for t in common.PROFILE_TYPES:
        st = profile["byType"][t]
        freq = st["countGe2Menus"] / float(games)
        ranked = int(st["rankedMenus"])
        low = int(st["lowConfMenus"])
        low_rate = low / float(ranked) if ranked > 0 else 0.0
        menus = int(st["menus"])
        override = st["policyArgmaxDiffersDeployedMenus"] / float(menus) if menus > 0 else 0.0
        cg2 = int(st["countGe2Menus"])
        stop_type = t in common.STOP_TYPES
        out[t] = {
            "selectionPath": st["selectionPath"], "directPath": t in common.DIRECT_PATH_TYPES,
            "menus": menus, "count1Menus": int(st["count1Menus"]), "countGe2Menus": cg2,
            "freq": float(freq), "rankedMenus": ranked, "unrankedMenus": int(st["unrankedMenus"]),
            "lowConfMenus": low, "lowConfRate": float(low_rate), "overrideRate": float(override),
            "policyStopRate": float(int(st["policyStopMenus"]) / float(cg2)) if (stop_type and cg2 > 0) else 0.0,
            "deployedStopRate": float(int(st["deployedStopMenus"]) / float(cg2)) if (stop_type and cg2 > 0) else 0.0,
            "top1EqualsDeployedRate": float(int(st["top1EqualsDeployedMenus"]) / float(ranked)) if ranked > 0 else 0.0,
            "headroom": float(freq * low_rate),
        }
    return out


def run_audit(args):
    packs_paths = validate_args(args)
    out = common.check_coplan25_out(args.out)
    log_path = out + ".log"
    meta_path = out + ".log.meta.json"
    for p in (out, log_path, meta_path):
        if os.path.exists(p):
            raise SystemExit("decision_value_audit: refusing overwrite, exists: %s" % p)
    for path in (args.profile, args.names):
        if not os.path.exists(path):
            raise common.ValidationError("missing input: %s" % path)
    with open(args.profile, encoding="utf-8") as handle:
        profile = json.load(handle)
    common.validate_profile(profile, check_liveness=True)
    with open(args.names, encoding="utf-8") as handle:
        names = json.load(handle)
    common.verify_names(names)
    scales = [1.0] * common.OBS_SIZE
    for idx, sc in common.SCALES.items():
        scales[idx] = sc
    common.verify_scales(scales)
    models = {}
    for n in ("value_1", "value_2", "value_3", "phase", "mulligan"):
        meta, params = common.load_value_model(os.path.join(args.models, n))
        models[n] = {"meta": meta, "params": params}
    pack_datas = []
    rng = np.random.default_rng(SEED)
    pack_hashes = {}
    for pack in packs_paths:
        pd = sample_pack(pack, len(names), rng)
        pack_datas.append(pd)
        pack_hashes[os.path.basename(pack)] = pd["manifest_sha256"]
    clip = common.VALUE_CLIP
    live = live_profile_metrics(profile)
    cues, cue_results = audit_cues(pack_datas, models, clip)
    gate_a_res = gate_a(cues, cue_results)
    gate_b_res = gate_b(live, int(profile["games"]))
    gate_c_res = gate_c(live)
    verdict, code = verdict_from_gates(gate_c_res, gate_a_res, gate_b_res)
    # calibration descriptive per pack/type/round band using assigned critic
    calibration = {}
    for pn, pd in zip(("cycle8", "world_ps0"), pack_datas):
        all_rows = []
        by_type = {}
        bands = {"round_le_8": [], "round_9_14": [], "round_ge_15": []}
        for t in common.PROFILE_TYPES:
            if t == "SELL_CARDS":
                continue
            d = pd["types"][t]
            critics = critic_for_type(t, models)
            per_member, ens = forward_critic(critics, clip, d["obs"])
            m = calibration_metrics(ens, d["margin"], d["outcome"])
            m["critic"] = "phase" if t == "PICK_PHASE" else ("mulligan" if t == "MULLIGAN" else "trio_mean")
            m["members"] = [calibration_metrics(per_member[i], d["margin"], d["outcome"])
                            for i in range(len(per_member))]
            by_type[t] = m
            all_rows.append((ens, d["margin"], d["outcome"]))
            for band, mask in (("round_le_8", d["round"] <= 8), ("round_9_14", (d["round"] >= 9) & (d["round"] <= 14)),
                               ("round_ge_15", d["round"] >= 15)):
                if mask.any():
                    bands[band].append((ens[mask], d["margin"][mask], d["outcome"][mask]))
        pred = np.concatenate([x[0] for x in all_rows])
        obs_lab = np.concatenate([x[1] for x in all_rows])
        outcome = np.concatenate([x[2] for x in all_rows])
        overall = calibration_metrics(pred, obs_lab, outcome)
        band_out = {}
        for band, chunks in bands.items():
            if chunks:
                band_out[band] = calibration_metrics(np.concatenate([x[0] for x in chunks]),
                                                     np.concatenate([x[1] for x in chunks]),
                                                     np.concatenate([x[2] for x in chunks]))
            else:
                band_out[band] = {"n": 0}
        calibration[pn] = {"overall": overall, "by_type": by_type, "by_round_band": band_out}
    critic_models = {}
    for n in ("value_1", "value_2", "value_3", "phase", "mulligan"):
        meta = models[n]["meta"]
        critic_models[n] = {"modelHash": meta.get("weightsSha256"), "tree_sha256": meta.get("tree_sha256"),
                            "weightsCount": meta.get("weightsCount"), "clip": meta.get("clip"),
                            "obsSize": meta.get("obsSize"), "hidden": meta.get("hidden"),
                            "observationHash": meta.get("observationHash")}
    target = {"kind": "none", "name": None}
    if verdict == "AUDIT_COVERAGE_DEFECT":
        target = {"kind": "coverage", "name": gate_c_res["defect_types"][0] if gate_c_res["defect_types"] else None,
                  "details": gate_c_res["defects"]}
    elif verdict == "AUDIT_TARGET_CUE":
        target = {"kind": "cue", "name": gate_a_res["target_cue"]}
    elif verdict == "AUDIT_TARGET_TYPE":
        target = {"kind": "type", "name": gate_b_res["target_type"]}
    models_meta_bytes = json.dumps({k: critic_models[k] for k in sorted(critic_models)},
                                   sort_keys=True, separators=(",", ":")).encode()
    report = {
        "type": "decision_value_audit", "schema": "decision_audit_v1", "verdict": verdict, "code": code,
        "in_sample_disclosure": "cycle8 and world_ps0 are zero-lineage training packs for at least one member; "
                                "Module B is a standalone trio/phase/mulligan function audit, not the live symmetric "
                                "search score, and is in-sample descriptive only; Gate A licenses only a held-out-"
                                "pre-screened pilot; no champion/NETWORK/served inputs were read.",
        "profile_checks": {"profile_valid": True, "games": int(profile["games"]),
                           "seed": int(profile["seed"]), "threads": int(profile["threads"]),
                           "liveness": True},
        "live_profile": live, "gate_b": gate_b_res, "gate_c": gate_c_res,
        "cue_audit": {"step_table": {c["id"]: c for c in cues}, "cues": {cid: {pn: cue_results[pn][cid]
                                                                              for pn in ("cycle8", "world_ps0")}
                                                                         for cid in [c["id"] for c in cues]}},
        "gate_a1": {"fires": gate_a_res["a1_fires"], "cue": gate_a_res["target_cue"] if gate_a_res["a1_fires"] else None,
                    "firing_cues": gate_a_res["a1_firing_cues"]},
        "gate_a2": {"fires": gate_a_res["a2_fires"], "cue": gate_a_res["target_cue"] if (not gate_a_res["a1_fires"] and gate_a_res["a2_fires"]) else None,
                    "firing_cues": gate_a_res["a2_firing_cues"]},
        "calibration": calibration, "critic_models": critic_models,
        "bootstrap": {"seed": BOOT_SEED, "n_resamples": BOOT_N, "cluster": "game",
                      "estimator": "ratio_sum_count", "percentiles": [2.5, 97.5],
                      "stream_order": "locked pack then cue order"},
        "power_disclosure": {"module_a": "census over 200 games; thresholds gap<=50, freq>=0.50, headroom>=0.50 "
                                          "arbitrary pre-registered choices",
                             "module_b": "<=400 rows/type/pack sample seed45110; 32 cues without multiplicity "
                                         "correction; in-sample standalone function audit, not play-strength test"},
        "hashes": {"profile_sha256": file_sha(args.profile),
                   "packs_manifest_sha256": pack_hashes,
                   "models_metadata_sha256": hashlib.sha256(models_meta_bytes).hexdigest(),
                   "names_sha256": file_sha(args.names)},
        "target": target,
    }
    parent = os.path.dirname(out)
    if not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    tmp = out + ".tmp"
    if os.path.exists(tmp):
        raise SystemExit("decision_value_audit: temp exists: %s" % tmp)
    try:
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(report, handle, indent=1)
        os.replace(tmp, out)
    except Exception:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
    print("[DECISION-AUDIT] verdict=%s code=%d target=%s gateA1=%s gateA2=%s gateB=%s gateC=%s"
          % (verdict, code, json.dumps(target), json.dumps(gate_a_res["a1_firing_cues"]),
             json.dumps(gate_a_res["a2_firing_cues"]), json.dumps(gate_b_res["top5"]),
             json.dumps(gate_c_res["defect_types"])), flush=True)
    return report, code


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", required=True)
    parser.add_argument("--names", required=True)
    parser.add_argument("--packs", required=True)
    parser.add_argument("--models", required=True)
    parser.add_argument("--rows-per-type", type=int, default=ROWS_PER_TYPE)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    try:
        out = common.check_coplan25_out(args.out)
    except SystemExit as error:
        print("decision_value_audit: %s" % error, flush=True)
        return 1
    try:
        report, code = run_audit(args)
    except (ValueError, KeyError, TypeError, common.ValidationError, OSError) as error:
        print("decision_value_audit: VOID %s" % error, flush=True)
        return 1
    except SystemExit as error:
        print("decision_value_audit: VOID %s" % error, flush=True)
        return 1
    return code


if __name__ == "__main__":
    sys.exit(main())
