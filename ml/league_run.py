"""Run league cells (docs/archive/LEAGUE.md) and fit Bradley-Terry.

Two axes, one runner:
  * `--axis value`  - same policy (the champion bundle), two VALUE models (the card line's axis). The seat is AGENT with
    `-Dares.agent.valueModel` against AGENT_V2 with `-Dares.agent.valueModel2`.
  * `--axis bundle` - two full model sets: AGENT plays `-Dares.agent.models` (policy/phase/mulligan of member A) and
    AGENT_V2 plays `-Dares.agent.models2` (member B's), each with its own critic. The phase and mulligan critics are
    GLOBAL properties, so both seats share one phase/mulligan model - the bundles in the roster have to agree on those, or
    the comparison is not a fair mirror (state it; do not silently mix).

Why Python and not the .ps1: the runner needs ~20 -D properties per game and PowerShell mangled the array.

    py -3 ml/league_run.py --axis value --out C:/ares/tmp/league_v0 --games 400
    py -3 ml/league_run.py --axis bundle --out C:/ares/tmp/league_bundles --games 800 --pairs "champion:line"
"""
import argparse
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHAMPION = "D:/ares/bundles/2026-11-27_five_it1/models"

VALUE_MEMBERS = {
    # The deployed champion is an ENSEMBLE of the three critics (RUN.json: valueModel=value_1,value_2,value_3).
    # `champion` is that ensemble; `v1`/`v2`/`v3` are its members alone, which is how the ensemble's own value is measured.
    "champion": CHAMPION + "/value_1," + CHAMPION + "/value_2," + CHAMPION + "/value_3",
    "v1": CHAMPION + "/value_1",
    "v2": CHAMPION + "/value_2",
    "v3": CHAMPION + "/value_3",
    "line": "D:/ares/bundles/2026-11-29_line/models/value_1",
    "gate_off": "C:/ares/runs/value/gate_off_s1",
    "gate_on": "C:/ares/runs/value/gate_on_s1",
    "hand_u1": "C:/ares/runs/value/hand_u1",
    "hand_m1": "C:/ares/runs/value/hand_m1",
}
BUNDLE_MEMBERS = {
    # "champion" keeps its 27/11 meaning: cells written before 02/12 are named after it, and renaming the slot would
    # silently change what a saved file means. New work names the champion explicitly.
    "champion": CHAMPION,
    "champ1202": "D:/ares/bundles/2026-12-02_diverse/models",
    "it1": "D:/ares/bundles/2026-12-02_it1/models",
    "line": "D:/ares/bundles/2026-11-29_line/models",
}

# The brick gate (METHOD 4): a cell does not start until the candidate's bricks are its own and at the champion's level,
# scored on ONE pack because the trio's members come from different corpora (ml/brick_gate.py). `--gate-off` is the only
# way past it and it says so in the log.
GATE_PACK = os.environ.get("ARES_GATE_PACK", "C:/ares/pack/fresh20k")
GATE = {"off": False, "extra_mask": False}
# THE COMMON PACK MUST BE ON THE CANDIDATE'S LAYOUT (11/12, L670/L674): `GATE_PACK` is 1256, so every 1260 cell either ran
# gate-off or was refused for a broadcast error. The gate now resolves the pack from the CANDIDATE's own observation width, and a
# layout port can be declared so the phase/mulligan of the champion (content-identical) are not treated as foreign bricks.
GATE_PACK_BY_WIDTH = {1256: "C:/ares/pack/fresh20k", 1260: "C:/ares/pack/curr7net",
                      # 1282 (12/12): the FOREIGN ruler - 1 000 games of the served player against NETWORK. `champ1282sp`
                      # is the player's own play and is inside value_1's fine-tune, so it can license, never judge.
                      1282: "C:/ares/pack/served_net1282"}


def gate_pack_for(models_root):
    """The common pack for this bundle's width, or the historical default when the width is unreadable."""
    model = os.path.join(models_root, "value_1", "model.json")
    try:
        with open(model, encoding="utf-8") as handle:
            width = int(json.load(handle).get("obsSize") or 0)
    except (OSError, ValueError):
        width = 0
    return GATE_PACK_BY_WIDTH.get(width, GATE_PACK)
VALUE_PAIRS = [("champion", "gate_off"), ("champion", "gate_on"), ("champion", "hand_u1"),
               ("gate_off", "gate_on"), ("hand_u1", "hand_m1"), ("gate_off", "hand_u1")]

PROPERTIES = [
    "-Dares.agent.search=oneply", "-Dares.agent.search.symmetric=true", "-Dares.agent.search.pairs=true",
    "-Dares.agent.search.phasePlayout=true", "-Dares.agent.search.playout=MULLIGAN",
    "-Dares.agent.search.junkGate=MULLIGAN", "-Dares.agent.search.junkMargin=50",
    "-Dares.agent.search.determinize=true", "-Dares.agent.search.determinizeSamples=1",
    "-Dares.agent.search.types=BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,PERFORM_BLUE_ACTION,"
    "DISCARD_CARDS,SELL_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,MULLIGAN",
]


def classpath():
    with open(os.path.join(ROOT, "target", "cp.txt"), encoding="utf-8") as f:
        extra = f.read().strip()
    return "target/classes" + os.pathsep + extra


def bundle_value(root):
    """The bundle's value ensemble - from its RECIPE, and with EVERY member (11/12).

    This used to return `value_1..3` unconditionally. Every 4- or 5-member bundle was therefore silently truncated to its first
    three members in every league cell, and the deployment cells T12/T13/T14 (the base's trio plus fresh members) compared the
    base's trio with itself and read exactly 50.00 % while their anchors - which read the RUN.json - read 62.65 %. A helper that
    decides for the caller how many members a critic has is the same class as a flag that cannot fire.

    Order: the recipe's `ares.agent.valueModel` when it exists (filtered to directories that really are under this root), else
    every `value_*` directory present. Never fewer than two if two exist: one member is not the deployed player (ensemble_check.py).
    """
    recipe = os.path.join(os.path.dirname(os.path.abspath(root)), "RUN.json")
    declared = []
    if os.path.exists(recipe):
        with open(recipe, encoding="utf-8-sig") as handle:
            flags = json.load(handle).get("flags") or {}
        for part in str(flags.get("ares.agent.valueModel", "")).split(","):
            part = part.strip()
            if part and os.path.isdir(part) and os.path.normcase(os.path.abspath(part)).startswith(
                    os.path.normcase(os.path.abspath(root))):
                declared.append(part)
    if declared:
        # A recipe that declares ONE member means ONE member: the old fallback to "every value_* directory" made the recipe
        # decide only above one (the critic's catch on L659's own fix). A one-member ensemble is a deliberate shape.
        return ",".join(declared)
    present = sorted(os.path.join(root, name) for name in os.listdir(root)
                     if name.startswith("value_") and os.path.isdir(os.path.join(root, name)))
    if len(present) > 1:
        return ",".join(present)
    return present[0] if present else os.path.join(root, "value_1")


def member_models(axis, name):
    """(models dir for the seat, value dir for its critic)."""
    if axis == "value":
        if name not in VALUE_MEMBERS:
            raise SystemExit(f"unknown value member '{name}'")
        return os.path.join(CHAMPION, "policy"), VALUE_MEMBERS[name]
    if name not in BUNDLE_MEMBERS:
        raise SystemExit(f"unknown bundle member '{name}'")
    root = BUNDLE_MEMBERS[name]
    # the model root is the POLICY folder (its children are the per-decision-type models), not the bundle root
    policy = os.path.join(root, "policy")
    if not os.path.isdir(policy):
        # A missing BUNDLE_MEMBERS path used to reach the JVM, which died inside NeuralPolicy and left no cell behind, so
        # the failure read as "the cell produced nothing" (01/12: a bundle with models/ one level deeper).
        raise SystemExit(f"bundle member '{name}': {policy} is not a directory - register the MODELS root "
                         f"(e.g. .../<bundle>/models), not the bundle root")
    return policy, bundle_value(root)


def gate_member(axis, name, strict=True, champion_models="", port_of=""):
    """Refuse a cell on a bundle whose bricks fail the gate. Returns a short line for the log.

    `strict` applies the CURRENT recipe rules (distinct corpora) and belongs to the CANDIDATE - the `a` side of a cell.
    A past champion used as the opponent was built before the rule existed and is gated leniently, or no cell against a
    past self could ever run.

    `port_of` DECLARES that this bundle is the named bundle's player ported to another layout: its phase and mulligan are that
    bundle's bricks (compared by CONTENT) and only the value member is this candidate's. Without the declaration the gate
    refuses the champion's own remapped bricks, which is why every 1260 cell of 11/12 ran GATE-OFF (the critic's catch, L674).
    """
    import brick_gate
    if axis == "bundle":
        root = BUNDLE_MEMBERS[name]
        found = brick_gate.parts(root)
        pack = gate_pack_for(os.path.join(root, "models") if os.path.isdir(os.path.join(root, "models")) else root)
        # The recipe's size is the bundle's own size: a 4-member candidate must be gated as four, not refused for being
        # four (the saturation question needs exactly that experiment, L452).
        members = len([part for part in found["value"].split(",") if part])
        # LINEAGE MODE (Review 34, D): a bundle that DECLARES its cycle (`RUN.json` -> lineage.cycle) is a young lineage's
        # link, not a deployment: the champion's lap depth is the wrong absolute bar, so the gate demands the DECLARED depth
        # exactly instead. Without the declaration nothing changes.
        lineage = 0
        # `--members` names the MODELS dir (`<bundle>/models`), `make_bundle`'s RUN.json sits one level up - check both.
        for candidate_root in (root, os.path.dirname(root)):
            recipe = os.path.join(candidate_root, "RUN.json")
            if os.path.exists(recipe):
                try:
                    lineage = int((json.load(open(recipe, encoding="utf-8-sig")).get("lineage") or {}).get("cycle") or 0)
                except (ValueError, OSError):
                    lineage = 0
                break
        if lineage:
            print("[GATE] %s declares lineage cycle %d - gated in lineage mode" % (name, lineage), flush=True)
        rows, failures, depth = brick_gate.gate_pieces(
            found["policy"], found["value"], found["phase"], found["mulligan"], pack,
            champion=champion_models or brick_gate.comparable.CHAMPION,
            members=members, require_distinct_corpora=strict, allow_extra_mask=GATE.get("extra_mask", False),
            port_values=brick_gate.parts(port_of)["value"] if port_of else "",
            lineage_cycle=lineage,
            # The waiver travels with the artefact (`RUN.json.lineage.volumeWaiver`): a number declared for one command and
            # forgotten in the league makes the same bundle comparable in one tool and refused in another (13/12).
            volume_waiver=brick_gate.lineage_volume_waiver(root),
            # A lineage's cycle 1 has ONE corpus by construction: its three members are three nets on it (B1). The exemption
            # is refused beyond cycle 1 (the guard inside comparable.check), so this cannot launder a later cycle.
            distinct_members_one_corpus=(lineage == 1))
        if not strict:
            # THE OPPONENT IS NOT A CANDIDATE (13/12): `strict=False` claimed "its LEVEL is not compared", but the shape rows
            # (mask, heads, laps) still fired and refused every past self - the held-out league was empty, which is the
            # failure this line exists to prevent. An opponent's gate keeps one question: are its bricks its OWN (provable
            # corpora), so a mixer cannot smuggle one corpus in as three members. Everything else is the candidate's.
            failures = [failure for failure in failures
                        if failure.startswith("value(corpora") or failure.startswith("value: cannot prove")]
        if port_of:
            port = brick_gate.parts(port_of)
            kept = []
            for failure in failures:
                if failure.startswith("phase:") and brick_gate.fingerprint(found["phase"]) == brick_gate.fingerprint(port["phase"]):
                    print("[GATE] DECLARED port: the phase critic is " + port_of + "'s (same content)", flush=True)
                    continue
                if failure.startswith("mulligan:") and brick_gate.fingerprint(found["mulligan"]) == brick_gate.fingerprint(port["mulligan"]):
                    print("[GATE] DECLARED port: the mulligan critic is " + port_of + "'s (same content)", flush=True)
                    continue
                kept.append(failure)
            failures = kept
    else:
        if name not in VALUE_MEMBERS:
            raise SystemExit(f"unknown value member '{name}'")
        rows, failures, depth = brick_gate.gate_pieces(os.path.join(CHAMPION, "policy"), VALUE_MEMBERS[name],
                                                       os.path.join(CHAMPION, "phase"),
                                                       os.path.join(CHAMPION, "mulligan"), GATE_PACK,
                                                       champion=champion_models or brick_gate.comparable.CHAMPION,
                                                       expect_trio=False,
                                                       allow_extra_mask=GATE.get("extra_mask", False))
    if failures:
        raise SystemExit("[GATE] " + name + " is NOT comparable, the cell is refused:\n  - " + "\n  - ".join(failures))
    return f"[GATE] {name}: comparable on {os.path.basename(pack) if axis == 'bundle' else os.path.basename(GATE_PACK)} "           f"({len(rows)} checks, chain {depth})"


def shared_critics(axis, a, b):
    """The critics of EACH seat: `(phase_a, phase_b, mulligan_a, mulligan_b)`.

    Phase and mulligan are per-seat properties in the engine (`ares.agent.valueModel.phase`/`.phase2` and
    `.mulligan`/`.mulligan2`: "the phase critic of THIS seat - a plan is a phase policy"), so each seat is wired with its
    OWN. Until 04/12 this function required the two bundles' critics to be identical and refused the pair otherwise, which
    made a bundle that changed its phase critic unmeasurable.
    """
    if axis != "bundle":
        champion_phase, champion_mulligan = os.path.join(CHAMPION, "phase"), os.path.join(CHAMPION, "mulligan")
        return champion_phase, champion_phase, champion_mulligan, champion_mulligan
    import brick_gate
    found = [brick_gate.parts(BUNDLE_MEMBERS[name]) for name in (a, b)]
    for key in ("phase", "mulligan"):
        # A fingerprint, not a path: `2026-12-02_diverse` re-uses the 27/11 phase critic verbatim, so its RUN.json names an
        # older directory and a path comparison would call a fair pair unfair. An EMPTY fingerprint is not evidence of a
        # working critic, and a seat silently playing without one is the class of no-op this project pays for.
        for index, name in enumerate((a, b)):
            if not brick_gate.fingerprint(found[index][key]):
                raise SystemExit(f"[LEAGUE] cannot fingerprint {name}'s {key} critic ({found[index][key]}); refusing the "
                                 f"cell rather than playing it with an unknown side")
    return found[0]["phase"], found[1]["phase"], found[0]["mulligan"], found[1]["mulligan"]


def run_cell(axis, a, b, out, games, concurrency, swap=False, force=False, extra=None, design=None, seed=0):
    """`extra` is a list of KEY=VALUE properties added to THIS cell - a search treatment applied to a pair.

    `design` (ml/cell_design.py) DECLARES what the cell means and is checked before the JVM starts: a question about a
    behaviour ("does it beat a caller?") must carry the clamp that produces that behaviour on the opponent seat, the judged
    bundle must sit in the candidate seat, and the verdict rule must be written down. Without it the cell prints a warning -
    L547 is the case that motivated the gate: a caller question launched as a mirror of two bundles, which the gate now refuses.
    """
    if games > 200:
        from plan_gate import require_launch_gate
        require_launch_gate("league_run.run_cell axis=%s a=%s b=%s games=%d seed=%s" % (axis, a, b, games, seed))
    if design is not None and design.get("kind") == "vs_opponent" and swap:
        raise SystemExit("a vs_opponent cell cannot be swapped: the reverse leg puts the candidate in the opponent seat, which "
                         "the declaration forbids - use swap=False (review 11)")
    if design is not None:
        import cell_design  # noqa: E402 - local: only declared cells need it
        failures = cell_design.validate(design, a, b, extra, bundles=BUNDLE_MEMBERS)
        if failures:
            for failure in failures:
                print("[DESIGN] REFUSED: " + failure, flush=True)
            raise SystemExit("the cell does not match its declaration (ml/cell_design.py)")
        cell_design.write(design, out, a, b)
        # THE TREATMENT IS THE ONLY DIFFERENCE (11/12, L674): checked on CONTENT before the JVM starts. A port declares that its
        # corpus is the opponent's own world by construction (the champion's own function, warm-started).
        declared = design.get("declared_brick")
        if declared and axis == "bundle":
            import treatment_check  # noqa: E402 - local: only declared cells need it
            reason = design.get("port_of") and "declared port: the candidate is the opponent's own function ported" or ""
            rows, failures = treatment_check.check(BUNDLE_MEMBERS[a], BUNDLE_MEMBERS[b], declared_brick=declared,
                                                   allow_opponent_world=reason)
            for row in rows:
                print("[TREATMENT] " + row, flush=True)
            if failures:
                for failure in failures:
                    print("[TREATMENT] REFUSED: " + failure, flush=True)
                raise SystemExit("the treatment is not the only difference (ml/treatment_check.py)")
    else:
        print("[DESIGN] WARNING: this cell has no declaration - who is judged and against what is only in the call site",
              flush=True)
    path = os.path.join(out, f"{a}-vs-{b}.json")
    if os.path.exists(path) and not force:
        print(f"[LEAGUE] skip (done) {a} vs {b}")
        return path
    if os.path.exists(path):
        # force: after retraining a member, the old cell is not evidence about the new one (critic 01/12, item 3).
        os.remove(path)
    models_a, value_a = member_models(axis, a)
    models_b, value_b = member_models(axis, b)
    if GATE["off"]:
        print("[GATE] OFF by request - this cell is not evidence until the bricks are gated", flush=True)
    else:
        # The candidate is measured against the OPPONENT's critic on the common pack ("at the level of the player it must
        # beat"), not against a pinned ruler from another week; the opponent itself is only sanity-checked.
        # The gate's `champion` argument is a MODELS ROOT (it needs `<root>/value_1` for the same-rows score), not the
        # seat's policy directory - passing the policy path made the check fail on a missing value_1/model.json.
        reference = BUNDLE_MEMBERS[b] if axis == "bundle" else CHAMPION
        # THE DECLARED PORT REACHES THE GATE (11/12, L674): the guard lived in the brick_gate CLI while the runner called
        # gate_pieces directly, so every 1260 cell ran GATE-OFF and the guard was a document relative to the cells it was written
        # for. The declaration now travels with the cell.
        port = (design or {}).get("port_of", "")
        if (design or {}).get("treatment", False):
            print("[GATE] DECLARED treatment cell: both sides are the served champion's own bricks (the copy is "
                  "byte-identical by ml/treatment_cell.py; the champion itself is the ruler); the candidate-brick gate "
                  "is not applicable", flush=True)
        else:
            print(gate_member(axis, a, True, reference, port_of=port), flush=True)
        # The opponent is sanity-checked as a bundle: its bricks must be its own (distinct corpora, mask), but its LEVEL is
        # not compared with the judged bundle - a held-out past self is expected to be below it, and the champion measured
        # in the same cell is the ruler (L628/L634). Before this, every past self was refused once our phase critic passed
        # the pinned 0.9108 bar, and the held-out league became empty.
        if not (design or {}).get("treatment", False):
            print(gate_member(axis, b, False, BUNDLE_MEMBERS[b] if axis == "bundle" else ""), flush=True)
    phase_a, phase_b, mulligan_a, mulligan_b = shared_critics(axis, a, b)
    # THE DEPLOYMENT CONFIG COMES FROM THE CANDIDATE'S RUN.json, not from PROPERTIES (11/12, the critic's finding): the comment
    # below claimed the flags come from the bundles, but the command was built from the module constant, so every league cell ran
    # `junkMargin=50` while both bundles declared 117 - the difference between the two seats stays fair, the absolute number is
    # not a deployment number and cannot be put beside the champion's 66.58. The model paths stay per seat and are appended after.
    deployment = {}
    peer = {}
    per_seat_types = False
    types_a = types_b = ""
    if axis == "bundle":
        # BUNDLE_MEMBERS holds the MODELS root (`<bundle>/models`); the recipe sits one level up, at the bundle root
        recipe = os.path.join(os.path.dirname(os.path.abspath(BUNDLE_MEMBERS[a])), "RUN.json")
        if os.path.exists(recipe):
            with open(recipe, encoding="utf-8-sig") as handle:
                deployment = json.load(handle).get("flags") or {}
        # The effective -D block is applied to BOTH seats, so a pair whose bundles disagree about the search config would measure
        # the CONFIG as well as the bricks, silently (critic, 11/12). The model paths ARE per seat and are excluded.
        MODEL_KEYS = ("ares.agent.models", "ares.agent.models2", "ares.agent.valueModel", "ares.agent.valueModel2",
                      "ares.agent.valueModel.phase", "ares.agent.valueModel.phase2",
                      "ares.agent.valueModel.mulligan", "ares.agent.valueModel.mulligan2")
        other = os.path.join(os.path.dirname(os.path.abspath(BUNDLE_MEMBERS[b])), "RUN.json")
        if os.path.exists(other):
            with open(other, encoding="utf-8-sig") as handle:
                peer = json.load(handle).get("flags") or {}
            mine = {k: v for k, v in deployment.items() if k not in MODEL_KEYS}
            theirs = {k: v for k, v in peer.items() if k not in MODEL_KEYS}
            differing = sorted(k for k in set(mine) | set(theirs) if mine.get(k) != theirs.get(k))
            declared = design.get("config_change") if isinstance(design, dict) else None
            if isinstance(declared, str):
                allowed_config = {declared}
            elif isinstance(declared, (list, tuple, set)):
                allowed_config = {str(item) for item in declared}
            else:
                allowed_config = set()
            if differing and (set(differing) - allowed_config or not allowed_config):
                raise SystemExit("[LEAGUE] the two bundles disagree about the SEARCH CONFIG " + ", ".join(differing)
                                 + " - declare config_change for these keys in the cell design or align the RUN.json flags")
            if differing:
                if differing != ["ares.agent.search.types"]:
                    raise SystemExit("[LEAGUE] per-seat config_change currently supports only ares.agent.search.types, got "
                                     + ", ".join(differing))
                types_a = deployment.get("ares.agent.search.types", "")
                types_b = peer.get("ares.agent.search.types", "")
                if not types_a or not types_b:
                    raise SystemExit("[LEAGUE] declared search.types config change needs both bundles' types")
                per_seat_types = True
                print("[LEAGUE] declared config_change search.types: AGENT=" + types_a + " | AGENT_V2=" + types_b, flush=True)
    if not deployment:
        print("[LEAGUE] WARNING: no RUN.json flags for the candidate seat - the cell runs the module defaults", flush=True)
    inherited = [f"-D{key}={value}" for key, value in deployment.items()
                 if key not in ("ares.agent.models", "ares.agent.models2", "ares.agent.valueModel",
                                "ares.agent.valueModel2", "ares.agent.valueModel.phase", "ares.agent.valueModel.phase2",
                                "ares.agent.valueModel.mulligan", "ares.agent.valueModel.mulligan2")
                 and not (per_seat_types and key == "ares.agent.search.types")]
    if per_seat_types:
        inherited += [f"-Dares.agent.search.types={types_a}", f"-Dares.agent.search.types2={types_b}"]
    command = ["java", "-Xmx12g"] + PROPERTIES + inherited + [
        f"-Dares.agent.models={models_a}",
        f"-Dares.agent.models2={models_b}",
        f"-Dares.agent.valueModel={value_a}",
        f"-Dares.agent.valueModel2={value_b}",
        # Per SEAT: the engine reads `.phase2`/`.mulligan2` for the strong seat, so each bundle plays with its own plan
        # critic and its own mulligan (04/12; before that the pair had to share them and a phase candidate was unmeasurable).
        f"-Dares.agent.valueModel.phase={phase_a}",
        f"-Dares.agent.valueModel.phase2={phase_b}",
        f"-Dares.agent.valueModel.mulligan={mulligan_a}",
        f"-Dares.agent.valueModel.mulligan2={mulligan_b}",
        "-cp", classpath(), "com.terraforming.ares.selfplay.SelfPlayMain",
        "--mode", "compare", "--a", "AGENT", "--b", "AGENT_V2",
        "--games", str(games), "--concurrency", str(concurrency), "--out", path,
    ]
    if seed:
        # A seeded cell is REPRODUCIBLE game for game (L571), so two arms of a paired comparison see the same decks.
        # COMPARE mode reads a system property (its `compare()` never sees the CLI flag), so both spellings are set here.
        command.insert(command.index("-cp"), f"-Dares.compare.seed={seed}")
        command += ["--seed", str(seed)]
    for setting in (extra or []):
        command.insert(command.index("-cp"), "-D" + setting)
    # A cell's file name is a member NAME, and names drift (`champion` still means the 27/11 bundle while the champion is
    # `2026-12-02_it1`). Write the name -> path map next to the cells so a later reader cannot misread who played (METHOD 20).
    os.makedirs(out, exist_ok=True)
    # PER CELL, not per directory: two cells in one directory (a `swap=False` pair, one per candidate) used to overwrite
    # `members.json`, so a later reader saw only the LAST pair and could not tell who played which cell (07/12: the retrofit
    # audit of `caller2` read `phase2 vs aligned` for both cells). The plain name is still written for old tools.
    # The EFFECTIVE command is recorded, not just the members: the seed and every -D the cell actually ran (the critic: a cell
    # whose config is not written down is not auditable, even when the two seats happened to share it).
    effective = [token for token in command if token.startswith("-D")]
    lineup = {a: {"models": models_a, "value": value_a, "phase": phase_a, "mulligan": mulligan_a},
              b: {"models": models_b, "value": value_b, "phase": phase_b, "mulligan": mulligan_b},
              "seed": seed, "properties": effective}
    with open(os.path.join(out, f"members-{a}-vs-{b}.json"), "w", encoding="utf-8") as handle:
        json.dump(lineup, handle, indent=1)
    with open(os.path.join(out, "members.json"), "w", encoding="utf-8") as handle:
        json.dump(lineup, handle, indent=1)
    print(f"[LEAGUE] {a} vs {b}, {games} games", flush=True)
    started = time.time()
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    for line in result.stdout.splitlines():
        if "RESULT" in line or "CRASH" in line:
            print("  " + line[:260])
    for line in result.stderr.splitlines():
        if "Exception" in line or "Error" in line:
            print("  stderr: " + line[:200])
    # A cell that RAN and produced nothing is worse than a crash: 07/12 a 2 500-game run took 1 189 s, printed no RESULT and
    # wrote no file, and the chain died 40 minutes later reading it - an hour lost with nothing to diagnose (L553). The JVM's
    # output is kept next to the cell, and a missing result fails HERE, with the tail of what the JVM said.
    with open(path + ".log", "w", encoding="utf-8") as handle:
        handle.write(result.stdout)
        handle.write("\n--- stderr ---\n")
        handle.write(result.stderr)
    if not os.path.exists(path):
        tail = " | ".join(result.stdout.strip().splitlines()[-6:])
        fail = " | ".join(line for line in result.stderr.splitlines() if line.strip())[-600:]
        raise SystemExit(f"the cell produced no result file (exit {result.returncode}); stdout tail: {tail}; stderr: {fail}")
    # The silent no-op guard (L441): a trio that the JVM parsed as one path would play with one critic and still produce
    # a number. The search prints "(N net(s)"; a count the bundles do not name fails the cell. (Count, not identity: the
    # flags come from the bundles' own RUN.json, so identity is fixed by construction - what can break is the parse.)
    import cell_log  # noqa: E402 - local: only cells need it
    expected = [len([part for part in value.split(",") if part]) for value in (value_a, value_b)]
    # The leaf and display critics are separate single nets by design and print their own `(N net(s)` line, so they are
    # expected counts too - read them off the command actually being launched, not from the environment.
    for argument in command:
        for key in ("ares.agent.valueModel.leaf", "ares.agent.valueModel.display",
                    "ares.agent.valueModel.leaf2", "ares.agent.valueModel.display2"):
            prefix = f"-D{key}="
            if argument.startswith(prefix):
                count = len([part for part in argument[len(prefix):].split(",") if part.strip()])
                if count:
                    expected.append(count)
    sizes, log_failures = cell_log.check(result.stdout, expected)
    if log_failures:
        raise SystemExit("[LEAGUE] " + a + " vs " + b + ": " + "; ".join(log_failures))
    print(f"  [LEAGUE] net counts {sizes} as expected {sorted(expected)}", flush=True)
    print(f"[LEAGUE] done in {time.time() - started:.0f} s", flush=True)
    if design is not None:
        import cell_design  # noqa: E402
        problems = cell_design.audit(out, a, b)
        for problem in problems:
            print("[DESIGN] AUDIT FAILED: " + problem, flush=True)
        if problems:
            raise SystemExit("the cell does not match its declaration (audit) - the number is not evidence")
    if swap:
        # METHOD 29: the seat effect is cancelled by playing the pair both ways, not estimated from a mirror. The two
        # cells are both written, and league.py fits them together. `extra` must travel with BOTH directions: a treatment
        # applied to one side only is the one-directional cell this swap exists to prevent (05/12: the reverse call used to
        # drop it, so `run_cell(..., swap=True, extra=...)` silently measured a treated side against an untreated one).
        # `design` must travel with the reverse direction too: the recursive call dropped it, so the second cell printed
        # "no declaration" and wrote no per-cell design file - the same class as `extra` being dropped before 05/12 (L565).
        run_cell(axis, b, a, out, games, concurrency, swap=False, force=force, extra=extra, design=design, seed=seed)
        check_swap_pair(a, b, out)
        return path


def check_swap_pair(a, b, out):
    """The sign guard (critic round 6, L754/L757): a swap pair's two files each record the score of the bundle named
    FIRST in their file name; the candidate's score is `aScore` of `a-vs-b.json` and `1 - aScore` of `b-vs-a.json`.
    L754 and L757 were read as if the second direction's aScore belonged to `a`, which put a player 8.2 points behind
    its own best in the current-best seat for four links. Print both directions explicitly and refuse a pair whose two
    readings of the candidate disagree by more than 5 points (they should sum to ~1).
    """
    forward = os.path.join(out, f"{a}-vs-{b}.json")
    reverse = os.path.join(out, f"{b}-vs-{a}.json")
    if not (os.path.exists(forward) and os.path.exists(reverse)):
        return
    with open(forward, encoding="utf-8") as handle:
        fa = json.load(handle)
    with open(reverse, encoding="utf-8") as handle:
        rb = json.load(handle)
    a_forward = float(fa["aScore"])
    a_reverse = 1.0 - float(rb["aScore"])
    pooled = 0.5 * (a_forward + a_reverse)
    gap = abs(a_forward - a_reverse)
    print(f"[LEAGUE] SWAP {a} vs {b}: {a} scores {a_forward * 100:.2f} % forward, {a_reverse * 100:.2f} % reverse -> "
          f"pooled {pooled * 100:.2f} % ({b} {100 - pooled * 100:.2f} %); direction gap {gap * 100:.1f} pts", flush=True)
    if gap > 0.05:
        raise SystemExit(f"[LEAGUE] SWAP guard: {a} reads {a_forward * 100:.1f} % forward against {a_reverse * 100:.1f} % "
                         f"reverse (gap {gap * 100:.1f} > 5) - the pair is not a clean swap; do not read it before checking "
                         "the cells' players and flags")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--axis", choices=("value", "bundle"), default="value")
    parser.add_argument("--out", default="C:/ares/tmp/league_v0")
    parser.add_argument("--games", type=int, default=400)
    parser.add_argument("--concurrency", type=int, default=10)
    parser.add_argument("--pairs", default="")
    parser.add_argument("--swap", action="store_true",
                        help="play every pair BOTH ways (METHOD 29): the seat effect cancels in the fit instead of being "
                             "estimated from a mirror")
    parser.add_argument("--members", default="", help="comma-separated extra bundle members: name=path")
    parser.add_argument("--gate-off", action="store_true",
                        help="skip the brick gate; the cell is then a diagnostic, not evidence")
    parser.add_argument("--extra-mask", action="store_true",
                        help="DECLARED hand-mask ablation: accept dropped_columns > 268 (e.g. true 536/556 identity "
                             "mask); every other gate check still applies; never a substitute for --gate-off")
    parser.add_argument("--seed", type=int, default=0,
                        help="the cell's game seed; it used to be accepted by run_cell and DROPPED by this call site, so "
                             "every league cell ran unseeded while the caller believed it had pinned the deals")
    args = parser.parse_args()
    if args.games > 200:
        from plan_gate import require_launch_gate
        require_launch_gate(" ".join(sys.argv))

    GATE["off"] = bool(args.gate_off)
    GATE["extra_mask"] = bool(args.extra_mask)
    if GATE["extra_mask"]:
        print("[GATE] DECLARED extra mask ablation: dropped > 268 accepted for this candidate", flush=True)
    for item in (args.members or "").split(","):
        if "=" in item:
            name, path = item.split("=", 1)
            BUNDLE_MEMBERS[name.strip()] = path.strip()
    os.makedirs(args.out, exist_ok=True)
    pairs = VALUE_PAIRS if args.axis == "value" else [("champion", "line")]
    if args.pairs:
        pairs = [(p.split(":")[0], p.split(":")[1]) for p in args.pairs.split(",")]
    for a, b in pairs:
        run_cell(args.axis, a, b, args.out, args.games, args.concurrency, args.swap, seed=args.seed)
    subprocess.run([sys.executable, os.path.join(ROOT, "ml", "league.py"), "--dir", args.out], cwd=ROOT)


if __name__ == "__main__":
    main()
