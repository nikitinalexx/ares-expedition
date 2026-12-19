"""A cell must DECLARE what it means before it runs - and the runner refuses a launch that does not match the declaration.

Why (owner, 07/12, after the fifth review): a cell is always `A vs B`, i.e. a MIRROR of two bundles, but the QUESTION is often
asymmetric ("does a critic trained against a caller play better AGAINST A CALLER?"). Nothing in the code knew the question, so I
ran the mirror, saw 47.73 %, and published "the caller ability cannot be manufactured" - a statement the cell never tested
(L547, caught by review 9). The flag check I did (the clamp fires: 47.7 % vs 25 %) verified the FLAG, not the DESIGN.

The declaration names:
  question            what is being asked, in words;
  kind                "mirror" (the two bundles play each other) or "vs_opponent" (a candidate against a fixed opponent);
  candidate/opponent  WHO is judged and WHO is the fixed opponent;
  opponent_behaviour  "none" | "caller" | "noncaller": if not "none", the opponent SEAT must carry the clamp that produces it,
                      otherwise the cell cannot answer a question about that behaviour;
  rule                the pre-declared verdict rule.

`validate()` returns the failures; `run_cell(design=...)` refuses to launch on any failure and writes `design.json` next to the
cells, so a later reader (and `audit()`) can check that the members actually played the declared roles.
"""
import json
import os

CALLER_FLAG = "ares.agent.preferPhase2=3"
NONCALLER_FLAGS = ("ares.agent.preferPhase2=1,2", "ares.agent.preferPhase2=1", "ares.agent.preferPhase2=5")
SEAT_B_FLAGS = ("ares.agent.preferPhase2=", "ares.agent.phaseProfile2=", "ares.agent.phaseProfile2ByRound=",
                "ares.agent.preferActiveCards2=", "ares.agent.planCode2=")
# Properties that OnePlySearch still applies to BOTH seats (audit L903): a treatment copy with one of these is not a
# one-seat treatment, even with treatPolicy set. One-seat ports exist for several of them (playoutExtra, junkGateExtra,
# junkMargin2, ...); a global dial has to be measured against a fixed opponent instead.
GLOBAL_TREATMENT_FLAGS = (
    "ares.agent.search.pairs", "ares.agent.search.playout", "ares.agent.search.junkGate",
    "ares.agent.search.junkMargin", "ares.agent.search.stopMargin", "ares.agent.search.stopMargins",
    "ares.agent.search.mustBuild", "ares.agent.search.phasePlayout", "ares.agent.search.horizon",
    "ares.agent.search.horizonTypes", "ares.agent.search.phaseBias", "ares.agent.search.determinize",
    "ares.agent.search.determinizeSamples", "ares.agent.search.types",
)


def _targets_seat_b(flag):
    return any(flag.startswith(prefix) for prefix in SEAT_B_FLAGS)


def bundle_name(models_path):
    """`D:/ares/bundles/2026-12-06_phase2/models/policy` -> `2026-12-06_phase2` (what a declaration names)."""
    parts = str(models_path).replace("\\", "/").split("/")
    if "bundles" in parts:
        return parts[parts.index("bundles") + 1]
    return ""


def validate(design, a, b, extra=None, bundles=None):
    """Failures that forbid the cell. Empty list = the launch matches the declaration.

    `a`/`b` are member KEYS (`challenger`, `opp`), while a declaration names BUNDLES (`2026-12-07_callerworld`), so the check
    resolves a key through `bundles` (league_run.BUNDLE_MEMBERS) and accepts either form.
    """
    extra = list(extra or [])
    bundles = bundles or {}

    def names(key):
        entry = bundles.get(key, "")
        # BUNDLE_MEMBERS maps a key to a PATH STRING; an older call site used a {"models": path} dict. Both are accepted.
        path = entry.get("models", "") if isinstance(entry, dict) else entry
        resolved = bundle_name(path)
        return {key, resolved} - {""}

    failures = []
    kind = design.get("kind")
    # THE SHAPE GUARD (11/12, L656): a candidate with TWO value members was compared with a THREE-member base twenty times, and
    # every conclusion inherited the shape (the "8 points behind", the "ceiling = (base + fresh)/2", the "history" story). A mean
    # of N members is a different estimator for every N, so a pair whose counts differ must SAY SO in its declaration.
    shapes = {}
    for key in (a, b):
        entry = bundles.get(key, "")
        path = entry.get("models", "") if isinstance(entry, dict) else entry
        recipe = os.path.join(os.path.dirname(os.path.abspath(path)), "RUN.json") if path else ""
        if recipe and os.path.exists(recipe):
            with open(recipe, encoding="utf-8-sig") as handle:
                flags = json.load(handle).get("flags") or {}
            value = flags.get("ares.agent.valueModel", "")
            shapes[key] = len([part for part in value.split(",") if part.strip()])
    # THE CAPACITY GUARD (11/12, L665/L666): the same class as the member count. Every 1260 value member in the record was trained
    # at [256,128] (the trainer's old default) while the champion's are [512,256], and a cell comparing them measured the WIDTH as
    # well as the bricks. A width difference must be declared, like a member-count difference.
    capacities = {}
    for key in (a, b):
        entry = bundles.get(key, "")
        path = entry.get("models", "") if isinstance(entry, dict) else entry
        recipe = os.path.join(os.path.dirname(os.path.abspath(path)), "RUN.json") if path else ""
        if not (recipe and os.path.exists(recipe)):
            continue
        with open(recipe, encoding="utf-8-sig") as handle:
            value = (json.load(handle).get("flags") or {}).get("ares.agent.valueModel", "")
        widths = set()
        for member in [part.strip() for part in value.split(",") if part.strip()]:
            model = os.path.join(member, "model.json")
            if os.path.exists(model):
                with open(model, encoding="utf-8") as handle:
                    widths.add(tuple(json.load(handle).get("hidden") or ()))
        if widths:
            capacities[key] = widths
    if len(capacities) == 2 and capacities[a] != capacities[b] and not design.get("capacity_differs"):
        failures.append(
            "the value ensembles have DIFFERENT capacities (%s) - a net of another width is a different estimator, so the cell "
            "measures the width as well as the bricks. Declare `capacity_differs: true` and say why, or compare equal widths "
            "(L665/L666)" % {key: sorted(widths) for key, widths in capacities.items()})

    if len(shapes) == 2:
        counts = sorted(shapes.values())
        if counts[0] != counts[1] and not design.get("member_count_differs"):
            failures.append(
                "the value ensembles have DIFFERENT member counts (%s) - the mean of %d members is a different estimator from "
                "the mean of %d, so the cell measures the SHAPE as well as the bricks. Declare `member_count_differs: true` and "
                "say in the question what the shape difference is, or compare equal shapes (L656)"
                % (shapes, counts[0], counts[1]))
    if kind not in ("mirror", "vs_opponent", "flag"):
        failures.append(f"kind '{kind}' is not 'mirror', 'vs_opponent' or 'flag'")
    if not str(design.get("question", "")).strip():
        failures.append("the declaration has no question - a cell without a question cannot be read afterwards")
    if not str(design.get("rule", "")).strip():
        failures.append("the declaration has no pre-declared verdict rule")
    candidate, opponent = design.get("candidate"), design.get("opponent")
    if not candidate or not opponent:
        failures.append("the declaration must name a candidate and an opponent")
    if candidate == opponent and kind != "flag":
        # A FLAG cell is the one legitimate self-pair: the arm is the flag, not the bundle (e.g. a search dial switched on for both
        # seats, compared with the same bundle without it). Any other self-pair measures nothing.
        failures.append(f"candidate == opponent ('{candidate}'): a bundle against itself is not a measurement")
    if kind == "flag" and not extra:
        failures.append("a flag cell must carry the flag it tests (extra is empty)")
    if kind == "flag" and candidate == opponent:
        # 08/12: `extra` is inserted as a JVM-wide -D property, so a GLOBAL search flag applies to BOTH seats. With the same
        # bundle on both seats that makes the two players identical and the cell reads ~50 % whatever the lever does - the
        # blue-playout re-probe spent 2 h 20 m this way (L586, corrected by L588). A self-pair flag cell must treat ONE seat.
        symmetric = [flag for flag in extra if not _targets_seat_b(flag)]
        if symmetric:
            failures.append(
                f"a self-pair flag cell with '{symmetric[0]}' is SYMMETRIC: the flag is JVM-wide, both seats get it, and the "
                f"cell must read ~50 % whatever the lever does. Apply it to one seat (a seat-B flag) or measure it against a "
                f"fixed opponent (`ml/bundle_vs_network.py --set {symmetric[0]}` against the anchor)")
    if kind == "vs_opponent":
        if candidate not in names(a):
            failures.append(f"seat A is '{a}' but the declaration says the CANDIDATE is '{candidate}' - the judged bundle "
                            f"must sit in the candidate seat")
        if opponent not in names(b):
            failures.append(f"seat B is '{b}' but the declaration says the OPPONENT is '{opponent}'")
    behaviour = design.get("opponent_behaviour", "none")
    if behaviour not in ("none", "caller", "noncaller"):
        failures.append(f"opponent_behaviour '{behaviour}' is not 'none', 'caller' or 'noncaller'")
    if behaviour == "caller":
        if CALLER_FLAG not in extra:
            failures.append("the question is about a CALLER opponent but this cell carries no clamp on the opponent seat "
                            f"({CALLER_FLAG}) - a mirror of two bundles cannot answer it (L547)")
        elif not _targets_seat_b(CALLER_FLAG):
            failures.append("the caller clamp is not a seat-B flag")
    if behaviour == "noncaller":
        if not any(flag in extra for flag in NONCALLER_FLAGS):
            failures.append("the question is about a NON-caller opponent but this cell carries no non-caller clamp on the "
                            "opponent seat")
    if behaviour == "none":
        for flag in extra:
            if _targets_seat_b(flag):
                failures.append(f"the declaration says opponent_behaviour 'none' but the cell clamps the opponent with "
                                f"'{flag}' - declare the behaviour or drop the flag")
    ours = [flag for flag in extra if flag.startswith(("ares.agent.preferPhase=", "ares.agent.phaseProfile=",
                                                      "ares.agent.phaseProfileWhen="))]
    theirs = [flag for flag in extra if _targets_seat_b(flag)]
    if ours and theirs:
        failures.append(f"the cell clamps BOTH seats ({ours[0]} and {theirs[0]}): neither is the control it claims to be")
    if design.get("config_change"):
        declared_config = design.get("config_change")
        declared_keys = ({declared_config} if isinstance(declared_config, str)
                         else set(declared_config) if isinstance(declared_config, (list, tuple, set)) else set())
        if declared_keys - {"ares.agent.search.types"}:
            failures.append("config_change declares unsupported key(s) %s; only ares.agent.search.types is "
                            "implemented per seat" % sorted(declared_keys - {"ares.agent.search.types"}))
    if design.get("treatment"):
        global_flags = [flag for flag in extra
                        if flag.split("=", 1)[0].strip() in GLOBAL_TREATMENT_FLAGS]
        if global_flags:
            failures.append(
                "one-seat treatment copy carries JVM-global flag(s) %s: OnePlySearch applies these to BOTH seats, so the "
                "copy is not a one-seat treatment; use a one-seat port (playoutExtra, junkGateExtra, junkMargin2, ...) "
                "or measure the dial against a fixed opponent" % ", ".join(global_flags))
    return failures


def changed_bricks(candidate_bundle, opponent_bundle, root="D:/ares/bundles"):
    """Which bricks differ between two bundles (the 'only the critic was substituted' claim, checked rather than asserted)."""
    import json as _json
    result = {}
    for label, name in (("candidate", candidate_bundle), ("opponent", opponent_bundle)):
        path = os.path.join(root, name, "RUN.json")
        if not os.path.exists(path):
            return {"error": f"no RUN.json for {name}"}
        built = _json.load(open(path, encoding="utf-8-sig")).get("built_from", {})
        digests = {}
        for key, value in built.items():
            paths = value if isinstance(value, list) else [value]
            digests[key] = "|".join(directory_digest(item) for item in paths)
        result[label] = digests
    # A brick "differs" only when its CONTENT differs. Comparing the recorded PATHS fired on every bundle (each lists its own
    # copy of the previous champion's models), which made the check useless and produced a failing audit next to an ACCEPT
    # (review 11, 08/12).
    return {key: (result["candidate"].get(key), result["opponent"].get(key))
            for key in set(result["candidate"]) | set(result["opponent"])
            if result["candidate"].get(key) != result["opponent"].get(key)}


def directory_digest(path):
    """sha256 over every file under a model directory (order-independent enough: names are included)."""
    import hashlib
    path = str(path).replace("\\", "/")
    if not os.path.isdir(path):
        return "missing"
    digest = hashlib.sha256()
    for root, dirs, files in os.walk(path):
        dirs.sort()
        for name in sorted(files):
            full = os.path.join(root, name)
            digest.update(os.path.relpath(full, path).replace("\\", "/").encode())
            digest.update(open(full, "rb").read())
    return digest.hexdigest()[:16]


def write(design, out, a=None, b=None):
    """Write the declaration; with `a`/`b` also per cell, so a two-cell directory keeps two declarations."""
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, "design.json")
    json.dump(design, open(path, "w", encoding="utf-8"), indent=1)
    if a and b:
        json.dump(design, open(os.path.join(out, f"design-{a}-vs-{b}.json"), "w", encoding="utf-8"), indent=1)
    return path


def audit(out, a=None, b=None):
    """Post-hoc: do the members on disk play the roles the declaration names? Returns a list of failures.

    `a`/`b` select the per-cell `members-<a>-vs-<b>.json` when a directory holds several cells (a `swap=False` pair writes one
    file per candidate); without them the legacy `members.json` is read, which is the LAST pair written.
    """
    path = (os.path.join(out, f"design-{a}-vs-{b}.json") if a and b and os.path.exists(os.path.join(out, f"design-{a}-vs-{b}.json"))
            else os.path.join(out, "design.json"))
    members_path = os.path.join(out, f"members-{a}-vs-{b}.json") if a and b else os.path.join(out, "members.json")
    if not os.path.exists(path):
        return [f"{out}: no design.json - this cell was launched without a declaration"]
    if not os.path.exists(members_path):
        return [f"{out}: no {os.path.basename(members_path)} - who played is unknown"]
    design = json.load(open(path, encoding="utf-8"))
    members = json.load(open(members_path, encoding="utf-8"))
    failures = []
    candidate, opponent = design.get("candidate"), design.get("opponent")
    # `run_cell(a=..., b=...)` keys the lineup by the MEMBER NAMES it was given (`caller`, `opp`), not by `a`/`b`; reading the
    # literal keys returned "" and the audit reported both seats as empty (07/12, the callercell audit). The seat is the ORDER.
    seats = list(members)

    def seat_bundle(seat):
        path = members.get(seat, {}).get("models", "") if seat in members else ""
        return bundle_name(path)

    brick = design.get("brick")
    if brick:
        diff = changed_bricks(candidate, opponent)
        if "error" in diff:
            failures.append(str(diff["error"]))
        elif set(diff) != {brick}:
            failures.append(f"the declaration says only '{brick}' changed, but the bundles differ in {sorted(diff)}")
    played_a = seat_bundle(seats[0]) if seats else ""
    played_b = seat_bundle(seats[1]) if len(seats) > 1 else ""
    # For a MIRROR either order is legitimate (the swap plays the pair both ways), so the pair must match, not the seats; for a
    # `vs_opponent` cell the judged bundle must be in seat A. The old code checked seats only for `vs_opponent`, so a mirror could
    # never fail (review 11).
    if design.get("kind") == "vs_opponent":
        if played_a != candidate:
            failures.append(f"seat A played '{played_a}', the declaration says '{candidate}'")
        if played_b != opponent:
            failures.append(f"seat B played '{played_b}', the declaration says '{opponent}'")
    else:
        if {played_a, played_b} != {candidate, opponent}:
            failures.append(f"the pair played was '{played_a}' vs '{played_b}', the declaration says "
                            f"'{candidate}' vs '{opponent}'")
    return failures
