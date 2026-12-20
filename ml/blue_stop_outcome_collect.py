"""Round 29 C.5/C.6 thin loud launcher for blue paired outcome diagnostic (`SelfPlayMain --mode bluestopoutcome`)."""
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

SCRIPT = "blue_stop_outcome_collect"
LOG_FIELDS = ("mode", "positions", "worlds", "seed0", "minTurn", "maxTurn", "threads",
              "positionsRequested", "rowsWritten", "captureAttemptsFailed", "positionsWithoutCapture",
              "malformedStopMenus", "unscoredActMenus", "policyStopMenus", "missingAfterChoiceErrors",
              "invalidChoiceErrors", "forceUseFailures", "forceMenuMismatchErrors",
              "policyArgmaxMismatch", "deployedLabelMismatch", "invalidRows", "freeBlueActionRows")


def check_output_paths(out_path):
    return common.output_paths(out_path, SCRIPT)


def build_java_command(flags, out_path, positions=240, worlds=16, seed0=4910000, min_turn=1, max_turn=20,
                       threads=14, cp=None):
    if int(positions) <= 0 or int(worlds) <= 0 or int(threads) <= 0 or int(seed0) <= 0:
        raise ValueError("positions/worlds/threads/seed0 must be positive")
    cp = gen_corpus.classpath() if cp is None else cp
    return common.build_java_command(flags, SCRIPT, "bluestopoutcome", out_path,
                                     ["--positions", int(positions), "--worlds", int(worlds),
                                      "--seed0", int(seed0), "--minTurn", int(min_turn),
                                      "--maxTurn", int(max_turn), "--threads", int(threads)], cp)


def validate_log(text, flags):
    lines = text.splitlines()
    common.validate_log_config(lines, flags, "bluestopoutcome", SCRIPT)
    numeric = set(LOG_FIELDS) - {"mode"}
    return common.validate_tail(lines, "[BLUESTOP-OUTCOME]", LOG_FIELDS, "bluestopoutcome", SCRIPT, numeric)


def cross_check(log_fields, doc, positions, worlds, seed0, min_turn, max_turn, threads):
    exact = {"positions": positions, "worlds": worlds, "seed0": seed0, "minTurn": min_turn,
             "maxTurn": max_turn, "threads": threads}
    for key, want in exact.items():
        if int(log_fields[key]) != int(want) or int(doc[key]) != int(want):
            raise SystemExit("%s: log/JSON %s mismatch" % (SCRIPT, key))
    counters = doc["counters"]
    for key in common.OUTCOME_COUNTERS:
        if int(log_fields[key]) != int(counters[key]):
            raise SystemExit("%s: log/JSON counter mismatch on %s" % (SCRIPT, key))


def run_collect(bundle, out_path, positions=240, worlds=16, seed0=4910000, min_turn=1, max_turn=20,
                threads=14, runner=subprocess.run, cp=None):
    norm, log_path, meta_path = check_output_paths(out_path)
    for path in (norm, log_path, meta_path):
        if os.path.exists(path):
            raise SystemExit("%s: refusing overwrite, exists: %s" % (SCRIPT, path))
    flags = common.load_bundle_flags(bundle, SCRIPT)
    cmd = build_java_command(flags, norm, positions, worlds, seed0, min_turn, max_turn, threads, cp=cp)
    parent = os.path.dirname(norm)
    if not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    meta = {"command": cmd, "positions": int(positions), "worlds": int(worlds), "seed0": int(seed0),
            "minTurn": int(min_turn), "maxTurn": int(max_turn), "threads": int(threads),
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
        common.validate_outcome(doc, positions=positions, worlds=worlds, seed0=seed0)
    except (ValueError, common.ValidationError) as error:
        raise SystemExit("%s: invalid blue outcome doc: %s" % (SCRIPT, error))
    log_fields = validate_log(log_text, flags)
    cross_check(log_fields, doc, positions, worlds, seed0, min_turn, max_turn, threads)
    meta.update({"rows": len(doc["rows"]), "counters": doc["counters"],
                 "file_sha256": common.file_sha256(norm),
                 "classpath_sha256": hashlib.sha256(gen_corpus.classpath().encode()).hexdigest()})
    with open(meta_path, "w", encoding="utf-8") as handle:
        json.dump(meta, handle, indent=1)
    c = doc["counters"]
    print("[BLUE-OUTCOME-COLLECT] rows=%d captureAttemptsFailed=%d unscored=%d elapsed=%.1fs out=%s"
          % (len(doc["rows"]), c["captureAttemptsFailed"], c["unscoredActMenus"], elapsed, norm), flush=True)
    return doc


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--positions", type=int, default=240)
    parser.add_argument("--worlds", type=int, default=16)
    parser.add_argument("--seed0", type=int, default=4910000)
    parser.add_argument("--minTurn", type=int, default=1)
    parser.add_argument("--maxTurn", type=int, default=20)
    parser.add_argument("--threads", type=int, default=14)
    args = parser.parse_args()
    if args.positions * args.worlds > 200:
        from plan_gate import require_launch_gate
        require_launch_gate(" ".join(sys.argv))
    try:
        run_collect(args.bundle, args.out, args.positions, args.worlds, args.seed0, args.minTurn,
                    args.maxTurn, args.threads)
    except ValueError as error:
        raise SystemExit("%s: %s" % (SCRIPT, error))
    return 0


if __name__ == "__main__":
    sys.exit(main())
