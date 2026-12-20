"""Thin loud launcher for round-21 paired STOP/ACT labels (`SelfPlayMain --mode relabel`).

Uses the bundle's exact 16-key flag set (no new deployed player flags); writes JSON labels + `<out>.log` under
C:/ares/tmp/coplan21 only; refuses existing out/log or any non-canonical/non-C: path.
"""
import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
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
ALLOWED_OUTPUT_PREFIX = "c:/ares/tmp/coplan21/"


def check_output_paths(out_path):
    if not os.path.isabs(out_path):
        raise SystemExit("stop_label_collect: --out must be an absolute C: path under %s, got %r"
                         % (ALLOWED_OUTPUT_PREFIX, out_path))
    norm = os.path.normpath(out_path).replace("\\", "/")
    if not norm.lower().startswith(ALLOWED_OUTPUT_PREFIX) or "/../" in ("/" + norm.lower() + "/"):
        raise SystemExit("stop_label_collect: --out must be canonical under %s, got %s"
                         % (ALLOWED_OUTPUT_PREFIX, norm))
    log_path = norm + ".log"
    return norm, log_path


def load_bundle_flags(bundle):
    run_json = os.path.join(bundle, "RUN.json")
    if not os.path.exists(run_json):
        raise SystemExit("stop_label_collect: bundle RUN.json not found: %s" % run_json)
    with open(run_json, encoding="utf-8-sig") as handle:
        blob = json.load(handle)
    flags = blob.get("flags")
    if not isinstance(flags, dict):
        raise SystemExit("stop_label_collect: bundle RUN.json has no flags object")
    keys = set(flags.keys())
    if keys != EXPECTED_FLAG_KEYS:
        missing = sorted(EXPECTED_FLAG_KEYS - keys)
        extra = sorted(keys - EXPECTED_FLAG_KEYS)
        raise SystemExit("stop_label_collect: bundle flags must be the exact 16-key set (missing=%s extra=%s)"
                         % (missing, extra))
    for key in keys:
        low = key.lower()
        if any(marker in low for marker in GENERATOR_KEY_MARKERS):
            raise SystemExit("stop_label_collect: bundle carries a generator-only key: %s" % key)
        if not isinstance(flags[key], str) or not flags[key].strip():
            raise SystemExit("stop_label_collect: bundle flag %s has non-string/empty value" % key)
    if flags["ares.agent.search"] != "oneply" or "BUILD_CARD" not in flags["ares.agent.search.types"].split(","):
        raise SystemExit("stop_label_collect: bundle must have search=oneply and BUILD_CARD in search.types")
    return dict(flags)


def build_java_command(flags, out_path, positions, worlds, threads, min_turn, max_turn, seed0,
                       force_id=65535, label_type="BUILD_CARD", cp=None):
    for key in flags:
        if key not in EXPECTED_FLAG_KEYS:
            raise ValueError("unexpected flag %s" % key)
    if label_type != "BUILD_CARD" or int(force_id) != 65535:
        raise ValueError("round-21 collector locks type=BUILD_CARD and forceId=65535")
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
                        raise SystemExit("stop_label_collect: log contains generator-only config %s" % key)
    missing = []
    for key, value in flags.items():
        if configs.get(key) != value:
            missing.append("%s=%r (saw %r)" % (key, value, configs.get(key)))
    if missing:
        raise SystemExit("stop_label_collect: log missing/mismatched 16 config lines: %s" % missing[:3])
    extra_ares = sorted(set(configs) - EXPECTED_FLAG_KEYS - {"ares.haltOnOutOfMemory"})
    if extra_ares:
        raise SystemExit("stop_label_collect: log has unexpected ares config keys: %s" % extra_ares)
    if not any("[SEARCH] one-ply on" in line for line in lines):
        raise SystemExit("stop_label_collect: log lacks [SEARCH] one-ply on")
    model_dir = flags["ares.agent.models"]
    if not any(("[POLICY] models=14" in line and ("from " + model_dir) in line) for line in lines):
        raise SystemExit("stop_label_collect: log lacks [POLICY] models=14 from %s" % model_dir)
    if configs.get("ares.agent.models") != model_dir:
        raise SystemExit("stop_label_collect: model path mismatch in log")
    return configs


def run_collect(bundle, out_path, label_type="BUILD_CARD", force_id=65535, positions=240, worlds=8,
                threads=14, min_turn=1, max_turn=20, seed0=3910000, seed=39101, runner=subprocess.run):
    norm, log_path = check_output_paths(out_path)
    if os.path.exists(norm):
        raise SystemExit("stop_label_collect: output exists (refusing overwrite): %s" % norm)
    if os.path.exists(log_path):
        raise SystemExit("stop_label_collect: log exists (refusing overwrite): %s" % log_path)
    flags = load_bundle_flags(bundle)
    cmd = build_java_command(flags, norm, positions, worlds, threads, min_turn, max_turn, seed0,
                             force_id=force_id, label_type=label_type)
    parent = os.path.dirname(norm)
    if not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    started = time.time()
    result = runner(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                    encoding="utf-8", errors="replace")
    elapsed = time.time() - started
    log_text = result.stdout or ""
    with open(log_path, "w", encoding="utf-8") as handle:
        handle.write(log_text)
    with open(log_path + ".meta.json", "w", encoding="utf-8") as handle:
        json.dump({"command": cmd, "returncode": int(result.returncode), "elapsed": elapsed,
                   "seed": int(seed), "positions": int(positions), "worlds": int(worlds),
                   "threads": int(threads), "minTurn": int(min_turn), "maxTurn": int(max_turn),
                   "seed0": int(seed0), "forceId": int(force_id), "type": label_type}, handle, indent=1)
    if result.returncode != 0:
        raise SystemExit("stop_label_collect: java exited %d (log %s)" % (result.returncode, log_path))
    validate_log(log_text, flags)
    if not os.path.exists(norm):
        raise SystemExit("stop_label_collect: java exited 0 but output is missing: %s" % norm)
    with open(norm, encoding="utf-8") as handle:
        try:
            rows = json.load(handle)
        except ValueError as error:
            raise SystemExit("stop_label_collect: output JSON malformed: %s" % error)
    if not isinstance(rows, list) or len(rows) == 0:
        raise SystemExit("stop_label_collect: output JSON is not a non-empty list")
    print("[STOP-LABEL] rows=%d elapsed=%.1fs out=%s log=%s" % (len(rows), elapsed, norm, log_path), flush=True)
    return len(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--type", default="BUILD_CARD")
    parser.add_argument("--force-id", type=int, default=65535)
    parser.add_argument("--positions", type=int, default=240)
    parser.add_argument("--worlds", type=int, default=8)
    parser.add_argument("--threads", type=int, default=14)
    parser.add_argument("--min-turn", type=int, default=1)
    parser.add_argument("--max-turn", type=int, default=20)
    parser.add_argument("--seed0", type=int, default=3910000)
    parser.add_argument("--seed", type=int, default=39101)
    args = parser.parse_args()
    if args.positions * args.worlds > 200:
        from plan_gate import require_launch_gate
        require_launch_gate(" ".join(sys.argv))
    try:
        run_collect(args.bundle, args.out, args.type, args.force_id, args.positions, args.worlds, args.threads,
                    args.min_turn, args.max_turn, args.seed0, args.seed)
    except ValueError as error:
        raise SystemExit("stop_label_collect: %s" % error)
    return 0


if __name__ == "__main__":
    sys.exit(main())
