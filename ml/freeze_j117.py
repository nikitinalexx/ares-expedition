"""Freeze `2026-12-09_j117`: the champion's bricks with `junkMargin=117`, the gate the record's 64.96 was measured with.

L587: the stop-baseline fix moved the mulligan gate by 67 milli (1.3 junk-margins), so the deployed bundle at `junkMargin=50`
now discards fewer cards than the player the record measured. The post-fix anchor reads 63.68 % [62.6, 64.7] over 8 000 against
64.96 [64.22, 65.70] - outside the pre-declared band - so the plan's rule applies: re-freeze with the gate that restores the
behaviour, then measure it.
"""
import json
import os
import shutil

CHAMPION = "D:/ares/bundles/2026-12-08_policyit6"
TARGET = "D:/ares/bundles/2026-12-09_j117"


def main():
    if os.path.isdir(TARGET):
        raise SystemExit(TARGET + " exists: bundles are never overwritten (rule 7)")
    shutil.copytree(os.path.join(CHAMPION, "models"), os.path.join(TARGET, "models"))
    recipe = json.load(open(os.path.join(CHAMPION, "RUN.json"), encoding="utf-8-sig"))
    flags = dict(recipe["flags"])
    flags["ares.agent.search.junkMargin"] = "117"
    recipe = dict(recipe)
    recipe["flags"] = flags
    recipe["built_from"] = dict(recipe.get("built_from", {}))
    recipe["built_from"]["policy"] = os.path.join(TARGET, "models", "policy")
    for name in ("value_1", "value_2", "value_3"):
        recipe["built_from"].setdefault("value", [])
    if isinstance(recipe["built_from"].get("value"), list):
        recipe["built_from"]["value"] = [os.path.join(TARGET, "models", name) for name in ("value_1", "value_2", "value_3")]
    recipe["built_from"]["phase"] = os.path.join(TARGET, "models", "phase")
    recipe["built_from"]["mulligan"] = os.path.join(TARGET, "models", "mulligan")
    with open(os.path.join(TARGET, "RUN.json"), "w", encoding="utf-8") as handle:
        json.dump(recipe, handle, indent=1)
    with open(os.path.join(TARGET, "NOTES.md"), "w", encoding="utf-8") as handle:
        handle.write(
            "# 2026-12-09_j117 - the champion's bricks, the gate the champion was measured with\n\n"
            "Built 08/12 from `2026-12-08_policyit6` with ONE flag changed: `ares.agent.search.junkMargin=117`.\n\n"
            "Why: the stop-baseline fix (L587) put `bestOfStop` in the candidates' units and thereby loosened the junk gate by\n"
            "67 milli (1.3 junk-margins) at the only menu it governs (MULLIGAN): 13.54 removals/game at 50 against 12.85 at\n"
            "117. The post-fix anchor of the same bricks reads **63.68 % [62.6, 64.7] over 8 000 games** against the recorded\n"
            "**64.96 [64.22, 65.70]** - outside the pre-declared band (63.86) - so the record's rule applies: freeze the\n"
            "behaviour its cells describe and measure it.\n\n"
            "Acceptance: `bundle_vs_network` 4 000 games, seed 96, compared with 63.68 (the same build at 50). The pointer moves\n"
            "only if the gate is the cause; if 117 does not recover the level, the `applyOn` DRAFT_CARDS branch (a real\n"
            "behaviour change on the draft menu) is the next suspect.\n")
    print("frozen " + TARGET)


if __name__ == "__main__":
    main()
