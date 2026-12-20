"""Round 24 Stage 1 launcher: exact read-only replay of the 240 round-22 states with matched V-gap diagnosis."""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import gen_corpus  # noqa: E402
from vstop_outcome_validate import ValidationError, validate_replay_doc  # noqa: E402

PREFIX = "c:/ares/tmp/coplan24/"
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
LOG_FIELDS = ("type", "positions", "threads", "rows", "noCaptureRetries", "rejectedDeployedStopPositions",
              "rejectedDeployedStopEvents", "missingAfterChoiceErrors", "invalidChoiceErrors",
              "policyArgmaxMismatch", "invalidRows", "unscoredActMenus")


def check_output_paths(out_path, script="vstop_outcome_replay"):
    if not isinstance(out_path, str) or not os.path.isabs(out_path):
        raise SystemExit("%s: --out must be absolute C: path under %s" % (script, PREFIX))
    raw = out_path.replace("\\", "/")
    if any(part == ".." for part in raw.split("/")):
        raise SystemExit("%s: --out escapes via '..'" % script)
    norm = os.path.normpath(out_path).replace("\\", "/")
    if not norm.lower().startswith(PREFIX):
        raise SystemExit("%s: --out must be under %s, got %s" % (script, PREFIX, norm))
    return norm, norm + ".log", norm + ".log.meta.json"


def load_bundle_flags(bundle):
    path = os.path.join(bundle, "RUN.json")
    if not os.path.exists(path):
        raise SystemExit("vstop_outcome_replay: bundle RUN.json not found: %s" % path)
    with open(path, encoding="utf-8-sig") as handle:
        blob = json.load(handle)
    flags = blob.get("flags")
    if not isinstance(flags, dict):
        raise SystemExit("vstop_outcome_replay: bundle RUN.json has no flags object")
    keys = set(flags.keys())
    if keys != EXPECTED_FLAG_KEYS:
        raise SystemExit("vstop_outcome_replay: bundle flags must be exact 16-key set")
    for key in keys:
        if any(m in key.lower() for m in GENERATOR_KEY_MARKERS):
            raise SystemExit("vstop_outcome_replay: generator-only key %s" % key)
        if not isinstance(flags[key], str) or not flags[key].strip():
            raise SystemExit("vstop_outcome_replay: bad value for %s" % key)
    if flags["ares.agent.search"] != "oneply" or "STANDARD_ACTION" not in flags["ares.agent.search.types"].split(","):
        raise SystemExit("vstop_outcome_replay: bundle must have search=oneply and STANDARD_ACTION in types")
    return dict(flags)


def build_java_command(flags, out_path, positions=240, threads=14, seed0=4110000, min_turn=1, max_turn=20,
                       cp=None):
    if set(flags.keys()) != EXPECTED_FLAG_KEYS:
        raise ValueError("flags must be exact 16-key set")
    cp = gen_corpus.classpath() if cp is None else cp
    cmd = ["java", "-Xmx12g"]
    for key in sorted(flags):
        cmd.append("-D%s=%s" % (key, flags[key]))
    cmd.extend(["-cp", cp, "com.terraforming.ares.selfplay.SelfPlayMain",
                "--mode", "relabelvgap", "--out", out_path, "--type", "STANDARD_ACTION", "--forceId", "0",
                "--rate", "1.0", "--positions", str(int(positions)), "--threads", str(int(threads)),
                "--minTurn", str(int(min_turn)), "--maxTurn", str(int(max_turn)),
                "--seed0", str(int(seed0)), "--require", "any"])
    return cmd


def tree_hash(path):
    h = hashlib.sha256()
    for base, dirs, files in os.walk(path):
        dirs.sort()
        for fn in sorted(files):
            fp = os.path.join(base, fn)
            h.update(os.path.relpath(fp, path).replace("\\", "/").encode())
            with open(fp, "rb") as fh:
                h.update(fh.read())
    return h.hexdigest()


def validate_log(text, flags, positions=240, threads=14):
    lines = text.splitlines()
    configs = {}
    for line in lines:
        if line.startswith("[CONFIG] ") and "=" in line and not line.startswith("[CONFIG] args="):
            key, value = line[len("[CONFIG] "):].split("=", 1)
            if key.startswith("ares."):
                configs[key] = value
                if key not in EXPECTED_FLAG_KEYS and key != "ares.haltOnOutOfMemory":
                    raise SystemExit("vstop_outcome_replay: unexpected config %s" % key)
    for key, value in flags.items():
        if configs.get(key) != value:
            raise SystemExit("vstop_outcome_replay: missing/mismatched config %s" % key)
    extra = sorted(set(configs) - set(EXPECTED_FLAG_KEYS) - {"ares.haltOnOutOfMemory"})
    if extra:
        raise SystemExit("vstop_outcome_replay: unexpected config keys %s" % extra)
    if not any("[SEARCH] one-ply on" in line for line in lines):
        raise SystemExit("vstop_outcome_replay: missing [SEARCH] one-ply on")
    model_dir = flags["ares.agent.models"]
    if not any(("[POLICY] models=14" in line and ("from " + model_dir) in line) for line in lines):
        raise SystemExit("vstop_outcome_replay: missing [POLICY] models=14 from %s" % model_dir)
    if not any("[CONFIG] args=" in line and "--mode relabelvgap" in line for line in lines):
        raise SystemExit("vstop_outcome_replay: missing args --mode relabelvgap")
    markers = [line for line in lines if line.startswith("[RELABEL-VGAP] ")]
    if len(markers) != 1:
        raise SystemExit("vstop_outcome_replay: expected one [RELABEL-VGAP] line, got %d" % len(markers))
    parsed = {}
    for token, value in re.findall(r"(\w+)=([A-Za-z0-9_.+-]+)", markers[0][len("[RELABEL-VGAP] "):]):
        if token in parsed:
            raise SystemExit("vstop_outcome_replay: duplicate log field %s" % token)
        parsed[token] = value
    if set(parsed.keys()) != set(LOG_FIELDS):
        raise SystemExit("vstop_outcome_replay: log fields mismatch: %s" % sorted(parsed.keys()))
    out = {}
    for field in LOG_FIELDS:
        if field == "type":
            if parsed[field] != "STANDARD_ACTION":
                raise SystemExit("vstop_outcome_replay: log type mismatch")
            out[field] = parsed[field]
        else:
            try:
                out[field] = int(parsed[field])
            except ValueError:
                raise SystemExit("vstop_outcome_replay: non-integer log field %s" % field)
    out["positions"] = out["positions"]
    if out["positions"] != int(positions) or out["threads"] != int(threads):
        raise SystemExit("vstop_outcome_replay: log positions/threads mismatch")
    return configs, out


def run_replay(bundle, out_path, runner=subprocess.run):
    norm, log_path, meta_path = check_output_paths(out_path)
    for path in (norm, log_path, meta_path):
        if os.path.exists(path):
            raise SystemExit("vstop_outcome_replay: refusing overwrite, exists: %s" % path)
    flags = load_bundle_flags(bundle)
    cmd = build_java_command(flags, norm)
    parent = os.path.dirname(norm)
    if not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    meta = {"command": cmd, "returncode": None, "elapsed": None}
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
        raise SystemExit("vstop_outcome_replay: java exited %d (log %s)" % (result.returncode, log_path))
    if not os.path.exists(norm):
        raise SystemExit("vstop_outcome_replay: java exit0 but output missing: %s" % norm)
    try:
        with open(norm, encoding="utf-8") as handle:
            doc = json.load(handle)
        validate_replay_doc(doc)
    except (ValueError, ValidationError) as error:
        raise SystemExit("vstop_outcome_replay: invalid replay JSON: %s" % error)
    configs, log_fields = validate_log(log_text, flags)
    counters = doc["counters"]
    if log_fields["positions"] != doc["positions"] or log_fields["threads"] != doc["threads"]:
        raise SystemExit("vstop_outcome_replay: log/doc positions/threads mismatch")
    if log_fields["rows"] != counters["rowsWritten"] or log_fields["noCaptureRetries"] != counters["noCaptureRetries"] \
            or log_fields["rejectedDeployedStopPositions"] != counters["rejectedDeployedStopPositions"] \
            or log_fields["rejectedDeployedStopEvents"] != counters["rejectedDeployedStopEvents"] \
            or log_fields["missingAfterChoiceErrors"] != counters["missingAfterChoiceErrors"] \
            or log_fields["invalidChoiceErrors"] != counters["invalidChoiceErrors"] \
            or log_fields["policyArgmaxMismatch"] != counters["policyArgmaxMismatch"] \
            or log_fields["invalidRows"] != counters["invalidRows"] \
            or log_fields["unscoredActMenus"] != counters["unscoredActMenus"]:
        raise SystemExit("vstop_outcome_replay: log/doc counter mismatch")
    cp = gen_corpus.classpath()
    meta.update({"file_sha256": hashlib.sha256(open(norm, "rb").read()).hexdigest(),
                 "classpath_sha256": hashlib.sha256(cp.encode()).hexdigest(),
                 "classes_sha256": tree_hash(os.path.join(ROOT, "target", "classes")),
                 "engine_base_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                                                 text=True).strip(),
                 "source_diff_sha256": hashlib.sha256(subprocess.check_output(
                     ["git", "diff", "HEAD", "--", "src/main/java"], cwd=ROOT,
                     text=True, errors="replace").encode()).hexdigest(),
                 "rows": len(doc["rows"]), "counters": counters})
    with open(meta_path, "w", encoding="utf-8") as handle:
        json.dump(meta, handle, indent=1)
    print("[VSTOP-REPLAY] rows=%d noCaptureRetries=%d rejectedDeployedStopPositions=%d unscored=%d elapsed=%.1fs "
          "out=%s" % (len(doc["rows"]), counters["noCaptureRetries"],
                      counters["rejectedDeployedStopPositions"], counters["unscoredActMenus"], elapsed, norm),
          flush=True)
    return doc


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    from plan_gate import require_launch_gate
    require_launch_gate(" ".join(sys.argv))
    try:
        run_replay(args.bundle, args.out)
    except ValueError as error:
        raise SystemExit("vstop_outcome_replay: %s" % error)
    return 0


if __name__ == "__main__":
    sys.exit(main())
