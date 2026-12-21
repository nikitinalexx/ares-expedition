"""Executable LAUNCH GATE (AGENTS.md): refuse heavy jobs without a valid, adversarial pre-launch gate.

Usage:
    py -3 ml/plan_gate.py --gate C:/ares/tmp/gates/<id>.json --command "<full command>"
    py -3 ml/plan_gate.py --template

Heavy wrappers (gen_corpus.py >200 games, train_value.py, train_policy_ce.py, train_policy_ppo.py,
train_adv_policy.py, train_phase.py, make_bundle.py, league_run.py >200 games/direction) call
require_launch_gate(), which reads ARES_PLAN_GATE.
A missing/invalid gate is a hard refusal (exit 2). This gate is an agent-instituted research-hygiene
contract, NOT an owner restriction; the owner constraints are the style_boundary, C:-only, no
main/served edits and no model/bundle deletion. For offline diagnostic training/builds on existing
own-lineage packs, set top-level `diagnostic_only: true`: the job may run without a prior cheap_test
(cheap_test only documents what diagnostic evidence exists); it cannot be used for gen_corpus/play
cells, and adoption still requires separate play evidence and gates.

Why this exists (owner audit, 19/12): the agent invented an arbitrary round-band phase profile
(called "adaptive" although it read no state) and launched 4000 games without checking mechanics,
history, or a pilot; it also copied the champion's blue/card profile into an opponent world.
Pre-registration alone only timestamped guesses. This file makes the seven checks mechanical;
the fresh-critic/self-red-team reasoning and the honest history search remain human/agent work.
"""
import argparse
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOC_FILES = ("docs/LEDGER.md", "docs/WHAT_IS_TRUE.md",
             os.path.join(ROOT, "docs", "LEDGER.md"), os.path.join(ROOT, "docs", "WHAT_IS_TRUE.md"))

# Mechanisms already measured NULL/HARM/FORBIDDEN; matched without a substantive reopen_mechanism -> refuse.
CLOSED_PATTERNS = (
    (r"phase[-_ ]?profile|phaseProfile|prefer[-_]?phase|preferPhase|byRound",
     "hardcoded/generator phase profile or override (L829-L832, L842, L844, L859)"),
    (r"opponent[-_]?code|planCode2|plan[-_]?code|prefer[-_]?cards|preferCard|preferActiveCards",
     "style/opponent/card-forcing generator knob (L828, L842, L864-L866)"),
    (r"mirror[-_ ]?(corpus|ownplay)|own[-_ ]?play iteration|selfplay iteration",
     "mirror/own-play iteration on a converged baseline (L820-L823, L839, L845-L846)"),
)
BAD_NUMBER_SOURCE = re.compile(r"\b(guess|guessed|invented|arbitrary|made up|intuition|by feel|vibes|unfounded)\b", re.I)
BAD_REOPEN = re.compile(
    r"^\s*(new seed|different seed|scale|scale[- ]?up|bigger|more games|more data|parameter|retune|another seed)\s*$",
    re.I)
CITE_RE = re.compile(r"([A-Za-z0-9_./\\-]+\.(?:java|py|md|json)):(\d+)")
TOOL_RE = re.compile(r"([A-Za-z0-9_]+\.py)")
PROFILE_CMD = re.compile(r"(phase-?profile|profile-?when|prefer-?phase|prefer-?cards|planNudge|explore|search\.)", re.I)
STOPWORDS = {"the", "and", "for", "with", "from", "that", "this", "into", "over", "under", "about", "after", "before"}


def nonempty_str(value):
    return isinstance(value, str) and bool(value.strip())


def need_keys(obj, keys, label, errors):
    if not isinstance(obj, dict):
        errors.append(f"{label}: must be an object")
        return False
    missing = [k for k in keys if k not in obj]
    if missing:
        errors.append(f"{label}: missing field(s) {', '.join(missing)}")
        return False
    return True


def check_citation(citation, label, errors):
    if not nonempty_str(citation):
        errors.append(f"{label}: citation must be non-empty")
        return
    matches = list(CITE_RE.finditer(citation))
    if not matches:
        errors.append(f"{label}: citation '{citation}' must contain file:line (e.g. StateTransitionService.java:282)")
        return
    for match in matches:
        rel, raw_line = match.group(1).replace("\\", "/"), int(match.group(2))
        path = rel if os.path.isabs(rel) else os.path.join(ROOT, rel)
        if not os.path.isfile(path):
            # allow a basename citation if it uniquely identifies a source file in ROOT
            found = []
            for dirpath, _, filenames in os.walk(ROOT):
                if ".git" in dirpath or "target" in dirpath or "node_modules" in dirpath:
                    continue
                if os.path.basename(rel) in filenames and dirpath.replace("\\", "/").endswith(os.path.dirname(rel).strip("/")):
                    found.append(os.path.join(dirpath, os.path.basename(rel)))
            if len(found) == 1:
                path = found[0]
            else:
                errors.append(f"{label}: cited file '{rel}' does not exist under repo root")
                continue
        try:
            with open(path, encoding="utf-8", errors="replace") as handle:
                lines = handle.readlines()
        except OSError as exc:
            errors.append(f"{label}: cannot read '{rel}': {exc}")
            continue
        if raw_line < 1 or raw_line > len(lines):
            errors.append(f"{label}: {rel}:{raw_line} is outside file ({len(lines)} lines)")


_ARCHIVE_LEDGER = None


def archive_ledger_text():
    """The compact LEDGER starts at L824; earlier closed rows live in the archived ledger (L1045)."""
    global _ARCHIVE_LEDGER
    if _ARCHIVE_LEDGER is None:
        try:
            _ARCHIVE_LEDGER = subprocess.check_output(
                ["git", "-C", ROOT, "show", "97199609:docs/LEDGER.md"],
                stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace", timeout=15)
        except Exception:
            _ARCHIVE_LEDGER = ""
    return _ARCHIVE_LEDGER


def docs_text():
    chunks = []
    for path in DOC_FILES:
        if os.path.isfile(path):
            try:
                chunks.append(open(path, encoding="utf-8", errors="replace").read())
            except OSError:
                pass
    archive = archive_ledger_text()
    if archive:
        chunks.append(archive)
    return "\n".join(chunks)


def history_matches(query, docs):
    words = [w.lower() for w in re.findall(r"[A-Za-z][A-Za-z0-9_-]{3,}", query or "") if w.lower() not in STOPWORDS]
    if not words:
        return 0
    low = docs.lower()
    return sum(1 for w in set(words) if w in low)


def validate_gate(gate, command):
    errors = []
    if not isinstance(gate, dict):
        return ["gate file must contain a JSON object"]
    if not need_keys(gate, ["id", "written_before_data", "command", "causal_hypothesis", "history",
                            "mechanics", "numbers", "style_boundary", "cheap_test", "adversarial_review"],
                     "gate", errors):
        return errors
    if not nonempty_str(gate["id"]):
        errors.append("gate.id: must be non-empty")
    if gate["written_before_data"] is not True:
        errors.append("gate.written_before_data: must be true")
    gate_command = gate["command"] if nonempty_str(gate["command"]) else ""
    diagnostic_only = gate.get("diagnostic_only") is True
    if not gate_command:
        errors.append("gate.command: must be non-empty")
    else:
        actual_tools = set(TOOL_RE.findall(command or ""))
        gate_tools = set(TOOL_RE.findall(gate_command))
        if actual_tools and not (actual_tools & gate_tools):
            errors.append(f"gate.command: tool mismatch (gate {sorted(gate_tools)}, launch {sorted(actual_tools)})")
        if diagnostic_only:
            tools = actual_tools | gate_tools
            forbidden = sorted(t for t in tools if t in {
                "gen_corpus.py", "league_run.py", "bundle_accept.py", "treatment_cell.py",
                "plan_run.py", "world_run.py", "night_loop.py"})
            if forbidden:
                errors.append("diagnostic_only: only for offline train_*/make_bundle on existing own packs, not corpus/cell tools %s" % forbidden)
            if not any(t.startswith("train_") or t == "make_bundle.py" for t in tools):
                errors.append("diagnostic_only: command must be an offline train_*.py or make_bundle.py job")

    # 1. Causal hypothesis
    hyp = gate["causal_hypothesis"]
    if need_keys(hyp, ["mechanism", "prediction", "falsifier", "expected_effect"], "causal_hypothesis", errors):
        for key in ("mechanism", "prediction", "falsifier", "expected_effect"):
            if not nonempty_str(hyp[key]):
                errors.append(f"causal_hypothesis.{key}: must be non-empty")

    # 2. History (closed-lines lookup)
    hist = gate["history"]
    if need_keys(hist, ["query", "hits"], "history", errors):
        if not nonempty_str(hist["query"]):
            errors.append("history.query: must be non-empty")
        if not isinstance(hist["hits"], list):
            errors.append("history.hits: must be a list (copy the matching ledger rows)")
        else:
            if any(not nonempty_str(h) for h in hist["hits"]):
                errors.append("history.hits: each hit must be a non-empty string")
            docs = docs_text()
            count = history_matches(hist["query"], docs)
            if len(hist["hits"]) == 0:
                extra = f" (query words occur in docs {count} times)" if count > 0 else ""
                errors.append("history.hits: must not be empty - copy the matching ledger rows" + extra
                              + " (AGENTS: empty history hit is a hard refusal)")
        hyp = gate.get("causal_hypothesis") if isinstance(gate.get("causal_hypothesis"), dict) else {}
        scan = " ".join([command or "", str(hyp.get("mechanism", "")), str(hyp.get("prediction", "")),
                         str(gate.get("numbers", ""))])
        closed = [why for pattern, why in CLOSED_PATTERNS if re.search(pattern, scan, re.I)]
        reopen = hist.get("reopen_mechanism", "")
        if closed:
            if not nonempty_str(reopen):
                errors.append("history.reopen_mechanism: command/gate touches a closed line (%s); reopen only with a named new mechanism, not a new seed/scale" % "; ".join(closed))
            elif BAD_REOPEN.match(reopen) or len(reopen.strip()) < 40:
                errors.append("history.reopen_mechanism: too thin ('%s'); state the new causal mechanism and why old failures do not apply" % reopen.strip()[:80])
            if not isinstance(hist["hits"], list) or len(hist["hits"]) == 0:
                errors.append("history.hits: a closed-line reopen must cite the failing ledger rows")

    # 3. Mechanics with real file:line citations
    mech = gate["mechanics"]
    if not isinstance(mech, list) or not mech:
        errors.append("mechanics: must be a non-empty list of {rule, citation, effect_both_seats}")
    else:
        for idx, item in enumerate(mech):
            label = f"mechanics[{idx}]"
            if need_keys(item, ["rule", "citation", "effect_both_seats"], label, errors):
                for key in ("rule", "effect_both_seats"):
                    if not nonempty_str(item[key]):
                        errors.append(f"{label}.{key}: must be non-empty")
                check_citation(item["citation"], f"{label}.citation", errors)

    # 4. Numbers: provenance or explicit "none"
    nums = gate["numbers"]
    if not isinstance(nums, list):
        errors.append("numbers: must be a list (each {name, value, source})")
    else:
        for idx, item in enumerate(nums):
            label = f"numbers[{idx}]"
            if need_keys(item, ["name", "value", "source"], label, errors):
                if not nonempty_str(item["name"]):
                    errors.append(f"{label}.name: must be non-empty")
                if item["value"] is None:
                    errors.append(f"{label}.value: must be present")
                if not nonempty_str(item["source"]):
                    errors.append(f"{label}.source: must name the pack row/state table/predeclared pilot grid")
                elif BAD_NUMBER_SOURCE.search(item["source"]):
                    errors.append(f"{label}.source: forbidden source '{item['source']}' (no invented constants)")
        if not nums and not nonempty_str(gate.get("numbers_note")):
            if PROFILE_CMD.search(command or ""):
                errors.append("numbers: parametric command requires a non-empty provenance list")
            else:
                errors.append("numbers: supply [] plus numbers_note explaining why the job tunes no numeric constant")

    # 5. Style boundary: self-play only; champion is ruler, never behavior target
    style = gate["style_boundary"]
    if need_keys(style, ["self_play_only", "champion_behavior_target", "champion_role",
                         "independent_of_champion_statistics", "statement"], "style_boundary", errors):
        if style["self_play_only"] is not True:
            errors.append("style_boundary.self_play_only: must be true (training data is own self-play only; no external opponent copying)")
        if style["champion_behavior_target"] is not False:
            errors.append("style_boundary.champion_behavior_target: must be false (champion is ruler only)")
        role = style["champion_role"] if isinstance(style["champion_role"], str) else ""
        if role.strip().lower().replace("_", " ") not in {"ruler only", "ruler", "not used"}:
            errors.append("style_boundary.champion_role: must be 'ruler only', 'ruler' or 'not used'")
        if style["independent_of_champion_statistics"] is not True:
            errors.append("style_boundary.independent_of_champion_statistics: must be true")
        if not nonempty_str(style["statement"]):
            errors.append("style_boundary.statement: must be non-empty")

    # 6. Cheap test first (for corpus/play scaling); offline diagnostic train_*/make_bundle on existing own
    # packs may set diagnostic_only:true and only document available diagnostics (no deadlock).
    test = gate["cheap_test"]
    if diagnostic_only:
        if not isinstance(test, dict):
            errors.append("cheap_test: diagnostic_only gate must include a cheap_test object documenting available diagnostics")
        else:
            for key in ("description", "result"):
                if not nonempty_str(test.get(key, "")):
                    errors.append(f"cheap_test.{key}: must be non-empty even for diagnostic_only")
    elif need_keys(test, ["kind", "description", "cost_games", "cost_minutes", "result", "liveness_passed",
                        "intermediate_metric", "observed", "threshold", "passed"], "cheap_test", errors):
        for key in ("kind", "description", "result", "intermediate_metric", "observed", "threshold"):
            if not nonempty_str(test[key]):
                errors.append(f"cheap_test.{key}: must be non-empty")
        if test["liveness_passed"] is not True:
            errors.append("cheap_test.liveness_passed: must be true (treatment must be proven live)")
        if test["passed"] is not True:
            errors.append("cheap_test.passed: must be true before scaling; if false, do not launch the heavy job")
        try:
            games = int(test["cost_games"])
            if games < 0 or games > 200:
                errors.append("cheap_test.cost_games: must be <=200 (a pilot, not a 4k world)")
        except (TypeError, ValueError):
            errors.append("cheap_test.cost_games: must be an integer <=200")
        try:
            minutes = float(test["cost_minutes"])
            if minutes < 0 or minutes > 15:
                errors.append("cheap_test.cost_minutes: must be <=15")
        except (TypeError, ValueError):
            errors.append("cheap_test.cost_minutes: must be a number <=15")

    # 7. Adversarial review (fresh-context critic or written self-red-team)
    review = gate["adversarial_review"]
    if need_keys(review, ["reviewer_type", "reviewer_verdict", "alternatives", "strongest_objection",
                          "response", "reviewed_at"], "adversarial_review", errors):
        if review["reviewer_type"] not in ("fresh_critic_subagent", "self_red_team"):
            errors.append("adversarial_review.reviewer_type: 'fresh_critic_subagent' or 'self_red_team'")
        if review["reviewer_verdict"] != "PASS":
            errors.append("adversarial_review.reviewer_verdict: must be PASS; REJECT blocks the launch")
        alts = review["alternatives"]
        if not isinstance(alts, list) or len(alts) < 2 or any(not nonempty_str(a) for a in alts):
            errors.append("adversarial_review.alternatives: at least two non-empty alternatives")
        for key in ("strongest_objection", "response", "reviewed_at"):
            if not nonempty_str(review[key]):
                errors.append(f"adversarial_review.{key}: must be non-empty")
        if review["reviewer_type"] == "fresh_critic_subagent":
            sid = review.get("reviewer_session_id", "")
            if not nonempty_str(sid) or not sid.startswith("ses_"):
                errors.append("adversarial_review.reviewer_session_id: required fresh critic session id (ses_...)")
            planner = gate.get("planner_session", "")
            if nonempty_str(planner) and sid == planner:
                errors.append("adversarial_review.reviewer_session_id: must not be the planner's own session")
    return errors


def load_gate(path):
    if not path:
        return None, "ARES_PLAN_GATE is not set"
    if not os.path.isfile(path):
        return None, f"gate file not found: {path}"
    try:
        with open(path, encoding="utf-8-sig") as handle:
            return json.load(handle), None
    except (OSError, ValueError) as exc:
        return None, f"cannot read gate JSON {path}: {exc}"


def require_launch_gate(command):
    path = os.environ.get("ARES_PLAN_GATE", "").strip()
    gate, error = load_gate(path)
    if error:
        print(f"[PLAN-GATE] REFUSE heavy command: {error}.\n"
              f"  Create C:/ares/tmp/gates/<id>.json (py -3 ml/plan_gate.py --template), fill all seven fields, "
              f"run an independent critic or self-red-team, then launch with ARES_PLAN_GATE=<gate file>.",
              file=sys.stderr)
        raise SystemExit(2)
    errors = validate_gate(gate, command)
    if errors:
        print("[PLAN-GATE] REFUSE heavy command; gate is invalid:", file=sys.stderr)
        for err in errors:
            print("  - " + err, file=sys.stderr)
        raise SystemExit(2)
    print(f"[PLAN-GATE] PASS {path}: {command[:160]}", flush=True)


def template():
    return {
        "id": "",
        "written_before_data": True,
        "planner_session": "",
        "command": "py -3 ml/... <full command with key args>",
        "causal_hypothesis": {
            "mechanism": "what changes, why (file:line of the rule), not a correlation",
            "prediction": "intermediate metric, direction and threshold in the <=200-game pilot",
            "falsifier": "observed result that would kill the hypothesis",
            "expected_effect": "expected effect vs baseline in points/win-rate, justified"
        },
        "history": {
            "query": "keywords searched in docs/LEDGER.md and docs/WHAT_IS_TRUE.md",
            "hits": ["L000: result of every matching prior attempt"],
            "reopen_mechanism": "required only if a closed line matches; name the NEW mechanism, not a new seed"
        },
        "mechanics": [
            {"rule": "exact game rule and what the lever changes at generation vs play time",
             "citation": "src/main/java/com/terraforming/ares/.../File.java:123",
             "effect_both_seats": "what happens to our seat and to the opponent"}
        ],
        "numbers": [
            {"name": "constant/flag", "value": 0, "source": "pack row / state table / predeclared pilot grid"}
        ],
        "numbers_note": "use only if numbers is empty",
        "style_boundary": {
            "self_play_only": True,
            "champion_behavior_target": False,
            "champion_role": "ruler only",
            "independent_of_champion_statistics": True,
            "statement": "where the hypothesis comes from if a champion trace motivated it (diagnosis only)"
        },
        "cheap_test": {
            "kind": "pilot|diagnostic|paired_rollout|analysis",
            "description": "what ran first; <=200 games / <=15 min",
            "cost_games": 0,
            "cost_minutes": 5,
            "result": "path to log/result or summary",
            "liveness_passed": True,
            "intermediate_metric": "the measured intermediate on the causal path",
            "observed": "observed value/direction",
            "threshold": "predeclared pass bar",
            "passed": True
        },
        "adversarial_review": {
            "reviewer_type": "fresh_critic_subagent|self_red_team",
            "reviewer_session_id": "ses_... if fresh critic",
            "reviewer_verdict": "PASS",
            "alternatives": ["alternative 1 and why it loses", "alternative 2 and why it loses"],
            "strongest_objection": "the strongest skeptic objection (arbitrary/closed/copying/confounded)",
            "response": "raw data/code answer; if it stands, verdict must be REJECT",
            "reviewed_at": "2026-12-19T00:00:00+01:00"
        }
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gate", default="", help="gate JSON path")
    parser.add_argument("--command", default="", help="exact heavy command about to be launched")
    parser.add_argument("--template", action="store_true", help="print a skeleton gate JSON")
    args = parser.parse_args()
    if args.template:
        print(json.dumps(template(), indent=2, ensure_ascii=False))
        return 0
    gate, error = load_gate(args.gate)
    if error:
        print("[PLAN-GATE] REFUSE: " + error, file=sys.stderr)
        return 2
    errors = validate_gate(gate, args.command)
    if errors:
        print("[PLAN-GATE] REFUSE:", file=sys.stderr)
        for err in errors:
            print("  - " + err, file=sys.stderr)
        return 2
    print(f"[PLAN-GATE] PASS {args.gate}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
