"""The league curriculum, iteration 2: the same four selves PLUS the phase-3 caller.

Iteration 1 (L624/L628) found the player loses only to `policyit6` and - the sharper reading - that the league-trained phase critic
wins the held-out self by +6.6 and GIVES BACK -3.4 against the caller clamp. Review 29's method says the mixture must follow the
learner's losses; the caller is a loss the four selves do not represent, so it joins the mixture.

    py -3 ml/league_curriculum.py --iteration 2 --games 2500 --threads 14

The caller arm is the champion's own weight clamped to phase 3 at 0.85 (`gen_corpus --opponent-prefer-phase 3`), which is the
record's crude best response - declared as crude, not as the meta-game optimum.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CHAMPION = "D:/ares/bundles/2026-12-09_j117"
LEAGUE = {
    "policyit6": ("D:/ares/bundles/2026-12-08_policyit6", 64.96),
    "phaseworld4": ("D:/ares/bundles/2026-12-07_phaseworld4", 62.65),
    "phase2": ("D:/ares/bundles/2026-12-06_phase2", 64.0),
    "diverse": ("D:/ares/bundles/2026-12-02_diverse", 53.9),
}


def run(command, **kwargs):
    print("[CURR2] " + " ".join(command[:5]) + (" ..." if len(command) > 5 else ""), flush=True)
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, **kwargs)
    if result.returncode != 0:
        tail = (result.stdout or "").strip().splitlines()[-6:]
        err = (result.stderr or "").strip().splitlines()[-6:]
        raise SystemExit("step failed: " + " ".join(command[:4]) + "\n" + "\n".join(tail + err))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--games", type=int, default=2500)
    parser.add_argument("--threads", type=int, default=14)
    parser.add_argument("--iteration", default="2")
    args = parser.parse_args()
    data = "D:/ares/data/curr" + args.iteration
    pack = "D:/ares/pack/curr" + args.iteration
    os.makedirs(data, exist_ok=True)
    for name, (path, anchor) in LEAGUE.items():
        out = os.path.join(data, name)
        if os.path.isdir(out) and os.listdir(out):
            continue
        run([sys.executable, "ml/gen_corpus.py", "--out", out, "--games", str(args.games), "--threads",
             str(args.threads), "--bundle", CHAMPION, "--opponent-bundle", path])
        print(f"[CURR2] {name} (anchor {anchor}) done", flush=True)
    # the caller: the champion's weights, clamped to phase 3 - the opponent the league phase critic gave back against
    caller = os.path.join(data, "caller")
    if not (os.path.isdir(caller) and os.listdir(caller)):
        # `--opponent-prefer-phase` is read per seat, so seat B must be an AGENT_V2 seat with the champion's own models
        # (`--opponent-bundle`); without the explicit matchup the generator refuses the flag as a silent no-op, which is
        # how iteration 2's first attempt died.
        run([sys.executable, "ml/gen_corpus.py", "--out", caller, "--games", str(args.games), "--threads",
             str(args.threads), "--bundle", CHAMPION, "--opponent-bundle", CHAMPION,
             "--matchups", "AGENT:AGENT_V2:1",
             "--opponent-prefer-phase", "3", "--opponent-prefer-phase-rate", "0.85"])
        print("[CURR2] caller done", flush=True)
    if not os.path.exists(os.path.join(pack, "manifest.json")):
        names = list(LEAGUE) + ["caller"]
        packs = []
        for name in names:
            sub = f"D:/ares/pack/curr{args.iteration}_{name}"
            if not os.path.exists(os.path.join(sub, "manifest.json")):
                run([sys.executable, "ml/pack_dataset.py", "--data", os.path.join(data, name), "--out", sub,
                     "--candidates"])
            packs.append(sub)
        run([sys.executable, "ml/pack_merge.py", "--packs", ",".join(packs), "--out", pack])
        for name in names:
            shutil.rmtree(os.path.join(data, name), ignore_errors=True)
    print("[CURR2] pack ready: " + pack)


if __name__ == "__main__":
    main()
