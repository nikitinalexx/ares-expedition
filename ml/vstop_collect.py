"""Thin loud launcher for round-23 read-only V-STOP label collection (`SelfPlayMain --mode vstop`)."""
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
import vstop_common as common  # noqa: E402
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
ALLOWED_OUTPUT_PREFIXES = ("c:/ares/tmp/coplan23/",)
LOG_FIELDS = ("mode", "games", "seed", "count1StopOnlyMenus", "eligibleMenus", "rowsWritten",
              "unscoredActMenus", "deployedStop0Menus", "excludedDeployedStop0Menus", "stopLabels",
              "actLabels", "missingScores", "invalidRows", "policyArgmaxMismatch", "blueMenus",
              "blueRankedMenus", "blueStopGapMenus", "blueScoresMissing")


def check_output_paths(out_path, script="vstop_collect"):
    if not isinstance(out_path, str) or not os.path.isabs(out_path):
        raise SystemExit("%s: --out must be an absolute C: path under %s, got %r"
                         % (script, ALLOWED_OUTPUT_PREFIXES[0], out_path))
    raw = out_path.replace("\\", "/")
    if any(part == ".." for part in raw.split("/")):
        raise SystemExit("%s: --out escapes via '..': %r" % (script, out_path))
    norm = os.path.normpath(out_path).replace("\\", "/")
    if not any(norm.lower().startswith(p) for p in ALLOWED_OUTPUT_PREFIXES):
        raise SystemExit("%s: --out must be canonical under %s, got %s"
                         % (script, ALLOWED_OUTPUT_PREFIXES[0], norm))
    log_path = norm + ".log"
    return norm, log_path, log_path + ".meta.json"


def load_bundle_flags(bundle):
    run_json = os.path.join(bundle, "RUN.json")
    if not os.path.exists(run_json):
        raise SystemExit("vstop_collect: bundle RUN.json not found: %s" % run_json)
    with open(run_json, encoding="utf-8-sig") as handle:
        blob = json.load(handle)
    flags = blob.get("flags")
    if not isinstance(flags, dict):
        raise SystemExit("vstop_collect: bundle RUN.json has no flags object")
    keys = set(flags.keys())
    if keys != EXPECTED_FLAG_KEYS:
        raise SystemExit("vstop_collect: bundle flags must be exact 16-key set (missing=%s extra=%s)"
                         % (sorted(EXPECTED_FLAG_KEYS - keys), sorted(keys - EXPECTED_FLAG_KEYS)))
    for key in keys:
        low = key.lower()
        if any(marker in low for marker in GENERATOR_KEY_MARKERS):
            raise SystemExit("vstop_collect: bundle carries generator-only key: %s" % key)
        if not isinstance(flags[key], str) or not flags[key].strip():
            raise SystemExit("vstop_collect: bundle flag %s non-string/empty" % key)
    if flags["ares.agent.search"] != "oneply":
        raise SystemExit("vstop_collect: bundle must have search=oneply")
    types = flags["ares.agent.search.types"].split(",")
    for needed in ("STANDARD_ACTION", "PERFORM_BLUE_ACTION"):
        if needed not in types:
            raise SystemExit("vstop_collect: bundle search.types lacks %s" % needed)
    return dict(flags)


def build_java_command(flags, out_path, games, threads, seed, cp=None):
    if set(flags.keys()) != EXPECTED_FLAG_KEYS:
        raise ValueError("flags must be exact 16-key set")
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
                "--mode", "vstop", "--out", out_path, "--games", str(int(games)),
                "--threads", str(int(threads)), "--seed", str(int(seed))])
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
                    raise SystemExit("vstop_collect: unexpected/generator config line %s" % key)
    for key, value in flags.items():
        if configs.get(key) != value:
            raise SystemExit("vstop_collect: missing/mismatched config %s" % key)
    extra = sorted(set(configs) - set(EXPECTED_FLAG_KEYS) - {"ares.haltOnOutOfMemory"})
    if extra:
        raise SystemExit("vstop_collect: unexpected config keys %s" % extra)
    if not any("[SEARCH] one-ply on" in line for line in lines):
        raise SystemExit("vstop_collect: missing [SEARCH] one-ply on")
    model_dir = flags["ares.agent.models"]
    if not any(("[POLICY] models=14" in line and ("from " + model_dir) in line) for line in lines):
        raise SystemExit("vstop_collect: missing [POLICY] models=14 from %s" % model_dir)
    if not any("[CONFIG] args=" in line and "--mode vstop" in line for line in lines):
        raise SystemExit("vstop_collect: missing args --mode vstop")
    markers = [line for line in lines if line.startswith("[VSTOP-LABEL] ")]
    if len(markers) != 1:
        raise SystemExit("vstop_collect: expected exactly one [VSTOP-LABEL] line, got %d" % len(markers))
    parsed = {}
    for token, value in re.findall(r"(\w+)=([A-Za-z0-9_.+-]+)", markers[0][len("[VSTOP-LABEL] "):]):
        if token in parsed:
            raise SystemExit("vstop_collect: duplicate [VSTOP-LABEL] field %s" % token)
        parsed[token] = value
    if set(parsed.keys()) != set(LOG_FIELDS):
        raise SystemExit("vstop_collect: [VSTOP-LABEL] fields mismatch: got %s" % sorted(parsed.keys()))
    if parsed["mode"] != "vstop":
        raise SystemExit("vstop_collect: log mode != vstop")
    out = {}
    for field in LOG_FIELDS:
        if field == "mode":
            out[field] = parsed[field]
        else:
            try:
                out[field] = int(parsed[field])
            except ValueError:
                raise SystemExit("vstop_collect: [VSTOP-LABEL] non-integer %s" % field)
    return configs, out


def cross_check_log_json(log_fields, doc, games, seed):
    if int(log_fields["games"]) != int(games) or int(doc["games"]) != int(games):
        raise SystemExit("vstop_collect: games mismatch")
    if int(log_fields["seed"]) != int(seed) or int(doc["seed"]) != int(seed):
        raise SystemExit("vstop_collect: seed mismatch")
    counters = doc["counters"]
    for key in common.COUNTER_FIELDS:
        if int(log_fields[key]) != int(counters[key]):
            raise SystemExit("vstop_collect: log/JSON mismatch on %s: %r != %r"
                             % (key, log_fields[key], counters[key]))


def load_preflight(path):
    if not os.path.exists(path):
        raise SystemExit("vstop_collect: preflight not found: %s" % path)
    try:
        with open(path, encoding="utf-8") as handle:
            doc = json.load(handle)
        return doc, common.validate_preflight(doc)
    except (ValueError, common.ValidationError) as error:
        raise SystemExit("vstop_collect: invalid preflight: %s" % error)


def run_collect(bundle, preflight_path, out_path, games=200, threads=14, seed=43100, runner=subprocess.run):
    norm, log_path, meta_path = check_output_paths(out_path)
    for path in (norm, log_path, meta_path):
        if os.path.exists(path):
            raise SystemExit("vstop_collect: refusing overwrite, exists: %s" % path)
    flags = load_bundle_flags(bundle)
    preflight_doc, policy = load_preflight(preflight_path)
    cmd = build_java_command(flags, norm, games, threads, seed)
    parent = os.path.dirname(norm)
    if not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    meta = {"command": cmd, "games": int(games), "threads": int(threads), "seed": int(seed),
            "preflight": preflight_path, "preflight_policy": policy, "baseline_mode": policy["baseline_mode"],
            "tolerance": policy["tolerance"], "returncode": None, "elapsed": None}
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
        raise SystemExit("vstop_collect: java exited %d (log %s)" % (result.returncode, log_path))
    if not os.path.exists(norm):
        raise SystemExit("vstop_collect: java exit0 but output missing: %s" % norm)
    try:
        with open(norm, encoding="utf-8") as handle:
            doc = json.load(handle)
        common.validate_labels(doc)
    except (ValueError, common.ValidationError) as error:
        raise SystemExit("vstop_collect: invalid labels: %s" % error)
    configs, log_fields = validate_log(log_text, flags)
    cross_check_log_json(log_fields, doc, games, seed)
    counters = doc["counters"]
    rate = int(counters["excludedDeployedStop0Menus"]) / float(max(1, int(counters["eligibleMenus"])))
    meta.update({"rows": len(doc["rows"]), "counters": counters, "blueGap": doc["blueGap"],
                 "deployed_stop_rate": rate, "tolerance_ok": bool(rate <= policy["tolerance"]),
                 "file_sha256": common.file_sha256(norm)})
    with open(meta_path, "w", encoding="utf-8") as handle:
        json.dump(meta, handle, indent=1)
    if rate > policy["tolerance"]:
        raise SystemExit("vstop_collect: VOID/OPEN deployed STOP0 rate %.6f > tol %.6f"
                         % (rate, policy["tolerance"]))
    print("[VSTOP-COLLECT] rows=%d eligible=%d unscored=%d excludedStop0=%d stopLabels=%d actLabels=%d "
          "blueRanked=%d blueStopGap=%d rate=%.6f tol=%.4f baseline_mode=%s elapsed=%.1fs out=%s"
          % (len(doc["rows"]), counters["eligibleMenus"], counters["unscoredActMenus"],
             counters["excludedDeployedStop0Menus"], counters["stopLabels"], counters["actLabels"],
             counters["blueRankedMenus"], counters["blueStopGapMenus"], rate, policy["tolerance"],
             policy["baseline_mode"], elapsed, norm), flush=True)
    return doc


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--preflight", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--games", type=int, default=200)
    parser.add_argument("--threads", type=int, default=14)
    parser.add_argument("--seed", type=int, default=43100)
    args = parser.parse_args()
    if args.games > 200:
        from plan_gate import require_launch_gate
        require_launch_gate(" ".join(sys.argv))
    try:
        run_collect(args.bundle, args.preflight, args.out, args.games, args.threads, args.seed)
    except ValueError as error:
        raise SystemExit("vstop_collect: %s" % error)
    return 0


if __name__ == "__main__":
    sys.exit(main())
