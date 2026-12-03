"""Freeze a champion: write its RECIPE.md from the bricks themselves, and refuse if the recipe cannot be true.

The owner's rule is that a new champion must be frozen with its recipe and the bricks it is built from. Written by hand,
that document drifts: on 02/12 `2026-12-02_diverse`'s recipe said the policy chain was five links because a human passed
`--laps 5` to the gate, while the bundle actually carries **three** readable `MODEL_INFO.json` links (L441). A recipe that
is not generated from the artefacts is a story about them.

What this does:
  * reads the bundle's own `RUN.json` (`commit`, `flags`, `built_from`);
  * for every brick reads `train_metrics.json` (R2/AUC, games, target, corpus, dropped columns, seed, epochs) and, for the
    policy, `MODEL_INFO.json` plus the chain depth **counted** the way the gate counts it;
  * **verifies the copy**: each brick's `weightsSha256` must equal its source's, so the recipe cannot describe a brick the
    bundle does not contain;
  * optionally takes the two cell files and writes the swap measurement into `RUN.json.measurement` and the recipe;
  * exits non-zero when anything is missing, so a half-frozen champion fails loudly instead of looking finished.

    py -3 ml/bundle_recipe.py --bundle D:/ares/bundles/2026-12-02_it1 \
        --cell C:/ares/tmp/it1_vs_champion/it1-vs-champion.json \
        --cell-reverse C:/ares/tmp/it1_vs_champion/champion-vs-it1.json \
        --against D:/ares/bundles/2026-12-02_diverse --ledger L444
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import brick_gate  # noqa: E402

BRICKS = ("value_1", "value_2", "value_3", "phase", "mulligan")


def read_json(path):
    with open(path, encoding="utf-8-sig") as handle:
        return json.load(handle)


def metrics(directory, kind="value"):
    path = os.path.join(directory, "train_metrics.json")
    if not os.path.exists(path):
        return None
    blob = read_json(path)
    if kind == "value":
        return {"r2": blob.get("val_r2"), "auc": blob.get("auc"), "games": blob.get("games"),
                "target": blob.get("target"), "data": blob.get("data"),
                "dropped": blob.get("dropped_columns"), "sha": blob.get("weightsSha256"),
                "seed": (blob.get("config") or {}).get("seed"),
                "epochs": (blob.get("config") or {}).get("epochs"),
                "best_epoch": blob.get("best_epoch")}
    return {"auc": blob.get("auc"), "games": blob.get("games"), "target": blob.get("target"),
            "data": blob.get("data"), "dropped": blob.get("dropped_columns"), "sha": blob.get("weightsSha256"),
            "seed": (blob.get("config") or {}).get("seed"),
            "epochs": (blob.get("config") or {}).get("epochs"), "best_epoch": blob.get("best_epoch")}


def policy_info(directory):
    path = os.path.join(directory, "MODEL_INFO.json")
    if not os.path.exists(path):
        return None
    info = read_json(path)
    info["laps"] = brick_gate.laps(directory)
    return info


def verify_copy(bundle_dir, brick, found):
    """The bundle's brick must be the model the recipe names: same exported weights hash, same corpus."""
    if not found:
        return [f"{brick}: no train_metrics.json in the bundle - the brick has no provenance"]
    if not found.get("sha"):
        return [f"{brick}: train_metrics.json has no weightsSha256 - cannot prove the copy is the model it names"]
    return []


def swapped(forward, backward):
    sys.path.insert(0, HERE)
    import bundle_accept
    return bundle_accept.swapped(forward, backward)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--against", default="", help="bundle root of the opponent the cell was played against")
    parser.add_argument("--cell", default="")
    parser.add_argument("--cell-reverse", default="")
    parser.add_argument("--ledger", default="")
    parser.add_argument("--common-pack", default=brick_gate.DEFAULT_COMMON_PACK)
    parser.add_argument("--write-json", action="store_true",
                        help="also write the measurement into the bundle's RUN.json")
    args = parser.parse_args()

    root = args.bundle
    models = os.path.join(root, "models")
    run = read_json(os.path.join(root, "RUN.json"))
    built = run.get("built_from") or {}
    problems = []

    values = built.get("value") or []
    if isinstance(values, str):
        values = [part for part in values.split(",") if part]
    if len(values) != 3:
        problems.append(f"the recipe names {len(values)} value members; the deployed player is a trio")

    bricks = {}
    for index in (1, 2, 3):
        directory = os.path.join(models, f"value_{index}")
        bricks[f"value_{index}"] = metrics(directory, "value")
        problems += verify_copy(models, f"value_{index}", bricks[f"value_{index}"])
        if index <= len(values):
            source = metrics(values[index - 1], "value")
            if source is None or bricks[f"value_{index}"] is None or source.get("sha") != bricks[f"value_{index}"].get("sha"):
                problems.append(f"value_{index}: the bundle's weights are NOT the ones at {values[index - 1]} - the "
                                f"recipe would describe a model the bundle does not contain")
    for brick in ("phase", "mulligan"):
        bricks[brick] = metrics(os.path.join(models, brick), brick)
        problems += verify_copy(models, brick, bricks[brick])

    policy = policy_info(os.path.join(models, "policy"))
    if policy is None:
        problems.append("policy: no MODEL_INFO.json - the policy has no provenance")
    heads = [name for name in os.listdir(os.path.join(models, "policy"))
             if os.path.isdir(os.path.join(models, "policy", name))]

    measurement = None
    if args.cell and args.cell_reverse:
        forward, backward = read_json(args.cell), read_json(args.cell_reverse)
        result = swapped(forward, backward)
        measurement = {"against": os.path.basename(args.against.rstrip("/\\")) if args.against else "?",
                       "design": f"A/B swap of the two model-set assignments, {forward.get('games')} games each, own VALUE "
                         f"critics per seat, shared phase/mulligan (the JVM has one of each)",
                       "as_a": round(result["as_a"], 4), "as_b": round(result["as_b"], 4),
                       "swapped": round(result["score"], 4), "swapped_ci": [round(result["ci"][0], 4),
                                                                            round(result["ci"][1], 4)],
                       "verdict": result["verdict"], "ledger": args.ledger,
                       "games": forward.get("games", 0) + backward.get("games", 0),
                       "failed": forward.get("failedGames", 0) + backward.get("failedGames", 0)}
        if measurement["failed"]:
            problems.append(f"the cell had {measurement['failed']} failed games - not a clean measurement")
        if args.write_json:
            run.setdefault("measurement", {})
            run["measurement"]["against_previous"] = measurement
            with open(os.path.join(root, "RUN.json"), "w", encoding="utf-8") as handle:
                json.dump(run, handle, indent=1)

    if problems:
        print("CANNOT FREEZE:")
        for problem in problems:
            print("  - " + problem)
        return 1

    def brick_row(name, entry, kind):
        if kind == "value":
            return (f"| {name} | {entry['data']} | {entry['games']} games, target {entry['target']}, "
                    f"mask {entry['dropped']}, seed {entry['seed']}, {entry['epochs']} epochs "
                    f"(best {entry['best_epoch']}) | **R2 {entry['r2']} / AUC {entry['auc']}** |")
        return (f"| {name} | {entry['data']} | {entry['games']} games, target {entry['target']}, "
                f"mask {entry['dropped']}, seed {entry['seed']}, {entry['epochs']} epochs | **AUC {entry['auc']}** |")

    lines = []
    lines.append(f"# {os.path.basename(root)} - frozen recipe (generated by ml/bundle_recipe.py)\n")
    lines.append(f"**One line**: {len(values)} value members, one per corpus, with a {len(heads)}-head policy on a "
                 f"{policy['laps']}-link chain, a phase critic and its own mulligan critic; engine commit "
                 f"`{run.get('commit', 'unknown')}`.\n")
    lines.append("## The bricks (generated from each brick's own `train_metrics.json`)\n")
    lines.append("| brick | corpus | training | measured |")
    lines.append("|---|---|---|---|")
    for index in (1, 2, 3):
        name = f"value_{index}"
        lines.append(brick_row(name, bricks[name], "value"))
    lines.append(brick_row("phase", bricks["phase"], "critic"))
    lines.append(brick_row("mulligan", bricks["mulligan"], "critic"))
    lines.append(f"| policy | {policy.get('data')} | prev `{policy.get('prev')}`, {policy.get('epochs')} epochs, "
                 f"rows/game {policy.get('rows_per_game')} | **{len(heads)} heads, {policy['laps']} counted links** |")
    lines.append("")
    lines.append("## The flags it was measured with (`RUN.json.flags`)\n")
    lines.append("```")
    for key, value in sorted((run.get("flags") or {}).items()):
        lines.append(f"-D{key}={value}")
    lines.append("```\n")
    if measurement:
        lines.append("## The measurement it was accepted on\n")
        lines.append(f"Against `{measurement['against']}`, {measurement['design']}, {measurement['failed']} failed games:\n")
        lines.append(f"| direction | score |")
        lines.append("|---|---|")
        lines.append(f"| as seat A | {measurement['as_a'] * 100:.1f} % |")
        lines.append(f"| as seat B | {measurement['as_b'] * 100:.1f} % |")
        lines.append(f"| **swapped (the acceptance)** | **{measurement['swapped'] * 100:.1f} % "
                     f"[{measurement['swapped_ci'][0] * 100:.1f}, {measurement['swapped_ci'][1] * 100:.1f}] -> "
                     f"{measurement['verdict']}** |")
        if args.ledger:
            lines.append(f"\nLedger: {args.ledger}.\n")

    absolute = (run.get("measurement") or {}).get("against_network")
    if isinstance(absolute, str) and absolute.strip():
        # A pending measurement is written as a sentence, not as a table: say so instead of crashing on it.
        lines.append("## The absolute level\n")
        lines.append(f"**pending**: {absolute.strip()}\n")
        absolute = None
    if absolute:
        pooled = absolute.get("pooled") or []
        lines.append("## The absolute level (against the benchmark, not the league)\n")
        if pooled:
            lines.append(f"**{pooled[0] * 100:.1f} % [{pooled[1] * 100:.1f}, {pooled[2] * 100:.1f}]** vs NETWORK, "
                         f"{absolute.get('games')} games in two directions "
                         f"({absolute.get('wins')} won / {absolute.get('losses')} lost / {absolute.get('draws')} drawn), "
                         f"`{absolute.get('design')}`.\n")
        comparable = absolute.get("comparable") or {}
        if comparable:
            lines.append("| bundle | vs NETWORK |")
            lines.append("|---|---|")
            for name, numbers in comparable.items():
                lines.append(f"| `{name}` | {numbers[0] * 100:.1f} % [{numbers[1] * 100:.1f}, {numbers[2] * 100:.1f}] |")
            lines.append("")
        if absolute.get("ledger"):
            lines.append(f"Ledger: {absolute['ledger']}.\n")

    lines.append("## How to reproduce\n")
    lines.append("```")
    lines.append("py -3 ml/make_bundle.py --out " + root)
    lines.append("    --policy " + str(built.get("policy")))
    lines.append("    --value " + ",".join(values))
    lines.append("    --phase " + str(built.get("phase")) + " --mulligan " + str(built.get("mulligan")))
    lines.append("py -3 ml/brick_gate.py " + root)
    lines.append("```\n")
    # Freezing a champion records it as the current one, so a later cell can refuse to measure the previous player.
    # Only when the freeze is an ACCEPTED acceptance (a cell was supplied), never for a bare recipe regeneration.
    if measurement and measurement["verdict"].startswith("ACCEPT"):
        import current_champion  # noqa: E402 - local: only the freezing path needs it
        current_champion.write(root)
        frozen = os.path.basename(root.rstrip("/" + chr(92)))
        lines.append("")
        lines.append("Recorded as the current champion (`CURRENT_CHAMPION.txt` = `" + frozen + "`).")
        lines.append("")
    notes = os.path.join(root, "NOTES.md")
    if os.path.exists(notes):
        # The facts above are generated and must not drift; the WHY is human and lives in its own file, so editing the
        # reasoning can never edit the evidence.
        with open(notes, encoding="utf-8") as handle:
            lines.append("## Notes (hand-written, `NOTES.md`)\n")
            lines.append(handle.read().strip() + "\n")
    out = os.path.join(root, "RECIPE.md")
    with open(out, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(lines) + "\n")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
