"""Pack a raw corpus and delete it - as ONE step, so a failed pack can never take the corpus with it.

Why (13/12, cycle 3): the sequence `pack_dataset ... ; Remove-Item raw` was typed as two shell steps, the pack refused for
free space (it demanded 0.75x the corpus, 30 GiB, against 29 free), and the delete ran anyway - 18 000 games (23 minutes of
generation and ~40 GiB) were gone with no pack and no way back. The project's own law (METHOD 4) says a lesson that is not an
executable check will be repeated; this is the check: the raw is deleted only after the packer exits 0 AND the manifest it
wrote is readable AND its rows are non-zero. Any failure keeps the raw and exits non-zero.

    py -3 ml/pack_and_prune.py --data C:/ares/spl/cycle3 --out C:/ares/pack/cycle3 --candidates --space-ratio 0.4
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def pack_and_prune(data, out, candidates=True, space_ratio=0.0, packer=None, python=None):
    """Returns (ok, message). `ok` False means the raw is STILL THERE."""
    packer = packer or os.path.join(HERE, "pack_dataset.py")
    python = python or sys.executable
    command = [python, packer, "--data", data, "--out", out]
    if candidates:
        command.append("--candidates")
    if space_ratio > 0:
        command += ["--space-ratio", str(space_ratio)]
    result = subprocess.run(command, text=True)
    if result.returncode != 0:
        return False, "the packer exited %d - the raw is KEPT at %s" % (result.returncode, data)
    manifest_path = os.path.join(out, "manifest.json")
    if not os.path.exists(manifest_path):
        return False, "no manifest at %s - the raw is KEPT" % manifest_path
    try:
        with open(manifest_path, encoding="utf-8") as handle:
            manifest = json.load(handle)
    except (OSError, ValueError) as error:
        return False, "the manifest is unreadable (%s) - the raw is KEPT" % error
    rows = int(manifest.get("rows") or 0)
    if rows <= 0:
        return False, "the manifest reports %d rows - the raw is KEPT" % rows
    shutil.rmtree(data)  # no ignore_errors: a raw that cannot be deleted is a failure, not a note (METHOD 34)
    if os.path.exists(data):
        return False, "the raw %s is still there after rmtree" % data
    return True, "packed %s: %d rows; raw deleted" % (os.path.basename(out), rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True, help="the raw chunk directory (deleted on success)")
    parser.add_argument("--out", required=True, help="the pack directory")
    parser.add_argument("--candidates", action="store_true", default=True)
    parser.add_argument("--space-ratio", type=float, default=0.0,
                        help="forwarded to pack_dataset: the measured pack/raw ratio (0.19-0.25 on 1282 with candidates)")
    args = parser.parse_args()
    ok, message = pack_and_prune(args.data, args.out, args.candidates, args.space_ratio)
    print(("[PACK] " if ok else "[PACK REFUSED] ") + message, flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
