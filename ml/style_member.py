"""E1: does the rotation's corpus carry strength, with the ENSEMBLE COMPOSITION held fixed?

The whole-trio swap of `style_recheck.py` has a composition term the cell's interval does not contain: three fresh seeds
against the deployed three. The critic (docs/archive/CRITIC_3011.md, E1) prescribes the paired design - swap ONE member into the
deployed trio, keep the other two, and play both ways:

    A = <member>, value_2, value_3      B = value_1, value_2, value_3

so the policy, the phase critic, the opponent and two thirds of the ensemble are identical, and the only difference is the
corpus (plus the seed the member was trained with, which no design can remove).

    py -3 ml/style_member.py --member C:/ares/runs/value/rot_nocode_s1 --games 2500
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bundle_accept  # noqa: E402
import plan_accept  # noqa: E402

CHAMPION = "D:/ares/bundles/2026-11-27_five_it1/models"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--member", required=True, help="the value member trained on the rotation corpus")
    parser.add_argument("--games", type=int, default=2500, help="per direction")
    parser.add_argument("--concurrency", type=int, default=14)
    parser.add_argument("--champion", default=CHAMPION)
    parser.add_argument("--out", default="C:/ares/tmp/style_member")
    args = parser.parse_args()

    if not os.path.isdir(args.member):
        raise SystemExit(f"member {args.member} is not a directory")
    os.makedirs(args.out, exist_ok=True)
    policy = os.path.join(args.champion, "policy")
    champion_values = ",".join(os.path.join(args.champion, f"value_{index}") for index in (1, 2, 3))
    candidate_values = ",".join([args.member, os.path.join(args.champion, "value_2"),
                                 os.path.join(args.champion, "value_3")])
    forward = plan_accept.cell(policy, candidate_values, 0, policy, champion_values, 0,
                               args.games, args.concurrency, os.path.join(args.out, "forward.json"), args.champion)
    backward = plan_accept.cell(policy, champion_values, 0, policy, candidate_values, 0,
                                args.games, args.concurrency, os.path.join(args.out, "backward.json"), args.champion)
    reading = bundle_accept.swapped(forward, backward)
    low, high = reading["ci"]
    report = {"member": args.member, "candidate_values": candidate_values, "champion_values": champion_values,
              "forward": forward, "backward": backward, **reading}
    json.dump(report, open(os.path.join(args.out, "style_member.json"), "w", encoding="utf-8"), indent=1)
    print(f"\n[E1] member as A {reading['as_a'] * 100:.1f}%, as B {reading['as_b'] * 100:.1f}% -> swapped "
          f"{reading['score'] * 100:.1f}% [{low * 100:.1f}, {high * 100:.1f}] over {2 * args.games} games -> "
          f"{reading['verdict']}")


if __name__ == "__main__":
    main()
