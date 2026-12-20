"""Does NETWORK actually run an action-card engine? The premise of the owner's correction, measured.

The owner (03/12): NETWORK "builds in phases 1-2 and almost never builds the action cards", so an arm that prices an
opponent's phase-3 engine is untestable against NETWORK. This records a small `AGENT:NETWORK` corpus and compares, per
seat group (`DecisionLogs.seatOf`: 0/1 = our agent, 2 = the non-agent opponent), how many cards are built, how many are
blue (action) cards, and how many blue actions are activated per game.

    py -3 ml/opponent_engine.py --games 40
"""
import argparse
import os
import subprocess
import sys
from collections import Counter

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import ares_data  # noqa: E402
import card_census  # noqa: E402
import card_shape  # noqa: E402

STOP = 0xFFFF
BLOCK = 50_000


def chosen_with_seat(pack, manifest, decision_type):
    data = ares_data.open_packed_type(pack, decision_type, manifest)
    chosen = np.asarray(data["chosen"], dtype=np.int64)
    ids = data["ids"]
    seats = np.asarray(data["seat"])
    picked = np.empty(len(chosen), dtype=np.int64)
    for start in range(0, len(chosen), BLOCK):
        stop = min(start + BLOCK, len(chosen))
        picked[start:stop] = [int(ids[row][int(chosen[row])]) for row in range(start, stop)]
    return picked, seats


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--games", type=int, default=40)
    parser.add_argument("--reuse", action="store_true")
    args = parser.parse_args()
    if args.games > 200:
        from plan_gate import require_launch_gate
        require_launch_gate(" ".join(sys.argv))

    data_dir = "C:/ares/data/opp_engine"
    pack = "C:/ares/pack/opp_engine"
    if not args.reuse or not os.path.exists(os.path.join(data_dir, "PICK_PHASE.000001.ares")):
        with open(os.path.join(ROOT, "target", "cp.txt"), encoding="utf-8") as handle:
            classpath = "target/classes" + os.pathsep + handle.read().strip()
        subprocess.run(["java", "-Xmx8g", "-Dares.agent.search=oneply", "-Dares.agent.search.symmetric=true",
                        "-Dares.agent.search.pairs=true", "-Dares.agent.search.phasePlayout=true",
                        "-Dares.agent.search.playout=MULLIGAN", "-Dares.agent.search.junkGate=MULLIGAN",
                        "-Dares.agent.search.junkMargin=50", "-Dares.agent.search.determinize=true",
                        "-Dares.agent.search.determinizeSamples=1",
                        "-Dares.agent.search.types=BUILD_CARD,DRAFT_CARDS,PICK_PHASE,STANDARD_ACTION,"
                        "PERFORM_BLUE_ACTION,DISCARD_CARDS,SELL_CARDS,SELL_CARDS_LAST_ROUND,BUILD_PAYMENT,"
                        "PICK_CORPORATION,BLUE_INPUT,BUILD_INPUT,MULLIGAN",
                        "-Dares.agent.valueModel=D:/ares/bundles/2026-12-02_it2/models/value_1,"
                        "D:/ares/bundles/2026-12-02_it2/models/value_2,D:/ares/bundles/2026-12-02_it2/models/value_3",
                        "-Dares.agent.valueModel.phase=D:/ares/bundles/2026-12-02_it2/models/phase",
                        "-Dares.agent.valueModel.mulligan=D:/ares/bundles/2026-12-02_it2/models/mulligan",
                        "-Dares.agent.models=D:/ares/bundles/2026-12-02_it2/models/policy",
                        "-cp", classpath, "com.terraforming.ares.selfplay.SelfPlayMain",
                        "--mode", "play", "--out", data_dir, "--games", str(args.games),
                        "--games-per-chunk", str(args.games), "--matchups", "AGENT:NETWORK:1",
                        "--threads", "3", "--max-rows-per-game-type", "0"],
                       cwd=ROOT)
        subprocess.run([sys.executable, "ml/pack_dataset.py", "--data", data_dir, "--out", pack, "--candidates"],
                       cwd=ROOT, stdout=subprocess.DEVNULL)

    manifest = ares_data.open_pack(pack)
    games = max(manifest["types"]["PICK_CORPORATION"]["rows"] // 2, 1)
    names = card_census.id_to_name()
    colours = card_shape.colour_of()

    builds, build_seats = chosen_with_seat(pack, manifest, "BUILD_CARD")
    actions, action_seats = chosen_with_seat(pack, manifest, "PERFORM_BLUE_ACTION")

    for label, mask in (("our agent (seats 0/1)", np.isin(build_seats, (0, 1))),
                        ("NETWORK (seat 2)", build_seats == 2)):
        cards = builds[mask]
        blue = [card for card in cards.tolist() if colours.get(names.get(card, "")) == "blue"]
        print(f"{label:24s} builds {len(cards) / games:5.1f}/game, blue {len(blue) / games:5.1f}/game")
    for label, mask in (("our agent (seats 0/1)", np.isin(action_seats, (0, 1))),
                        ("NETWORK (seat 2)", action_seats == 2)):
        acts = actions[mask]
        real = acts[acts != STOP]
        print(f"{label:24s} blue activations {len(real) / games:5.1f}/game "
              f"({len(set(real.tolist()))} distinct cards)")


if __name__ == "__main__":
    main()
