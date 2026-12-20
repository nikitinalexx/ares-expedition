"""Thin loud launcher for round-22 parent-STOP0 prevalence preflight (`SelfPlayMain --mode parentstop`)."""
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
ALLOWED_OUTPUT_PREFIXES = ("c:/ares/tmp/coplan22/", "c:/ares/tmp/coplan23/")
BY_TYPE_RE = re.compile(r"([A-Z_]+)\{menus=(\d+),countGe2=(\d+),parentStop=(\d+),deployedStop=(\d+)\}")


def check_output_paths(out_path, script="parent_stop_preflight"):
    if not isinstance(out_path, str) or not os.path.isabs(out_path):
        raise SystemExit("%s: --out must be an absolute C: path under %s, got %r"
                         % (script, "/".join(ALLOWED_OUTPUT_PREFIXES), out_path))
    norm = os.path.normpath(out_path).replace("\\", "/")
    if not any(norm.lower().startswith(prefix) for prefix in ALLOWED_OUTPUT_PREFIXES) \
            or "/../" in ("/" + norm.lower() + "/"):
        raise SystemExit("%s: --out must be canonical under %s, got %s"
                         % (script, "/".join(ALLOWED_OUTPUT_PREFIXES), norm))
    log_path = norm + ".log"
    return norm, log_path, log_path + ".meta.json"


def load_bundle_flags(bundle):
    run_json = os.path.join(bundle, "RUN.json")
    if not os.path.exists(run_json):
        raise SystemExit("parent_stop_preflight: bundle RUN.json not found: %s" % run_json)
    with open(run_json, encoding="utf-8-sig") as handle:
        blob = json.load(handle)
    flags = blob.get("flags")
    if not isinstance(flags, dict):
        raise SystemExit("parent_stop_preflight: bundle RUN.json has no flags object")
    keys = set(flags.keys())
    if keys != EXPECTED_FLAG_KEYS:
        raise SystemExit("parent_stop_preflight: bundle flags must be the exact 16-key set (missing=%s extra=%s)"
                         % (sorted(EXPECTED_FLAG_KEYS - keys), sorted(keys - EXPECTED_FLAG_KEYS)))
    for key in keys:
        low = key.lower()
        if any(marker in low for marker in GENERATOR_KEY_MARKERS):
            raise SystemExit("parent_stop_preflight: bundle carries a generator-only key: %s" % key)
        if not isinstance(flags[key], str) or not flags[key].strip():
            raise SystemExit("parent_stop_preflight: bundle flag %s has non-string/empty value" % key)
    if flags["ares.agent.search"] != "oneply":
        raise SystemExit("parent_stop_preflight: bundle must have search=oneply")
    if "STANDARD_ACTION" not in flags["ares.agent.search.types"].split(","):
        raise SystemExit("parent_stop_preflight: bundle search.types lacks STANDARD_ACTION")
    return dict(flags)


def build_java_command(flags, out_path, games=500, threads=14, seed=42000, cp=None):
    if set(flags.keys()) != EXPECTED_FLAG_KEYS:
        raise ValueError("flags must be the exact 16-key set")
    for key in flags:
        if any(marker in key.lower() for marker in GENERATOR_KEY_MARKERS):
            raise ValueError("generator-only flag %s" % key)
    if int(games) <= 0 or int(threads) <= 0:
        raise ValueError("games/threads must be positive")
    cp = gen_corpus.classpath() if cp is None else cp
    cmd = ["java", "-Xmx12g"]
    for key in sorted(flags):
        cmd.append("-D%s=%s" % (key, flags[key]))
    cmd.extend(["-cp", cp, "com.terraforming.ares.selfplay.SelfPlayMain",
                "--mode", "parentstop", "--out", out_path,
                "--games", str(int(games)), "--threads", str(int(threads)), "--seed", str(int(seed))])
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
                        raise SystemExit("parent_stop_preflight: log contains generator-only config %s" % key)
    missing = []
    for key, value in flags.items():
        if configs.get(key) != value:
            missing.append("%s=%r (saw %r)" % (key, value, configs.get(key)))
    if missing:
        raise SystemExit("parent_stop_preflight: log missing/mismatched 16 config lines: %s" % missing[:3])
    extra_ares = sorted(set(configs) - set(EXPECTED_FLAG_KEYS) - {"ares.haltOnOutOfMemory"})
    if extra_ares:
        raise SystemExit("parent_stop_preflight: log has unexpected ares config keys: %s" % extra_ares)
    if not any("[SEARCH] one-ply on" in line for line in lines):
        raise SystemExit("parent_stop_preflight: log lacks [SEARCH] one-ply on")
    model_dir = flags["ares.agent.models"]
    if not any(("[POLICY] models=14" in line and ("from " + model_dir) in line) for line in lines):
        raise SystemExit("parent_stop_preflight: log lacks [POLICY] models=14 from %s" % model_dir)
    if configs.get("ares.agent.models") != model_dir:
        raise SystemExit("parent_stop_preflight: model path mismatch in log")
    if not any("[CONFIG] args=" in line and "--mode parentstop" in line for line in lines):
        raise SystemExit("parent_stop_preflight: log lacks --mode parentstop args")
    marker = "[PARENT-STOP] "
    matches = [line for line in lines if line.startswith(marker)]
    if len(matches) != 1:
        raise SystemExit("parent_stop_preflight: expected exactly one [PARENT-STOP] line, got %d" % len(matches))
    line = matches[0]
    fields = {}
    for token in ("games", "seed", "eligibleMenus", "parentStop0Menus", "deployedStop0Menus"):
        m = re.search(r"\b%s=([0-9]+)\b" % token, line)
        if not m:
            raise SystemExit("parent_stop_preflight: [PARENT-STOP] lacks %s" % token)
        fields[token] = int(m.group(1))
    m = re.search(r"byType=(\S.*)$", line)
    if not m:
        raise SystemExit("parent_stop_preflight: [PARENT-STOP] lacks byType")
    parsed_by_type = {}
    for tm in BY_TYPE_RE.finditer(m.group(1).strip()):
        parsed_by_type[tm.group(1)] = {
            "menus": int(tm.group(2)), "countGe2Menus": int(tm.group(3)),
            "parentStopArgmaxMenus": int(tm.group(4)), "deployedStopChosenMenus": int(tm.group(5)),
        }
    if set(parsed_by_type.keys()) != set(common.STOP_TYPES):
        raise SystemExit("parent_stop_preflight: [PARENT-STOP] byType types mismatch: %s" % sorted(parsed_by_type))
    fields["byType"] = parsed_by_type
    return configs, fields


def cross_check_log_json(parsed, doc):
    for key in ("games", "seed", "eligibleMenus", "parentStop0Menus", "deployedStop0Menus"):
        if int(parsed[key]) != int(doc[key]):
            raise SystemExit("parent_stop_preflight: log/JSON mismatch on %s: %r != %r"
                             % (key, parsed[key], doc[key]))
    for type_name in common.STOP_TYPES:
        p = parsed["byType"][type_name]
        j = doc["byType"][type_name]
        for field in ("menus", "countGe2Menus", "parentStopArgmaxMenus", "deployedStopChosenMenus"):
            if int(p[field]) != int(j[field]):
                raise SystemExit("parent_stop_preflight: log/JSON byType mismatch %s.%s: %r != %r"
                                 % (type_name, field, p[field], j[field]))


def run_preflight(bundle, out_path, games=500, threads=14, seed=42000, runner=subprocess.run):
    norm, log_path, meta_path = check_output_paths(out_path)
    for path in (norm, log_path, meta_path):
        if os.path.exists(path):
            raise SystemExit("parent_stop_preflight: refusing overwrite, exists: %s" % path)
    flags = load_bundle_flags(bundle)
    cmd = build_java_command(flags, norm, games, threads, seed)
    parent = os.path.dirname(norm)
    if not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    meta = {"command": cmd, "games": int(games), "threads": int(threads), "seed": int(seed),
            "started": time.time(), "returncode": None, "elapsed": None, "calls": 0}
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
        raise SystemExit("parent_stop_preflight: java exited %d (log %s)" % (result.returncode, log_path))
    if not os.path.exists(norm):
        raise SystemExit("parent_stop_preflight: java exited 0 but output is missing: %s" % norm)
    try:
        with open(norm, encoding="utf-8") as handle:
            doc = json.load(handle)
    except ValueError as error:
        raise SystemExit("parent_stop_preflight: output JSON malformed: %s" % error)
    try:
        common.validate_parentstop(doc)
    except common.ValidationError as error:
        raise SystemExit("parent_stop_preflight: output JSON invalid schema: %s" % error)
    configs, parsed = validate_log(log_text, flags)
    cross_check_log_json(parsed, doc)
    policy = common.preflight_policy(doc)
    meta.update({"baseline_mode": policy["baseline_mode"], "eligibleMenus": policy["eligibleMenus"],
                 "parentStop0Menus": policy["parentStop0Menus"], "tolerance": policy["tolerance"],
                 "parentStopRate": policy["parentStopRate"], "parentStop0Upper95": policy["parentStop0Upper95"]})
    with open(meta_path, "w", encoding="utf-8") as handle:
        json.dump(meta, handle, indent=1)
    print("[PARENT-STOP-PREFLIGHT] games=%d eligibleMenus=%d parentStop0Menus=%d deployedStop0Menus=%d "
          "baseline_mode=%s tolerance=%.4f parentStopRate=%.6f upper95=%.6f elapsed=%.1fs out=%s"
          % (int(games), policy["eligibleMenus"], policy["parentStop0Menus"], policy["deployedStop0Menus"],
             policy["baseline_mode"], policy["tolerance"], policy["parentStopRate"],
             policy["parentStop0Upper95"], elapsed, norm), flush=True)
    return doc


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--games", type=int, default=500)
    parser.add_argument("--threads", type=int, default=14)
    parser.add_argument("--seed", type=int, default=42000)
    args = parser.parse_args()
    if args.games > 200:
        from plan_gate import require_launch_gate
        require_launch_gate(" ".join(sys.argv))
    try:
        run_preflight(args.bundle, args.out, args.games, args.threads, args.seed)
    except ValueError as error:
        raise SystemExit("parent_stop_preflight: %s" % error)
    return 0


if __name__ == "__main__":
    sys.exit(main())
