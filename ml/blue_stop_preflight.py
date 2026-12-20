"""Round 29 C.1 read-only count>=2-scoped blue STOP prevalence preflight launcher."""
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

SCRIPT = "blue_stop_preflight"
LOG_FIELDS = ("mode", "games", "seed", "menus", "count1Menus", "countGe2Menus",
              "countGe2StopPresentMenus", "malformedStopMenus", "policyStopGe2Menus",
              "parentStopArgmaxGe2Menus", "deployedStopGe2Menus", "policyArgmaxMismatch",
              "invalidChoiceErrors", "missingAfterChoiceErrors")


def check_output_paths(out_path):
    return common.output_paths(out_path, SCRIPT)


def build_java_command(flags, out_path, games=500, threads=14, seed=49110, cp=None):
    if int(games) <= 0 or int(threads) <= 0 or int(seed) <= 0:
        raise ValueError("games/threads/seed must be positive")
    cp = gen_corpus.classpath() if cp is None else cp
    return common.build_java_command(flags, SCRIPT, "bluestopprevalence", out_path,
                                     ["--games", int(games), "--threads", int(threads), "--seed", int(seed)], cp)


def validate_log(text, flags):
    lines = text.splitlines()
    common.validate_log_config(lines, flags, "bluestopprevalence", SCRIPT)
    parsed = common.validate_tail(lines, "[BLUE-STOP-PREVALENCE]", LOG_FIELDS, "bluestopprevalence", SCRIPT,
                                  set(LOG_FIELDS) - {"mode"})
    return parsed


def cross_check(log_fields, doc, games, seed):
    if int(log_fields["games"]) != int(games) or int(doc["games"]) != int(games):
        raise SystemExit("%s: games mismatch" % SCRIPT)
    if int(log_fields["seed"]) != int(seed) or int(doc["seed"]) != int(seed):
        raise SystemExit("%s: seed mismatch" % SCRIPT)
    counters = doc["counters"]
    for key in common.PREVALENCE_COUNTERS:
        if int(log_fields[key]) != int(counters[key]):
            raise SystemExit("%s: log/JSON counter mismatch on %s" % (SCRIPT, key))


def run_preflight(bundle, out_path, games=500, threads=14, seed=49110, runner=subprocess.run, cp=None):
    norm, log_path, meta_path = check_output_paths(out_path)
    for path in (norm, log_path, meta_path):
        if os.path.exists(path):
            raise SystemExit("%s: refusing overwrite, exists: %s" % (SCRIPT, path))
    flags = common.load_bundle_flags(bundle, SCRIPT)
    cmd = build_java_command(flags, norm, games, threads, seed, cp=cp)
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
        raise SystemExit("%s: java exited %d (log %s)" % (SCRIPT, result.returncode, log_path))
    if not os.path.exists(norm):
        raise SystemExit("%s: java exit0 but output missing: %s" % (SCRIPT, norm))
    try:
        with open(norm, encoding="utf-8") as handle:
            doc = json.load(handle)
        common.validate_prevalence(doc)
    except (ValueError, common.ValidationError) as error:
        raise SystemExit("%s: invalid prevalence doc: %s" % (SCRIPT, error))
    log_fields = validate_log(log_text, flags)
    cross_check(log_fields, doc, games, seed)
    c = {k: int(doc["counters"][k]) for k in common.PREVALENCE_COUNTERS}
    if c["countGe2Menus"] <= 0 or c["countGe2StopPresentMenus"] <= 0:
        raise SystemExit("%s: VOID/OPEN count>=2 blue menu floor failed: %s" % (SCRIPT, c))
    if c["parentStopArgmaxGe2Menus"] != 0 or c["policyStopGe2Menus"] != 0:
        raise SystemExit("%s: VOID/OPEN parent policy STOP argmax on count>=2 blue menus: %s" % (SCRIPT, c))
    if c["deployedStopGe2Menus"] <= 0:
        raise SystemExit("%s: VOID/OPEN deployedStopGe2Menus==0 (no-op premise): %s" % (SCRIPT, c))
    rate = c["deployedStopGe2Menus"] / float(c["countGe2Menus"])
    meta.update({"counters": c, "deployed_stop_ge2_rate": rate,
                 "file_sha256": common.file_sha256(norm),
                 "classpath_sha256": hashlib.sha256(gen_corpus.classpath().encode()).hexdigest(),
                 "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
                 if os.path.isdir(os.path.join(ROOT, ".git")) else None})
    with open(meta_path, "w", encoding="utf-8") as handle:
        json.dump(meta, handle, indent=1)
    print("[BLUE-PREFLIGHT] countGe2Menus=%d count1Menus=%d countGe2StopPresentMenus=%d "
          "parentStopArgmaxGe2Menus=%d deployedStopGe2Menus=%d rate=%.6f elapsed=%.1fs out=%s"
          % (c["countGe2Menus"], c["count1Menus"], c["countGe2StopPresentMenus"],
             c["parentStopArgmaxGe2Menus"], c["deployedStopGe2Menus"], rate, elapsed, norm), flush=True)
    return doc


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--games", type=int, default=500)
    parser.add_argument("--threads", type=int, default=14)
    parser.add_argument("--seed", type=int, default=49110)
    args = parser.parse_args()
    if args.games > 200:
        from plan_gate import require_launch_gate
        require_launch_gate(" ".join(sys.argv))
    try:
        run_preflight(args.bundle, args.out, args.games, args.threads, args.seed)
    except ValueError as error:
        raise SystemExit("%s: %s" % (SCRIPT, error))
    return 0


if __name__ == "__main__":
    sys.exit(main())
