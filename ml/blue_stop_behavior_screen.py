"""Round 29 C.4 held-out behavior/liveness screen: parent vs candidate decprofile on fresh seed 49150."""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import blue_stop_common as common  # noqa: E402
import gen_corpus  # noqa: E402
import decision_audit_common as audit  # noqa: E402

SCRIPT = "blue_stop_behavior_screen"
LOG_SCALARS = (
    "menus", "count1Menus", "countGe2Menus", "policyArgmaxEqualsDeployedMenus",
    "policyArgmaxDiffersDeployedMenus", "rankedMenus", "unrankedMenus", "noFiniteMenus",
    "singleFiniteMenus", "stopIdMenus", "policyStopMenus", "deployedStopMenus", "top1StopMenus",
    "top1EqualsDeployedMenus", "gapMenus", "lowConfMenus", "gapSum", "gapMin", "gapMax",
)
HIST_KEYS = ("policyArgmaxIdHistogram", "deployedIdHistogram")


def check_output_paths(out_path):
    return common.output_paths(out_path, SCRIPT)


def build_java_command(flags, out_path, games, threads, seed, cp=None):
    cp = gen_corpus.classpath() if cp is None else cp
    cmd = ["java", "-Xmx12g"]
    for key in sorted(flags):
        cmd.append("-D%s=%s" % (key, flags[key]))
    cmd.extend(["-cp", cp, "com.terraforming.ares.selfplay.SelfPlayMain", "--mode", "decprofile",
                "--out", out_path, "--games", str(int(games)), "--threads", str(int(threads)),
                "--seed", str(int(seed))])
    return cmd


def run_one(label, bundle, out_path, games, threads, seed, runner=subprocess.run, cp=None):
    norm, log_path, meta_path = check_output_paths(out_path)
    for path in (norm, log_path, meta_path):
        if os.path.exists(path):
            raise SystemExit("%s: refusing overwrite, exists: %s" % (SCRIPT, path))
    flags = common.load_bundle_flags(bundle, SCRIPT)
    cmd = build_java_command(flags, norm, games, threads, seed, cp=cp)
    parent = os.path.dirname(norm)
    if not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    meta = {"label": label, "bundle": bundle, "command": cmd, "games": int(games),
            "threads": int(threads), "seed": int(seed), "returncode": None, "elapsed": None}
    with open(meta_path, "w", encoding="utf-8") as handle:
        json.dump(meta, handle, indent=1)
    started = time.time()
    result = runner(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                    encoding="utf-8", errors="replace")
    elapsed = time.time() - started
    log_text = result.stdout or ""
    with open(log_path, "w", encoding="utf-8") as handle:
        handle.write(log_text)
    meta.update({"returncode": int(result.returncode), "elapsed": elapsed})
    with open(meta_path, "w", encoding="utf-8") as handle:
        json.dump(meta, handle, indent=1)
    if result.returncode != 0:
        raise SystemExit("%s: %s java exited %d (log %s)" % (SCRIPT, label, result.returncode, log_path))
    if not os.path.exists(norm):
        raise SystemExit("%s: %s java exit0 but output missing: %s" % (SCRIPT, label, norm))
    try:
        with open(norm, encoding="utf-8") as handle:
            doc = json.load(handle)
        audit.validate_profile(doc, check_liveness=False)
    except (ValueError, KeyError, TypeError, audit.ValidationError) as error:
        raise SystemExit("%s: %s invalid profile: %s" % (SCRIPT, label, error))
    if int(doc["games"]) != int(games) or int(doc["seed"]) != int(seed) \
            or int(doc["threads"]) != int(threads):
        raise SystemExit("%s: %s profile games/seed/threads mismatch" % (SCRIPT, label))
    c = doc["counters"]
    for key in ("policyArgmaxMissing", "invalidChoiceErrors", "missingAfterChoiceErrors",
                "nonFiniteErrors", "noFiniteMenus"):
        if int(c.get(key, -1)) != 0:
            raise SystemExit("%s: %s profile counter %s != 0" % (SCRIPT, label, key))
    lines = log_text.splitlines()
    common.validate_log_config(lines, flags, "decprofile", SCRIPT, model_dir=flags["ares.agent.models"])
    marker = [l for l in lines if l.startswith("[DECPROFILE] ")]
    if len(marker) != 1:
        raise SystemExit("%s: %s expected one [DECPROFILE] line" % (SCRIPT, label))
    if ("schema=decprofile_v1" not in marker[0] or ("games=%d" % int(games)) not in marker[0]
            or ("seed=%d" % int(seed)) not in marker[0]):
        raise SystemExit("%s: %s DECPROFILE marker mismatch" % (SCRIPT, label))
    meta.update({"file_sha256": common.file_sha256(norm), "log_sha256": common.file_sha256(log_path),
                 "meta_sha256": None, "counters": c})
    with open(meta_path, "w", encoding="utf-8") as handle:
        json.dump(meta, handle, indent=1)
    meta["meta_sha256"] = common.file_sha256(meta_path)
    with open(meta_path, "w", encoding="utf-8") as handle:
        json.dump(meta, handle, indent=1)
    return doc, meta


def blue_summary(st):
    c = st
    rate = int(c["deployedStopMenus"]) / float(int(c["countGe2Menus"])) if int(c["countGe2Menus"]) > 0 else 0.0
    return {
        "count1Menus": int(c["count1Menus"]),
        "countGe2Menus": int(c["countGe2Menus"]),
        "policyStopMenus": int(c["policyStopMenus"]),
        "deployedStopMenus": int(c["deployedStopMenus"]),
        "top1StopMenus": int(c["top1StopMenus"]),
        "deployedStopRate": float(rate),
    }


def per_type_delta(parent_doc, cand_doc):
    out = {}
    changed_types = []
    for t in ("PERFORM_BLUE_ACTION", "PICK_PHASE", "MULLIGAN"):
        p = parent_doc["byType"][t]
        c = cand_doc["byType"][t]
        pd = {}
        any_diff = False
        for field in LOG_SCALARS:
            pv = p.get(field)
            cv = c.get(field)
            if pv is not None and cv is not None:
                if float(pv) != float(cv):
                    any_diff = True
                pd[field] = {"parent": pv, "candidate": cv,
                             "delta": float(cv) - float(pv) if audit._is_num(cv) and audit._is_num(pv) else None}
        for hk in HIST_KEYS:
            if p.get(hk) != c.get(hk):
                any_diff = True
        if p.get("seats") != c.get("seats") or p.get("turnBands") != c.get("turnBands"):
            any_diff = True
        out[t] = pd
        if t in ("PICK_PHASE", "MULLIGAN") and any_diff:
            changed_types.append(t)
    return out, changed_types


def run_screen(parent, candidate, games, threads, seed, out_parent, out_candidate, out,
               runner=None, cp=None):
    if runner is None:
        runner = subprocess.run
    norm_out, log_out, meta_out = check_output_paths(out)
    if os.path.exists(norm_out) or os.path.exists(log_out) or os.path.exists(meta_out):
        raise SystemExit("%s: refusing overwrite, report/log/meta exists: %s" % (SCRIPT, norm_out))
    p_doc, p_meta = run_one("parent", parent, out_parent, games, threads, seed, runner=runner, cp=cp)
    c_doc, c_meta = run_one("candidate", candidate, out_candidate, games, threads, seed, runner=runner, cp=cp)
    pb = blue_summary(p_doc["byType"][common.TYPE])
    cb = blue_summary(c_doc["byType"][common.TYPE])
    deployed_delta = cb["deployedStopMenus"] - pb["deployedStopMenus"]
    deltas, changed_types = per_type_delta(p_doc, c_doc)
    live_change = bool(deployed_delta != 0 or len(changed_types) > 0)
    checks = {
        "parent_blue_count_ge2_gt_0": bool(pb["countGe2Menus"] > 0),
        "parent_blue_deployed_stop_ge_20": bool(pb["deployedStopMenus"] >= 20),
        "parent_blue_deployed_stop_rate_0.02_0.50": bool(0.02 <= pb["deployedStopRate"] <= 0.50),
        "parent_blue_policy_stop_eq_0": bool(pb["policyStopMenus"] == 0),
        "candidate_blue_count_ge2_gt_0": bool(cb["countGe2Menus"] > 0),
        "candidate_blue_deployed_stop_ge_20": bool(cb["deployedStopMenus"] >= 20),
        "candidate_blue_deployed_stop_rate_0.02_0.50": bool(0.02 <= cb["deployedStopRate"] <= 0.50),
        "candidate_blue_policy_stop_ge_20": bool(cb["policyStopMenus"] >= 20),
        "live_change_beyond_policy_counter": live_change,
    }
    if all(checks.values()):
        verdict, code = "PASS", 0
    elif not live_change:
        verdict, code = "FAIL_INERT", 3
    else:
        verdict, code = "FAIL", 3
    manifest = {
        "parent": parent, "candidate": candidate, "games": int(games), "threads": int(threads),
        "seed": int(seed), "tracked_fields": list(LOG_SCALARS) + list(HIST_KEYS),
        "changed_non_blue_types": changed_types,
        "parent_profile": out_parent, "candidate_profile": out_candidate,
        "parent_flags": common.load_bundle_flags(parent, SCRIPT),
        "candidate_flags": common.load_bundle_flags(candidate, SCRIPT),
    }
    report = {
        "type": "blue_stop_behavior_screen",
        "schema": "blue_stop_behavior_screen_v1",
        "verdict": verdict,
        "code": code,
        "params": {"games": int(games), "threads": int(threads), "seed": int(seed)},
        "parent_blue": pb,
        "candidate_blue": cb,
        "deployed_stop_delta": int(deployed_delta),
        "per_type_deltas": deltas,
        "live_change_beyond_policy_counter": live_change,
        "checks": checks,
        "manifest": manifest,
        "hashes": {
            "parent_profile_sha256": common.file_sha256(out_parent),
            "candidate_profile_sha256": common.file_sha256(out_candidate),
            "parent_meta_sha256": p_meta["meta_sha256"],
            "candidate_meta_sha256": c_meta["meta_sha256"],
            "parent_log_sha256": p_meta["log_sha256"],
            "candidate_log_sha256": c_meta["log_sha256"],
        },
    }
    return report, code


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--parent", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--games", type=int, default=200)
    parser.add_argument("--threads", type=int, default=14)
    parser.add_argument("--seed", type=int, default=49150)
    parser.add_argument("--out-parent", required=True)
    parser.add_argument("--out-candidate", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    if args.games > 200:
        from plan_gate import require_launch_gate
        require_launch_gate(" ".join(sys.argv))
    try:
        out = common.check_coplan29_path(args.out, SCRIPT)
    except SystemExit as error:
        print("%s: %s" % (SCRIPT, error), flush=True)
        return 1
    try:
        report, code = run_screen(args.parent, args.candidate, args.games, args.threads, args.seed,
                                  args.out_parent, args.out_candidate, args.out)
    except SystemExit as error:
        print("%s: VOID %s" % (SCRIPT, error), flush=True)
        return 1
    except (ValueError, KeyError, TypeError, OSError, audit.ValidationError) as error:
        print("%s: VOID %s" % (SCRIPT, error), flush=True)
        return 1
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=1)
    print("[BLUE-BEHAVIOR] verdict=%s code=%d parentBlue=%s candidateBlue=%s delta=%d liveChange=%s"
          % (report["verdict"], code, json.dumps(report["parent_blue"]),
             json.dumps(report["candidate_blue"]), report["deployed_stop_delta"],
             report["live_change_beyond_policy_counter"]), flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
