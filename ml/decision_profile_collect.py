"""Round 25 loud launcher for `SelfPlayMain --mode decprofile` (live zero_world decision profile)."""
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
import decision_audit_common as common  # noqa: E402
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
PREFIX = "c:/ares/tmp/coplan25/"
LOG_FIELDS = ("schema", "games", "seed", "totalMenus", "otherMenus", "countGe2Menus", "directPathMenus",
              "searchPublishedMenus", "rankedMenus", "unrankedMenus", "noFiniteMenus", "singleFiniteMenus")
BYTYPE_RE = re.compile(r"([A-Z_]+)\{menus=(\d+),count1=(\d+),countGe2=(\d+),path=(search|direct),ranked=(\d+),unranked=(\d+)\}")


def check_output_paths(out_path, script="decision_profile_collect"):
    if not isinstance(out_path, str) or not os.path.isabs(out_path):
        raise SystemExit("%s: --out must be absolute C: path under %s" % (script, PREFIX))
    raw = out_path.replace("\\", "/")
    if any(p == ".." for p in raw.split("/")):
        raise SystemExit("%s: --out escapes via '..'" % script)
    norm = os.path.normpath(out_path).replace("\\", "/")
    if not norm.lower().startswith(PREFIX):
        raise SystemExit("%s: --out must be under %s, got %s" % (script, PREFIX, norm))
    return norm, norm + ".log", norm + ".log.meta.json"


def load_bundle_flags(bundle):
    path = os.path.join(bundle, "RUN.json")
    if not os.path.exists(path):
        raise SystemExit("decision_profile_collect: bundle RUN.json missing: %s" % path)
    with open(path, encoding="utf-8-sig") as handle:
        blob = json.load(handle)
    flags = blob.get("flags")
    if not isinstance(flags, dict) or set(flags.keys()) != EXPECTED_FLAG_KEYS:
        raise SystemExit("decision_profile_collect: bundle flags must be exact 16-key set")
    for key in flags:
        if any(m in key.lower() for m in GENERATOR_KEY_MARKERS):
            raise SystemExit("decision_profile_collect: generator-only key %s" % key)
        if not isinstance(flags[key], str) or not flags[key].strip():
            raise SystemExit("decision_profile_collect: bad flag value %s" % key)
    if flags["ares.agent.search"] != "oneply":
        raise SystemExit("decision_profile_collect: bundle search != oneply")
    return dict(flags)


def build_java_command(flags, out_path, games=200, threads=14, seed=45100, cp=None):
    if set(flags.keys()) != EXPECTED_FLAG_KEYS:
        raise ValueError("flags must be exact 16-key set")
    if int(games) != 200 or int(threads) != 14 or int(seed) != 45100:
        raise ValueError("decprofile locks games=200 threads=14 seed=45100")
    cp = gen_corpus.classpath() if cp is None else cp
    cmd = ["java", "-Xmx12g"]
    for key in sorted(flags):
        cmd.append("-D%s=%s" % (key, flags[key]))
    cmd.extend(["-cp", cp, "com.terraforming.ares.selfplay.SelfPlayMain", "--mode", "decprofile",
                "--out", out_path, "--games", str(games), "--threads", str(threads), "--seed", str(seed)])
    return cmd


def validate_log(text, flags, games=200, threads=14, seed=45100):
    lines = text.splitlines()
    configs = {}
    for line in lines:
        if line.startswith("[CONFIG] ") and "=" in line and not line.startswith("[CONFIG] args="):
            key, value = line[len("[CONFIG] "):].split("=", 1)
            if key.startswith("ares."):
                configs[key] = value
                if key not in EXPECTED_FLAG_KEYS and key != "ares.haltOnOutOfMemory":
                    raise SystemExit("decision_profile_collect: unexpected config %s" % key)
    for key, value in flags.items():
        if configs.get(key) != value:
            raise SystemExit("decision_profile_collect: missing/mismatched config %s" % key)
    extra = sorted(set(configs) - set(EXPECTED_FLAG_KEYS) - {"ares.haltOnOutOfMemory"})
    if extra:
        raise SystemExit("decision_profile_collect: unexpected config keys %s" % extra)
    if not any("[SEARCH] one-ply on" in line for line in lines):
        raise SystemExit("decision_profile_collect: missing [SEARCH] one-ply on")
    model_dir = flags["ares.agent.models"]
    if not any(("[POLICY] models=14" in line and ("from " + model_dir) in line) for line in lines):
        raise SystemExit("decision_profile_collect: missing [POLICY] models=14 from %s" % model_dir)
    if not any("[CONFIG] args=" in line and "--mode decprofile" in line for line in lines):
        raise SystemExit("decision_profile_collect: missing args --mode decprofile")
    markers = [line for line in lines if line.startswith("[DECPROFILE] ")]
    if len(markers) != 1:
        raise SystemExit("decision_profile_collect: expected one [DECPROFILE] line")
    line = markers[0][len("[DECPROFILE] "):]
    parsed = {}
    m_by = re.search(r"byType=(\S.*)$", line)
    if not m_by:
        raise SystemExit("decision_profile_collect: [DECPROFILE] lacks byType")
    prefix = line[:m_by.start()]
    for token in ("schema", "games", "seed", "totalMenus", "otherMenus", "countGe2Menus", "directPathMenus",
                  "searchPublishedMenus", "rankedMenus", "unrankedMenus", "noFiniteMenus", "singleFiniteMenus"):
        m = re.search(r"\b%s=(\S+)" % token, prefix)
        if not m:
            raise SystemExit("decision_profile_collect: [DECPROFILE] lacks %s" % token)
        parsed[token] = m.group(1)
    if parsed["schema"] != "decprofile_v1" or int(parsed["games"]) != int(games) \
            or int(parsed["seed"]) != int(seed):
        raise SystemExit("decision_profile_collect: [DECPROFILE] header mismatch")
    by = {}
    for tm in BYTYPE_RE.finditer(m_by.group(1).strip()):
        by[tm.group(1)] = {"menus": int(tm.group(2)), "count1Menus": int(tm.group(3)),
                           "countGe2Menus": int(tm.group(4)), "selectionPath": tm.group(5),
                           "rankedMenus": int(tm.group(6)), "unrankedMenus": int(tm.group(7))}
    if tuple(by.keys()) != common.PROFILE_TYPES:
        raise SystemExit("decision_profile_collect: [DECPROFILE] byType order/types mismatch")
    return configs, parsed, by


def cross_check_log(parsed, by, doc):
    counters = doc["counters"]
    for key in ("totalMenus", "otherMenus", "countGe2Menus", "directPathMenus", "searchPublishedMenus",
                "rankedMenus", "unrankedMenus", "noFiniteMenus", "singleFiniteMenus"):
        if int(parsed[key]) != int(counters[key]):
            raise SystemExit("decision_profile_collect: log/doc mismatch %s" % key)
    for t in common.PROFILE_TYPES:
        st = doc["byType"][t]
        lg = by[t]
        for lk, jk in (("menus", "menus"), ("count1Menus", "count1Menus"), ("countGe2Menus", "countGe2Menus"),
                       ("rankedMenus", "rankedMenus"), ("unrankedMenus", "unrankedMenus"),
                       ("selectionPath", "selectionPath")):
            if lg[lk] != st[jk]:
                raise SystemExit("decision_profile_collect: log/doc mismatch %s.%s" % (t, lk))


def run_collect(bundle, out_path, games=200, threads=14, seed=45100, runner=subprocess.run):
    norm, log_path, meta_path = check_output_paths(out_path)
    for path in (norm, log_path, meta_path):
        if os.path.exists(path):
            raise SystemExit("decision_profile_collect: refusing overwrite, exists: %s" % path)
    if int(games) != 200 or int(threads) != 14 or int(seed) != 45100:
        raise SystemExit("decision_profile_collect: locked games=200 threads=14 seed=45100")
    flags = load_bundle_flags(bundle)
    cmd = build_java_command(flags, norm, games, threads, seed)
    parent = os.path.dirname(norm)
    if not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    meta = {"command": cmd, "games": int(games), "threads": int(threads), "seed": int(seed),
            "returncode": None, "elapsed": None}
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
        raise SystemExit("decision_profile_collect: java exited %d (log %s)" % (result.returncode, log_path))
    if not os.path.exists(norm):
        raise SystemExit("decision_profile_collect: java exit0 but output missing")
    try:
        with open(norm, encoding="utf-8") as handle:
            doc = json.load(handle)
        common.validate_profile(doc, check_liveness=True)
    except (ValueError, common.ValidationError) as error:
        raise SystemExit("decision_profile_collect: invalid profile JSON: %s" % error)
    configs, parsed, by = validate_log(log_text, flags, games, threads, seed)
    cross_check_log(parsed, by, doc)
    cp = gen_corpus.classpath()
    meta.update({"file_sha256": common.file_sha256(norm),
                 "classpath_sha256": hashlib.sha256(cp.encode()).hexdigest(),
                 "classes_tree_sha256": common.tree_hash(os.path.join(ROOT, "target", "classes")),
                 "engine_base_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT,
                                                                 text=True).strip(),
                 "zero_world_stored_commit": "fb944acb",
                 "source_diff_sha256": hashlib.sha256(subprocess.check_output(
                     ["git", "diff", "HEAD", "--", "src/main/java"], cwd=ROOT, text=True,
                     errors="replace").encode()).hexdigest()})
    with open(meta_path, "w", encoding="utf-8") as handle:
        json.dump(meta, handle, indent=1)
    c = doc["counters"]
    print("[DECPROFILE-COLLECT] totalMenus=%d countGe2Menus=%d directPathMenus=%d searchPublishedMenus=%d "
          "ranked=%d unranked=%d elapsed=%.1fs out=%s"
          % (c["totalMenus"], c["countGe2Menus"], c["directPathMenus"], c["searchPublishedMenus"],
             c["rankedMenus"], c["unrankedMenus"], elapsed, norm), flush=True)
    return doc


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--games", type=int, default=200)
    parser.add_argument("--threads", type=int, default=14)
    parser.add_argument("--seed", type=int, default=45100)
    args = parser.parse_args()
    try:
        run_collect(args.bundle, args.out, args.games, args.threads, args.seed)
    except ValueError as error:
        raise SystemExit("decision_profile_collect: %s" % error)
    return 0


if __name__ == "__main__":
    sys.exit(main())
