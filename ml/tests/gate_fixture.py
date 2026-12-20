"""A minimal valid ARES_PLAN_GATE for cheap synthetic trainer tests (not a real research gate).

The trainers call `plan_gate.require_launch_gate` even in unit-test fixtures; this helper writes a gate whose command
names the tool under test and whose citations exist in the repository, so the test reaches the trainer code it is
actually testing. Real launches still need a gate with an honest research hypothesis, history and pilot.
"""
import json
import os


def write_gate(directory, tool):
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, "test_gate_%s.json" % tool.replace(".py", ""))
    gate = {
        "id": "unit-test-fixture-%s" % tool,
        "written_before_data": True,
        "planner_session": "unit-test",
        "command": "py -3 ml/%s --unit-fixture" % tool,
        "causal_hypothesis": {
            "mechanism": "Synthetic fixture exercises the trainer export/loss path only; no game treatment.",
            "prediction": "Fixture training converges on the synthetic rule and exports a reloadable model.",
            "falsifier": "Fixture export mismatch or failure to converge on the synthetic rule.",
            "expected_effect": "No production effect; unit-test fixture (<= seconds, no games).",
        },
        "history": {
            "query": "unusedunitfixturetokenxyz",
            "hits": ["unit-test fixture only: synthetic trainer smoke, no research history (not a real launch gate)"],
        },
        "mechanics": [
            {
                "rule": "Synthetic trainer reads only synthetic chunks and writes to a temporary directory.",
                "citation": "ml/train_phase.py:1",
                "effect_both_seats": "No live game seats; unit-test fixture only.",
            }
        ],
        "numbers": [],
        "numbers_note": "Unit-test fixture uses only explicit CLI arguments; no production numeric lever is tuned.",
        "style_boundary": {
            "self_play_only": True,
            "champion_behavior_target": False,
            "champion_role": "not used",
            "independent_of_champion_statistics": True,
            "statement": "Synthetic data only; no champion or external-opponent data.",
        },
        "cheap_test": {
            "kind": "unit_fixture",
            "description": "Synthetic fixture in a temporary directory (seconds, 0 games).",
            "cost_games": 0,
            "cost_minutes": 0.1,
            "result": "The trainer reaches its synthetic fixture path.",
            "liveness_passed": True,
            "intermediate_metric": "trainer fixture starts",
            "observed": "passed",
            "threshold": "exit 0 on synthetic fixture",
            "passed": True,
        },
        "adversarial_review": {
            "reviewer_type": "self_red_team",
            "reviewer_verdict": "PASS",
            "alternatives": [
                "Call the trainer's Python functions directly instead of its CLI wrapper.",
                "Keep a bypass flag for tests (rejected: no bypass flag for heavy trainers).",
            ],
            "strongest_objection": "A test fixture gate does not authorize a real heavy run.",
            "response": "True: the fixture is scoped to synthetic unit tests and carries no production treatment.",
            "reviewed_at": "2026-12-19T18:00:00+01:00",
        },
    }
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(gate, handle, indent=1)
    return path
