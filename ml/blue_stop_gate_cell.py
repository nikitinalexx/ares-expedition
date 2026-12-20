"""Round 31 one-seat blue STOP-value-gate liveness preflight and locked whole-game swap cell.

Read-only on frozen bundles: verifies `zero_world` and `zero_world_treat` are byte-identical source copies
(and that the hidden phase/mulligan critics resolved from their RUN.json recipes match the frozen bundle
critics), writes only under the requested C:/ares/tmp/coplan31 out directory, and never writes bundles,
models, packs, corpora or frozen coplan21-30 artifacts.

CLI:
  --preflight --out C:/ares/tmp/coplan31/cell_preflight
  --full      --out C:/ares/tmp/coplan31/cell_vstop_ablation

Exit contract:
  0 = valid completed preflight (PREFLIGHT_PASS) or valid completed full verdict
      (HARM_CONFIRMED / INCONCLUSIVE / OPPOSITE_SIGNAL)
  2 = refusal, invalid preflight/VOID, or full VOID (no verdict.json written for a full-run VOID)
"""
import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import league_run  # noqa: E402
import cell_design  # noqa: E402
import bundle_accept  # noqa: E402

TYPE = "blue_stop_gate_cell"
SCHEMA = "blue_stop_gate_cell_v1"
FLAG = "ares.agent.search.blueStopValueGate"
FLAG_VALUE = "true"
TREAT_POLICY = "C:/ares/bundles/zero_world_treat/models/policy"
ZERO_WORLD = "C:/ares/bundles/zero_world"
ZERO_WORLD_TREAT = "C:/ares/bundles/zero_world_treat"
ZERO_WORLD_MODELS = ZERO_WORLD + "/models"
ZERO_WORLD_TREAT_MODELS = ZERO_WORLD_TREAT + "/models"
PREFIX = "C:/ares/tmp/coplan31/"
PREFLIGHT_OUT = "C:/ares/tmp/coplan31/cell_preflight"
FULL_OUT = "C:/ares/tmp/coplan31/cell_vstop_ablation"
PREFLIGHT_VERDICT = PREFLIGHT_OUT + "/verdict.json"
ALLOWED_BASENAMES = {"preflight": "cell_preflight", "full": "cell_vstop_ablation"}
FROZEN_PREFIXES = tuple(["c:/ares/tmp/coplan%d" % n for n in range(21, 31)] + [
    "c:/ares/bundles/zero_world", "c:/ares/bundles/zero_world_treat",
    "c:/ares/bundles/zero_world_cue_preserve", "d:/",
])

PREFLIGHT_GAMES = 20
PREFLIGHT_CONCURRENCY = 4
PREFLIGHT_SEED = 49349
PREVALENCE_GAMES = 20
PREVALENCE_THREADS = 4
PREVALENCE_SEED = 49348
FULL_GAMES = 2000
FULL_CONCURRENCY = 14
FULL_SEED = 49350
EXPECTED_MODEL_FILES = 75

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
CELL_LOG_ALLOWED_KEYS = set(EXPECTED_FLAG_KEYS) | {
    "ares.agent.models2", "ares.agent.valueModel2",
    "ares.agent.valueModel.phase2", "ares.agent.valueModel.mulligan2",
    "ares.compare.seed", "ares.haltOnOutOfMemory",
    FLAG, "ares.agent.search.treatPolicy",
}
PREVALENCE_ALLOWED_KEYS = set(EXPECTED_FLAG_KEYS) | {"ares.haltOnOutOfMemory"}
PREVALENCE_LOG_ALLOWED_KEYS = PREVALENCE_ALLOWED_KEYS | {FLAG}
ZERO_PREVALENCE_ERROR_KEYS = (
    "malformedStopMenus", "policyArgmaxMismatch", "invalidChoiceErrors", "missingAfterChoiceErrors",
)
PREVALENCE_COUNTER_KEYS = (
    "countGe2Menus", "countGe2StopPresentMenus", "policyStopGe2Menus", "deployedStopGe2Menus",
    "malformedStopMenus", "policyArgmaxMismatch", "invalidChoiceErrors", "missingAfterChoiceErrors",
)
EXTRA = [
    "ares.agent.search.treatPolicy=" + TREAT_POLICY,
    "ares.agent.search.blueStopValueGate=true",
]
DESIGN = {
    "kind": "flag",
    "candidate": "zero_world_treat",
    "opponent": "zero_world",
    "opponent_behaviour": "none",
    "treatment": True,
    "question": ("does the historical blue value-STOP override (ON on one seat) help or harm in whole games "
                 "against the rollback default (OFF) on zero_world?"),
    "rule": ("HARM_CONFIRMED: swapped_score < 0.50 and swapped_ci95_high < 0.50; OPPOSITE_SIGNAL: "
             "swapped_score > 0.50 and swapped_ci95_low > 0.50; INCONCLUSIVE: otherwise"),
}
FULL_RULE = DESIGN["rule"]
PREFLIGHT_RULE = "liveness only: PREFLIGHT_PASS requires all declared liveness checks; not a strength/harm estimate"
FULL_ESTIMAND = ("whole-game one-seat swap on zero_world; not a population/decision-level estimate and not a "
                 "strength claim")
PREFLIGHT_ESTIMAND = ("20-game/direction preflight is liveness only; not a strength/harm estimate and not a "
                      "population/decision-level estimate")
GATE_LINE = re.compile(r"^\[BLUE-STOP-GATE\] onMenus=(\d+) onStops=(\d+) offMenus=(\d+) offWouldStops=(\d+)$")
CELL_RESULT_KEYS = (
    "games", "failedGames", "aWins", "bWins", "draws", "aScore", "aScoreCi95Low", "aScoreCi95High",
)
CELL_SECTION_KEYS = (
    "forward_path", "forward_sha256", "reverse_path", "reverse_sha256", "as_a", "as_b",
    "swapped_score", "swapped_ci95", "swapped_se", "pooled_games", "wins", "losses", "draws",
    "direction_gap", "a_score_forward", "a_score_reverse", "gate_counters", "logs",
)
PREFLIGHT_CELL_SECTION_KEYS = CELL_SECTION_KEYS
FULL_PREFLIGHT_KEYS = (
    "liveness_only", "verdict_path", "verdict_sha256", "rollback_default_false", "flag_true_global",
    "cell_preflight_counters", "hidden_critics",
)
PREFLIGHT_PREFLIGHT_KEYS = (
    "liveness_only", "rollback_default_false", "flag_true_global", "timing", "hidden_critics",
    "bundles_verified_before_after", "error",
)
CONFIG_KEYS = (
    "games_per_direction", "concurrency", "seed", "swap", "flag", "flag_value", "treat_policy", "bundles",
)
TOP_KEYS = ("type", "schema", "mode", "verdict", "config", "preflight", "cell", "rule", "estimand_note")


class RunnerError(Exception):
    pass


def _norm(path):
    return os.path.normpath(os.path.abspath(path)).replace("\\", "/")


def validate_out_path(path, mode):
    if mode not in ALLOWED_BASENAMES:
        raise RunnerError("unknown mode %r" % (mode,))
    if not isinstance(path, str) or not path or not os.path.isabs(path):
        raise RunnerError("out path must be an absolute path under %s, got %r" % (PREFIX, path))
    raw = path.replace("\\", "/")
    if any(part == ".." for part in raw.split("/")):
        raise RunnerError("out path must not contain '..': %r" % (path,))
    norm = _norm(path)
    low = norm.lower()
    if not low.startswith(PREFIX.lower()):
        raise RunnerError("out path must be under %s, got %s" % (PREFIX, norm))
    for frozen in FROZEN_PREFIXES:
        if low == frozen or low.startswith(frozen + "/") or (frozen.endswith("/") and low.startswith(frozen)):
            raise RunnerError("out path touches frozen prefix %s: %s" % (frozen, norm))
    base = norm.rsplit("/", 1)[-1]
    if base != ALLOWED_BASENAMES[mode]:
        raise RunnerError("out basename must be %s for mode %s, got %s"
                          % (ALLOWED_BASENAMES[mode], mode, base))
    return norm


def own_output_paths(out, mode):
    out = out.rstrip("/")
    paths = [out, out + ".tmp", out + "/verdict.json", out + "/verdict.json.tmp"]
    if mode == "preflight":
        paths += [
            out + "/rollback_default_false.json", out + "/rollback_default_false.log",
            out + "/flag_true_global.json", out + "/flag_true_global.log",
            out + "/zero_world_treat-vs-zero_world.json", out + "/zero_world_treat-vs-zero_world.json.log",
            out + "/zero_world-vs-zero_world_treat.json", out + "/zero_world-vs-zero_world_treat.json.log",
        ]
    else:
        paths += [
            out + "/zero_world_treat-vs-zero_world.json", out + "/zero_world_treat-vs-zero_world.json.log",
            out + "/zero_world-vs-zero_world_treat.json", out + "/zero_world-vs-zero_world_treat.json.log",
        ]
    return paths


def check_out_absent(out, mode):
    for path in own_output_paths(out, mode):
        if os.path.lexists(path):
            raise RunnerError("refusing existing output path: %s" % path)


def file_sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _reject_constant(value):
    raise ValueError("non-finite JSON constant %r" % value)


def load_json_strict(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle, parse_constant=_reject_constant)


def canonical_sha256(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def tree_sha256(root):
    digest = hashlib.sha256()
    root = os.path.abspath(root)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            digest.update(rel.encode("utf-8"))
            digest.update(b"\0")
            with open(full, "rb") as handle:
                for block in iter(lambda: handle.read(1 << 20), b""):
                    digest.update(block)
    return digest.hexdigest()


def dir_manifest(path):
    if not os.path.isdir(path):
        raise RunnerError("required critic directory missing: %s" % path)
    entries = []
    root = os.path.abspath(path)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, root).replace(os.sep, "/")
            entries.append((rel, file_sha256(full)))
    entries.sort()
    digest = hashlib.sha256()
    for rel, sha in entries:
        digest.update(rel.encode("utf-8"))
        digest.update(b"\0")
        digest.update(sha.encode("ascii"))
    return digest.hexdigest(), dict(entries)


def load_bundle_flags(bundle_root):
    run_json = os.path.join(bundle_root, "RUN.json")
    if not os.path.exists(run_json):
        raise RunnerError("bundle RUN.json missing: %s" % run_json)
    with open(run_json, encoding="utf-8-sig") as handle:
        blob = json.load(handle)
    flags = blob.get("flags")
    if not isinstance(flags, dict):
        raise RunnerError("bundle RUN.json has no flags object: %s" % run_json)
    if set(flags.keys()) != set(EXPECTED_FLAG_KEYS):
        raise RunnerError("bundle RUN.json must carry exact 16-key flags: %s"
                          % sorted(set(flags.keys()) ^ set(EXPECTED_FLAG_KEYS)))
    for key in flags:
        if any(marker in key.lower() for marker in GENERATOR_KEY_MARKERS):
            raise RunnerError("bundle carries generator-only key: %s" % key)
        if not isinstance(flags[key], str) or not flags[key].strip():
            raise RunnerError("bundle flag %s is not a non-empty string" % key)
    if flags["ares.agent.search"] != "oneply":
        raise RunnerError("bundle must have ares.agent.search=oneply")
    if "PERFORM_BLUE_ACTION" not in flags["ares.agent.search.types"].split(","):
        raise RunnerError("bundle search.types lacks PERFORM_BLUE_ACTION")
    return flags, blob


def _value_csv(root, flags):
    declared = []
    for part in str(flags.get("ares.agent.valueModel", "")).split(","):
        part = part.strip()
        if part and os.path.isdir(part) and os.path.normcase(os.path.abspath(part)).startswith(
                os.path.normcase(os.path.abspath(root))):
            declared.append(part)
    if declared:
        return ",".join(declared)
    present = sorted(os.path.join(root, name) for name in os.listdir(root)
                     if name.startswith("value_") and os.path.isdir(os.path.join(root, name)))
    return ",".join(present)


def verify_bundle_pair(zero_root=ZERO_WORLD, treat_root=ZERO_WORLD_TREAT):
    zero_root = _norm(zero_root)
    treat_root = _norm(treat_root)
    if not os.path.isdir(zero_root) or not os.path.isdir(treat_root):
        raise RunnerError("bundle roots missing: %s / %s" % (zero_root, treat_root))
    zero_flags, zero_blob = load_bundle_flags(zero_root)
    treat_flags, treat_blob = load_bundle_flags(treat_root)
    if zero_flags != treat_flags:
        raise RunnerError("zero_world and zero_world_treat flags differ")
    zero_run_sha = file_sha256(os.path.join(zero_root, "RUN.json"))
    treat_run_sha = file_sha256(os.path.join(treat_root, "RUN.json"))
    if zero_run_sha != treat_run_sha:
        raise RunnerError("root RUN.json differs between zero_world and zero_world_treat")

    def file_map(root):
        out = {}
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames.sort()
            for name in sorted(filenames):
                full = os.path.join(dirpath, name)
                rel = os.path.relpath(full, root).replace(os.sep, "/")
                out[rel] = (full, file_sha256(full))
        return out

    zero_files = file_map(zero_root)
    treat_files = file_map(treat_root)
    allowed_extras = {"models/RUN.json", "NOTES.md"}
    extras = set(treat_files) - set(zero_files)
    if not extras <= allowed_extras:
        raise RunnerError("zero_world_treat has unexpected extra files: %s" % sorted(extras - allowed_extras))
    missing = set(zero_files) - set(treat_files)
    if missing:
        raise RunnerError("zero_world_treat is missing shared files: %s" % sorted(missing))
    differing = sorted(rel for rel in zero_files if zero_files[rel][1] != treat_files[rel][1])
    if differing:
        raise RunnerError("zero_world_treat differs from zero_world in shared files: %s" % differing)
    shared_models = sorted(rel for rel in zero_files if rel.startswith("models/") and rel != "models/RUN.json")
    if len(shared_models) != EXPECTED_MODEL_FILES:
        raise RunnerError("expected %d shared source model files, got %d" % (EXPECTED_MODEL_FILES, len(shared_models)))
    non_models = sorted(rel for rel in zero_files if not rel.startswith("models/"))
    if non_models != ["RUN.json"]:
        raise RunnerError("unexpected non-model shared files: %s" % non_models)
    if "models/RUN.json" in treat_files and treat_files["models/RUN.json"][1] != zero_run_sha:
        raise RunnerError("zero_world_treat/models/RUN.json is not the shared recipe")

    def hidden(root, blob, key):
        built = blob.get("built_from") or {}
        value = built.get(key)
        if not isinstance(value, str) or not value.strip():
            raise RunnerError("%s/RUN.json built_from.%s is missing" % (root, key))
        return _norm(value)

    zero_built = zero_blob.get("built_from") or {}
    treat_built = treat_blob.get("built_from") or {}
    hidden_info = {}
    for key, bundle_critic in (("phase", "phase"), ("mulligan", "mulligan")):
        zpath = hidden(zero_root, zero_blob, key)
        tpath = hidden(treat_root, treat_blob, key)
        if zpath != tpath:
            raise RunnerError("built_from.%s differs between bundles: %s vs %s" % (key, zpath, tpath))
        bundle_path = os.path.join(zero_root, "models", bundle_critic)
        run_hash, run_manifest = dir_manifest(zpath)
        bundle_hash, bundle_manifest = dir_manifest(bundle_path)
        if run_hash != bundle_hash or run_manifest != bundle_manifest:
            raise RunnerError("hidden %s critic %s differs from %s" % (key, zpath, bundle_path))
        hidden_info[key] = {"path": zpath, "sha256": run_hash}

    models = {}
    for name, root, flags in (("zero_world", zero_root, zero_flags),
                              ("zero_world_treat", treat_root, treat_flags)):
        models_root = root + "/models"
        policy = os.path.join(models_root, "policy")
        if not os.path.isdir(policy):
            raise RunnerError("bundle policy directory missing: %s" % policy)
        value = _value_csv(models_root, flags)
        if not value:
            raise RunnerError("bundle value critics missing under %s" % models_root)
        for part in value.split(","):
            if not os.path.isdir(part):
                raise RunnerError("bundle value member missing: %s" % part)
        models[name] = {"policy": policy, "value": value}

    bundles = {
        "zero_world": {"tree_sha256": tree_sha256(zero_root), "flags_sha256": zero_run_sha},
        "zero_world_treat": {"tree_sha256": tree_sha256(treat_root), "flags_sha256": treat_run_sha},
    }
    return {
        "bundles": bundles,
        "hidden_critics": hidden_info,
        "models": models,
        "flags": zero_flags,
        "zero_root": zero_root,
        "treat_root": treat_root,
    }


def verify_bundles():
    return verify_bundle_pair(ZERO_WORLD, ZERO_WORLD_TREAT)


class bundle_members:
    """Install the two read-only bundle keys in league_run.BUNDLE_MEMBERS only for this call."""

    def __init__(self):
        self.saved = None

    def __enter__(self):
        self.saved = dict(league_run.BUNDLE_MEMBERS)
        league_run.BUNDLE_MEMBERS["zero_world"] = ZERO_WORLD_MODELS
        league_run.BUNDLE_MEMBERS["zero_world_treat"] = ZERO_WORLD_TREAT_MODELS
        return league_run.BUNDLE_MEMBERS

    def __exit__(self, exc_type, exc, tb):
        league_run.BUNDLE_MEMBERS.clear()
        league_run.BUNDLE_MEMBERS.update(self.saved)
        return False


def build_prevalence_command(flags, out_json, flag_true, cp=None):
    if set(flags.keys()) != set(EXPECTED_FLAG_KEYS):
        raise RunnerError("flags must be exact 16-key set")
    cp = league_run.classpath() if cp is None else cp
    cmd = ["java", "-Xmx12g"]
    for key in sorted(flags):
        cmd.append("-D%s=%s" % (key, flags[key]))
    if flag_true:
        cmd.append("-D%s=true" % FLAG)
    cmd += [
        "-cp", cp, "com.terraforming.ares.selfplay.SelfPlayMain",
        "--mode", "bluestopprevalence",
        "--out", out_json,
        "--games", str(PREVALENCE_GAMES),
        "--threads", str(PREVALENCE_THREADS),
        "--seed", str(PREVALENCE_SEED),
    ]
    return cmd


def _parse_config_lines(text):
    configs = {}
    lines = text.splitlines()
    for line in lines:
        if line.startswith("[CONFIG] ") and not line.startswith("[CONFIG] args=") and "=" in line:
            key, value = line[len("[CONFIG] "):].split("=", 1)
            if key.startswith("ares."):
                if key in configs:
                    raise RunnerError("duplicate [CONFIG] line for %s" % key)
                configs[key] = value
    return configs, lines


def validate_prevalence_log(text, flags, flag_true):
    configs, lines = _parse_config_lines(text)
    allowed = set(PREVALENCE_LOG_ALLOWED_KEYS)
    unknown = sorted(set(configs) - allowed)
    if unknown:
        raise RunnerError("prevalence log has unexpected config keys: %s" % unknown)
    missing = sorted(set(EXPECTED_FLAG_KEYS) - set(configs))
    if missing:
        raise RunnerError("prevalence log missing expected config keys: %s" % missing)
    for key, value in flags.items():
        if key in configs and configs[key] != value:
            raise RunnerError("prevalence log config %s mismatch" % key)
    if "ares.haltOnOutOfMemory" in configs and configs["ares.haltOnOutOfMemory"] != "true":
        raise RunnerError("prevalence log haltOnOutOfMemory not true")
    if flag_true:
        if configs.get(FLAG) != "true":
            raise RunnerError("flag-true prevalence log missing %s=true" % FLAG)
    else:
        if FLAG in configs:
            raise RunnerError("default prevalence log unexpectedly carries %s" % FLAG)
    if not any("[SEARCH] one-ply on" in line for line in lines):
        raise RunnerError("prevalence log missing [SEARCH] one-ply on")
    marker = "[BLUE-STOP-PREVALENCE] mode=bluestopprevalence games=%d seed=%d" % (
        PREVALENCE_GAMES, PREVALENCE_SEED)
    if not any(marker in line for line in lines):
        raise RunnerError("prevalence log missing marker: %s" % marker)
    return configs


def validate_prevalence_doc(doc):
    if not isinstance(doc, dict) or doc.get("type") != "bluestopprevalence" \
            or doc.get("schema") != "bluestopprevalence_v1":
        raise RunnerError("prevalence JSON type/schema mismatch")
    if doc.get("games") != PREVALENCE_GAMES or doc.get("seed") != PREVALENCE_SEED \
            or doc.get("threads") != PREVALENCE_THREADS:
        raise RunnerError("prevalence JSON games/seed/threads mismatch")
    counters = doc.get("counters")
    if not isinstance(counters, dict):
        raise RunnerError("prevalence JSON counters missing")
    out = {}
    for key in PREVALENCE_COUNTER_KEYS:
        value = counters.get(key)
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise RunnerError("prevalence counter %s invalid: %r" % (key, value))
        out[key] = value
    for key in ZERO_PREVALENCE_ERROR_KEYS:
        if out[key] != 0:
            raise RunnerError("prevalence error counter %s=%d != 0" % (key, out[key]))
    if out["countGe2Menus"] <= 0:
        raise RunnerError("prevalence countGe2Menus must be > 0")
    if out["policyStopGe2Menus"] != 0:
        raise RunnerError("prevalence policyStopGe2Menus must be 0 on zero_world")
    if counters.get("parentStopArgmaxGe2Menus", out["policyStopGe2Menus"]) != out["policyStopGe2Menus"]:
        raise RunnerError("prevalence parentStopArgmaxGe2Menus alias mismatch")
    by_type = doc.get("byType")
    if not isinstance(by_type, dict) or by_type.get("PERFORM_BLUE_ACTION") is None:
        raise RunnerError("prevalence JSON byType.PERFORM_BLUE_ACTION missing")
    for key in PREVALENCE_COUNTER_KEYS:
        if by_type["PERFORM_BLUE_ACTION"].get(key) != out[key]:
            raise RunnerError("prevalence byType alias mismatch on %s" % key)
    return out


def run_prevalence(out_dir, flag_true, flags, runner=subprocess.run, cp=None):
    name = "flag_true_global" if flag_true else "rollback_default_false"
    json_path = os.path.join(out_dir, name + ".json").replace("\\", "/")
    log_path = json_path + ".log"
    for path in (json_path, log_path):
        if os.path.lexists(path):
            raise RunnerError("refusing existing prevalence output: %s" % path)
    cmd = build_prevalence_command(flags, json_path, flag_true, cp=cp)
    started = time.time()
    result = runner(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                    encoding="utf-8", errors="replace")
    elapsed = time.time() - started
    log_text = result.stdout or ""
    with open(log_path, "w", encoding="utf-8") as handle:
        handle.write(log_text)
    if int(result.returncode) != 0:
        raise RunnerError("prevalence %s exited %d (log %s)" % (name, result.returncode, log_path))
    if not os.path.exists(json_path):
        raise RunnerError("prevalence %s produced no JSON: %s" % (name, json_path))
    try:
        doc = load_json_strict(json_path)
    except Exception as error:
        raise RunnerError("prevalence %s invalid JSON: %s" % (name, error))
    counters = validate_prevalence_doc(doc)
    if flag_true:
        if counters["deployedStopGe2Menus"] <= counters["policyStopGe2Menus"]:
            raise RunnerError("flag-true prevalence deployedStopGe2Menus must exceed policyStopGe2Menus")
        if counters["countGe2StopPresentMenus"] <= 0:
            raise RunnerError("flag-true prevalence countGe2StopPresentMenus must be > 0")
    else:
        if counters["deployedStopGe2Menus"] != counters["policyStopGe2Menus"]:
            raise RunnerError("default prevalence must satisfy deployedStopGe2Menus == policyStopGe2Menus")
        if counters["deployedStopGe2Menus"] != 0:
            raise RunnerError("default prevalence deployedStopGe2Menus must be 0")
        if counters["countGe2StopPresentMenus"] <= 0:
            raise RunnerError("default prevalence countGe2StopPresentMenus must be > 0")
    validate_prevalence_log(log_text, flags, flag_true)
    return {
        "json_path": json_path,
        "json_sha256": file_sha256(json_path),
        "log_path": log_path,
        "log_sha256": file_sha256(log_path),
        "counters": counters,
        "elapsed_seconds": elapsed,
    }


def _expected_cell_lineup(snapshot):
    models = snapshot["models"]
    hidden = snapshot["hidden_critics"]
    out = {}
    for direction, a, b in (
            ("forward", "zero_world_treat", "zero_world"),
            ("reverse", "zero_world", "zero_world_treat")):
        out[direction] = {
            a: {"models": models[a]["policy"], "value": models[a]["value"],
                "phase": hidden["phase"]["path"], "mulligan": hidden["mulligan"]["path"]},
            b: {"models": models[b]["policy"], "value": models[b]["value"],
                "phase": hidden["phase"]["path"], "mulligan": hidden["mulligan"]["path"]},
        }
    return out


def validate_cell_log(text, snapshot, seed, direction):
    configs, lines = _parse_config_lines(text)
    unknown = sorted(set(configs) - CELL_LOG_ALLOWED_KEYS)
    if unknown:
        raise RunnerError("cell log has unexpected config keys: %s" % unknown)
    flags = snapshot["flags"]
    for key, value in flags.items():
        if key not in configs:
            raise RunnerError("cell log missing bundle flag %s" % key)
        if key in ("ares.agent.models", "ares.agent.valueModel",
                   "ares.agent.valueModel.phase", "ares.agent.valueModel.mulligan"):
            continue  # per-seat overrides checked below
        if configs[key] != value:
            raise RunnerError("cell log bundle flag %s mismatch" % key)
    lineup = _expected_cell_lineup(snapshot)[direction]
    seat_a, seat_b = ("zero_world_treat", "zero_world") if direction == "forward" else ("zero_world", "zero_world_treat")
    expected = {
        "ares.agent.search": flags["ares.agent.search"],
        "ares.agent.models": lineup[seat_a]["models"],
        "ares.agent.models2": lineup[seat_b]["models"],
        "ares.agent.valueModel": lineup[seat_a]["value"],
        "ares.agent.valueModel2": lineup[seat_b]["value"],
        "ares.agent.valueModel.phase": lineup[seat_a]["phase"],
        "ares.agent.valueModel.phase2": lineup[seat_b]["phase"],
        "ares.agent.valueModel.mulligan": lineup[seat_a]["mulligan"],
        "ares.agent.valueModel.mulligan2": lineup[seat_b]["mulligan"],
        "ares.compare.seed": str(int(seed)),
        "ares.haltOnOutOfMemory": "true",
        FLAG: "true",
        "ares.agent.search.treatPolicy": TREAT_POLICY,
    }
    if configs.get("ares.agent.search.rank") == "false":
        raise RunnerError("cell log has [CONFIG] ares.agent.search.rank=false")
    for key, want in expected.items():
        if configs.get(key) != want:
            raise RunnerError("cell log %s=%r != %r" % (key, configs.get(key), want))
    if not any("[SEARCH] one-ply on" in line for line in lines):
        raise RunnerError("cell log missing [SEARCH] one-ply on")
    if "PERFORM_BLUE_ACTION" not in configs.get("ares.agent.search.types", "").split(","):
        raise RunnerError("cell log search.types lacks PERFORM_BLUE_ACTION")
    gate_lines = [line.strip() for line in lines if line.startswith("[BLUE-STOP-GATE]")]
    if len(gate_lines) != 1:
        raise RunnerError("cell log must have exactly one [BLUE-STOP-GATE] line, got %d" % len(gate_lines))
    match = GATE_LINE.fullmatch(gate_lines[0])
    if not match:
        raise RunnerError("cell log [BLUE-STOP-GATE] line malformed: %r" % gate_lines[0])
    counters = {
        "onMenus": int(match.group(1)), "onStops": int(match.group(2)),
        "offMenus": int(match.group(3)), "offWouldStops": int(match.group(4)),
    }
    if any(value <= 0 for value in counters.values()):
        raise RunnerError("cell log [BLUE-STOP-GATE] counters must all be > 0: %s" % counters)
    return counters


def validate_cell_result(path, games):
    if not os.path.exists(path):
        raise RunnerError("cell result missing: %s" % path)
    try:
        doc = load_json_strict(path)
    except Exception as error:
        raise RunnerError("cell result invalid JSON %s: %s" % (path, error))
    if not isinstance(doc, dict):
        raise RunnerError("cell result not object: %s" % path)
    for key in CELL_RESULT_KEYS:
        if key not in doc:
            raise RunnerError("cell result %s lacks %s" % (path, key))
    for key in ("games", "failedGames", "aWins", "bWins", "draws"):
        value = doc[key]
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise RunnerError("cell result %s field %s invalid: %r" % (path, key, value))
    if doc["games"] != int(games):
        raise RunnerError("cell result %s games=%d != %d" % (path, doc["games"], games))
    if doc["failedGames"] != 0:
        raise RunnerError("cell result %s failedGames=%d != 0" % (path, doc["failedGames"]))
    if doc["aWins"] + doc["bWins"] + doc["draws"] != doc["games"]:
        raise RunnerError("cell result %s wins+losses+draws != games" % path)
    for key in ("aScore", "aScoreCi95Low", "aScoreCi95High"):
        value = doc[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
            raise RunnerError("cell result %s field %s invalid: %r" % (path, key, value))
    low, high = float(doc["aScoreCi95Low"]), float(doc["aScoreCi95High"])
    score = float(doc["aScore"])
    if not (0.0 <= score <= 1.0) or low > high or not (0.0 <= low <= 1.0) or not (0.0 <= high <= 1.0):
        raise RunnerError("cell result %s score/CI invalid: %s [%s,%s]" % (path, score, low, high))
    want = (doc["aWins"] + 0.5 * doc["draws"]) / float(doc["games"])
    if abs(score - want) > 1e-9:
        raise RunnerError("cell result %s aScore=%s != (aWins+0.5*draws)/games=%.12f"
                          % (path, score, want))
    return doc


def validate_members(out, direction, snapshot, seed):
    seat_a, seat_b = ("zero_world_treat", "zero_world") if direction == "forward" else ("zero_world", "zero_world_treat")
    path = os.path.join(out, "members-%s-vs-%s.json" % (seat_a, seat_b)).replace("\\", "/")
    if not os.path.exists(path):
        raise RunnerError("missing members file: %s" % path)
    try:
        doc = load_json_strict(path)
    except Exception as error:
        raise RunnerError("invalid members JSON %s: %s" % (path, error))
    if not isinstance(doc, dict):
        raise RunnerError("members not object: %s" % path)
    if doc.get("seed") != int(seed):
        raise RunnerError("members seed %r != %d" % (doc.get("seed"), seed))
    props = doc.get("properties")
    if not isinstance(props, list):
        raise RunnerError("members properties not list: %s" % path)
    for want in ("-D" + FLAG + "=true", "-Dares.agent.search.treatPolicy=" + TREAT_POLICY):
        if want not in props:
            raise RunnerError("members properties lack %s: %s" % (want, path))
    expected = _expected_cell_lineup(snapshot)[direction]
    for seat, bundle in ((seat_a, seat_a), (seat_b, seat_b)):
        entry = doc.get(seat)
        if not isinstance(entry, dict):
            raise RunnerError("members lacks seat %s: %s" % (seat, path))
        for key in ("models", "value", "phase", "mulligan"):
            if entry.get(key) != expected[bundle][key]:
                raise RunnerError("members %s.%s=%r != %r"
                                  % (seat, key, entry.get(key), expected[bundle][key]))
    return path


def _cell_log_path(cell_json_path):
    return cell_json_path + ".log"


def validate_cell_pair(out, snapshot, games, seed):
    out = _norm(out)
    forward_path = out + "/zero_world_treat-vs-zero_world.json"
    reverse_path = out + "/zero_world-vs-zero_world_treat.json"
    forward = validate_cell_result(forward_path, games)
    reverse = validate_cell_result(reverse_path, games)
    forward_log = _cell_log_path(forward_path)
    reverse_log = _cell_log_path(reverse_path)
    for path in (forward_log, reverse_log):
        if not os.path.exists(path):
            raise RunnerError("cell log missing: %s" % path)
    with open(forward_log, encoding="utf-8", errors="replace") as handle:
        forward_text = handle.read()
    with open(reverse_log, encoding="utf-8", errors="replace") as handle:
        reverse_text = handle.read()
    forward_gate = validate_cell_log(forward_text, snapshot, seed, "forward")
    reverse_gate = validate_cell_log(reverse_text, snapshot, seed, "reverse")
    problems = []
    for a, b in (("zero_world_treat", "zero_world"), ("zero_world", "zero_world_treat")):
        problems.extend(cell_design.audit(out, a, b))
    if problems:
        raise RunnerError("cell_design audit failed: %s" % "; ".join(problems))
    forward_members = validate_members(out, "forward", snapshot, seed)
    reverse_members = validate_members(out, "reverse", snapshot, seed)
    as_a = float(forward["aScore"])
    as_b = 1.0 - float(reverse["aScore"])
    gap = abs(as_a - as_b)
    swapped = bundle_accept.swapped(forward, reverse)
    pooled = bundle_accept.pooled([(forward, reverse)])
    if pooled["games"] != 2 * int(games):
        raise RunnerError("pooled games %d != %d" % (pooled["games"], 2 * int(games)))
    if pooled["wins"] + pooled["losses"] + pooled["draws"] != pooled["games"]:
        raise RunnerError("pooled counts do not add to games")
    return {
        "forward": forward,
        "reverse": reverse,
        "forward_path": forward_path,
        "reverse_path": reverse_path,
        "forward_sha256": file_sha256(forward_path),
        "reverse_sha256": file_sha256(reverse_path),
        "forward_log": forward_log,
        "reverse_log": reverse_log,
        "forward_log_sha256": file_sha256(forward_log),
        "reverse_log_sha256": file_sha256(reverse_log),
        "forward_gate": forward_gate,
        "reverse_gate": reverse_gate,
        "forward_members": forward_members,
        "reverse_members": reverse_members,
        "as_a": as_a,
        "as_b": as_b,
        "swapped": swapped,
        "pooled": pooled,
        "direction_gap": gap,
    }


def cell_section(pair):
    if pair is None:
        return {key: None for key in CELL_SECTION_KEYS}
    return {
        "forward_path": pair["forward_path"],
        "forward_sha256": pair["forward_sha256"],
        "reverse_path": pair["reverse_path"],
        "reverse_sha256": pair["reverse_sha256"],
        "as_a": pair["as_a"],
        "as_b": pair["as_b"],
        "swapped_score": float(pair["swapped"]["score"]),
        "swapped_ci95": [float(pair["swapped"]["ci"][0]), float(pair["swapped"]["ci"][1])],
        "swapped_se": float(pair["swapped"]["se"]),
        "pooled_games": int(pair["pooled"]["games"]),
        "wins": int(pair["pooled"]["wins"]),
        "losses": int(pair["pooled"]["losses"]),
        "draws": int(pair["pooled"]["draws"]),
        "direction_gap": float(pair["direction_gap"]),
        "a_score_forward": float(pair["forward"]["aScore"]),
        "a_score_reverse": float(pair["reverse"]["aScore"]),
        "gate_counters": {"forward": pair["forward_gate"], "reverse": pair["reverse_gate"]},
        "logs": {
            "forward_path": pair["forward_log"],
            "forward_sha256": pair["forward_log_sha256"],
            "reverse_path": pair["reverse_log"],
            "reverse_sha256": pair["reverse_log_sha256"],
        },
    }


def verdict_branch(score, ci_low, ci_high):
    if score < 0.50 and ci_high < 0.50:
        return "HARM_CONFIRMED"
    if score > 0.50 and ci_low > 0.50:
        return "OPPOSITE_SIGNAL"
    return "INCONCLUSIVE"


def _config(mode, seed, swap, snapshot):
    return {
        "games_per_direction": PREFLIGHT_GAMES if mode == "preflight" else FULL_GAMES,
        "concurrency": PREFLIGHT_CONCURRENCY if mode == "preflight" else FULL_CONCURRENCY,
        "seed": int(seed),
        "swap": bool(swap),
        "flag": FLAG,
        "flag_value": FLAG_VALUE,
        "treat_policy": TREAT_POLICY,
        "bundles": json.loads(json.dumps(snapshot["bundles"])),
    }


def _preflight_empty_section(error=None):
    return {
        "liveness_only": True,
        "rollback_default_false": None,
        "flag_true_global": None,
        "timing": None,
        "hidden_critics": None,
        "bundles_verified_before_after": False,
        "error": error,
    }


def base_verdict(mode, seed, swap, snapshot, verdict):
    return {
        "type": TYPE,
        "schema": SCHEMA,
        "mode": mode,
        "verdict": verdict,
        "config": _config(mode, seed, swap, snapshot),
        "preflight": _preflight_empty_section(),
        "cell": cell_section(None),
        "rule": PREFLIGHT_RULE if mode == "preflight" else FULL_RULE,
        "estimand_note": PREFLIGHT_ESTIMAND if mode == "preflight" else FULL_ESTIMAND,
    }


def write_verdict_atomic(out, doc):
    if not os.path.isdir(out):
        raise RunnerError("output directory missing for verdict: %s" % out)
    final = os.path.join(out, "verdict.json")
    tmp = final + ".tmp"
    if os.path.lexists(final):
        raise RunnerError("refusing to replace existing verdict: %s" % final)
    if os.path.lexists(tmp):
        raise RunnerError("refusing existing verdict tmp: %s" % tmp)
    try:
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(doc, handle, indent=1)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, final)
    except Exception:
        try:
            if os.path.lexists(tmp):
                os.remove(tmp)
        except OSError:
            pass
        raise
    return final


def _cell_runner_default(**kwargs):
    return league_run.run_cell(**kwargs)


def _common_preflight_call(check_runner, b_kwargs, out, snapshot):
    with bundle_members():
        return check_runner(**b_kwargs)


def run_preflight(out, java_runner=subprocess.run, cell_runner=None, cp=None):
    out = validate_out_path(out, "preflight")
    check_out_absent(out, "preflight")
    snapshot = verify_bundles()
    os.makedirs(out, exist_ok=False)
    doc = base_verdict("preflight", PREFLIGHT_SEED, False, snapshot, "VOID_PREFLIGHT_FAIL")
    pair = None
    rollback = None
    flag_true = None
    timing = None
    error_text = None
    try:
        t0 = time.time()
        rollback = run_prevalence(out, False, snapshot["flags"], runner=java_runner, cp=cp)
        flag_true = run_prevalence(out, True, snapshot["flags"], runner=java_runner, cp=cp)
        prevalence_wall = time.time() - t0
        cell_runner = _cell_runner_default if cell_runner is None else cell_runner
        cell_t0 = time.time()
        common = dict(
            axis="bundle", out=out, games=PREFLIGHT_GAMES, concurrency=PREFLIGHT_CONCURRENCY,
            swap=False, force=False, extra=list(EXTRA), design=dict(DESIGN), seed=PREFLIGHT_SEED,
        )
        with bundle_members():
            cell_runner(a="zero_world_treat", b="zero_world", **common)
            cell_runner(a="zero_world", b="zero_world_treat", **common)
        cell_wall = time.time() - cell_t0
        pair = validate_cell_pair(out, snapshot, PREFLIGHT_GAMES, PREFLIGHT_SEED)
        after = verify_bundles()
        if canonical_sha256(after) != canonical_sha256(snapshot):
            raise RunnerError("bundle/critic snapshot changed during preflight")
        per_game = cell_wall / float(2 * PREFLIGHT_GAMES)
        timing = {
            "prevalence_wall_seconds": prevalence_wall,
            "cell_wall_seconds": cell_wall,
            "per_game_seconds": per_game,
            "projected_full_seconds": per_game * float(2 * FULL_GAMES),
            "projection": "conservative pooled wall per game without crediting concurrency 14 vs 4",
        }
        doc["verdict"] = "PREFLIGHT_PASS"
        doc["preflight"] = {
            "liveness_only": True,
            "rollback_default_false": rollback,
            "flag_true_global": flag_true,
            "timing": timing,
            "hidden_critics": snapshot["hidden_critics"],
            "bundles_verified_before_after": True,
            "error": None,
        }
        doc["cell"] = cell_section(pair)
        # structural invariants for the preflight verdict
        assert set(doc.keys()) == set(TOP_KEYS)
        assert set(doc["preflight"].keys()) == set(PREFLIGHT_PREFLIGHT_KEYS)
        write_verdict_atomic(out, doc)
        return 0, doc
    except BaseException as error:
        if isinstance(error, KeyboardInterrupt):
            raise
        error_text = str(error) or error.__class__.__name__
        # try one best-effort after-snapshot; any change is part of the failure
        try:
            after = verify_bundles()
            unchanged = canonical_sha256(after) == canonical_sha256(snapshot)
        except Exception:
            unchanged = False
        doc["verdict"] = "VOID_PREFLIGHT_FAIL"
        doc["preflight"] = {
            "liveness_only": True,
            "rollback_default_false": rollback,
            "flag_true_global": flag_true,
            "timing": timing,
            "hidden_critics": snapshot["hidden_critics"],
            "bundles_verified_before_after": bool(unchanged),
            "error": error_text,
        }
        doc["cell"] = cell_section(pair)
        if os.path.isdir(out):
            if not os.path.exists(os.path.join(out, "verdict.json")):
                try:
                    write_verdict_atomic(out, doc)
                except Exception:
                    pass
        print("[BLUE-STOP-GATE-CELL] preflight VOID: %s" % error_text, flush=True)
        return 2, doc


def load_preflight_pass(path=PREFLIGHT_VERDICT):
    if not os.path.exists(path):
        raise RunnerError("preflight verdict missing: %s" % path)
    try:
        doc = load_json_strict(path)
    except Exception as error:
        raise RunnerError("preflight verdict invalid JSON: %s" % error)
    if not isinstance(doc, dict) or set(doc.keys()) != set(TOP_KEYS):
        raise RunnerError("preflight verdict top-level schema mismatch")
    if doc.get("type") != TYPE or doc.get("schema") != SCHEMA or doc.get("mode") != "preflight":
        raise RunnerError("preflight verdict type/schema/mode mismatch")
    if doc.get("verdict") != "PREFLIGHT_PASS":
        raise RunnerError("preflight verdict is not PREFLIGHT_PASS: %r" % doc.get("verdict"))
    return doc


def run_full(out, java_runner=None, cell_runner=None, cp=None, preflight_path=PREFLIGHT_VERDICT):
    out = validate_out_path(out, "full")
    check_out_absent(out, "full")
    preflight_doc = load_preflight_pass(preflight_path)
    snapshot = verify_bundles()
    if preflight_doc.get("config", {}).get("bundles") != snapshot["bundles"]:
        raise RunnerError("bundle hashes changed since preflight PASS")
    preflight_sha = file_sha256(preflight_path)
    cell_runner = _cell_runner_default if cell_runner is None else cell_runner
    os.makedirs(out, exist_ok=False)
    try:
        with bundle_members():
            cell_runner(
                axis="bundle", a="zero_world_treat", b="zero_world", out=out,
                games=FULL_GAMES, concurrency=FULL_CONCURRENCY, swap=True, force=False,
                extra=list(EXTRA), design=dict(DESIGN), seed=FULL_SEED,
            )
        pair = validate_cell_pair(out, snapshot, FULL_GAMES, FULL_SEED)
        if pair["direction_gap"] > 0.05:
            raise RunnerError("direction gap %.6f > 5 points" % pair["direction_gap"])
        after = verify_bundles()
        if canonical_sha256(after) != canonical_sha256(snapshot):
            raise RunnerError("bundle/critic snapshot changed during full cell")
        score = float(pair["swapped"]["score"])
        low, high = float(pair["swapped"]["ci"][0]), float(pair["swapped"]["ci"][1])
        verdict = verdict_branch(score, low, high)
        pre = preflight_doc["preflight"]
        doc = {
            "type": TYPE,
            "schema": SCHEMA,
            "mode": "full",
            "verdict": verdict,
            "config": _config("full", FULL_SEED, True, snapshot),
            "preflight": {
                "liveness_only": True,
                "verdict_path": _norm(preflight_path),
                "verdict_sha256": preflight_sha,
                "rollback_default_false": pre["rollback_default_false"],
                "flag_true_global": pre["flag_true_global"],
                "cell_preflight_counters": {
                    "forward": preflight_doc["cell"]["gate_counters"]["forward"],
                    "reverse": preflight_doc["cell"]["gate_counters"]["reverse"],
                },
                "hidden_critics": snapshot["hidden_critics"],
            },
            "cell": cell_section(pair),
            "rule": FULL_RULE,
            "estimand_note": FULL_ESTIMAND,
        }
        assert set(doc.keys()) == set(TOP_KEYS)
        assert set(doc["preflight"].keys()) == set(FULL_PREFLIGHT_KEYS)
        # move full cell own gate counters? they are in cell.gate_counters, not preflight.
        write_verdict_atomic(out, doc)
        print("[BLUE-STOP-GATE-CELL] FULL verdict=%s score=%.6f ci=[%.6f,%.6f] gap=%.6f"
              % (verdict, score, low, high, pair["direction_gap"]), flush=True)
        return 0, doc
    except BaseException as error:
        if isinstance(error, KeyboardInterrupt):
            raise
        print("[BLUE-STOP-GATE-CELL] full VOID (no verdict written): %s"
              % (str(error) or error.__class__.__name__), flush=True)
        return 2, None


def main(argv=None):
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--preflight", action="store_true")
    group.add_argument("--full", action="store_true")
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    if args.full:
        from plan_gate import require_launch_gate
        require_launch_gate(" ".join(sys.argv))
    mode = "preflight" if args.preflight else "full"
    try:
        out = validate_out_path(args.out, mode)
        check_out_absent(out, mode)
    except RunnerError as error:
        print("[BLUE-STOP-GATE-CELL] REFUSED: %s" % error, flush=True)
        return 2
    try:
        if mode == "preflight":
            code, _ = run_preflight(out)
        else:
            code, _ = run_full(out)
        return code
    except RunnerError as error:
        print("[BLUE-STOP-GATE-CELL] REFUSED/VOID: %s" % error, flush=True)
        return 2
    except Exception as error:
        print("[BLUE-STOP-GATE-CELL] VOID: %s: %s" % (error.__class__.__name__, error), flush=True)
        return 2


if __name__ == "__main__":
    sys.exit(main())
