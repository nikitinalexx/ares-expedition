"""Round 30 thin loud launcher for STOP-stratified blue paired-world diagnostic (`SelfPlayMain --mode bluestopoutcome2`)."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import blue_stop_outcome2_common as common  # noqa: E402
import gen_corpus  # noqa: E402

SCRIPT = "blue_stop_outcome2_collect"
SMOKE_OUT_A = "C:/ares/tmp/coplan30/smoke_blue_outcome2_a.json"
SMOKE_OUT_B = "C:/ares/tmp/coplan30/smoke_blue_outcome2_b.json"
LOG_FIELDS = ("mode", "positions", "stopPositions", "actPositions", "worlds", "seed0", "minTurn", "maxTurn",
              "threads") + tuple(k for k in common.COUNTER_KEYS if k != "positionsRequested")


def check_output_paths(out_path):
    norm = common.check_coplan30_path(out_path, SCRIPT)
    return norm, norm + ".log", norm + ".log.meta.json"


def build_java_command(flags, config, out_path, cp=None):
    if set(flags.keys()) != common.EXPECTED_FLAG_KEYS:
        raise ValueError("flags must be exact 16-key set")
    for key in flags:
        if any(marker in key.lower() for marker in common.GENERATOR_KEY_MARKERS):
            raise ValueError("generator-only flag %s" % key)
    cp = gen_corpus.classpath() if cp is None else cp
    cmd = ["java", "-Xmx12g"]
    for key in sorted(flags):
        cmd.append("-D%s=%s" % (key, flags[key]))
    cmd.extend(["-cp", cp, "com.terraforming.ares.selfplay.SelfPlayMain", "--mode", "bluestopoutcome2",
                "--out", out_path,
                "--stopPositions", str(int(config["stopPositions"])),
                "--actPositions", str(int(config["actPositions"])),
                "--worlds", str(int(config["worlds"])),
                "--seed0", str(int(config["seed0"])),
                "--minTurn", str(int(config["minTurn"])),
                "--maxTurn", str(int(config["maxTurn"])),
                "--threads", str(int(config["threads"]))])
    return cmd


def validate_log(text, flags):
    lines = text.splitlines()
    configs = {}
    for line in lines:
        if line.startswith("[CONFIG] ") and "=" in line and not line.startswith("[CONFIG] args="):
            key, value = line[len("[CONFIG] "):].split("=", 1)
            if key.startswith("ares."):
                configs[key] = value
                if key not in common.EXPECTED_FLAG_KEYS and key != "ares.haltOnOutOfMemory":
                    raise SystemExit("%s: unexpected/generator config line %s" % (SCRIPT, key))
    for key, value in flags.items():
        if configs.get(key) != value:
            raise SystemExit("%s: missing/mismatched config %s" % (SCRIPT, key))
    extra = sorted(set(configs) - set(common.EXPECTED_FLAG_KEYS) - {"ares.haltOnOutOfMemory"})
    if extra:
        raise SystemExit("%s: unexpected config keys %s" % (SCRIPT, extra))
    if not any("[SEARCH] one-ply on" in line for line in lines):
        raise SystemExit("%s: missing [SEARCH] one-ply on" % SCRIPT)
    model_dir = flags["ares.agent.models"]
    if not any(("[POLICY] models=14" in line and ("from " + model_dir) in line) for line in lines):
        raise SystemExit("%s: missing [POLICY] models=14 from %s" % (SCRIPT, model_dir))
    if not any("[CONFIG] args=" in line and "--mode bluestopoutcome2" in line for line in lines):
        raise SystemExit("%s: missing args --mode bluestopoutcome2" % SCRIPT)
    markers = [line for line in lines if line.startswith("[BLUESTOP-OUTCOME2] ")]
    if len(markers) != 1:
        raise SystemExit("%s: expected exactly one [BLUESTOP-OUTCOME2] line, got %d" % (SCRIPT, len(markers)))
    parsed = {}
    for token, value in re.findall(r"(\w+)=([A-Za-z0-9_.+-]+)", markers[0][len("[BLUESTOP-OUTCOME2] "):]):
        if token in parsed:
            raise SystemExit("%s: duplicate marker field %s" % (SCRIPT, token))
        parsed[token] = value
    if set(parsed.keys()) != set(LOG_FIELDS):
        raise SystemExit("%s: marker fields mismatch: got %s expected %s"
                         % (SCRIPT, sorted(parsed.keys()), sorted(LOG_FIELDS)))
    if parsed["mode"] != "bluestopoutcome2":
        raise SystemExit("%s: marker mode mismatch" % SCRIPT)
    out = {}
    for field in LOG_FIELDS:
        if field == "mode":
            out[field] = parsed[field]
        else:
            try:
                out[field] = int(parsed[field])
            except ValueError:
                raise SystemExit("%s: marker non-integer field %s" % (SCRIPT, field))
    return out


def cross_check_log(log_fields, doc, config):
    for key in ("positions", "stopPositions", "actPositions", "worlds", "seed0", "minTurn", "maxTurn", "threads"):
        if int(log_fields[key]) != int(doc[key]) or int(doc[key]) != int(config[key]):
            raise SystemExit("%s: log/JSON config mismatch %s" % (SCRIPT, key))
    for key in LOG_FIELDS:
        if key in ("mode", "positions", "stopPositions", "actPositions", "worlds", "seed0", "minTurn",
                   "maxTurn", "threads"):
            continue
        if int(log_fields[key]) != int(doc["counters"][key]):
            raise SystemExit("%s: log/JSON counter mismatch on %s" % (SCRIPT, key))
    if int(log_fields["positions"]) != int(doc["counters"]["positionsRequested"]):
        raise SystemExit("%s: positions != positionsRequested" % SCRIPT)


def _git_value(args):
    try:
        return subprocess.check_output(args, cwd=ROOT, text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return None


def run_collect(bundle, out_path, config, smoke=False, runner=subprocess.run, cp=None):
    norm, log_path, meta_path = check_output_paths(out_path)
    if smoke:
        expected = {os.path.normpath(x).replace("\\", "/").lower() for x in (SMOKE_OUT_A, SMOKE_OUT_B)}
        if norm.lower() not in expected:
            raise SystemExit("%s: --smoke requires exact smoke path %s or %s" % (SCRIPT, SMOKE_OUT_A, SMOKE_OUT_B))
    for path in (norm, log_path, meta_path):
        if os.path.exists(path):
            raise SystemExit("%s: refusing overwrite, exists: %s" % (SCRIPT, path))
    tmp_out = norm + ".tmp"
    if os.path.exists(tmp_out):
        raise SystemExit("%s: refusing existing tmp output: %s" % (SCRIPT, tmp_out))
    flags = common.load_bundle_flags(bundle, SCRIPT)
    cp = gen_corpus.classpath() if cp is None else cp
    cmd = build_java_command(flags, config, norm, cp=cp)
    parent = os.path.dirname(norm)
    if not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    meta = {"command": cmd, "bundle": bundle, "smoke": bool(smoke)}
    for key in ("stopPositions", "actPositions", "positions", "worlds", "seed0", "minTurn", "maxTurn", "threads"):
        meta[key] = int(config[key])
    meta.update({"returncode": None, "elapsed": None})
    with open(meta_path, "w", encoding="utf-8") as handle:
        json.dump(meta, handle, indent=1)
    started = time.time()
    result = runner(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                    encoding="utf-8", errors="replace")
    elapsed = time.time() - started
    log_text = result.stdout or ""
    with open(log_path, "w", encoding="utf-8") as handle:
        handle.write(log_text)
    meta.update({"returncode": int(result.returncode), "elapsed": elapsed,
                 "per_position_seconds": elapsed / float(int(config["positions"])),
                 "log_sha256": common.file_sha256(log_path)})
    with open(meta_path, "w", encoding="utf-8") as handle:
        json.dump(meta, handle, indent=1)
    if result.returncode != 0:
        raise SystemExit("%s: java exited %d (log %s)" % (SCRIPT, result.returncode, log_path))
    if not os.path.exists(norm):
        raise SystemExit("%s: java exit0 but output missing: %s" % (SCRIPT, norm))
    if os.path.exists(tmp_out):
        raise SystemExit("%s: leftover tmp output after java exit0: %s" % (SCRIPT, tmp_out))
    try:
        doc = common.load_json_strict(norm)
        if smoke:
            common.validate_smoke_outcome2(doc)
        else:
            common.validate_outcome2(doc, config=common.LOCKED_CONFIG)
    except (ValueError, KeyError, TypeError, common.ValidationError) as error:
        raise SystemExit("%s: invalid outcome JSON: %s" % (SCRIPT, error))
    log_fields = validate_log(log_text, flags)
    cross_check_log(log_fields, doc, config)
    meta.update({
        "rows": len(doc["rows"]), "counters": doc["counters"],
        "file_sha256": common.file_sha256(norm),
        "classpath_sha256": hashlib.sha256(cp.encode("utf-8")).hexdigest(),
        "commit": _git_value(["git", "rev-parse", "HEAD"]),
        "source_diff": _git_value(["git", "diff", "--stat", "--", "src/main/java"]),
    })
    canonical = {k: v for k, v in meta.items() if k != "meta_sha256"}
    meta["meta_sha256"] = hashlib.sha256(
        json.dumps(canonical, separators=(",", ":"), sort_keys=True).encode("utf-8")).hexdigest()
    with open(meta_path, "w", encoding="utf-8") as handle:
        json.dump(meta, handle, indent=1)
    c = doc["counters"]
    print("[BLUE-OUTCOME2-COLLECT] rows=%d stop=%d act=%d captureAttemptsFailed=%d "
          "freeBlueUnsafe=%d elapsed=%.1fs per_position=%.3fs out=%s"
          % (len(doc["rows"]), c["stopRowsWritten"], c["actRowsWritten"], c["captureAttemptsFailed"],
             c["captureAttemptsFreeBlueUnsafe"], elapsed, meta["per_position_seconds"], norm), flush=True)
    return doc


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--stopPositions", type=int, default=None)
    parser.add_argument("--actPositions", type=int, default=None)
    parser.add_argument("--worlds", type=int, default=None)
    parser.add_argument("--seed0", type=int, default=None)
    parser.add_argument("--minTurn", type=int, default=None)
    parser.add_argument("--maxTurn", type=int, default=None)
    parser.add_argument("--threads", type=int, default=None)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    if not args.smoke:
        from plan_gate import require_launch_gate
        require_launch_gate(" ".join(sys.argv))
    explicit = [args.stopPositions, args.actPositions, args.worlds, args.seed0, args.minTurn, args.maxTurn,
                args.threads]
    if args.smoke:
        if any(v is not None for v in explicit):
            raise SystemExit("%s: --smoke refuses explicit positional/size/world/seed/minTurn/maxTurn/threads args"
                             % SCRIPT)
        norm = common.check_coplan30_path(args.out, SCRIPT)
        expected = {os.path.normpath(x).replace("\\", "/").lower() for x in (SMOKE_OUT_A, SMOKE_OUT_B)}
        if norm.lower() not in expected:
            raise SystemExit("%s: --smoke requires exact path %s or %s" % (SCRIPT, SMOKE_OUT_A, SMOKE_OUT_B))
        config = dict(common.SMOKE_CONFIG)
        smoke = True
    else:
        if any(v is None for v in explicit):
            raise SystemExit("%s: all locked args stopPositions/actPositions/worlds/seed0/minTurn/maxTurn/threads "
                             "are required" % SCRIPT)
        config = {
            "stopPositions": int(args.stopPositions), "actPositions": int(args.actPositions),
            "positions": int(args.stopPositions) + int(args.actPositions), "worlds": int(args.worlds),
            "seed0": int(args.seed0), "minTurn": int(args.minTurn), "maxTurn": int(args.maxTurn),
            "threads": int(args.threads),
        }
        if config != common.LOCKED_CONFIG:
            raise SystemExit("%s: locked config refused: got %s expected %s"
                             % (SCRIPT, config, common.LOCKED_CONFIG))
        smoke = False
    try:
        run_collect(args.bundle, args.out, config, smoke=smoke)
    except ValueError as error:
        raise SystemExit("%s: %s" % (SCRIPT, error))
    return 0


if __name__ == "__main__":
    sys.exit(main())
