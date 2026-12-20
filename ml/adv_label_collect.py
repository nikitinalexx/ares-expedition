"""Thin loud launcher for round-22 STANDARD_ACTION paired STOP/ACT labels (`SelfPlayMain --mode relabel`)."""
import argparse
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import adv_label_common as common  # noqa: E402
import gen_corpus  # noqa: E402

EXPECTED_FLAG_KEYS = frozenset({
    "ares.agent.search", "ares.agent.search.symmetric", "ares.agent.search.pairs",
    "ares.agent.search.phasePlayout", "ares.agent.search.playout", "ares.agent.search.junkGate",
    "ares.agent.search.junkMargin", "ares.agent.search.determinize", "ares.agent.search.determinizeSamples",
    "ares.agent.search.types", "ares.obs.layout", "ares.agent.sell",
    "ares.agent.models", "ares.agent.valueModel", "ares.agent.valueModel.phase",
    "ares.agent.valueModel.mulligan",
})
GENERATOR_KEY_MARKERS = (
    "explore", "buildalways", "prefer", "phaseprofile", "planrandom", "plannudges", "generation.",
    "opponent", "noswap", "pressblueactions", "policychoice", "fulltypes", "stopmargin", "mustbuild",
)
ALLOWED_OUTPUT_PREFIX = "c:/ares/tmp/coplan22/"
ADV_LABEL_RE = re.compile(
    r"^\[ADV-LABEL\] type=(\S+) rows=(\d+) requested=(\d+) rejectedDeployedStop=(\d+) "
    r"rejectedDeployedStopEvents=(\d+) rejectedDeployedStopPositions=(\d+) noCaptureRetries=(\d+) "
    r"missingAfterChoiceErrors=(\d+) invalidChoiceErrors=(\d+) forceUseFailures=(\d+)$")


def check_output_paths(out_path, script="adv_label_collect"):
    if not isinstance(out_path, str) or not os.path.isabs(out_path):
        raise SystemExit("%s: --out must be an absolute C: path under %s, got %r"
                         % (script, ALLOWED_OUTPUT_PREFIX, out_path))
    norm = os.path.normpath(out_path).replace("\\", "/")
    if not norm.lower().startswith(ALLOWED_OUTPUT_PREFIX) or "/../" in ("/" + norm.lower() + "/"):
        raise SystemExit("%s: --out must be canonical under %s, got %s" % (script, ALLOWED_OUTPUT_PREFIX, norm))
    log_path = norm + ".log"
    return norm, log_path, log_path + ".meta.json"


def load_bundle_flags(bundle):
    run_json = os.path.join(bundle, "RUN.json")
    if not os.path.exists(run_json):
        raise SystemExit("adv_label_collect: bundle RUN.json not found: %s" % run_json)
    with open(run_json, encoding="utf-8-sig") as handle:
        blob = json.load(handle)
    flags = blob.get("flags")
    if not isinstance(flags, dict):
        raise SystemExit("adv_label_collect: bundle RUN.json has no flags object")
    keys = set(flags.keys())
    if keys != EXPECTED_FLAG_KEYS:
        raise SystemExit("adv_label_collect: bundle flags must be the exact 16-key set (missing=%s extra=%s)"
                         % (sorted(EXPECTED_FLAG_KEYS - keys), sorted(keys - EXPECTED_FLAG_KEYS)))
    for key in keys:
        low = key.lower()
        if any(marker in low for marker in GENERATOR_KEY_MARKERS):
            raise SystemExit("adv_label_collect: bundle carries a generator-only key: %s" % key)
        if not isinstance(flags[key], str) or not flags[key].strip():
            raise SystemExit("adv_label_collect: bundle flag %s has non-string/empty value" % key)
    if flags["ares.agent.search"] != "oneply":
        raise SystemExit("adv_label_collect: bundle must have search=oneply")
    if "STANDARD_ACTION" not in flags["ares.agent.search.types"].split(","):
        raise SystemExit("adv_label_collect: bundle search.types lacks STANDARD_ACTION")
    return dict(flags)


def load_preflight(path):
    if not isinstance(path, str) or not os.path.exists(path):
        raise SystemExit("adv_label_collect: preflight file not found: %r" % path)
    try:
        with open(path, encoding="utf-8") as handle:
            doc = json.load(handle)
        return doc, common.preflight_policy(doc)
    except (ValueError, common.ValidationError) as error:
        raise SystemExit("adv_label_collect: invalid preflight %s: %s" % (path, error))


def build_java_command(flags, out_path, positions=240, worlds=16, threads=14, min_turn=1, max_turn=20,
                       seed0=4110000, seed=41101, force_id=0, label_type="STANDARD_ACTION", cp=None):
    if set(flags.keys()) != EXPECTED_FLAG_KEYS:
        raise ValueError("flags must be the exact 16-key set")
    for key in flags:
        if any(marker in key.lower() for marker in GENERATOR_KEY_MARKERS):
            raise ValueError("generator-only flag %s" % key)
    if label_type != "STANDARD_ACTION" or int(force_id) != 0:
        raise ValueError("round-22 collector locks type=STANDARD_ACTION and forceId=0")
    if int(positions) <= 0 or int(worlds) <= 0 or int(threads) <= 0:
        raise ValueError("positions/worlds/threads must be positive")
    if int(min_turn) < 0 or int(max_turn) < 0 or (int(min_turn) == 0) != (int(max_turn) == 0) \
            or (int(min_turn) > 0 and int(max_turn) < int(min_turn)):
        raise ValueError("minTurn/maxTurn must both 0 or 0 < minTurn <= maxTurn")
    cp = gen_corpus.classpath() if cp is None else cp
    cmd = ["java", "-Xmx12g"]
    for key in sorted(flags):
        cmd.append("-D%s=%s" % (key, flags[key]))
    cmd.extend(["-cp", cp, "com.terraforming.ares.selfplay.SelfPlayMain",
                "--mode", "relabel", "--out", out_path, "--type", label_type,
                "--forceId", str(int(force_id)), "--rate", "1.0",
                "--positions", str(int(positions)), "--worlds", str(int(worlds)),
                "--threads", str(int(threads)), "--minTurn", str(int(min_turn)),
                "--maxTurn", str(int(max_turn)), "--seed0", str(int(seed0)), "--require", "any"])
    return cmd


def validate_log(text, flags):
    lines = text.splitlines()
    configs = {}
    for line in lines:
        if line.startswith("[CONFIG] ") and "=" in line and not line.startswith("[CONFIG] args="):
            key, value = line[len("[CONFIG] "):].split("=", 1)
            if key.startswith("ares."):
                configs[key] = value
                low = key.lower()
                if key not in EXPECTED_FLAG_KEYS and key != "ares.haltOnOutOfMemory":
                    if any(marker in low for marker in GENERATOR_KEY_MARKERS):
                        raise SystemExit("adv_label_collect: log contains generator-only config %s" % key)
    missing = []
    for key, value in flags.items():
        if configs.get(key) != value:
            missing.append("%s=%r (saw %r)" % (key, value, configs.get(key)))
    if missing:
        raise SystemExit("adv_label_collect: log missing/mismatched 16 config lines: %s" % missing[:3])
    extra_ares = sorted(set(configs) - set(EXPECTED_FLAG_KEYS) - {"ares.haltOnOutOfMemory"})
    if extra_ares:
        raise SystemExit("adv_label_collect: log has unexpected ares config keys: %s" % extra_ares)
    if not any("[SEARCH] one-ply on" in line for line in lines):
        raise SystemExit("adv_label_collect: log lacks [SEARCH] one-ply on")
    model_dir = flags["ares.agent.models"]
    if not any(("[POLICY] models=14" in line and ("from " + model_dir) in line) for line in lines):
        raise SystemExit("adv_label_collect: log lacks [POLICY] models=14 from %s" % model_dir)
    if configs.get("ares.agent.models") != model_dir:
        raise SystemExit("adv_label_collect: model path mismatch in log")
    if not any("[CONFIG] args=" in line and "--mode relabel" in line for line in lines):
        raise SystemExit("adv_label_collect: log lacks --mode relabel args")
    markers = [line for line in lines if line.startswith("[ADV-LABEL] ") and not line.startswith("[ADV-LABEL] type=")]
    summary = [line for line in lines if line.startswith("[ADV-LABEL] type=")]
    if len(summary) != 1:
        raise SystemExit("adv_label_collect: expected exactly one [ADV-LABEL] summary line, got %d"
                         % len(summary))
    m = ADV_LABEL_RE.match(summary[0])
    if not m:
        raise SystemExit("adv_label_collect: malformed [ADV-LABEL] line: %s" % summary[0][:200])
    parsed = {
        "type": m.group(1), "rows": int(m.group(2)), "requested": int(m.group(3)),
        "rejectedDeployedStop": int(m.group(4)), "rejectedDeployedStopEvents": int(m.group(5)),
        "rejectedDeployedStopPositions": int(m.group(6)), "noCaptureRetries": int(m.group(7)),
        "missingAfterChoiceErrors": int(m.group(8)), "invalidChoiceErrors": int(m.group(9)),
        "forceUseFailures": int(m.group(10)),
    }
    if parsed["type"] != "STANDARD_ACTION":
        raise SystemExit("adv_label_collect: [ADV-LABEL] type %r != STANDARD_ACTION" % parsed["type"])
    if parsed["rejectedDeployedStop"] != parsed["rejectedDeployedStopPositions"]:
        raise SystemExit("adv_label_collect: [ADV-LABEL] rejectedDeployedStop != rejectedDeployedStopPositions")
    return configs, parsed, len(markers)


def run_collect(bundle, preflight_path, out_path, positions=240, worlds=16, threads=14,
                min_turn=1, max_turn=20, seed0=4110000, seed=41101, runner=subprocess.run,
                label_type="STANDARD_ACTION", force_id=0):
    norm, log_path, meta_path = check_output_paths(out_path)
    for path in (norm, log_path, meta_path):
        if os.path.exists(path):
            raise SystemExit("adv_label_collect: refusing overwrite, exists: %s" % path)
    flags = load_bundle_flags(bundle)
    preflight_doc, policy = load_preflight(preflight_path)
    cmd = build_java_command(flags, norm, positions, worlds, threads, min_turn, max_turn, seed0, seed,
                             force_id=force_id, label_type=label_type)
    parent = os.path.dirname(norm)
    if not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    meta = {"command": cmd, "positions": int(positions), "worlds": int(worlds), "threads": int(threads),
            "minTurn": int(min_turn), "maxTurn": int(max_turn), "seed0": int(seed0), "seed": int(seed),
            "type": label_type, "forceId": int(force_id), "preflight": preflight_path,
            "preflight_counts": policy, "baseline_mode": policy["baseline_mode"],
            "tolerance": policy["tolerance"], "returncode": None, "elapsed": None, "calls": 0}
    with open(meta_path, "w", encoding="utf-8") as handle:
        json.dump(meta, handle, indent=1)
    started = time.time()
    result = runner(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                    encoding="utf-8", errors="replace")
    elapsed = time.time() - started
    log_text = result.stdout or ""
    with open(log_path, "w", encoding="utf-8") as handle:
        handle.write(log_text)
    meta.update({"returncode": int(result.returncode), "elapsed": elapsed, "calls": meta["calls"] + 1})
    with open(meta_path, "w", encoding="utf-8") as handle:
        json.dump(meta, handle, indent=1)
    if result.returncode != 0:
        raise SystemExit("adv_label_collect: java exited %d (log %s)" % (result.returncode, log_path))
    if not os.path.exists(norm):
        raise SystemExit("adv_label_collect: java exited 0 but output is missing: %s" % norm)
    try:
        with open(norm, encoding="utf-8") as handle:
            raw_rows = json.load(handle)
    except ValueError as error:
        raise SystemExit("adv_label_collect: output JSON malformed: %s" % error)
    try:
        rows = common.validate_rows(raw_rows, expected_worlds=int(worlds), expected_type="STANDARD_ACTION")
    except common.ValidationError as error:
        raise SystemExit("adv_label_collect: output rows invalid: %s" % error)
    configs, parsed, event_lines = validate_log(log_text, flags)
    if parsed["rows"] != len(rows):
        raise SystemExit("adv_label_collect: [ADV-LABEL] rows=%d != JSON rows=%d" % (parsed["rows"], len(rows)))
    if parsed["requested"] != int(positions):
        raise SystemExit("adv_label_collect: [ADV-LABEL] requested=%d != --positions=%d"
                         % (parsed["requested"], int(positions)))
    for key in ("missingAfterChoiceErrors", "invalidChoiceErrors", "forceUseFailures"):
        if parsed[key] != 0:
            raise SystemExit("adv_label_collect: [ADV-LABEL] %s=%d (must be 0)" % (key, parsed[key]))
    ok, tol_info = common.check_tolerance(len(rows), parsed["rejectedDeployedStopPositions"], preflight_doc)
    meta.update({"rows": len(rows), "rejected": parsed, "eventLines": event_lines,
                 "tolerance_check": tol_info, "tolerance_ok": bool(ok)})
    with open(meta_path, "w", encoding="utf-8") as handle:
        json.dump(meta, handle, indent=1)
    if not ok:
        raise SystemExit("adv_label_collect: VOID/OPEN rejected rate %.6f > tolerance %.6f (rows=%d rejected=%d)"
                         % (tol_info["r_rej"], tol_info["tolerance"], len(rows),
                            parsed["rejectedDeployedStopPositions"]))
    print("[ADV-LABEL-COLLECT] rows=%d requested=%d rejectedDeployedStop=%d events=%d noCaptureRetries=%d "
          "r_rej=%.6f tol=%.4f baseline_mode=%s elapsed=%.1fs out=%s log=%s"
          % (len(rows), int(positions), parsed["rejectedDeployedStop"], parsed["rejectedDeployedStopEvents"],
             parsed["noCaptureRetries"], tol_info["r_rej"], tol_info["tolerance"], policy["baseline_mode"],
             elapsed, norm, log_path), flush=True)
    return len(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--preflight", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--positions", type=int, default=240)
    parser.add_argument("--worlds", type=int, default=16)
    parser.add_argument("--threads", type=int, default=14)
    parser.add_argument("--min-turn", type=int, default=1)
    parser.add_argument("--max-turn", type=int, default=20)
    parser.add_argument("--seed0", type=int, default=4110000)
    parser.add_argument("--seed", type=int, default=41101)
    args = parser.parse_args()
    if args.positions * args.worlds > 200:
        from plan_gate import require_launch_gate
        require_launch_gate(" ".join(sys.argv))
    try:
        run_collect(args.bundle, args.preflight, args.out, args.positions, args.worlds, args.threads,
                    args.min_turn, args.max_turn, args.seed0, args.seed)
    except ValueError as error:
        raise SystemExit("adv_label_collect: %s" % error)
    return 0


if __name__ == "__main__":
    sys.exit(main())
