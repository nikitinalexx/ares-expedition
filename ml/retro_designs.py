"""Retrofit the declaration onto the twelve cells that ran before the gate, from their `members.json`.

Not a rewrite of history: each cell's design is RECONSTRUCTED from who actually played, and `kind` is decided by the shape of
the launch (a `swap=True` cell is a mirror by construction; a `swap=False` cell with a clamp on seat B is a vs_opponent cell).
The point is that `cell_design.audit()` can then read every cell in C:/ares/tmp and say whether its members match its design -
which is what makes a later mis-reading visible instead of plausible.

    py -3 ml/retro_designs.py            # dry run, prints what it would write
    py -3 ml/retro_designs.py --apply
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cell_design  # noqa: E402

CELLS = {
    "phase2_vs_champ": ("does the refreshed phase critic beat the champion?", "mirror", "2026-12-06_phase2", "2026-12-06_aligned"),
    "phase2_vs_champ_b": ("does the accept hold its replicate?", "mirror", "2026-12-06_phase2", "2026-12-06_aligned"),
    "phase3b_vs_champ": ("does an on-policy phase corpus beat the champion?", "mirror", "2026-12-06_phase3b", "2026-12-06_phase2"),
    "phaseworld4_vs_champ": ("does the contrast world pay?", "mirror", "2026-12-07_phaseworld4", "2026-12-06_phase2"),
    "phaseworld4b_vs_champ": ("does the contrast world hold its replicate?", "mirror", "2026-12-07_phaseworld4", "2026-12-06_phase2"),
    "phaseworld6_vs_champ": ("does a build-heavy, normal-income world pay?", "mirror", "2026-12-07_phaseworld6", "2026-12-07_phaseworld4"),
    "buildworld_vs_champ": ("does the build-share world pay?", "mirror", "2026-12-07_buildworld", "2026-12-07_phaseworld4"),
    "value3b_vs_champ": ("does the own-play value member beat the champion in the slot the gate picks?", "mirror",
                         "2026-12-07_ownplay_value2", "2026-12-06_phase2"),
    "blueplayout_b": ("does the blue playout hold its replicate?", "mirror", "blueplayout_b", "champ"),
    "bluetree_vs_champ": ("does the blue line tree beat the champion?", "mirror", "bt", "champ"),
    "callerworld_vs_champ": ("does the caller-trained critic beat the champion IN THE MIRROR (not against a caller - L547/L549)",
                             "mirror", "2026-12-07_callerworld", "2026-12-07_phaseworld4"),
    "caller2": ("is the champion better than its predecessor against a caller built from `aligned`?", "vs_opponent",
                "2026-12-07_phaseworld4", "2026-12-06_aligned"),
}


def bundle_of(seat):
    models = seat.get("models", "").replace("\\", "/")
    parts = models.split("/")
    if "bundles" in parts:
        return parts[parts.index("bundles") + 1]
    return parts[-3] if len(parts) >= 3 else "?"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    for name, (question, kind, candidate, opponent) in CELLS.items():
        directory = os.path.join("C:/ares/tmp", name)
        if not os.path.exists(os.path.join(directory, "members.json")):
            print("%-24s no members.json" % name)
            continue
        members = json.load(open(os.path.join(directory, "members.json"), encoding="utf-8"))
        played_a, played_b = bundle_of(members.get("a" if "a" in members else list(members)[0])), \
            bundle_of(members.get("b" if "b" in members else list(members)[-1]))
        design = {"question": question, "kind": kind, "candidate": candidate, "opponent": opponent,
                  "opponent_behaviour": "none", "rule": "see the ledger row for this cell",
                  "retrofit": True, "played": {"a": played_a, "b": played_b},
                  "note": "reconstructed from members.json after the fact (ml/retro_designs.py); the declaration did not "
                          "exist when the cell ran"}
        drift = "" if kind == "mirror" else f"  (declared candidate {candidate} vs opponent {opponent})"
        print("%-24s a=%-26s b=%-26s %s%s" % (name, played_a, played_b, kind, drift))
        if args.apply:
            cell_design.write(design, directory)
    if args.apply:
        print("designs written; run `py -3 -c \"import cell_design; print(cell_design.audit('<dir>'))\"` per cell")


if __name__ == "__main__":
    main()
