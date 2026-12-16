"""Round 28 behavioral liveness probe for the residual value trio (torch-free; no cell).

Runs `SelfPlayMain --mode decprofile` sequentially on the parent bundle and the candidate bundle, validates each
20-game / seed 48100 / threads 14 profile (validate_profile(check_liveness=False) + explicit locks/zero errors), writes
the two per-profile logs atomically, cross-checks each log against its JSON, and returns PASS (0) iff both profiles are
valid and differ deeply, STOP (3) iff both valid and identical, VOID (1) on any invalid/refusal.
"""
import argparse
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import decision_audit_common as common  # noqa: E402
import residual_common as rc  # noqa: E402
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
GAMES = 20
THREADS = 14
SEED = 48100
PARENT_BUNDLE = "C:/ares/bundles/zero_world"
CANDIDATE_BUNDLE = "C:/ares/bundles/zero_world_residual"
BYTYPE_RE = re.compile(r"([A-Z_]+)\{menus=(\d+),count1=(\d+),countGe2=(\d+),path=(search|direct),ranked=(\d+),unranked=(\d+)\}")


def _norm(p):
    return os.path.normpath(p).replace("\\", "/")


def _check_out(path, label):
    try:
        norm = rc.check_coplan28_out(path)
    except SystemExit as e:
        raise SystemExit("%s: %s" % (label, e))
    if not norm.lower().endswith(".json"):
        raise SystemExit("%s must end with .json: %s" % (label, norm))
    log_path = norm[:-5] + "_run.log"
    return norm, log_path


def validate_args(args):
    out_parent, log_parent = _check_out(args.out_parent, "--out-parent")
    out_candidate, log_candidate = _check_out(args.out_candidate, "--out-candidate")
    if _norm(out_parent).lower() == _norm(out_candidate).lower():
        raise SystemExit("--out-parent and --out-candidate must differ")
    if int(args.games) != GAMES or int(args.threads) != THREADS or int(args.seed) != SEED:
        raise SystemExit("residual_liveness locks --games 20 --threads 14 --seed 48100")
    for p in (out_parent, out_candidate, log_parent, log_candidate,
              out_parent + ".tmp", out_candidate + ".tmp", log_parent + ".tmp", log_candidate + ".tmp"):
        if os.path.exists(p):
            raise SystemExit("residual_liveness: refusing overwrite, exists: %s" % p)
    return out_parent, out_candidate, log_parent, log_candidate


def expected_model_paths(bundle):
    root = _norm(os.path.abspath(bundle))
    return {
        "ares.agent.models": root + "/models/policy",
        "ares.agent.valueModel": ",".join(root + "/models/value_%d" % i for i in (1, 2, 3)),
        "ares.agent.valueModel.phase": root + "/models/phase",
        "ares.agent.valueModel.mulligan": root + "/models/mulligan",
    }


def load_bundle_flags(bundle):
    path = os.path.join(bundle, "RUN.json")
    if not os.path.exists(path):
        raise SystemExit("residual_liveness: bundle RUN.json missing: %s" % path)
    try:
        with open(path, encoding="utf-8-sig") as handle:
            blob = json.load(handle)
    except (OSError, ValueError) as error:
        raise SystemExit("residual_liveness: cannot read bundle RUN.json: %s" % error)
    flags = blob.get("flags")
    if not isinstance(flags, dict) or set(flags.keys()) != EXPECTED_FLAG_KEYS:
        raise SystemExit("residual_liveness: bundle flags must be the exact 16-key set")
    for key, value in flags.items():
        if any(marker in key.lower() for marker in GENERATOR_KEY_MARKERS):
            raise SystemExit("residual_liveness: generator-only key %s" % key)
        if not isinstance(value, str) or not value.strip():
            raise SystemExit("residual_liveness: invalid flag value for %s" % key)
    if flags["ares.agent.search"] != "oneply":
        raise SystemExit("residual_liveness: bundle search != oneply")
    want = expected_model_paths(bundle)
    for key, expected in want.items():
        if key == "ares.agent.valueModel":
            parts = [_norm(x) for x in flags[key].split(",")]
            exp_parts = [_norm(x) for x in expected.split(",")]
            if [p.lower() for p in parts] != [p.lower() for p in exp_parts]:
                raise SystemExit("residual_liveness: %s=%r does not point at bundle %s" % (key, flags[key], bundle))
        elif _norm(flags[key]).lower() != _norm(expected).lower():
            raise SystemExit("residual_liveness: %s=%r does not point at bundle %s" % (key, flags[key], bundle))
    return dict(flags)


def build_java_command(flags, out_path, games=GAMES, threads=THREADS, seed=SEED, cp=None):
    if set(flags.keys()) != EXPECTED_FLAG_KEYS:
        raise ValueError("flags must be exact 16-key set")
    if int(games) != GAMES or int(threads) != THREADS or int(seed) != SEED:
        raise ValueError("residual_liveness locks games=20 threads=14 seed=48100")
    cp = gen_corpus.classpath() if cp is None else cp
    cmd = ["java", "-Xmx12g"]
    for key in sorted(flags):
        cmd.append("-D%s=%s" % (key, flags[key]))
    cmd.extend(["-cp", cp, "com.terraforming.ares.selfplay.SelfPlayMain", "--mode", "decprofile",
                "--out", out_path, "--games", str(games), "--threads", str(threads), "--seed", str(seed)])
    return cmd


def validate_log(text, flags, games=GAMES, threads=THREADS, seed=SEED):
    lines = text.splitlines()
    configs = {}
    for line in lines:
        if line.startswith("[CONFIG] ") and "=" in line and not line.startswith("[CONFIG] args="):
            key, value = line[len("[CONFIG] "):].split("=", 1)
            if key.startswith("ares."):
                configs[key] = value
                if key not in EXPECTED_FLAG_KEYS and key != "ares.haltOnOutOfMemory":
                    raise SystemExit("residual_liveness: unexpected config %s" % key)
    for key, value in flags.items():
        if configs.get(key) != value:
            raise SystemExit("residual_liveness: missing/mismatched config %s" % key)
    if not any("[SEARCH] one-ply on" in line and ("value model " + flags["ares.agent.valueModel"]) in line
               for line in lines):
        raise SystemExit("residual_liveness: missing [SEARCH] one-ply on ... value model %s"
                         % flags["ares.agent.valueModel"])
    if not any(("[POLICY] models=14" in line and ("from " + flags["ares.agent.models"]) in line)
               for line in lines):
        raise SystemExit("residual_liveness: missing [POLICY] models=14 from %s" % flags["ares.agent.models"])
    args_lines = [line for line in lines if "[CONFIG] args=" in line]
    if not args_lines or not all(token in args_lines[0] for token in (
            "--mode decprofile", "--games %d" % int(games), "--threads %d" % int(threads), "--seed %d" % int(seed))):
        raise SystemExit("residual_liveness: missing/mismatched [CONFIG] args decprofile line")
    markers = [line for line in lines if line.startswith("[DECPROFILE] ")]
    if len(markers) != 1:
        raise SystemExit("residual_liveness: expected one [DECPROFILE] line")
    line = markers[0][len("[DECPROFILE] "):]
    m_by = re.search(r"byType=(\S.*)$", line)
    if not m_by:
        raise SystemExit("residual_liveness: [DECPROFILE] lacks byType")
    prefix = line[:m_by.start()]
    parsed = {}
    for token in ("schema", "games", "seed", "totalMenus", "otherMenus", "countGe2Menus", "directPathMenus",
                  "searchPublishedMenus", "rankedMenus", "unrankedMenus", "noFiniteMenus", "singleFiniteMenus"):
        m = re.search(r"\b%s=(\S+)" % token, prefix)
        if not m:
            raise SystemExit("residual_liveness: [DECPROFILE] lacks %s" % token)
        parsed[token] = m.group(1)
    if parsed["schema"] != "decprofile_v1" or int(parsed["games"]) != int(games) or int(parsed["seed"]) != int(seed):
        raise SystemExit("residual_liveness: [DECPROFILE] header mismatch")
    by = {}
    for tm in BYTYPE_RE.finditer(m_by.group(1).strip()):
        by[tm.group(1)] = {"menus": int(tm.group(2)), "count1Menus": int(tm.group(3)),
                           "countGe2Menus": int(tm.group(4)), "selectionPath": tm.group(5),
                           "rankedMenus": int(tm.group(6)), "unrankedMenus": int(tm.group(7))}
    if tuple(by.keys()) != common.PROFILE_TYPES:
        raise SystemExit("residual_liveness: [DECPROFILE] byType order/types mismatch")
    return configs, parsed, by


def cross_check_log(parsed, by, doc):
    counters = doc["counters"]
    for key in ("totalMenus", "otherMenus", "countGe2Menus", "directPathMenus", "searchPublishedMenus",
                "rankedMenus", "unrankedMenus", "noFiniteMenus", "singleFiniteMenus"):
        if int(parsed[key]) != int(counters[key]):
            raise SystemExit("residual_liveness: log/doc mismatch %s" % key)
    for t in common.PROFILE_TYPES:
        st = doc["byType"][t]
        lg = by[t]
        for lk, jk in (("menus", "menus"), ("count1Menus", "count1Menus"), ("countGe2Menus", "countGe2Menus"),
                       ("rankedMenus", "rankedMenus"), ("unrankedMenus", "unrankedMenus"),
                       ("selectionPath", "selectionPath")):
            if lg[lk] != st[jk]:
                raise SystemExit("residual_liveness: log/doc mismatch %s.%s" % (t, lk))


def _walk_finite(value, path="doc"):
    if isinstance(value, dict):
        for k, v in value.items():
            _walk_finite(v, path + "." + str(k))
    elif isinstance(value, (list, tuple)):
        for i, v in enumerate(value):
            _walk_finite(v, "%s[%d]" % (path, i))
    elif isinstance(value, bool) or value is None or isinstance(value, str):
        return
    elif isinstance(value, (int, float)):
        import math
        if not math.isfinite(float(value)):
            raise SystemExit("residual_liveness: non-finite at %s" % path)
    else:
        raise SystemExit("residual_liveness: non-JSON value at %s" % path)


def validate_declared_profile(doc, flags, games=GAMES, threads=THREADS, seed=SEED):
    try:
        common.validate_profile(doc, check_liveness=False)
    except common.ValidationError as error:
        raise SystemExit("residual_liveness: invalid profile: %s" % error)
    if doc.get("type") != "decprofile" or doc.get("schema") != "decprofile_v1":
        raise SystemExit("residual_liveness: profile type/schema mismatch")
    if int(doc["games"]) != int(games) or int(doc["seed"]) != int(seed) or int(doc["threads"]) != int(threads):
        raise SystemExit("residual_liveness: profile games/seed/threads mismatch")
    counters = doc["counters"]
    for key in ("policyArgmaxMissing", "invalidChoiceErrors", "missingAfterChoiceErrors", "nonFiniteErrors"):
        if int(counters.get(key, -1)) != 0:
            raise SystemExit("residual_liveness: profile error counter %s != 0" % key)
    if int(counters.get("noFiniteMenus", -1)) != 0:
        raise SystemExit("residual_liveness: profile noFiniteMenus != 0")
    _walk_finite(doc, "profile")
    return doc


def _atomic_write(path, text):
    if os.path.exists(path):
        raise SystemExit("residual_liveness: refusing overwrite, exists: %s" % path)
    tmp = path + ".tmp"
    if os.path.exists(tmp):
        raise SystemExit("residual_liveness: temp exists: %s" % tmp)
    parent = os.path.dirname(path)
    if parent and not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    try:
        with open(tmp, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        if os.path.exists(path):
            raise SystemExit("residual_liveness: refusing overwrite, exists: %s" % path)
        os.replace(tmp, path)
    except SystemExit:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
    except Exception as error:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise SystemExit("residual_liveness: atomic log write failed: %s" % error)


def _collect_profile(bundle, out_path, log_path, flags, runner, cp=None):
    if os.path.exists(out_path) or os.path.exists(log_path):
        raise SystemExit("residual_liveness: refusing overwrite, exists: %s" % (out_path if os.path.exists(out_path) else log_path))
    cmd = build_java_command(flags, out_path, GAMES, THREADS, SEED, cp=cp)
    parent = os.path.dirname(out_path)
    if parent and not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    result = runner(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, encoding="utf-8", errors="replace")
    log_text = result.stdout or ""
    _atomic_write(log_path, log_text)
    if int(result.returncode) != 0:
        raise SystemExit("residual_liveness: java exited %d (log %s)" % (int(result.returncode), log_path))
    if not os.path.exists(out_path):
        raise SystemExit("residual_liveness: java exit0 but output missing: %s" % out_path)
    try:
        with open(out_path, encoding="utf-8") as handle:
            doc = json.load(handle)
    except (OSError, ValueError) as error:
        raise SystemExit("residual_liveness: invalid profile JSON: %s" % error)
    validate_declared_profile(doc, flags)
    configs, parsed, by = validate_log(log_text, flags)
    cross_check_log(parsed, by, doc)
    return doc


def run_liveness(parent, candidate, out_parent, out_candidate, games=GAMES, threads=THREADS, seed=SEED,
                 runner=subprocess.run, cp=None):
    """Returns 0 (PASS), 3 (STOP) or 1 (VOID); never overwrites existing outputs/logs."""
    try:
        if int(games) != GAMES or int(threads) != THREADS or int(seed) != SEED:
            raise SystemExit("residual_liveness locks --games 20 --threads 14 --seed 48100")
        for label, path in (("--out-parent", out_parent), ("--out-candidate", out_candidate)):
            if not isinstance(path, str) or not os.path.isabs(path):
                raise SystemExit("%s must be an absolute C: path under C:/ares/tmp/coplan28/" % label)
        norm_parent, log_parent = _check_out(out_parent, "--out-parent")
        norm_candidate, log_candidate = _check_out(out_candidate, "--out-candidate")
        if norm_parent.lower() == norm_candidate.lower():
            raise SystemExit("output paths must differ")
        for p in (norm_parent, norm_candidate, log_parent, log_candidate,
                  norm_parent + ".tmp", norm_candidate + ".tmp", log_parent + ".tmp", log_candidate + ".tmp"):
            if os.path.exists(p):
                raise SystemExit("refusing overwrite, exists: %s" % p)
        parent_flags = load_bundle_flags(parent)
        candidate_flags = load_bundle_flags(candidate)
        parent_doc = _collect_profile(parent, norm_parent, log_parent, parent_flags, runner, cp=cp)
        candidate_doc = _collect_profile(candidate, norm_candidate, log_candidate, candidate_flags, runner, cp=cp)
        differs = (parent_doc["counters"] != candidate_doc["counters"]
                   or parent_doc["byType"] != candidate_doc["byType"])
        if differs:
            print("[RESIDUAL-LIVENESS] PASS profiles differ parent_counters=%s candidate_counters=%s"
                  % (json.dumps(parent_doc["counters"], sort_keys=True),
                     json.dumps(candidate_doc["counters"], sort_keys=True)), flush=True)
            return 0
        print("[RESIDUAL-LIVENESS] STOP profiles identical", flush=True)
        return 3
    except (SystemExit, ValueError, OSError, common.ValidationError, rc.ValidationError) as error:
        print("[RESIDUAL-LIVENESS] VOID code=1 message=%s" % str(error)[:500], flush=True)
        return 1


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--parent", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--games", type=int, default=GAMES)
    parser.add_argument("--threads", type=int, default=THREADS)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--out-parent", required=True)
    parser.add_argument("--out-candidate", required=True)
    args = parser.parse_args(argv)
    return run_liveness(args.parent, args.candidate, args.out_parent, args.out_candidate,
                        args.games, args.threads, args.seed)


if __name__ == "__main__":
    sys.exit(main())
