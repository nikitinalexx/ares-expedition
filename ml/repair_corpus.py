"""Delete the `.ares` chunks that cannot be read (a JVM killed mid-write leaves a truncated file; L521).

The pack refuses the whole corpus when one chunk is truncated, and the error names a byte count that is the body size, not
the file size - finding it by hand cost two rounds. This reads every chunk, reports and (with --delete) removes the broken
ones, so a resumed corpus packs cleanly.

    py -3 ml/repair_corpus.py --dir C:/ares/data/plancond2 [--delete]
"""
import argparse
import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dir", required=True)
    parser.add_argument("--delete", action="store_true")
    args = parser.parse_args()

    broken = []
    files = sorted(glob.glob(os.path.join(args.dir, "*.ares")))
    for index, path in enumerate(files, start=1):
        if path.endswith(".tmp"):
            continue
        try:
            ares_data.read_decisions(path)
        except Exception as error:  # noqa: BLE001 - any unreadable chunk is broken by definition
            broken.append((path, str(error)[:120]))
            print(f"BROKEN {os.path.basename(path)}: {str(error)[:120]}", flush=True)
        if index % 50 == 0:
            print(f"  checked {index}/{len(files)}", flush=True)
    print(f"{len(files)} chunks, {len(broken)} broken")
    if args.delete:
        for path, _ in broken:
            os.remove(path)
        print(f"deleted {len(broken)} broken chunks")


if __name__ == "__main__":
    main()
