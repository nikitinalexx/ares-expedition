"""Round 27 torch-free held-out pilot screen: round-26 cue-twin repair + A2 preservation bars.

Valid report written for CUE_PRESERVE_GO (exit 0) or CUE_PRESERVE_FILTER_REJECT (exit 3); any validity/hash/schema/
sampling/A2-insufficient/internal failure is VOID (exit 1, no report/log/meta, temp removed, sentinel untouched).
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
import cue_preserve_common as common  # noqa: E402
import cue_twin_common as ct  # noqa: E402
import cue_twin_screen as tscr  # noqa: E402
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
SERIES_NAMES = tscr.SERIES_NAMES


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
        out = common.check_coplan27_out(args.out)
    except SystemExit as error:
        raise ScreenVoid("V_cli_args_paths_out", str(error))
    if _norm(args.candidate).lower() != _norm(RUN_DIR).lower():
        raise ScreenVoid("V_cli_args_paths_out", "candidate must be %s" % RUN_DIR)
    if _norm(args.parent_models).lower() != _norm(PARENT_MODELS).lower():
        raise ScreenVoid("V_cli_args_paths_out", "parent-models must be %s" % PARENT_MODELS)
    packs = [p.strip() for p in str(args.packs).split(",")]
    if [_norm(p).lower() for p in packs] != [_norm(p).lower() for p in PACKS]:
        raise ScreenVoid("V_cli_args_paths_out", "packs must be exactly %s,%s" % PACKS)
    if _norm(args.names).lower() != _norm(NAMES).lower():
        raise ScreenVoid("V_cli_args_paths_out", "names must be %s" % NAMES)
    if int(args.rows_per_type) != ROWS_PER_TYPE or int(args.seed) != SEED \
            or int(args.boot_seed) != CUE_BOOT_SEED:
        raise ScreenVoid("V_cli_args_paths_out", "locked values rows-per-type=400 seed=47110 boot-seed=47120")
    for path in (out, out + ".log", out + ".log.meta.json"):
        if os.path.exists(path):
            raise ScreenVoid("V_cli_args_paths_out", "output/log/meta exists (refusing overwrite): %s" % path)
    return out, out + ".log", out + ".log.meta.json"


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
    for pn in common.PACK_NAMES:
        base = pack_bases[pn]
        m = base["margin"]
        expected[pn] = {
            "own_mean": float(np.mean(np.clip(m + 1.0, -common.CLIP_BOUNDS, common.CLIP_BOUNDS)
                                       - np.clip(m, -common.CLIP_BOUNDS, common.CLIP_BOUNDS))),
            "op_mean": float(np.mean(np.clip(m - 1.0, -common.CLIP_BOUNDS, common.CLIP_BOUNDS)
                                      - np.clip(m, -common.CLIP_BOUNDS, common.CLIP_BOUNDS))),
            "saturated_fraction": float(np.mean(np.abs(m) >= common.CLIP_BOUNDS)),
            "rows": len(m),
        }
    for cue in cues:
        cid = cue["id"]
        results[cid] = {}
        idx = cue["idx"]
        for pn in common.PACK_NAMES:
            base = pack_bases[pn]
            obs, games = base["obs"], base["game"]
            mask = obs[:, idx] < 0.5 if cue.get("eligible") == "base_lt_0.5" else np.ones(len(obs), dtype=bool)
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
            series = {name: {"mean": mean, "ci_low": lo, "ci_high": hi}
                      for name, (mean, lo, hi) in zip(SERIES_NAMES, stats)}
            results[cid][pn] = {"n_rows": n_rows, "n_games": n_games, "clusters_G": int(len(uniq)),
                                "status": "ok", "series": series}
    step_table = {cue["id"]: dict(cue) for cue in cues}
    return {"step_table": step_table, "expected_clipped_target_derivative": expected, "cues": results}


def member_delta_vs_parent(cue_audit_res):
    out = {}
    expected_ids = [c["id"] for c in common.A2_CUES]
    for pn in common.PACK_NAMES:
        per = {}
        max_abs = -1.0
        argmax = None
        for cid in expected_ids:
            entry = cue_audit_res["cues"][cid][pn]
            ps = entry["series"]["parent_value_3"]
            cs = entry["series"]["candidate_value_3"]
            delta = float(cs["mean"]) - float(ps["mean"])
            abs_d = abs(delta)
            per[cid] = {
                "parent_mean": float(ps["mean"]), "candidate_mean": float(cs["mean"]),
                "delta": delta, "abs_delta": abs_d,
                "n_rows": int(entry["n_rows"]), "n_games": int(entry["n_games"]),
                "parent_ci": [float(ps["ci_low"]), float(ps["ci_high"])],
                "candidate_ci": [float(cs["ci_low"]), float(cs["ci_high"])],
            }
            if abs_d > max_abs:
                max_abs = abs_d
                argmax = cid
        out[pn] = {"per_cue": per, "max_abs_delta": float(max_abs), "argmax": argmax}
    return out


def _shim_call(func, *args, **kwargs):
    try:
        return func(*args, **kwargs)
    except tscr.ScreenVoid as error:
        _void(error.condition if error.condition.startswith("V_") else "V_internal_bootstrap", str(error))


def build_conditions(max_abs_diff, cue_res, fit, a2):
    base_conds = _shim_call(tscr.build_conditions, max_abs_diff, cue_res, fit, a2)
    conds = list(base_conds)
    for pn in common.PACK_NAMES:
        block = a2["member_delta_vs_parent"][pn]
        val = float(block["max_abs_delta"])
        conds.append({
            "id": "S_preserve_A2_member_delta_%s" % pn,
            "passed": bool(val <= 0.50),
            "value": {"max_abs_delta": val, "argmax": block["argmax"]},
            "bar": "max over 30 A2 cues |candidate_member_mean - parent_member_mean| <= 0.50 margin pts",
        })
    if [c["id"] for c in conds] != list(common.CONDITION_IDS):
        _void("V_internal_bootstrap", "condition order mismatch")
    return conds


def _parent_metadata_sha(parents):
    payload = {name: {"weightsSha256": parents[name]["meta"].get("weightsSha256"),
                      "tree_sha256": str(parents[name]["meta"].get("tree_sha256"))[:16]}
               for name in ("value_1", "value_2", "value_3")}
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _source_diff_sha():
    files = ["ml/train_value.py", "ml/cue_preserve_common.py", "ml/cue_preserve_screen.py",
             "ml/tests/test_cue_preserve_common.py", "ml/tests/test_cue_preserve_screen.py",
             "ml/tests/test_cue_preserve_train.py"]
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


def enforce_all_cues_ok(cue_audit_res):
    for cue in common.cue_table():
        for pn in common.PACK_NAMES:
            entry = cue_audit_res.get("cues", {}).get(cue["id"], {}).get(pn)
            if not isinstance(entry, dict) or entry.get("status") != "ok":
                _void("V_internal_bootstrap", "cue %s/%s status not ok -> VOID" % (cue["id"], pn))
    return True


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
        if "known" in msg and ("hash" in msg or "zero_world" in msg):
            _void("V_candidate_weights_distinct_known", msg)
        if any(k in msg for k in ("metrics", "init_from", "config", "cue_twins", "cue_preserve",
                                  "history", "export_check", "val_r2", "device", "best_epoch")):
            _void("V_candidate_train_metrics", msg)
        _void("V_candidate_model", msg)
    if candidate["meta"].get("weightsSha256") in common.KNOWN_WEIGHTS_SHA \
            or str(candidate["meta"].get("tree_sha256", ""))[:16] in common.KNOWN_TREE_HASHES:
        _void("V_candidate_weights_distinct_known", "candidate hash equals excluded known hash")
    try:
        parents = common.validate_parent_models(args.parent_models)
    except common.ValidationError as error:
        _void("V_parent_models", str(error))
    models = {
        "parent_value_1": parents["value_1"], "parent_value_2": parents["value_2"],
        "parent_value_3": parents["value_3"], "candidate_value_3": candidate,
    }
    rng = np.random.default_rng(SEED)
    pack_data = {}
    pack_hashes = {}
    for pn, pack_path in zip(common.PACK_NAMES, args.packs.split(",")):
        try:
            data = tscr.sample_pack_data(_norm(pack_path), pn, rng, expected_heldout.get(pn))
        except tscr.ScreenVoid as error:
            _void(error.condition, str(error))
        pack_data[pn] = data
        pack_hashes[pn] = data["manifest_sha256"]
    if sum(pack_data[pn]["heldout_rows"] for pn in common.PACK_NAMES) != int(expected_rowval):
        _void("V_heldout_split_proof", "total heldout rows != %d" % int(expected_rowval))
    if pack_data["cycle8"]["heldout_games"] & pack_data["world_ps0"]["heldout_games"]:
        _void("V_heldout_split_proof", "cross-pack heldout game ids overlap")
    pack_bases = {}
    sampled_games = {}
    for pn in common.PACK_NAMES:
        obs, margin, outcome, game = tscr._concat_pack(pack_data[pn])
        preds = base_predictions(models, obs)
        pack_bases[pn] = {"obs": obs, "margin": margin, "outcome": outcome, "game": game, "preds": preds}
        sampled_games[pn] = int(len(np.unique(game)))
    max_diff = 0.0
    for pn in common.PACK_NAMES:
        diff = np.max(np.abs(pack_bases[pn]["preds"]["candidate_value_3"]
                             - pack_bases[pn]["preds"]["parent_value_3"]))
        max_diff = max(max_diff, float(diff))
    if not math.isfinite(max_diff):
        _void("V_internal_bootstrap", "non-finite prediction diff")
    cue_audit_res = cue_audit(pack_bases, models)
    # NEW round-27 validity rule: all 30 A2 cues (and A1 own/op) must be ok in both packs, otherwise VOID
    enforce_all_cues_ok(cue_audit_res)
    try:
        fit_res = tscr.fit_evaluation(pack_bases, models)
        a2_base = tscr.a2_safety(cue_audit_res)
    except tscr.ScreenVoid as error:
        _void(error.condition if error.condition.startswith("V_") else "V_internal_bootstrap", str(error))
    mdp = member_delta_vs_parent(cue_audit_res)
    a2_res = {
        "parent_member_fires": a2_base["parent_member_fires"],
        "candidate_member_fires": a2_base["candidate_member_fires"],
        "parent_trio_fires": a2_base["parent_trio_fires"],
        "candidate_trio_fires": a2_base["candidate_trio_fires"],
        "series_means_cis": a2_base["series_means_cis"],
        "member_delta_vs_parent": mdp,
    }
    conditions = build_conditions(max_diff, cue_audit_res, fit_res, a2_res)
    fires = any(not c["passed"] for c in conditions)
    verdict = "CUE_PRESERVE_FILTER_REJECT" if fires else "CUE_PRESERVE_GO"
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
    report = {
        "type": "cue_preserve_screen", "schema": "cue_preserve_screen_v1",
        "verdict": verdict, "code": code,
        "heldout_disclosure": common.HELDOUT_DISCLOSURE,
        "in_sample_disclosure": common.IN_SAMPLE_DISCLOSURE,
        "offline_regularizer_disclosure": common.OFFLINE_DISCLOSURE,
        "liveness": {vid: True for vid in common.LIVENESS_IDS},
        "candidate": {
            "path": _norm(args.candidate),
            "weightsSha256": candidate["meta"]["weightsSha256"],
            "tree_sha256": str(candidate["meta"]["tree_sha256"])[:16],
            "metrics_checks": {
                "train_metrics_valid": True, "rows_train": 3548053, "rows_val": 394870,
                "cue_twins_enabled": True, "cue_preserve_a2_enabled": True,
                "init_from_verified": True,
            },
            "weights_distinct_known": True,
        },
        "parent_models": {name: {"weightsSha256": parents[name]["meta"]["weightsSha256"],
                                 "tree_sha256": str(parents[name]["meta"]["tree_sha256"])[:16]}
                          for name in ("value_1", "value_2", "value_3")},
        "sampling": sampling,
        "fit_scope": common.FIT_SCOPE_TEXT,
        "cue_audit": cue_audit_res,
        "fit": fit_res,
        "a2_safety": a2_res,
        "gates": {"conditions": conditions, "fires": fires,
                  "condition_order": list(common.CONDITION_IDS)},
        "bootstrap": {
            "cue_seed": 47120, "fit_seed": 47121, "n_resamples": 4000, "cluster": "game",
            "percentile": [2.5, 97.5], "insufficient_consumes_draw": False,
            "rng_order": "locked pack/cue; ok only; fit pack,pooled order",
        },
        "power_disclosure": dict(common.POWER_DISCLOSURE),
        "hashes": hashes,
    }
    try:
        common.validate_screen_report(report)
    except common.ValidationError as error:
        _void("V_internal_bootstrap", "report schema self-check failed: %s" % error)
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
        print("[CUE-PRESERVE-SCREEN] VOID condition=%s code=1 message=%s"
              % (error.condition, str(error)[:400]), flush=True)
        return 1
    except (common.ValidationError, ValueError, KeyError, TypeError, OSError) as error:
        print("[CUE-PRESERVE-SCREEN] VOID condition=V_internal_bootstrap code=1 message=%s"
              % str(error)[:400], flush=True)
        return 1
    failed = [c["id"] for c in report["gates"]["conditions"] if not c["passed"]]
    line = ("[CUE-PRESERVE-SCREEN] verdict=%s code=%d failed=%s rows=%d "
            "preserve_cycle8=%s preserve_world_ps0=%s elapsed=%.1fs"
            % (report["verdict"], code, json.dumps(failed),
               report["sampling"]["rows_per_pack"]["cycle8"] + report["sampling"]["rows_per_pack"]["world_ps0"],
               json.dumps(report["a2_safety"]["member_delta_vs_parent"]["cycle8"]["max_abs_delta"]),
               json.dumps(report["a2_safety"]["member_delta_vs_parent"]["world_ps0"]["max_abs_delta"]),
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
        "candidate": _norm(args.candidate), "parent_models": _norm(args.parent_models),
        "packs": [p.strip() for p in args.packs.split(",")], "names": _norm(args.names),
        "report_sha256": common.file_sha256(out),
        "candidate_weights_sha256": report["candidate"]["weightsSha256"],
        "parent_models_sha256": report["hashes"]["parent_metadata_sha256"],
        "source_diff_sha256": _source_diff_sha(),
        "engine_base_commit": head, "zero_world_stored_commit": "fb944acb",
    }
    with open(meta_path, "w", encoding="utf-8") as handle:
        json.dump(meta, handle, indent=1)
    print(line, flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
