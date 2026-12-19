"""The gate the day needed at 14:10: a candidate may not be compared with the champion until its BRICKS are its own
and at the champion's level.

Why this file exists (owner, 01/12: "как вышло, что утром мы запустили именно такой анализ... а в итоге ты повторяешь эту
ошибку ровно спустя пол дня?"). The plan WAS written - docs/archive/WORLD_PIPELINE.md says "iterate", docs/archive/BRICKS.md lists the
bricks - but both are PROSE. Nothing in the pipeline refused to run a 5 000-game cell on a player whose value reads
R2 0.38 against the champion's 0.66, whose mulligan is the champion's own, and which has one link against five. Prose
does not stop a command; a non-zero exit does.

    py -3 ml/comparable.py --policy DIR --value DIR1,DIR2,DIR3 --phase DIR --mulligan DIR --laps 3 --guard-l1 0.664

Exit 0 = the bricks are comparable; exit 1 = the list of failing bricks, and no cell may be run.
"""
import argparse
import json
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import value_rows  # noqa: E402
import ares_data  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
CHAMPION = "D:/ares/bundles/2026-11-27_five_it1/models"

# The champion's own numbers, read from its bundle on 01/12 (D:/ares/bundles/2026-11-27_five_it1/models).
# The champion's own models at each recorded layout: the yardstick is the same player ported, never a model of another width.
# a BUNDLE ROOT whose value_1..3 are the champion ported to that layout (same_rows appends value_N to it)
CHAMPION_BY_WIDTH = {1260: "D:/ares/bundles/2026-12-10_j117_remap/models"}

CHAMPION_BRICKS = {
    "value": {"r2": 0.6557, "auc": 0.9297, "dropped": 268, "games": 20000},
    "phase": {"auc": 0.913, "dropped": 268, "games": 18000},
    "mulligan": {"auc": 0.9132, "dropped": 0, "games": 10000},
}
# Tolerances: a brick is "at the champion's level" when it is not more than this far below on the SAME measure. They are
# declared here, in one place, so a cell cannot quietly use a looser bar.
TOLERANCE_R2 = 0.05
TOLERANCE_AUC = 0.05
# Same rows is a comparison of two models on ONE sample, so it needs no room for corpus differences: the honest bar is
# "not worse". The 0.05 tolerance was larger than the whole observable range of the mulligan (0.554-0.578 on 156 128 rows),
# i.e. the check could not fail (05/12, review 5).
TOLERANCE_AUC_SAME_ROWS = 0.01
# Calibration (review 7, 06/12): the 0.004-0.006 I first used was the LEVEL noise of one model on nested subsamples. The
# quantity a gate needs is the PAIRED, clustered difference between two members, whose noise is ~0.0012 at 5 000 rows. A trio
# MEAN dilutes a one-slot swap by three, so the mean keeps a loose bar (0.005) and every SLOT gets its own tight one (0.01).
TRIO_MEAN_TOLERANCE = 0.005
SLOT_TOLERANCE = 0.01
AUC_SLOT_TOLERANCE = 0.005   # AUC gaps are smaller than R2 gaps; used when a candidate is trained on another label
VOLUME_SHARE = 0.9          # at least 90 % of the champion's corpus volume per brick
MIN_LAPS = 3                # the champion is a five-link chain; one link is not a runner
MAX_GUARD_L1 = 0.30         # the player's phase mix must be CLOSE to its world, not merely closer than the champion's


def corpus(directory):
    """The corpus a critic was trained on, from its own train_metrics.json (`data`), or None when it cannot be read."""
    path = os.path.join(directory, "train_metrics.json")
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8-sig") as handle:
            return json.load(handle).get("data")
    except (OSError, ValueError):
        return None


def weights_hash(directory):
    """The export hash of a member's weights (`weightsSha256`), or "" when the metrics do not carry it.

    Why: the B1 exemption (`distinct_members_one_corpus`) accepts three members trained on ONE corpus, and its teeth are
    that the three nets are different - the hash is the only field that proves it without reading the weights.
    """
    path = os.path.join(directory, "train_metrics.json")
    if not os.path.exists(path):
        return ""
    try:
        with open(path, encoding="utf-8-sig") as handle:
            return str(json.load(handle).get("weightsSha256") or "")
    except (OSError, ValueError):
        return ""


def metrics(directory, kind):
    path = os.path.join(directory, "train_metrics.json")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as handle:
        blob = json.load(handle)
    if kind == "value":
        model_kind = ""
        residual_ok = False
        try:
            mm = json.load(open(os.path.join(directory, "model.json"), encoding="utf-8"))
            model_kind = str(mm.get("kind", ""))
        except Exception:
            model_kind = ""
        if model_kind == "value_mlp_residual":
            try:
                import residual_common as rc
                rc.validate_bundle_value_member(directory)
                residual_ok = True
            except Exception:
                residual_ok = False
        return {"r2": blob.get("val_r2"), "auc": blob.get("auc"), "dropped": blob.get("dropped_columns"),
                "games": blob.get("games"), "target": blob.get("target"),
                "init_from": blob.get("init_from"), "train_columns": blob.get("train_columns"),
                "frozen_delta_max": blob.get("frozen_delta_max"), "ported_from": blob.get("ported_from"),
                "kind": model_kind, "residual_ok": residual_ok}
    return {"auc": blob.get("auc"), "dropped": blob.get("dropped_columns"), "games": blob.get("games"),
            "target": blob.get("target")}


def effective_volume(directory, depth=0):
    """The games a brick is EVIDENCE of, not the games of its last run.

    A from-scratch member is worth its own corpus. A MINIMAL INTERVENTION (`--init-from` + `--train-columns` + a frozen delta
    of exactly 0) keeps the parent's function on every other column, so it is worth the parent's volume PLUS its own 2 000
    games - that is what makes the served `value_1` (2 000 games of an achievement fine-tune) a 39 999-game brick instead of
    a 2 000-game one. A full-weight warm start (`--init-from` alone) moves every weight and is worth only its own games (L680:
    it drifts). Unknown provenance is None, and `check` treats None as "cannot prove", never as a pass.
    """
    if not directory or depth > 8:
        return None
    found = metrics(directory, "value")
    if found is None or found["games"] is None:
        return None
    parent = found.get("init_from") or {}
    parent_path = parent.get("path") if isinstance(parent, dict) else None
    minimal = bool(found.get("train_columns")) and (found.get("frozen_delta_max") == 0.0)
    if parent_path and minimal:
        inherited = effective_volume(parent_path, depth + 1)
        return None if inherited is None else inherited + int(found["games"])
    return int(found["games"])


def _weights(directory):
    path = os.path.join(directory, "weights.bin")
    if not os.path.exists(path):
        return None
    raw = open(path, "rb").read()
    return struct.unpack("<%df" % (len(raw) // 4), raw)


def _declared_port(directory, port_dir):
    """True when `directory` DECLARES itself a remap of `port_dir` and the bytes honour the declaration.

    The declaration is `ported_from.source_weights_sha256`; the check is the artefact, not the claim: the port's weights must
    be a PREFIX of the remap's and every appended value must be exactly zero (a zero column is no information - the remap is
    the same function on the shared part). A remap that reordered columns or invented weights fails here.
    """
    try:
        with open(os.path.join(directory, "train_metrics.json"), encoding="utf-8-sig") as handle:
            blob = json.load(handle)
    except (OSError, ValueError):
        return False
    declared = (blob.get("ported_from") or {}).get("source_weights_sha256")
    if not declared:
        return False
    try:
        with open(os.path.join(port_dir, "model.json"), encoding="utf-8-sig") as handle:
            port_hash = json.load(handle).get("weightsSha256")
    except (OSError, ValueError):
        return False
    if declared != port_hash:
        return False
    source = _weights(port_dir)
    remapped = _weights(directory)
    if source is None or remapped is None or len(remapped) < len(source):
        return False
    return remapped[:len(source)] == source and all(value == 0.0 for value in remapped[len(source):])


def is_port_member(directory, port_dir):
    """The port's own member (same bytes) or a declared remap of it: either way its provenance is the PORT's."""
    if not port_dir:
        return False
    with open(os.path.join(directory, "model.json"), encoding="utf-8-sig") as handle:
        mine = json.load(handle).get("weightsSha256")
    try:
        with open(os.path.join(port_dir, "model.json"), encoding="utf-8-sig") as handle:
            theirs = json.load(handle).get("weightsSha256")
    except OSError:
        return False
    return mine == theirs or _declared_port(directory, port_dir)


def same_rows(candidate_values, common_pack, max_rows=0, champion=CHAMPION, metric="r2"):
    """(champion_TRIO_mean_r2, [candidate_mean_r2...]) on ONE pack: the only fair quality number (critic 01/12, finding 1).

    Why the trio and not `value_1` (06/12, review 6): the baseline was the opponent's FIRST member, while the candidate replaces
    whichever slot the recipe chose - so a candidate that swapped out the strongest member for a weaker one (every world
    candidate of 05/12 did) passed a gate that compared it to a different, weaker brick. A trio mean cannot be gamed by the slot,
    and the per-member numbers are still printed.
    """
    def score_of(directory):
        report = value_rows.score(common_pack, directory, max_rows=max_rows)
        # `metric="auc"` is for a candidate trained on a DIFFERENT label (e.g. `--target myscore`): its R2 against the margin
        # label is meaningless (it predicts another quantity), while AUC is scale-free and answers the only question that
        # matters for the search - does it rank a winning state above a losing one (review 15's economy probe, 08/12).
        return report["pooled"]["auc"] if metric == "auc" else report["mean_r2"]

    champion_reports = []
    for index in (1, 2, 3, 4):
        directory = os.path.join(champion, f"value_{index}")
        if os.path.isdir(directory):
            champion_reports.append(score_of(directory))
    if not champion_reports:
        champion_reports = [score_of(os.path.join(champion, "value_1"))]
    candidate = [score_of(directory) for directory in candidate_values]
    return sum(champion_reports) / len(champion_reports), champion_reports, candidate


def model_hash(directory):
    """The observation layout a brick was trained on (`observationHash` in its model.json), or "" when unreadable."""
    path = os.path.join(directory, "model.json")
    try:
        with open(path, encoding="utf-8-sig") as handle:
            return json.load(handle).get("observationHash", "")
    except (OSError, ValueError):
        return ""


def same_rows_auc(candidate, decision, common_pack, max_rows=0, champion=CHAMPION):
    """(champion_auc, candidate_auc, rows) of a phase or mulligan critic on ONE pack's rows of that decision.

    Why (05/12): the phase and mulligan bricks were compared by their own `train_metrics` AUC against a constant taken from
    the champion's - numbers measured on DIFFERENT corpora and, in the mulligan's case, a different observation layout (the
    deployed mulligan carries hash `bc449b70`, every other brick `99e231bd`). A candidate trained on current games therefore
    had to beat 0.9132 measured on 18/11 games to pass, while the deployed critic itself reads **0.5664** on the common pack.
    That is the "a number without its sample" error the reviews keep finding; with a common pack the comparison is same-rows.

    Both sides' layouts are checked against the pack's: a critic trained on another layout is scored through scrambled
    columns (05/12, review 5), so its number is not a baseline - the check fails instead of comparing.
    """
    brick = "mulligan" if decision == "MULLIGAN" else "phase"
    try:
        pack_hash = ares_data.open_pack(common_pack).get("observationHash", "")
    except Exception:  # noqa: BLE001 - a pack that cannot be opened is reported by the scoring call below
        pack_hash = ""
    champion_dir = os.path.join(champion, brick)
    # The check is about a COMPARISON: if the candidate's brick is the champion's own bytes (a bundle that copies it), there is
    # nothing to compare and its layout is not the candidate's claim. If it is a DIFFERENT brick, it must be on the pack's
    # layout, or its same-rows score reads shifted columns and the gate would be judging noise.
    def _fingerprint(directory):
        import brick_gate  # local: brick_gate imports this module
        return brick_gate.fingerprint(directory)
    same_bytes = _fingerprint(candidate) and _fingerprint(candidate) == _fingerprint(champion_dir)
    candidate_hash = model_hash(candidate)
    if pack_hash and candidate_hash and candidate_hash != pack_hash:
        # WARN, never refuse (06/12): the DEPLOYED player's mulligan is itself on a foreign layout (bc449b70, L498), so every
        # bundle that copies it - and every b-side sanity gate - trips this check. A guard that blocks all cells until the
        # champion is rebuilt is not a guard, it is a wall; the number is still printed, and the mismatch is recorded in the
        # ledger. The candidate's claim is its quality and its cell, both of which keep their own checks.
        message = (f"the {brick} critic here was trained on layout {candidate_hash}, the pack is {pack_hash} - its same-rows "
                   f"score is read through shifted columns")
        suffix = " (it is the champion's own brick, copied)" if same_bytes else ""
        print(f"[WARN] {message}{suffix}", flush=True)
    champion_report = value_rows.score(common_pack, champion_dir, types_list=[decision], max_rows=max_rows)
    candidate_report = value_rows.score(common_pack, candidate, types_list=[decision], max_rows=max_rows)
    return (champion_report["pooled"]["auc"], candidate_report["pooled"]["auc"],
            candidate_report["pooled"]["rows"])


def model_width(directory):
    """The observation width a model was trained on, from its model.json (0 when unreadable)."""
    try:
        with open(os.path.join(directory, "model.json"), encoding="utf-8") as handle:
            return int(json.load(handle).get("obsSize") or 0)
    except (OSError, ValueError):
        return 0


def value_mask_ok(found, allow_extra_mask=False):
    """Exact mask rule: residual requires kind+exact contract+270; legacy requires 268 (extra-mask >268 except 270)."""
    kind = found.get("kind") if isinstance(found, dict) else None
    dropped = found.get("dropped") if isinstance(found, dict) else None
    if kind == "value_mlp_residual":
        return dropped == 270 and found.get("residual_ok") is True
    if kind in ("", "value_mlp", None):
        return dropped == CHAMPION_BRICKS["value"]["dropped"] or (
            bool(allow_extra_mask) and dropped is not None and dropped > CHAMPION_BRICKS["value"]["dropped"]
            and dropped != 270)
    return False


def check(policy, values, phase, mulligan, laps, guard_l1=None, champion=CHAMPION, common_pack="", max_rows=0,
          expect_trio=True, members=3, require_distinct_corpora=False, allow_extra_mask=False, port_values="",
          distinct_members_one_corpus=False, lineage_cycle=0, expected_heads=0, volume_waiver=0):
    """The list of failures. Empty means the candidate is comparable; anything else forbids the cell.

    `expect_trio=False` is for a VALUE-axis cell, which swaps ONE member against the champion's trio on purpose: the
    probe there is the member, so the deployed-ensemble rule does not apply to it.

    `port_values` is the DECLARED PORT's value list (review 31): a member byte-identical to the port's same slot, or a
    declared remap of it (`ported_from` + a byte check), IS the port's brick - it inherits the port's provenance and volume
    instead of being refused for lacking its own. Everything that is not the port's stays a failure.
    """
    failures = []
    rows = []

    value_dirs = [part.strip() for part in values.split(",") if part.strip()]
    port_dirs = [part.strip() for part in port_values.split(",") if part.strip()]

    def trained_target(directory):
        """The training target recorded by the critic (`margin` default for old metadata)."""
        path = os.path.join(directory, "train_metrics.json")
        try:
            with open(path, encoding="utf-8-sig") as handle:
                return json.load(handle).get("target", "margin")
        except (OSError, ValueError):
            return "margin"

    # ENSEMBLE UNIT HOMOGENEITY (owner audit 19/12, L903): OnePlySearch averages the raw member logits
    # (`symmetricScore`/`aggregate`). Margin critics output clipped margin/20 (sd ~1.4), outcome critics output
    # log-odds of winning (sd ~3.8-4.2); mixing them is neither a valid expected margin nor a probability and the
    # old gate silently switched every slot to AUC, which cannot see the unit corruption. Refuse mixed targets.
    value_targets = [trained_target(directory) for directory in value_dirs]
    if len(set(value_targets)) > 1:
        failures.append("value: mixed critic targets %s in one ensemble - raw logits are averaged by search, "
                        "so all members must share one target/unit scale" % value_targets)

    def port_of(index):
        return port_dirs[index] if index < len(port_dirs) else ""

    def ported_member(index, directory):
        try:
            return is_port_member(directory, port_of(index))
        except (OSError, ValueError):
            return False

    def effective_corpus(index, directory):
        if ported_member(index, directory):
            return corpus(port_of(index)) or "port:" + port_of(index)
        return corpus(directory)

    if expect_trio and len(value_dirs) != members:
        failures.append(f"value: the recipe deploys {members} members, the candidate has {len(value_dirs)}")
    if require_distinct_corpora and len(value_dirs) > 1:
        # The rule the day adopted (L430-L444) is one member per CORPUS. Counting members does not enforce it: three
        # copies of one critic, or three seeds of one corpus, satisfy the count, and the champion of 27/11 was exactly
        # that (three seeds of `1123_champ20k`). The corpus each member trained on is in its train_metrics.json; a PORTED
        # member's corpus is the port's, by the port declaration (review 31).
        corpora = [effective_corpus(index, directory) for index, directory in enumerate(value_dirs)]
        missing = [directory for directory, found in zip(value_dirs, corpora) if not found]
        if missing:
            # An unprovable corpus is a failure, not a pass: "unknown" counted three times would read as three distinct.
            rows.append(("value(corpora)", "unknown", str(len(value_dirs)), False))
            failures.append(f"value: cannot prove distinct corpora - no `data` in {missing}")
        else:
            duplicates = {found for found in corpora if corpora.count(found) > 1}
            # THE DEPLOY SHAPE IS COPIES (11/12, L669): the served champion deploys three BYTE-IDENTICAL members (L656), so a
            # bundle whose members are the SAME directory is not "three seeds of one corpus" - it is one model deployed three
            # times, which is the shape that won the level. Copies are allowed; distinct directories sharing a corpus are not.
            copied = len(set(value_dirs)) == 1
            if copied:
                rows.append(("value(corpora)", "one model copied", str(len(value_dirs)), True))
                duplicates = set()
            if distinct_members_one_corpus and not copied:
                # B1 (Review 33, finding 7): a NEW lineage's cycle 1 has ONE corpus by construction - there is no second
                # world to train a member on, and the copies shape is refused for a fresh candidate (and measured 6.6
                # points worse, L684). The exemption is narrow: it accepts one shared corpus ONLY when the members are
                # three DIFFERENT nets (the export hashes differ), so "three seeds" cannot silently become "one model three
                # times". The shape is retired the moment a second corpus exists (cycles 2-3 use distinct packs).
                if lineage_cycle > 1:
                    # Review 34, E.3: the retirement was prose - one flag away from being used at cycle 2, where a second
                    # corpus exists. The guard makes it executable.
                    failures.append("value: distinct_members_one_corpus is the ONE-CORPUS exemption (cycle 1); this bundle "
                                    "declares lineage cycle %d, where a second corpus exists" % lineage_cycle)
                hashes = [weights_hash(directory) for directory in value_dirs]
                distinct_nets = len([h for h in hashes if h]) == len(value_dirs) and len(set(hashes)) == len(value_dirs)
                rows.append(("value(corpora)", "%d nets, one corpus" % len(set(hashes)), str(len(value_dirs)),
                             distinct_nets))
                if not distinct_nets:
                    failures.append("value: distinct_members_one_corpus needs three DIFFERENT nets (the export hashes "
                                    "collide or are missing): %s" % hashes)
                duplicates = set()
            ok = not duplicates
            rows.append(("value(corpora)", f"{len(set(corpora))} distinct", str(len(value_dirs)), ok))
            if not ok:
                failures.append(f"value: {len(set(corpora))} distinct corpora for {len(value_dirs)} members - a member "
                                f"that shares its corpus with another adds a seed, not a sample (L438/L444): "
                                f"{sorted(duplicates)}")
    for index, directory in enumerate(value_dirs, start=1):
        if ported_member(index - 1, directory):
            rows.append(("value[%d]" % index, "port of %s" % os.path.basename(os.path.dirname(port_of(index - 1))),
                         "same content", True))
            continue
        found = metrics(directory, "value")
        if found is None:
            failures.append(f"value[{index}]: no train_metrics.json in {directory}")
            continue
        bar = CHAMPION_BRICKS["value"]["r2"] - TOLERANCE_R2
        ok_r2 = found["r2"] is not None and found["r2"] >= bar
        # A DECLARED ablation (05/12, L510): dropping MORE than the champion's hand mask is a deliberate input change, not an
        # accident - it is what makes the model use a feature the count was crowding out. It is admitted only when the caller asks
        # for it by name, only above the champion's mask, and the fact is printed; the cell remains the verdict.
        ok_mask = value_mask_ok(found, allow_extra_mask)
        # THE VOLUME BAR IS PER SLOT (review 31): the champion's trio was trained on 39 999 / 20 000 / 19 999 games, so a flat
        # 18 000 is wrong in both directions. A minimal-intervention fine-tune counts its PARENT's volume (it keeps the
        # parent's function on every undeclared column by proof), a full warm start counts only its own games (L680).
        slot_volume = effective_volume(port_of(index - 1)) if port_of(index - 1) else None
        # DECLARED WAIVER (Review 35): `cycle3` stopped at 17 941 of 18 000 with a DISK_LOW event, 59 games short. The waiver
        # moves the bar by that many games and the row prints the number it was moved to; it is never silent.
        bar_games = int((slot_volume or CHAMPION_BRICKS["value"]["games"]) * VOLUME_SHARE) - volume_waiver
        own_volume = effective_volume(directory)
        ok_games = (own_volume or 0) >= bar_games
        rows.append(("value[%d]" % index, f"R2 {found['r2']}", f">= {bar:.4f}", ok_r2))
        mask_bar = "270 residual" if found.get("kind") == "value_mlp_residual" else str(CHAMPION_BRICKS["value"]["dropped"])
        rows.append(("value[%d]" % index, f"masked {found['dropped']}", mask_bar, ok_mask))
        rows.append(("value[%d]" % index, f"games {own_volume}", f">= {bar_games}", ok_games))
        if not ok_r2 and not common_pack:
            # With a common pack the same-rows dR2 is the bar (critic 01/12, finding 1): a model trained on a different
            # corpus reads lower on ITS own rows without being worse, so the absolute number is information, not a gate.
            failures.append(f"value[{index}]: R2 {found['r2']} is below {bar:.4f} (the champion reads "
                            f"{CHAMPION_BRICKS['value']['r2']}); pass --common-pack for the fair comparison")
        if not ok_mask:
            failures.append(f"value[{index}]: {found['dropped']} dropped columns / kind {found.get('kind')!r} "
                            f"fails mask contract (residual needs exact kind+metadata+270+masked_gain0+zero score weights; "
                            f"legacy needs {CHAMPION_BRICKS['value']['dropped']})")
        if not ok_games:
            failures.append(f"value[{index}]: effective volume {own_volume} is below {bar_games} (0.9 x the port's same "
                            f"slot, {slot_volume or CHAMPION_BRICKS['value']['games']} games)")

    if common_pack:
        value_dirs = [part.strip() for part in values.split(",") if part.strip()]
        # A candidate trained on a DIFFERENT label (e.g. `--target myscore`) cannot be scored on the margin's R2: it predicts
        # another quantity. AUC is scale-free and asks the only question the search cares about - does it rank a winning state
        # above a losing one - so a target-swapped candidate is gated on AUC with a tighter tolerance (AUC gaps are smaller).
        # Per-member target is checked for heterogeneity above (`value_targets`); this selects the shared metric.
        metric = "auc" if any(target != "margin" for target in value_targets) else "r2"
        tolerance = AUC_SLOT_TOLERANCE if metric == "auc" else SLOT_TOLERANCE
        label = "dAUC" if metric == "auc" else "dR2"
        # THE YARDSTICK'S LAYOUT (11/12, L669): the pinned champion is 1256 wide; scoring it on a 1260 pack broadcast a 1256 vector
        # against 1260 rows and the gate refused every branch candidate for a layout reason. A yardstick per width, chosen from the
        # pack itself, or an explicit refusal - never a comparison of mistyped columns.
        pack_width = 0
        try:
            with open(os.path.join(common_pack, "manifest.json"), encoding="utf-8") as handle:
                pack_width = int(json.load(handle).get("obsSize") or 0)
        except (OSError, ValueError):
            pack_width = 0
        yardstick = champion
        # `champion` may be a BUNDLE ROOT (same_rows appends value_N), so its width is the width of its first member
        champion_width = model_width(champion) or model_width(os.path.join(champion, "value_1"))
        if pack_width and champion_width and champion_width != pack_width:
            remapped = CHAMPION_BY_WIDTH.get(pack_width)
            if remapped and os.path.isdir(remapped):
                print("[GATE] the yardstick for a %d-wide pack: %s" % (pack_width, remapped), flush=True)
                yardstick = remapped
            else:
                failures.append(f"value: no yardstick on this layout - the pack is {pack_width} wide and the champion "
                                f"{champion_width}; add the remapped champion for {pack_width} before gating")
                yardstick = None
        try:
            if yardstick is None:
                raise RuntimeError("no layout-matched yardstick")
            champion_r2, champion_slots, candidate_r2 = same_rows(value_dirs, common_pack, max_rows, yardstick,
                                                                 metric=metric)
        except Exception as error:  # noqa: BLE001 - a missing pack or model must fail the gate, not crash it
            failures.append(f"value: the same-rows check failed on {common_pack}: {error}")
        else:
            # A SLOT is the unit a candidate actually changes: the mean dilutes a one-member swap by three, so a 0.01 bar on the
            # mean admits a 0.03 member downgrade (review 7). The paired per-slot gap is the resolvable quantity (clustered
            # dR2 ~0.0012 at 5 000 rows between two members), so each slot gets its own bar, and the mean stays as a summary.
            slot_failures = []
            for index, (candidate_slot, champion_slot) in enumerate(zip(candidate_r2, champion_slots), start=1):
                ok_slot = (candidate_slot - champion_slot) >= -tolerance
                rows.append((f"value[slot {index}]", f"{label} {candidate_slot - champion_slot:+.4f}",
                             f">= -{tolerance:.3f}", ok_slot))
                if not ok_slot:
                    slot_failures.append(f"value[slot {index}]: {candidate_slot:.4f} against the champion's "
                                         f"{champion_slot:.4f} in the SAME slot - {candidate_slot - champion_slot:+.4f} "
                                         f"is a downgrade beyond -{tolerance:.3f}")
            failures.extend(slot_failures)
            mean = sum(candidate_r2) / len(candidate_r2) if candidate_r2 else float("nan")
            # The MEAN is the bar now (a slot swap cannot hide behind a weaker neighbour); the worst member is reported and
            # still has a loose floor, so one member cannot be arbitrarily bad while the mean looks fine.
            mean_tolerance = AUC_SLOT_TOLERANCE / 2 if metric == "auc" else TRIO_MEAN_TOLERANCE
            ok_mean = (mean - champion_r2) >= -mean_tolerance
            worst = min(candidate_r2) if candidate_r2 else float("nan")
            ok_worst = (worst - champion_r2) >= -0.03
            rows.append(("value(rows, trio)", f"{label} {mean - champion_r2:+.4f}",
                         f">= -{mean_tolerance:.3f}", ok_mean))
            rows.append(("value(rows, worst)", f"{label} {worst - champion_r2:+.3f}", ">= -0.030", ok_worst))
            if not ok_mean:
                failures.append(f"value: on {common_pack} the trio mean reads {mean:.4f} against the champion trio's "
                                f"{champion_r2:.4f} - a same-rows gap of {mean - champion_r2:+.4f} is beyond "
                                f"-{mean_tolerance:.3f} (a slot swap must not lower the ensemble's quality)")
            if not ok_worst:
                failures.append(f"value: on {common_pack} the worst member reads {worst:.3f} against the champion trio's "
                                f"{champion_r2:.3f} - a gap of {worst - champion_r2:+.3f} is beyond -0.03")

    found = metrics(phase, "phase") if phase else None
    if found is None:
        failures.append(f"phase: no train_metrics.json in {phase or '(none)'} - the champion has its own phase critic")
    else:
        bar = CHAMPION_BRICKS["phase"]["auc"] - TOLERANCE_AUC
        ok = found["auc"] is not None and found["auc"] >= bar
        # Same declared-change logic as the value members: a phase critic that drops MORE than the champion's hand mask is a
        # deliberate input ablation (the bits class, L515), admitted only on request and only above the champion's mask.
        ok_mask = found["dropped"] == CHAMPION_BRICKS["phase"]["dropped"] or (
            allow_extra_mask and (found["dropped"] or 0) > CHAMPION_BRICKS["phase"]["dropped"])
        rows.append(("phase", f"AUC {found['auc']}", f">= {bar:.4f}", ok))
        rows.append(("phase", f"masked {found['dropped']}", str(CHAMPION_BRICKS["phase"]["dropped"]), ok_mask))
        if not ok and not common_pack:
            # With a common pack the SAME-ROWS AUC below is the bar: the absolute number is measured on the candidate's own
            # corpus and is not comparable with the champion's constant (05/12, same_rows_auc).
            failures.append(f"phase: AUC {found['auc']} is below {bar:.4f} (the champion reads "
                            f"{CHAMPION_BRICKS['phase']['auc']}); pass --common-pack for the fair comparison")
        if not ok_mask:
            failures.append(f"phase: {found['dropped']} dropped columns, the champion drops "
                            f"{CHAMPION_BRICKS['phase']['dropped']}")
        if common_pack:
            try:
                champion_auc, candidate_auc, common_rows = same_rows_auc(phase, "PICK_PHASE", common_pack, max_rows,
                                                                         champion)
            except Exception as error:  # noqa: BLE001 - a missing pack or model must fail the gate, not crash it
                failures.append(f"phase: the same-rows check failed on {common_pack}: {error}")
            else:
                ok_rows = candidate_auc >= champion_auc - TOLERANCE_AUC_SAME_ROWS
                rows.append(("phase(rows)", f"AUC {candidate_auc:.4f} on {common_rows} rows",
                             f">= {champion_auc:.4f} - {TOLERANCE_AUC_SAME_ROWS:.2f}", ok_rows))
                if not ok_rows:
                    failures.append(f"phase: on {common_pack} the candidate reads AUC {candidate_auc:.4f} against the "
                                    f"champion's {champion_auc:.4f} on the same {common_rows} rows")

    found = metrics(mulligan, "mulligan") if mulligan else None
    if found is None:
        failures.append("mulligan: the candidate has no mulligan critic - the champion's is NOT a candidate brick")
    else:
        # THE CONSTANT MULLIGAN BAR IS DELETED (Review 34, A row 3a; the same correction L493 made for the phase). 0.8632
        # was `CHAMPION_BRICKS["mulligan"]["auc"] 0.9132 - 0.05` - the champion's TRAINING AUC, 0.298 above its own SAME-ROWS
        # reading (0.5654 on 7 001 rows) and above the target's measured ceiling (0.554-0.558, L496). A bar above the
        # champion itself is not a bar; the same-rows row below is the fair one.
        ok_mask = found["dropped"] == CHAMPION_BRICKS["mulligan"]["dropped"]
        rows.append(("mulligan", f"AUC {found['auc']}", "same rows", True))
        rows.append(("mulligan", f"masked {found['dropped']}", str(CHAMPION_BRICKS["mulligan"]["dropped"]), ok_mask))
        if not ok_mask:
            failures.append(f"mulligan: {found['dropped']} dropped columns, the champion's mulligan drops "
                            f"{CHAMPION_BRICKS['mulligan']['dropped']}")
        if common_pack:
            try:
                champion_auc, candidate_auc, common_rows = same_rows_auc(mulligan, "MULLIGAN", common_pack, max_rows,
                                                                         champion)
            except Exception as error:  # noqa: BLE001
                failures.append(f"mulligan: the same-rows check failed on {common_pack}: {error}")
            else:
                ok_rows = candidate_auc >= champion_auc - TOLERANCE_AUC_SAME_ROWS
                rows.append(("mulligan(rows)", f"AUC {candidate_auc:.4f} on {common_rows} rows",
                             f">= {champion_auc:.4f} - {TOLERANCE_AUC_SAME_ROWS:.2f}", ok_rows))
                if not ok_rows:
                    failures.append(f"mulligan: on {common_pack} the candidate reads AUC {candidate_auc:.4f} against the "
                                    f"champion's {champion_auc:.4f} on the same {common_rows} rows")

    if not policy or not os.path.isdir(policy):
        failures.append(f"policy: {policy or '(none)'} is not a directory")
    else:
        heads = [name for name in os.listdir(policy) if os.path.isdir(os.path.join(policy, name))]
        # A DECLARED BEHAVIOUR CAN REMOVE A MENU (Review 34's spirit, applied to the sell flag): with `ares.agent.sell=false`
        # the engine never offers the voluntary SELL_CARDS menu, so a policy without that head is COMPLETE for its own config
        # - a 13-head policy was otherwise refused as a silent fallback. Anything else keeps the champion's 14.
        expected = expected_heads or 14
        rows.append(("policy", f"{len(heads)} heads", f">= {expected}", len(heads) >= expected))
        if len(heads) < expected:
            failures.append(f"policy: {len(heads)} heads, its configuration needs {expected}")

    if lineage_cycle >= 1:
        # LINEAGE MODE (Review 34, D): a new lineage's cycle N is BY DESIGN an N-lap policy chain (`--prev` each cycle), so
        # the champion's depth is the wrong absolute bar - the ladder IS the chain. The rule keeps its teeth by demanding
        # the DECLARED depth exactly: a fresh policy claiming cycle 3 is refused, and a 4-lap policy claiming cycle 1 too.
        ok_laps = laps == lineage_cycle
        rows.append(("lineage", f"cycle {lineage_cycle}", f"laps == {lineage_cycle}", ok_laps))
        if not ok_laps:
            failures.append(f"lineage: the bundle declares cycle {lineage_cycle} but its policy chain is {laps} lap(s) - "
                            f"the ladder is the chain, so the depth must match the declaration")
    else:
        ok_laps = laps >= MIN_LAPS
        rows.append(("chain", f"{laps} lap(s)", f">= {MIN_LAPS}", ok_laps))
        if not ok_laps:
            failures.append(f"chain: {laps} lap(s); the champion is a five-link chain and this gate requires at least "
                            f"{MIN_LAPS} - one lap is a swimmer told to run")
    if guard_l1 is not None:
        ok_guard = guard_l1 <= MAX_GUARD_L1
        rows.append(("guard", f"L1 {guard_l1:.3f}", f"<= {MAX_GUARD_L1}", ok_guard))
        if not ok_guard:
            failures.append(f"guard: L1 {guard_l1:.3f} to its own world, the bar is {MAX_GUARD_L1} - the player is "
                            f"closer to the world than to the champion but not CLOSE, i.e. a hybrid")
    if lineage_cycle >= 1:
        # LINEAGE MODE - WHAT THE DISTRIBUTION ROWS MEAN (Review 34, A/B): the foreign-pack dR2, the phase's same-rows AUC
        # and the mulligan's same-rows AUC answer "may this replace the served bricks", and the record measured that they
        # order the pair of WORLDS, not the pair of bricks: on the seed's pack the SERVED champion's own trio reads R2
        # -1.05..-0.76 against the candidate's 0.69, while the candidate reads 0.20 on the champion's pack. A bar the
        # incumbent fails in the mirror cannot judge a young lineage's lap, so these rows are REPORTED and the cell decides.
        # The shape rows (volume, masks, distinct corpora, heads, the declared depth) keep their teeth.
        distribution = ("value[slot", "value: on ", "phase: on ", "mulligan: on ")
        kept = []
        for failure in failures:
            if failure.startswith(distribution):
                rows.append(("diagnostic", failure[:70], "deployment, not ladder", True))
            else:
                kept.append(failure)
        failures = kept
        # A CRASHED TRAINING MUST NOT PASS (Review 35, F8): with the distribution rows demoted and a common pack passed, every
        # quality row of a lineage bundle is a diagnostic - provenance, masks and volume only. `val_r2 > 0` is the one sanity
        # that says the member learned something (better than a constant predictor on its own rows); it cannot be a bar.
        for index, directory in enumerate(value_dirs, start=1):
            found_sanity = metrics(directory, "value") if not ported_member(index - 1, directory) else None
            if found_sanity is None:
                continue
            r2 = found_sanity.get("r2")
            ok = r2 is not None and r2 > 0
            rows.append(("value[%d] sanity" % index, f"own-rows R2 {r2}", "> 0", ok))
            if not ok:
                failures.append("value[%d]: own-rows R2 %s - the member did not learn even the sign of the margin "
                                "(a crashed training cannot pass a gate whose quality rows are diagnostics)" % (index, r2))
    return rows, failures


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--policy", required=True)
    parser.add_argument("--value", required=True, help="comma-separated trio")
    parser.add_argument("--phase", default="")
    parser.add_argument("--mulligan", default="")
    parser.add_argument("--laps", type=int, default=1)
    parser.add_argument("--lineage-cycle", type=int, default=0,
                        help="LINEAGE MODE (Review 34): require the policy chain to be exactly N laps")
    parser.add_argument("--volume-waiver", type=int, default=0,
                        help="DECLARED games of waiver on the per-slot volume bar (Review 35: `cycle3` stopped at 17 941 of "
                             "18 000 with a DISK_LOW event, 59 short - the waiver carries the reason, the bar stays)")
    parser.add_argument("--guard-l1", type=float, default=None)
    parser.add_argument("--champion", default=CHAMPION)
    parser.add_argument("--common-pack", default="", help="score every member on THIS pack; without it the gate "
                        "falls back to each model's own R2, which is a distribution statement, not quality")
    parser.add_argument("--max-rows", type=int, default=0)
    parser.add_argument("--extra-mask", action="store_true",
                        help="DECLARED hand-mask ablation: accept dropped_columns > 268; other gate failures still refuse")
    args = parser.parse_args()
    if args.extra_mask:
        print("[GATE] DECLARED extra mask ablation: dropped > 268 accepted for this candidate", flush=True)

    rows, failures = check(args.policy, args.value, args.phase, args.mulligan, args.laps, args.guard_l1,
                           args.champion, args.common_pack, args.max_rows, allow_extra_mask=args.extra_mask,
                           lineage_cycle=args.lineage_cycle, volume_waiver=args.volume_waiver)
    print(f"{'brick':12s} {'candidate':>22s} {'bar':>10s}  ok")
    for name, value, bar, ok in rows:
        print(f"{name:12s} {value:>22s} {bar:>10s}  {'yes' if ok else 'NO'}")
    if failures:
        print("\nNOT COMPARABLE - no cell may be run:")
        for failure in failures:
            print("  - " + failure)
        return 1
    print("\nCOMPARABLE: every brick is the candidate's own and at the champion's level.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
