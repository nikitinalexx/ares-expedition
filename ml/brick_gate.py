"""Refuse to start a CELL on a bundle whose bricks are not its own and not at the champion's level.

Why this file exists (METHOD 4: "a lesson that is not an executable check will be repeated"). `ml/comparable.py` was
written on 01/12 as the gate, and `docs/DESIGN.md` says every cell must pass it - but nothing in the cell runners CALLS
it. On 02/12 the `it1` league cell ran on a candidate whose value member is trained on a different corpus, which is
exactly the kind of candidate the gate's absolute-R2 check would have refused for the wrong reason (a member trained on
its own corpus reads lower on its own rows without being worse). So the gate has to be called, and it has to score every
member on ONE pack (`--common-pack`), otherwise "we gated it" is prose again.

    py -3 ml/brick_gate.py D:/ares/bundles/2026-12-02_it1            # exit 1 = do not run the cell
    py -3 ml/brick_gate.py D:/ares/bundles/2026-12-02_it1 --common-pack C:/ares/pack/fresh20k

The bundle is read from its `RUN.json` (`built_from`), so the gate scores exactly the bricks the cell will run. The
chain depth (`laps`) is counted by following `prev` through the policy's `MODEL_INFO.json`, so it cannot be typed in as
a hopeful number.
"""
import argparse
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import comparable  # noqa: E402

DEFAULT_COMMON_PACK = "C:/ares/pack/fresh20k"
# THE COMMON PACK MUST BE ON THE CANDIDATE'S LAYOUT (11/12, L669): the gate scored a 1260 candidate against resh20k (1256) and
# every same-rows number read shifted columns. A pack per layout, chosen by the candidate's own observation width.
# THE COMMON PACK MUST BE FOREIGN TO BOTH SIDES (11/12, L671). `curr11cond` is documented as the CHAMPION'S OWN plan world (L656),
# so as a common pack it gave every candidate a handicap against a brick that had already seen that distribution: the branch read
# -0.0106 there and -0.004 on a pack foreign to both. `curr7net` (games against NETWORK, 4 chunks) is outside every 1260 training
# corpus on disk and is the default for 1260.
COMMON_PACK_BY_WIDTH = {1256: "C:/ares/pack/fresh20k", 1260: "C:/ares/pack/curr7net",
                        # 1282 (12/12): the FOREIGN pack - 1 000 games of the served player against NETWORK, written by the
                        # served bundle but by no candidate's generator lineage, so a member trained on the player's own
                        # play can be scored out of distribution. `champ1282sp` is the player's own play and leaks into any
                        # member trained from it (L671); it stays only as the disk audit's fallback.
                        1282: "C:/ares/pack/served_net1282"}
MAX_PREV_HOPS = 40


def models_dir(bundle):
    """The bundle may be given as the bundle root (RUN.json + models/) or directly as its models/ dir."""
    if os.path.isdir(os.path.join(bundle, "models")):
        return os.path.join(bundle, "models"), os.path.join(bundle, "RUN.json")
    return bundle, os.path.join(os.path.dirname(bundle), "RUN.json")


def parts(bundle):
    """(policy, value trio, phase, mulligan) as the cell will load them, from the bundle's own RUN.json."""
    root, run_json = models_dir(bundle)
    if not os.path.exists(run_json):
        raise SystemExit(f"brick_gate: no RUN.json for {bundle} - a bundle without a recipe cannot be gated")
    with open(run_json, encoding="utf-8-sig") as handle:
        blob = json.load(handle)
    built = blob.get("built_from") or {}
    value = built.get("value") or []
    if isinstance(value, str):
        value = [part for part in value.split(",") if part]
    if not value:
        # A bundle frozen before `make_bundle` wrote `built_from` (the 27/11 champion) has no recipe block, but the bricks
        # it plays are on disk: the gate must read them, not fall back to `value_1` alone and then complain about the
        # member count. Which members a cell loads is a fact about the directory.
        value = [os.path.join(root, f"value_{index}") for index in (1, 2, 3)
                 if os.path.isdir(os.path.join(root, f"value_{index}"))]
    return {
        "policy": built.get("policy") or os.path.join(root, "policy"),
        "value": ",".join(value) if value else os.path.join(root, "value_1"),
        "phase": built.get("phase") or os.path.join(root, "phase"),
        "mulligan": built.get("mulligan") or os.path.join(root, "mulligan"),
    }


def fingerprint(directory):
    """Content hash of a critic's weights. Two bundles can name the SAME brick by different paths (a bundle that
    re-uses the champion's phase critic records the champion's path), so agreement is a fact about the bytes."""
    digest = hashlib.sha256()
    found = False
    for name in ("model.json", "weights.bin", "models.pt", "model.pt"):
        path = os.path.join(directory, name)
        if os.path.exists(path):
            found = True
            digest.update(name.encode())
            with open(path, "rb") as handle:
                for block in iter(lambda: handle.read(1 << 20), b""):
                    digest.update(block)
    # No known weight file means NO evidence: two such directories would hash equal (the digest of nothing) and two
    # different critics would look identical - the failure mode the fingerprint exists to prevent.
    return digest.hexdigest()[:16] if found else ""


def laps(policy):
    """How many links the policy chain has: follow `prev` through MODEL_INFO.json. Unreadable = 1 lap, not a guess."""
    count = 1
    seen = set()
    current = policy
    while count < MAX_PREV_HOPS:
        info = os.path.join(current, "MODEL_INFO.json")
        if not os.path.exists(info):
            break
        try:
            with open(info, encoding="utf-8-sig") as handle:
                previous = json.load(handle).get("prev")
        except (OSError, ValueError):
            break
        if not previous or previous in seen:
            break
        seen.add(previous)
        count += 1
        current = previous
    return count


def gate_pieces(policy, values, phase, mulligan, common_pack=DEFAULT_COMMON_PACK, max_rows=10000,
                allow_extra_mask=False,
                champion=comparable.CHAMPION, expect_trio=True, members=3, require_distinct_corpora=True,
                port_values="", distinct_members_one_corpus=False, lineage_cycle=0, expected_heads=0,
                volume_waiver=0):
    """(rows, failures, laps) for an explicit brick list. A non-empty failure list forbids the cell.

    `port_values` (review 31) is the DECLARED PORT's value list: a member byte-identical to the port's same slot, or a
    declared remap of it, is the port's brick and needs no provenance of its own. Passed down, not filtered here, so the
    dependency-corpora and per-slot volume rules see the real provenance.
    """
    depth = laps(policy)
    if not common_pack:
        # The fallback in comparable.py scores each member on ITS OWN rows, which is a distribution statement, not
        # quality - and the recipe now REQUIRES members from different corpora, so that fallback would reject a good
        # candidate. Refuse instead of silently gating on the wrong number.
        return [], ["gate: no --common-pack - the trio's members come from different corpora, so only a same-rows score "
                    "is a comparable number"], depth
    if not os.path.isdir(common_pack):
        return [], [f"gate: the common pack {common_pack} does not exist"], depth
    rows, failures = comparable.check(policy, values, phase, mulligan, depth, None, champion, common_pack, max_rows,
                                     allow_extra_mask=allow_extra_mask,
                                      expect_trio=expect_trio, members=members,
                                      require_distinct_corpora=require_distinct_corpora,
                                      port_values=port_values,
                                      distinct_members_one_corpus=distinct_members_one_corpus,
                                      lineage_cycle=lineage_cycle, expected_heads=expected_heads,
                                      volume_waiver=volume_waiver)
    return rows, failures, depth


def lineage_volume_waiver(bundle):
    """The DECLARED games of waiver on the per-slot volume bar, read from the bundle's own RUN.json
    (`lineage.volumeWaiver`). 0 when undeclared.

    Why it lives in the artefact (Review 35): `cycle3` stopped at 17 941 of 18 000 because the generator hit the 25 GiB
    floor (`stoppedReason: DISK_LOW`) - 59 games, an instrument event, not a plan. A waiver typed on one command line and
    forgotten on the next (the league) makes the same bundle comparable in one tool and refused in another.
    """
    for root in (bundle, os.path.dirname(os.path.abspath(bundle))):
        recipe = os.path.join(root, "RUN.json")
        if os.path.exists(recipe):
            try:
                with open(recipe, encoding="utf-8-sig") as handle:
                    lineage = json.load(handle).get("lineage") or {}
            except (OSError, ValueError):
                return 0
            try:
                return int(lineage.get("volumeWaiver") or 0)
            except (TypeError, ValueError):
                return 0
    return 0


def expected_heads(bundle):
    """How many policy heads the bundle's OWN configuration needs: the champion's 14, minus the voluntary SELL_CARDS menu
    when the bundle turns selling off (`ares.agent.sell=false` - the engine then never offers it, Review 34's spirit applied
    to a declared behaviour). An unreadable recipe keeps 14."""
    for root in (bundle, os.path.dirname(os.path.abspath(bundle))):
        recipe = os.path.join(root, "RUN.json")
        if os.path.exists(recipe):
            try:
                with open(recipe, encoding="utf-8-sig") as handle:
                    flags = json.load(handle).get("flags", {})
            except (OSError, ValueError):
                return 14
            return 13 if str(flags.get("ares.agent.sell", "true")).lower() == "false" else 14
    return 14


def gate(bundle, common_pack=DEFAULT_COMMON_PACK, max_rows=10000, champion=comparable.CHAMPION, members=3,  # noqa: C901
         require_distinct_corpora=True, port_of="", distinct_members_one_corpus=False, lineage_cycle=0,
         allow_extra_mask=False):
    """(rows, failures, laps) for a bundle directory (its RUN.json names the bricks).

    `require_distinct_corpora` is ON by default here because a bundle handed to this function is a CANDIDATE being frozen
    or accepted; a past champion used as an OPPONENT is gated with it off (it was built before the rule existed).
    `allow_extra_mask` is the DECLARED hand-mask ablation (Review 46): only drops > 268 are accepted and every other gate
    failure still refuses; it is never `--gate-off`.
    """
    if allow_extra_mask:
        print("[GATE] DECLARED extra mask ablation: dropped > 268 accepted for this candidate", flush=True)
    found = parts(bundle)
    # KEYWORD arguments: the 7th positional of `gate_pieces` is `allow_extra_mask`, so passing `champion` positionally made every
    # CLI gate (a) judge against the pinned 27/11 ruler instead of the bundle named by --champion, and (b) allow extra masks
    # always (a non-empty string is truthy) - a silent no-op of exactly the kind this project pays for (review 7, 06/12).
    # the pack must be on the CANDIDATE's layout (L669): a 1260 candidate against the 1256 resh20k scored shifted columns.
    if common_pack == DEFAULT_COMMON_PACK:
        width = 0
        # parts() returns the value list as a COMMA-JOINED STRING (
        # parts() returns the value list as a COMMA-JOINED STRING (one string in RUN.json), so slicing it gave a
        # single character and the layout resolution never fired - the same class as every other silent no-op here.
        # character and the layout resolution never fired - the same class as every other silent no-op here.
        first = str(found.get("value") or "").split(",")[0].strip()
        for directory in ([first] if first else []):
            model = os.path.join(directory, "model.json")
            if os.path.exists(model):
                with open(model, encoding="utf-8") as handle:
                    width = json.load(handle).get("obsSize", 0)
        resolved = COMMON_PACK_BY_WIDTH.get(width)
        if resolved and os.path.isdir(resolved):
            print("[GATE] common pack for a %d-wide candidate: %s" % (width, resolved), flush=True)
            common_pack = resolved
    port_values = parts(port_of)["value"] if port_of else ""
    rows, failures, depth = _gate(found, common_pack, max_rows, champion, members, require_distinct_corpora,
                                  port_values, distinct_members_one_corpus, lineage_cycle, expected_heads(bundle),
                                  lineage_volume_waiver(bundle), allow_extra_mask=allow_extra_mask)
    if port_of:
        # A DECLARED PORT (11/12, L669): a bundle can be the champion's own player PORTED to another observation layout - its
        # policy, phase and mulligan are the champion's bricks remapped (identity on every shared column), and the only NEW brick
        # is the value member. The gate has no vocabulary for that, so it refused the whole candidate for using the champion's
        # phase and mulligan. The declaration is explicit, the bricks are compared by CONTENT, and anything that does not match
        # the port stays a failure.
        port = parts(port_of)
        kept = []
        for failure in failures:
            if failure.startswith("phase:") and fingerprint(found["phase"]) == fingerprint(port["phase"]):
                print("[GATE] DECLARED port: the phase critic is %s's (same content)" % port_of, flush=True)
                continue
            if failure.startswith("mulligan:") and fingerprint(found["mulligan"]) == fingerprint(port["mulligan"]):
                print("[GATE] DECLARED port: the mulligan critic is %s's (same content)" % port_of, flush=True)
                continue
            kept.append(failure)
        failures = kept
    return rows, failures, depth


def _gate(found, common_pack, max_rows, champion, members, require_distinct_corpora, port_values="",
          distinct_members_one_corpus=False, lineage_cycle=0, expected_heads=0, volume_waiver=0,
          allow_extra_mask=False):
    return gate_pieces(found["policy"], found["value"], found["phase"], found["mulligan"], common_pack, max_rows,
                       champion=champion, expect_trio=True, members=members,
                       require_distinct_corpora=require_distinct_corpora, port_values=port_values,
                       distinct_members_one_corpus=distinct_members_one_corpus, lineage_cycle=lineage_cycle,
                       expected_heads=expected_heads, volume_waiver=volume_waiver,
                       allow_extra_mask=allow_extra_mask)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle")
    parser.add_argument("--common-pack", default=DEFAULT_COMMON_PACK)
    parser.add_argument("--port-of", default="",
                        help="this bundle is the named bundle's player ported to another layout: its phase/mulligan bricks are that "
                             "bundle's, compared by CONTENT, and only the value member is this candidate's (L669)")
    parser.add_argument("--max-rows", type=int, default=10000)
    parser.add_argument("--champion", default="", help="the critic to measure the candidate against (models dir of the "
                                                      "player it must beat); default: the pinned 27/11 ruler")
    parser.add_argument("--lenient", action="store_true",
                        help="accept a bundle built before the distinct-corpora rule (use it to gate an OPPONENT, never a "
                             "candidate)")
    parser.add_argument("--distinct-members-one-corpus", action="store_true",
                        help="B1 (Review 33): a NEW lineage's cycle 1 has one corpus; accept three members trained on it "
                             "ONLY when their export hashes differ (three nets, not one net copied). Retire it as soon as "
                             "a second corpus exists")
    parser.add_argument("--lineage-cycle", type=int, default=0,
                        help="LINEAGE MODE (Review 34): the cycle this bundle is, N >= 1. The gate then requires the policy "
                             "chain to be exactly N laps (the ladder IS the chain) and refuses the one-corpus exemption "
                             "beyond cycle 1. Never use it on a deployment path")
    parser.add_argument("--extra-mask", action="store_true",
                        help="DECLARED hand-mask ablation: accept dropped_columns > 268 (e.g. the true 536/556 mask); "
                             "other gate failures still refuse; never a substitute for --gate-off")
    args = parser.parse_args()

    rows, failures, depth = gate(args.bundle, args.common_pack, args.max_rows, port_of=args.port_of,
                                 champion=args.champion or comparable.CHAMPION,
                                 require_distinct_corpora=not args.lenient,
                                 distinct_members_one_corpus=args.distinct_members_one_corpus,
                                 lineage_cycle=args.lineage_cycle, allow_extra_mask=args.extra_mask)
    print(f"{'brick':12s} {'candidate':>22s} {'bar':>10s}  ok")
    for name, value, bar, ok in rows:
        print(f"{name:12s} {value:>22s} {bar:>10s}  {'yes' if ok else 'NO'}")
    print(f"chain depth (counted from MODEL_INFO.json): {depth}")
    print(f"yardstick: {args.champion or comparable.CHAMPION}/value_1 (the same ruler for every candidate unless "
          f"--champion says otherwise)")
    if failures:
        print("\nNOT COMPARABLE:")
        for failure in failures:
            print(f"  - {failure}")
        return 1
    print("\nCOMPARABLE: every brick is the candidate's own and at the champion's level.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
