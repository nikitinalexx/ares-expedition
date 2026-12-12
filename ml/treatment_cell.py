"""One-seat TREATMENT cells: the champion's own weights at a second path, so a treatment can be applied to ONE seat.

Why (L588): `run_cell` passes `extra` as JVM-wide `-D` properties, so a search treatment reaches BOTH seats; with the same bundle
on both seats the cell is a symmetric mirror and must read ~50 % whatever the lever does. The engine's gate for this is
`-Dares.agent.search.treatPolicy=DIR` (a treatment applies only to the seat whose policy lives under DIR), and it needs two
distinct paths for the same weights: the champion is copied once to `<champion>_treat/models` (53 MiB, the models only).

    py -3 ml/treatment_cell.py --name blueplayout --games 2500 --seed 81 \
        --flag ares.agent.search.playout=MULLIGAN,PERFORM_BLUE_ACTION

The declared question is "does the treatment pay on ONE seat", the design is `kind=flag` with the copy as the candidate, and the
A/B swap makes the seat effect cancel: in the reverse leg the treated bundle sits on the other seat and the gate follows the
policy path.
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

import current_champion  # noqa: E402

# The rule is "never quietly measure the previous player" (current_champion.run_cell's docstring): the treatment is applied to
# the SERVED champion, read from the pointer, so a cell can never describe a player that is no longer deployed.
CHAMPION = os.path.join("D:/ares/bundles", current_champion.read() or "2026-12-09_j117")
TREAT = CHAMPION + "_treat"
TREAT_MODELS = os.path.join(TREAT, "models")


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
    additions (the recipe RUN.json copied into models/), which are not part of the champion's weights."""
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


def ensure_copy():
    source = os.path.join(CHAMPION, "models")
    target = TREAT_MODELS
    if not os.path.isdir(target):
        os.makedirs(TREAT, exist_ok=True)
        shutil.copytree(source, target)
    # The gate reads a bundle's bricks from its RUN.json (`brick_gate.parts`), so the instrument carries the champion's recipe
    # verbatim: the same bricks, byte for byte, at a second path. Without it the cell is refused before the JVM starts.
    recipe = os.path.join(TREAT, "RUN.json")
    if not os.path.exists(recipe):
        shutil.copyfile(os.path.join(CHAMPION, "RUN.json"), recipe)
    interior = os.path.join(target, "RUN.json")
    if not os.path.exists(interior):
        shutil.copyfile(os.path.join(CHAMPION, "RUN.json"), interior)
    notes = os.path.join(TREAT, "NOTES.md")
    with open(notes, "w", encoding="utf-8") as handle:
        handle.write(
            "# treatment copy - identical weights at a second path (instrument, 08/12)\n\n"
            "Not a champion: the served champion's own models at a second path, used only so `-Dares.agent.search.treatPolicy`\n"
            "can apply a\n"
            "search treatment to ONE seat (L588: the same bundle on both seats with a global flag is a symmetric mirror).\n"
            "Nothing here is trained or measured as a player; delete nothing (rule 7), it is 54 MiB and it is the instrument that\n"
            "makes every treatment cell valid.\n")
    identical, detail = _same_tree(source, target)
    if not identical:
        raise SystemExit("[TREAT] the copy does not contain the champion's models byte-for-byte: " + detail)
    print("[TREAT] models byte-identical to the champion (sha256 " + detail + ")", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", required=True)
    parser.add_argument("--flag", action="append", default=[], metavar="KEY=VALUE")
    parser.add_argument("--games", type=int, default=2500)
    parser.add_argument("--concurrency", type=int, default=12)
    parser.add_argument("--seed", type=int, default=81)
    parser.add_argument("--out", default="")
    parser.add_argument("--question", default="")
    parser.add_argument("--rule", default="the treatment pays only if the swapped score clears 50 + 2 SE")
    args = parser.parse_args()
    ensure_copy()
    out = args.out or os.path.join("C:/ares/tmp/treat_" + args.name)
    os.makedirs(out, exist_ok=True)
    design = {
        "question": args.question or ("does " + args.name + " pay when applied to ONE seat only?"),
        "kind": "flag",
        "candidate": os.path.basename(TREAT),
        "opponent": os.path.basename(CHAMPION),
        "opponent_behaviour": "none",
        "rule": args.rule,
        # A treatment copy is NOT a candidate brick: it is the opponent's own weights at a second path so `treatPolicy`
        # can one-seat a flag. The gate's distinct-corpora rule belongs to a new brick; declared here so the lenient
        # gate is loud, never a silent bypass (the L410/L412/L416 class).
        "treatment": True,
    }
    extra = ["ares.agent.search.treatPolicy=" + TREAT_MODELS + "/policy"] + list(args.flag)
    league_run.BUNDLE_MEMBERS["treat"] = TREAT_MODELS
    league_run.BUNDLE_MEMBERS["champion"] = os.path.join(CHAMPION, "models")
    league_run.run_cell("bundle", "treat", "champion", out, args.games, args.concurrency, swap=True, force=True,
                        extra=extra, design=design, seed=args.seed)
    forward = json.load(open(os.path.join(out, "treat-vs-champion.json"), encoding="utf-8"))
    reverse = json.load(open(os.path.join(out, "champion-vs-treat.json"), encoding="utf-8"))
    result = bundle_accept.swapped(forward, reverse)
    payload = {"name": args.name, "flags": args.flag, "as_a": result["as_a"], "as_b": result["as_b"],
               "score": result["score"], "ci": list(result["ci"]), "verdict": result["verdict"],
               "games_per_direction": args.games, "seed": args.seed, "date": "2026-12-08"}
    with open(os.path.join(out, "verdict.json"), "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=1)
    print("TREATMENT %s: as A %.3f, as B %.3f -> %.3f [%.3f, %.3f] %s" % (
        args.name, result["as_a"], result["as_b"], result["score"], result["ci"][0], result["ci"][1],
        result["verdict"]))


if __name__ == "__main__":
    main()
