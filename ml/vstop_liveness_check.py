"""Round-23 behavioral liveness check for a V-STOP candidate bundle's parentstop preflight JSON."""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import vstop_common as common  # noqa: E402


def evaluate(doc):
    common.validate_preflight(doc)
    by_type = doc["byType"]
    sa = by_type.get("STANDARD_ACTION", {})
    checks = {
        "eligibleMenus_gt_0": bool(int(doc["eligibleMenus"]) > 0),
        "parentStop0Menus_gt_0": bool(int(doc["parentStop0Menus"]) > 0),
        "deployedStop0Menus_gt_0": bool(int(doc["deployedStop0Menus"]) > 0),
        "standard_action_countGe2_gt_0": bool(int(sa.get("countGe2Menus", 0)) > 0),
    }
    return checks, {
        "eligibleMenus": int(doc["eligibleMenus"]),
        "parentStop0Menus": int(doc["parentStop0Menus"]),
        "deployedStop0Menus": int(doc["deployedStop0Menus"]),
        "standard_action_countGe2Menus": int(sa.get("countGe2Menus", 0)),
        "baseline_mode": doc["baseline_mode"],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    try:
        out = common.check_c_out(args.out)
    except SystemExit as error:
        print("vstop_liveness_check: %s" % error, flush=True)
        return 1
    if os.path.exists(out):
        print("vstop_liveness_check: output exists (refusing overwrite): %s" % out, flush=True)
        return 1
    if not os.path.exists(args.json):
        print("vstop_liveness_check: input missing: %s" % args.json, flush=True)
        return 1
    try:
        with open(args.json, encoding="utf-8") as handle:
            doc = json.load(handle)
        checks, info = evaluate(doc)
    except (ValueError, KeyError, TypeError, common.ValidationError, OSError) as error:
        print("vstop_liveness_check: VOID %s" % error, flush=True)
        return 1
    verdict = "PASS" if all(checks.values()) else "FAIL"
    report = {"verdict": verdict, "checks": checks, "info": info,
              "source": args.json, "baseline_mode": info["baseline_mode"]}
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=1)
    print("[VSTOP-LIVENESS] verdict=%s checks=%s" % (verdict, json.dumps(checks)), flush=True)
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
