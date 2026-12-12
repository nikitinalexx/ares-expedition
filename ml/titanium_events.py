"""The titanium/event closed loop (owner, 30/11): are events rare because the player has no titanium?

The owner's argument: space-tag events pay with titanium, there are discounts of -2 (corporation), -5 (card) per event, and
cards that give cards per event - so events cannot be worth ~1 per game. If the player never builds titanium income, it
never gets cheap events, never values the event-payoff cards, and the loop closes.

This measures the loop from a candidates pack: per game, the maximum TITANIUM income the playing seat ever had, and how
many EVENT cards it built. If events do not rise with titanium, the discount is not the binding constraint; if they do, the
style is locked out of the engine.

    py -3 ml/titanium_events.py --pack C:/ares/pack/fresh2k_c
"""
import argparse
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ares_data  # noqa: E402
import card_offered as co  # noqa: E402
import event_rate as er  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", action="append", required=True)
    parser.add_argument("--names", default="C:/ares/tmp/obs_names.json")
    args = parser.parse_args()

    names = None
    import json
    for pack in args.pack:
        manifest = ares_data.open_pack(pack)
        data = ares_data.open_packed_type(pack, "BUILD_CARD", manifest)
        if names is None:
            names = json.load(open(args.names, encoding="utf-8"))
            titanium = [i for i, n in enumerate(names) if str(n) == "titanium_income"][0]
        obs = np.asarray(data["obs"], dtype=np.float32)
        chosen = np.asarray(data["chosen"])
        ids = data["ids"]
        game = np.asarray(data["game"], dtype=np.int64)
        event_ids = {cid for cid, name in co.id_to_name().items() if name in er.event_classes()}
        per_game = {}
        for start in range(0, len(chosen), 2048):
            block = np.arange(start, min(start + 2048, len(chosen)))
            rows = ids[block]
            for local, row_index in enumerate(block):
                g = int(game[row_index])
                entry = per_game.setdefault(g, {"ti": 0.0, "events": 0, "builds": 0})
                entry["ti"] = max(entry["ti"], float(obs[row_index, titanium]))
                pick = int(rows[local][int(chosen[row_index])])
                if pick == 0xFFFF:
                    continue
                entry["builds"] += 1
                if pick in event_ids:
                    entry["events"] += 1
        ti = np.asarray([v["ti"] for v in per_game.values()])
        ev = np.asarray([v["events"] for v in per_game.values()])
        print(f"\n{pack}: {len(per_game)} games")
        print(f"  max titanium income: mean {ti.mean():.2f}, share of games with 0: {(ti <= 0).mean():.2f}")
        print(f"  events per game: mean {ev.mean():.2f}")
        for lo, hi in ((0.0, 0.0), (0.01, 1.0), (1.01, 3.0), (3.01, 99.0)):
            mask = (ti >= lo) & (ti <= hi)
            if mask.sum() == 0:
                continue
            print(f"    titanium {lo:.1f}-{hi:.1f}: {int(mask.sum()):4d} games, events/game {ev[mask].mean():.2f}")
        if ti.std() > 0:
            print(f"  correlation(titanium, events) = {np.corrcoef(ti, ev)[0, 1]:+.3f}")


if __name__ == "__main__":
    main()
