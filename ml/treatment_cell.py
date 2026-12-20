"""One-seat TREATMENT cells: a bundle's own weights at a second path, so a treatment can be applied to ONE seat.

Why (L588): `run_cell` passes `extra` as JVM-wide `-D` properties, so a search treatment reaches BOTH seats; with the same bundle
on both seats the cell is a symmetric mirror and must read ~50 % whatever the lever does. The engine's gate for this is
`-Dares.agent.search.treatPolicy=DIR` (a treatment applies only to the seat whose policy lives under DIR), and it needs two
distinct paths for the same weights: the bundle is copied once to `<bundle>_treat/models` (the models only).

    py -3 ml/treatment_cell.py --bundle C:/ares/bundles/zero_world --name draft_playout --games 2000 --seed 25001 \
        --flag ares.agent.search.playoutExtra=DRAFT_CARDS

The declared question is "does the treatment pay on ONE seat", the design is `kind=flag` with the copy as the candidate, and the
A/B swap makes the seat effect cancel: in the reverse leg the treated bundle sits on the other seat and the gate follows the
policy path.

Review 40: `--bundle` generalises the runner to any bundle (default: the served champion from the pointer); the copy is verified
byte-identical (`_same_tree`), and because `design["treatment"]` is true the league runner skips BOTH brick gates - the byte
check is the gate proof, stated loudly.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bundle_accept  # noqa: E402
import league_run  # noqa: E402


def _tree_hash(root):
    digest = hashlib.sha256()
    for base, dirs, files in os.walk(root):
        dirs.sort()
        for name in sorted(files):
            path = os.path.join(base, name)
            digest.update(os.path.relpath(path, root).replace("\\", "/").encode("utf-8"))
            with open(path, "rb") as handle:
                for chunk in iter(lambda: handle.read(1 << 20), b""):
                    digest.update(chunk)
    return digest.hexdigest()


def _same_tree(source, target):
    """Every SOURCE file must exist in the target with the same bytes; the target may carry the instrument's own
    additions (the recipe RUN.json copied into models/), which are not part of the bundle's weights."""
    for base, dirs, files in os.walk(source):
        dirs.sort()
        for name in sorted(files):
            path = os.path.join(base, name)
            rel = os.path.relpath(path, source)
            mirror = os.path.join(target, rel)
            if not os.path.exists(mirror):
                return False, "missing " + rel
            with open(path, "rb") as left, open(mirror, "rb") as right:
                for chunk in iter(lambda: left.read(1 << 20), b""):
                    if chunk != right.read(len(chunk)):
                        return False, "differs " + rel
    return True, _tree_hash(source)


def resolve_bundle(bundle):
    if bundle:
        resolved = os.path.normpath(bundle)
    else:
        import current_champion  # noqa: E402 - local: only the default needs the pointer
        name = (current_champion.read() or "").strip()
        if not name:
            raise SystemExit("[TREAT] no --bundle given and no current champion recorded; pass --bundle on C:")
        resolved = os.path.normpath(os.path.join("C:/ares/bundles", name))
        if not os.path.isdir(resolved):
            raise SystemExit("[TREAT] default champion bundle %s does not exist on C; pass --bundle explicitly" % resolved)
    drive = os.path.splitdrive(os.path.abspath(resolved))[0].lower()
    if drive != "c:":
        raise SystemExit("[TREAT] --bundle must be on C: (owner rule: no D: writes and no new work there); got %s"
                         % resolved)
    return resolved


def ensure_copy(bundle, treat):
    if not os.path.exists(os.path.join(bundle, "RUN.json")):
        raise SystemExit("[TREAT] --bundle %s has no RUN.json" % bundle)
    source = os.path.join(bundle, "models")
    target = os.path.join(treat, "models")
    if not os.path.isdir(source):
        raise SystemExit("[TREAT] --bundle %s has no models directory" % bundle)
    if not os.path.isdir(target):
        os.makedirs(treat, exist_ok=True)
        shutil.copytree(source, target)
    # The recipe verbatim so the copy carries the same bricks at a second path (brick_gate.parts reads RUN.json; the
    # treatment design declares the copy, and _same_tree is the gate proof because treatment cells skip both gates).
    recipe_source = os.path.join(bundle, "RUN.json")
    for recipe in (os.path.join(treat, "RUN.json"), os.path.join(target, "RUN.json")):
        shutil.copyfile(recipe_source, recipe)
    notes = os.path.join(treat, "NOTES.md")
    with open(notes, "w", encoding="utf-8") as handle:
        handle.write(
            "# treatment copy - identical weights at a second path (instrument)\n\n"
            "Not a player: %s's own models at a second path, used only so `-Dares.agent.search.treatPolicy` can apply a\n"
            "search treatment to ONE seat. The copy is checked byte-identical by `ml/treatment_cell.py`.\n" % os.path.basename(bundle))
    identical, detail = _same_tree(source, target)
    if not identical:
        raise SystemExit("[TREAT] the copy does not contain the bundle's models byte-for-byte: " + detail)
    print("[TREAT] models byte-identical to %s (sha256 %s)" % (os.path.basename(bundle), detail), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", default="", help="bundle root (RUN.json + models/); default: the served champion")
    parser.add_argument("--name", required=True)
    parser.add_argument("--flag", action="append", default=[], metavar="KEY=VALUE")
    parser.add_argument("--games", type=int, default=2500)
    parser.add_argument("--concurrency", type=int, default=12)
    parser.add_argument("--seed", type=int, default=81)
    parser.add_argument("--out", default="")
    parser.add_argument("--question", default="")
    parser.add_argument("--rule", default="the treatment pays only if the swapped score clears 50 + 2 SE")
    args = parser.parse_args()
    if args.games > 200:
        from plan_gate import require_launch_gate
        require_launch_gate(" ".join(sys.argv))
    bundle = resolve_bundle(args.bundle)
    for item in list(args.flag or []):
        key = item.split("=", 1)[0].strip()
        if (key.startswith("ares.agent.valueModel") or key.startswith("ares.agent.models")
                or key == "ares.obs.layout"):
            raise SystemExit("[TREAT] --flag %s changes model/observation bricks; treatment_cell's byte-identical "
                             "copy proof covers bundle files only, not external model-path overrides (use a rebuilt "
                             "bundle and a declared design)" % key)
    treat = bundle + "_treat"
    treat_models = os.path.join(treat, "models")
    bundle_name = os.path.basename(bundle)
    treat_name = os.path.basename(treat)
    ensure_copy(bundle, treat)
    out = args.out or os.path.join("C:/ares/tmp/treat_" + args.name)
    os.makedirs(out, exist_ok=True)
    design = {
        "question": args.question or ("does " + args.name + " pay when applied to ONE seat only?"),
        "kind": "flag",
        "candidate": treat_name,
        "opponent": bundle_name,
        "opponent_behaviour": "none",
        "rule": args.rule,
        "treatment": True,
    }
    extra = ["ares.agent.search.treatPolicy=" + treat_models + "/policy"] + list(args.flag)
    league_run.BUNDLE_MEMBERS["treat"] = treat_models
    league_run.BUNDLE_MEMBERS[bundle_name] = os.path.join(bundle, "models")
    league_run.run_cell("bundle", "treat", bundle_name, out, args.games, args.concurrency, swap=True, force=True,
                        extra=extra, design=design, seed=args.seed)
    forward = json.load(open(os.path.join(out, "treat-vs-" + bundle_name + ".json"), encoding="utf-8"))
    reverse = json.load(open(os.path.join(out, bundle_name + "-vs-treat.json"), encoding="utf-8"))
    result = bundle_accept.swapped(forward, reverse)
    payload = {"name": args.name, "bundle": bundle, "flags": args.flag, "as_a": result["as_a"], "as_b": result["as_b"],
               "score": result["score"], "ci": list(result["ci"]), "verdict": result["verdict"],
               "games_per_direction": args.games, "seed": args.seed, "date": "2026-12-15"}
    with open(os.path.join(out, "verdict.json"), "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=1)
    print("TREATMENT %s: as A %.3f, as B %.3f -> %.3f [%.3f, %.3f] %s" % (
        args.name, result["as_a"], result["as_b"], result["score"], result["ci"][0], result["ci"][1],
        result["verdict"]))


if __name__ == "__main__":
    main()
