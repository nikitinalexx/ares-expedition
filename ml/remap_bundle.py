"""Remap a whole bundle to another observation layout and assemble it as a real bundle.

Why a tool: the layout switch (L641) makes every frozen bundle unreadable - the models are dimension-bound and the loader validates
`modelHash` per decision type - so a corpus against a past self needs that self remapped too, six models at a time (policy,
value_1..3, phase, mulligan), with the three hash fields set to three different values (a schema hash per type, a model hash per
type, and the layout's observation hash). Four selves x six models by hand is how a path gets mistyped.

    py -3 ml/remap_bundle.py --bundle D:/ares/bundles/2026-12-03_it3 --out D:/ares/bundles/2026-12-03_it3_L1260 \
        --names-off D:/ares/tmp/names_off.json --names-on D:/ares/tmp/names_on.json \
        --schemas D:/ares/tmp/schemas_on.json --layout-hash 3a7c235af05cbbf9 --layout 2026-12
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MEMBERS = ("policy", "value_1", "value_2", "value_3", "phase", "mulligan")


def run(command):
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    if result.returncode != 0:
        tail = ((result.stdout or "") + "\n" + (result.stderr or "")).strip().splitlines()[-6:]
        raise SystemExit("step failed: " + " ".join(command[:3]) + "\n" + "\n".join(tail))
    return result.stdout


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--bundle", required=True, help="the source bundle root (RUN.json + models/)")
    parser.add_argument("--out", required=True, help="the remapped bundle root")
    parser.add_argument("--names-off", required=True)
    parser.add_argument("--names-on", required=True)
    parser.add_argument("--schemas", required=True, help="`--mode schemas` under the NEW layout")
    parser.add_argument("--layout-hash", required=True,
                        help="the NEW layout's hash: either the string (`bb5a02d3f816b7bb`) or the JSON file that `--mode "
                             "layouthash` wrote - passing the FILE PATH under a string-expecting tool wrote the path into every "
                             "model's observationHash and the JVM refused at startup (11/12)")
    parser.add_argument("--layout", default="2026-12")
    parser.add_argument("--work", default="", help="where the raw remapped model dirs go (default: <out>/models)")
    args = parser.parse_args()
    # THE HASH IS A HASH, NOT A PATH (11/12): `--mode layouthash --out FILE` writes {"layout": ..., "observationHash": "bb5a.."};
    # the remap passed the path through to the model writer, so every remapped model claimed to have been trained on
    # `C:/ares/tmp/layouthash_2026-12a.txt` - and the JVM's layout guard refused the bundle at startup, which is the guard
    # working and the contract being wrong. A file is read, a plain string is used as-is, and the value is checked for shape.
    if os.path.exists(args.layout_hash):
        import json as _json
        with open(args.layout_hash, encoding="utf-8") as handle:
            payload = _json.load(handle)
        value = payload.get("observationHash") if isinstance(payload, dict) else None
        if not value:
            raise SystemExit("%s holds no observationHash - pass the hash itself" % args.layout_hash)
        args.layout_hash = str(value)
    if not (len(args.layout_hash) == 16 and all(c in "0123456789abcdef" for c in args.layout_hash)):
        raise SystemExit("--layout-hash must be a 16-character hex hash, got %r (pass the hash, not a path)"
                         % args.layout_hash)
    print("[REMAP] layout hash " + args.layout_hash)

    source = os.path.abspath(args.bundle)
    out = os.path.abspath(args.out)
    work = os.path.abspath(args.work) if args.work else os.path.join(out, "models")
    if not os.path.exists(os.path.join(source, "RUN.json")):
        raise SystemExit(source + " has no RUN.json: not a bundle")
    if os.path.isdir(out) and os.listdir(out):
        raise SystemExit(out + " is not empty - refusing to overwrite a bundle")
    os.makedirs(work, exist_ok=True)

    run([sys.executable, "ml/remap_model.py", "--model", os.path.join(source, "models", "policy"),
         "--old-names", args.names_off, "--new-names", args.names_on, "--schemas", args.schemas,
         "--out", os.path.join(work, "policy")])
    for member in MEMBERS[1:]:
        run([sys.executable, "ml/remap_model.py", "--value", os.path.join(source, "models", member),
             "--old-names", args.names_off, "--new-names", args.names_on,
             "--layout-hash", args.layout_hash, "--out", os.path.join(work, member)])

    recipe = json.load(open(os.path.join(source, "RUN.json"), encoding="utf-8-sig"))
    recipe["flags"]["ares.obs.layout"] = args.layout
    for key in ("policy", "phase", "mulligan"):
        recipe["flags"]["ares.agent.models" if key == "policy" else
                     ("ares.agent.valueModel.phase" if key == "phase" else "ares.agent.valueModel.mulligan")] = \
            os.path.join(work, key)
    recipe["flags"]["ares.agent.valueModel"] = ",".join(os.path.join(work, "value_%d" % i) for i in (1, 2, 3))
    recipe["built_from"] = {"policy": os.path.join(work, "policy"),
                            "value": [os.path.join(work, "value_%d" % i) for i in (1, 2, 3)],
                            "phase": os.path.join(work, "phase"), "mulligan": os.path.join(work, "mulligan")}
    recipe["remapped_from"] = source
    recipe["remapped_layout"] = args.layout
    json.dump(recipe, open(os.path.join(out, "RUN.json"), "w", encoding="utf-8"), indent=1)
    for member in MEMBERS:
        if os.path.isdir(os.path.join(source, "models", member)) and member != "policy":
            pass
    sizes = {member: json.load(open(os.path.join(work, member, "model.json"), encoding="utf-8")).get("obsSize")
             for member in MEMBERS if member != "policy"}
    print("[REMAP] %s -> %s (%s)" % (os.path.basename(source), os.path.basename(out), sizes))


if __name__ == "__main__":
    main()
