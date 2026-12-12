"""Decisions per game by type for a play corpus (each .ares row is one decision). Used to compare two bundles'
behaviour on the profile the owner watches: cards sold, discarded, mulliganned, built."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ml"))
import ares_data

TYPES = ["BLUE_INPUT", "BUILD_CARD", "BUILD_INPUT", "BUILD_PAYMENT", "DISCARD_CARDS", "DRAFT_CARDS",
         "MULLIGAN", "PERFORM_BLUE_ACTION", "PICK_CORPORATION", "PICK_PHASE", "SELL_CARDS",
         "SELL_CARDS_LAST_ROUND", "STANDARD_ACTION", "UNMI_RT"]


def main():
    directory, games = sys.argv[1], int(sys.argv[2])
    print(f"{os.path.basename(directory)}: decisions per game ({games} games)")
    for t in TYPES:
        paths = ares_data.chunk_paths(directory, t)
        if not paths:
            continue
        n = 0
        for p in paths:
            _, rows = ares_data.read_decisions(p)
            n += len(rows)
        print(f"  {t:<24} {n / games:6.2f}")


if __name__ == "__main__":
    main()
