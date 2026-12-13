"""Generate a self-play corpus with the champion's own flags (the value line's data lever, L363-L366).

The league's result: the deployed value's strength came from 20 000 games of ONE distribution (`rand20k`); 2 000 games of
it lose 87 %, twice as many ROWS from other corpora lose 80-86 %, and 8 epochs overfit. So the only way up is MORE GAMES
OF THE SAME KIND - this script produces them with the champion's models and flags, into a fresh chunk directory that
`ml/pack_dataset.py` then packs.

    py -3 ml/gen_corpus.py --out C:/ares/data/fresh2k --games 2000 --matchups AGENT:AGENT:1
"""
import argparse
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHAMPION = "D:/ares/bundles/2026-11-27_five_it1"


def classpath():
    with open(os.path.join(ROOT, "target", "cp.txt"), encoding="utf-8") as f:
        extra = f.read().strip()
    return "target/classes" + os.pathsep + extra


# The properties a ZERO launch must not inherit from its bundle (critic 13/12, finding 1): a learned policy answers 13
# decision types before UniformRandomAgent is ever reached, so a "random" seat with these flags is the bundle's player with
# four extra menu constraints. `models` also covers `models2`; `valueModel` covers `valueModel2`/`.phase`/`.mulligan`.
ZERO_STRIPPED = ("ares.agent.search", "ares.agent.models", "ares.agent.valueModel", "ares.agent.planRandom",
                 "ares.agent.planNudges", "ares.agent.planNudgeRate", "ares.agent.planCode2", "ares.agent.explore",
                 "ares.agent.preferCard", "ares.agent.preferPhase", "ares.agent.phaseProfile", "ares.agent.preferActiveCards",
                 "ares.obs.layout")


def build_command(args, flags, cp):
    """The JVM command for one generation arm. A pure function so a test can prove the PLAN flags reach the JVM.

    The plan code is the engine's latent style variable (four bits: prefer income, prefer non-green, press blue actions,
    prefer the build phases). `planRandom` assigns a code per seat and `planNudges` lets it switch the generator's
    exploration; without `planNudges` the code is a label in the observation and NO arm practises a different plan - which
    is exactly what the 30/11 card rotation did (L411).
    """
    command = ["java", "-Xmx12g"]
    for key, value in flags.items():
        # THE ZERO SEED (owner 15/12; critic S1). The bundle is read for its LAYOUT and nothing else: the search, the
        # policy, the four critics and the plan nudges are stripped, because a launch that inherits them generates
        # `five_it1`-under-search, not the zero (13/12: mean final score 108.2 against the legacy random world's 74.7,
        # +45 %, while the plan's own sanity guard is 15 %). The layout is then forced EXPLICITLY: the default is
        # "2026-01" (1256 columns) while the served champion speaks "2026-12a" (1282), and a seed at the wrong width
        # cannot be compared with the champion without an undeclared shape change (critic 13/12, finding 2).
        if getattr(args, "zero", False) and any(key.startswith(prefix) for prefix in ZERO_STRIPPED):
            continue
        command.append(f"-D{key}={value}")
    if getattr(args, "zero", False):
        command.append("-Dares.obs.layout=" + getattr(args, "zero_layout", "2026-12a"))
        # The positive marker (Review 33, finding 16): `[POLICY] NO MODEL LOADED` and `[SEARCH] OFF` are the DEPLOY-FAILURE
        # alarms (NOW 12/12's grep). In a zero seed they are the success condition, and a reader who greps for the alarm
        # must see the launch's own line next to it.
        command.append("-Dares.seed.zero=true")
    for setting in getattr(args, "set", []) or []:
        # `--set KEY=VALUE`: one extra -D property for THIS world (e.g. ares.agent.search.stopMargins=BUILD_CARD:-400). Without it
        # a corpus could only be built from flags some argument had already wrapped, so a "build-heavy teacher" was not
        # expressible (review 16, 08/12).
        if "=" not in setting:
            raise SystemExit(f"--set needs KEY=VALUE, got '{setting}'")
        if getattr(args, "zero", False) and setting.startswith("ares.obs.layout"):
            # `--set` runs AFTER the zero launch's forced layout, so one `--set ares.obs.layout=2026-01` would silently
            # re-break the width the whole seed depends on (Review 33, finding 16). The zero's width is `--zero-layout`.
            raise SystemExit("--zero owns the layout: use --zero-layout, not --set ares.obs.layout=...")
        command.append(f"-D{setting}")
    if getattr(args, "explore", ""):
        # Generator exploration (e.g. BUILD_CARD:0.1): a deterministic teacher makes the imitation a fixed
        # point by construction (critic 01/12, B-7), so a corpus meant to teach a NEW habit needs some.
        command.append(f"-Dares.agent.explore={args.explore}")
    if args.plan_nudges >= 0:
        command += ["-Dares.agent.planRandom=true", "-Dares.agent.planNudges=true",
                    f"-Dares.agent.planNudgeRate={args.plan_nudges}"]
    if getattr(args, "prefer_corporation", -1) >= 0:
        command += [f"-Dares.agent.preferCorporation={args.prefer_corporation}"]
    if args.prefer_cards:
        command += ["-Dares.agent.planRandom=true", "-Dares.agent.preferCardBit=1",
                    f"-Dares.agent.preferCards={args.prefer_cards}"]
    if args.prefer_phase:
        # A PHASE PROFILE corpus: the generator leans to the listed phases at a rate, so the games practise that plan and
        # the policy learns it from the choices. Generation only - nothing here is in the observation, so at play the
        # player must have learned the profile, which is what makes the cell a test of the plan and not of the flag.
        command += [f"-Dares.agent.preferPhase={args.prefer_phase}",
                    f"-Dares.agent.preferPhaseRate={args.prefer_phase_rate}"]
    if args.phase_profile:
        # A DISTRIBUTION, not a priority list: `5:0.4,1:0.25,2:0.2,4:0.15` plays that mix of the legal phases, so the
        # economy keeps its income phase and the plan is the one the owner described (critic 01/12, section 3.1).
        command += [f"-Dares.agent.phaseProfile={args.phase_profile}",
                    f"-Dares.agent.phaseProfileRate={args.phase_profile_rate}"]
    needs_second_seat = []
    if getattr(args, "opponent_active_cards", False):
        # THE ENGINE HALF of a plan, for seat B only (05/12, review 5): the plan-code nudges could not produce an opponent with a
        # fatter phase-3 engine (measured: fewer blue cards than our own seat). This builds an ACTION card whenever one is
        # offered, which is what an engine is. Requires an AGENT_V2 seat or it does nothing (checked at the end, on the
        # matchups AFTER the opponent flags have set them).
        needs_second_seat.append("--opponent-active-cards")
        command += ["-Dares.agent.preferActiveCards2=true"]
    if getattr(args, "opponent_prefer_phase", ""):
        # THE CALLER (owner's model, 05/12, L509): seat B takes phase 3 whenever it is legal, at the arm's rate. The distribution
        # profile only dampens a share; the priority list is what makes an opponent who actually calls, which is the victim the
        # abuser learns from.
        needs_second_seat.append("--opponent-prefer-phase")
        if args.opponent_prefer_phase_rate <= 0:
            raise SystemExit("--opponent-prefer-phase with a zero rate can never fire")
        command += [f"-Dares.agent.preferPhase2={args.opponent_prefer_phase}",
                    f"-Dares.agent.preferPhaseRate={args.opponent_prefer_phase_rate}"]
    if getattr(args, "phase_profile2_by_round", ""):
        # A SEQUENCE for the second seat (05/12, L509): build the engine in the early rounds, call it later - what a static
        # distribution cannot express, because the engine refuses phase 3 when there is nothing to activate.
        needs_second_seat.append("--phase-profile2-by-round")   # checked at the end, on the final matchups
        if args.phase_profile_rate <= 0:
            raise SystemExit("--phase-profile2-by-round with --phase-profile-rate <= 0 can never fire")
        command += [f"-Dares.agent.phaseProfile2ByRound={args.phase_profile2_by_round}"]
    if getattr(args, "phase_profile2", ""):
        # THE OPPONENT'S OWN PLAN (05/12): a phase distribution for the SECOND model set only, so one world can hold two
        # plans - our seat normal, the opponent an engine player who refuses to call phase 3 (the owner's wife: she builds
        # the phase-3 engine and lets the computer call 3, so her engines fire on its calls).
        # The property is read only for an AGENT_V2 seat: without one this flag does NOTHING and the corpus looks like a
        # seat-B plan that never existed (review 5, 05/12). The check runs at the end, after the opponent flags have set the
        # matchups, so `--opponent-code`/`--opponent-bundle` can supply the seat.
        needs_second_seat.append("--phase-profile2")
        if args.phase_profile_rate <= 0:
            # A profile with rate 0 never fires, at either seat: same class of silent no-op.
            raise SystemExit("--phase-profile2 with --phase-profile-rate <= 0 can never fire")
        command += [f"-Dares.agent.phaseProfile2={args.phase_profile2}"]
    if getattr(args, "phase_profile_when", ""):
        # A CONDITIONAL plan: the second distribution is played when the condition on the OPPONENT holds (owner, 03/12:
        # "leave phase 3 when his engine is stronger than mine"). Generator-only, like the profile itself.
        if not args.phase_profile:
            raise SystemExit("--phase-profile-when needs --phase-profile as the fallback distribution")
        command += [f"-Dares.agent.phaseProfileWhen={args.phase_profile_when}",
                    f"-Dares.agent.phaseProfileCondition={args.phase_profile_condition}"]
    if getattr(args, "opponent_code", -1) >= 0:
        # A FIXED PLAN FOR SEAT B ONLY (`-Dares.agent.planCode2`): the world that punishes a habit of OURS. The owner's wife
        # beats the champion by building a phase-3 engine and activating it every time the computer picks phase 3 (05/12);
        # code 14 = non-green builds + press blue actions + prefer the build phases is that plan, played by the opponent.
        # Seat A keeps its own plan (no fixed code), so the corpus prices an ENGINE OPPONENT, not a style for ourselves.
        command += ["-Dares.agent.planNudges=true", f"-Dares.agent.planNudgeRate={args.opponent_code_rate}",
                    f"-Dares.agent.planCode2={args.opponent_code}"]
        if args.matchups == "AGENT:AGENT:1":
            args.matchups = "AGENT:AGENT_V2:1"
    if getattr(args, "opponent_bundle", ""):
        # A LEAGUE CORPUS: seat A is the flags' player, seat B is a PAST SELF (its own policy, value trio, phase and
        # mulligan). Still self-play - no external opponent - but the OPPONENT varies, which is the one distribution the
        # mirror never contains (the critic is never told what a position is worth against a weaker engine).
        opponent = args.opponent_bundle
        if not os.path.exists(os.path.join(opponent, "RUN.json")):
            raise SystemExit(f"--opponent-bundle {opponent} has no RUN.json")
        command += [f"-Dares.agent.models2={os.path.join(opponent, 'models', 'policy')}",
                    f"-Dares.agent.valueModel2={','.join(os.path.join(opponent, 'models', 'value_' + str(i)) for i in (1, 2, 3))}",
                    f"-Dares.agent.valueModel.phase2={os.path.join(opponent, 'models', 'phase')}",
                    f"-Dares.agent.valueModel.mulligan2={os.path.join(opponent, 'models', 'mulligan')}"]
        if args.matchups == "AGENT:AGENT:1":
            args.matchups = "AGENT:AGENT_V2:1"
    if needs_second_seat and "AGENT_V2" not in args.matchups.upper():
        raise SystemExit(f"{' and '.join(needs_second_seat)} need an AGENT_V2 seat in --matchups (e.g. AGENT:AGENT_V2:1): "
                         f"both flags are read per seat and do nothing without one")
    command += [
        "-cp", cp, "com.terraforming.ares.selfplay.SelfPlayMain",
        "--mode", "play", "--out", args.out, "--games", str(args.games),
        "--games-per-chunk", str(args.games_per_chunk), "--matchups", args.matchups,
        "--threads", str(args.threads), "--max-rows-per-game-type", str(args.max_rows_per_game_type),
        # The runner stops itself (exit 5) instead of dying with an IOException at 85 % of a corpus (L521: two disk-fulls).
        "--min-free-gb", str(MIN_FREE_GB_DEFAULT),
    ]
    if getattr(args, "seed", 0):
        command += ["--seed", str(args.seed)]
    if getattr(args, "resume", False) and os.path.isdir(args.out):
        # Continue the chunk NUMBERING from what is already there, so a resumed run appends instead of overwriting chunk 1.
        command += ["--count-chunks-from", args.out]
    if args.max_seconds:
        command += ["--max-seconds", str(args.max_seconds)]
    return command


MIN_FREE_GB_DEFAULT = 25     # what the runner keeps free; the preflight must reserve it too


def free_bytes(path):
    """Free space on the volume that holds `path`, or None when it cannot be read.

    The path itself often does not exist yet (the runner creates it), and `GetDiskFreeSpaceExW` on a missing directory returns
    0 without raising - which the preflight then read as "the disk is full" and refused a 20 000-game corpus on a drive with
    465 GiB free (08/12). Walk up to the nearest existing ancestor before asking.
    """
    try:
        import ctypes
        probe = os.path.abspath(path)
        while probe and not os.path.exists(probe):
            parent = os.path.dirname(probe)
            if parent == probe:
                break
            probe = parent
        value = ctypes.c_ulonglong(0)
        if not ctypes.windll.kernel32.GetDiskFreeSpaceExW(ctypes.c_wchar_p(probe), None, None, ctypes.byref(value)):
            return None
        return value.value or None
    except Exception:  # noqa: BLE001 - a non-Windows box or a missing API is not a reason to refuse a run
        return None


def check_space(out, games, megabytes_per_game):
    """Two disk-fulls in two nights (L521) - refuse before generating instead of crashing at 85 %."""
    free = free_bytes(out if os.path.isdir(out) else os.path.dirname(out) or ".")
    if free is None:
        return
    # The generator STOPS when free space falls below `--min-free-gb`, so the space a run really needs is the corpus PLUS
    # that floor, not the corpus alone. The first version of this check omitted the floor: a 12 000-game run started at
    # 34 GiB free, was predicted to need 25, and stopped itself at 7 992 games because free reached the 25 GiB floor - a
    # preflight that says "go" and a generator that then says "stop" is the silent-no-op class this project pays for
    # (L410/L412/L416). 07/12.
    floor = MIN_FREE_GB_DEFAULT * 2 ** 30
    needed = int(games * megabytes_per_game * 2 ** 20) + floor + 2 * 2 ** 30
    if free < needed:
        raise SystemExit(f"{out}: a {games}-game corpus needs about {needed / 2 ** 30:.0f} GiB "
                         f"({megabytes_per_game} MB/game + the {floor / 2 ** 30:.0f} GiB the generator keeps free "
                         f"+ 2 GiB), {free / 2 ** 30:.0f} GiB free. Delete a packed corpus or a stale mix first (L521).")


def finished_games(out, games_per_chunk):
    """Games already written to `out`, from the highest chunk index (chunk files are `<TYPE>.NNNNNN.ares`)."""
    if not os.path.isdir(out):
        return 0
    highest = 0
    for name in os.listdir(out):
        if not name.endswith(".ares") or name.endswith(".tmp"):
            continue
        parts = name.split(".")
        if len(parts) < 3:
            continue
        try:
            highest = max(highest, int(parts[-2]))
        except ValueError:
            continue
    return highest * games_per_chunk


def corpus_identity(args):
    """The fields that define WHICH corpus this is. Two runs with different values are two corpora, not one resumed one.

    `set` belongs here (Review 33, finding 14): the zero seed's WORLD - `buildAlways`, `phase3MinActive=99`, `spMinMc=51` -
    arrived through `--set`, and neither the recipe nor this identity recorded it, so the next reader could not tell the
    pack from one generated with the floor off. A corpus's rules are recorded, not remembered (METHOD 32.4).
    """
    return {"generator": os.path.abspath(args.bundle), "matchups": args.matchups, "seed": args.seed,
            "max_rows_per_game_type": args.max_rows_per_game_type, "phase_profile": args.phase_profile,
            "phase_profile_rate": args.phase_profile_rate, "phase_profile_when": args.phase_profile_when,
            "phase_profile_condition": args.phase_profile_condition, "opponent_bundle": args.opponent_bundle,
            "opponent_code": args.opponent_code, "explore": args.explore, "prefer_cards": args.prefer_cards,
            "prefer_corporation": getattr(args, "prefer_corporation", -1), "prefer_phase": args.prefer_phase,
            "zero": getattr(args, "zero", False), "zero_layout": getattr(args, "zero_layout", ""),
            "set": sorted(getattr(args, "set", []) or [])}


def foreign_output(out, identity):
    """A chunk directory is APPENDED to, never replaced - so a launch into somebody else's directory silently mixes two corpora.

    15/12, the zero seed: `C:/ares/spl/seed_zero` still held the 0-row legacy RANDOM run's scores.csv / card_yields.csv /
    summary.json, and the AGENT_R launch appended 20 000 games to them. The chunks were clean (the RANDOM run wrote none),
    but its scores.csv read as 60 000 games and every per-game number taken from it would have been a mix of two worlds -
    exactly the stale output METHOD 4 forbids in a cell runner. It cost 18 minutes to notice and a re-run.
    The check has teeth in two places: csv/ranking WITHOUT a chunk means a run that logged no rows wrote here; a recipe.json
    whose identity differs from this launch means a different world wrote here. Returns the reason or None.
    """
    if not os.path.isdir(out):
        return None
    entries = [name for name in os.listdir(out) if not name.startswith(".")]
    if not entries:
        return None
    chunks = [name for name in entries if name.endswith(".ares")]
    logged = [name for name in entries if name.endswith(".csv") or name.endswith(".jsonl") or name == "summary.json"]
    if logged and not chunks:
        return ("%s holds %d csv/ranking files and NO chunk: a run that logged no rows (a legacy RANDOM seat) wrote them, and "
                "this run would APPEND its scores to those. Use a fresh --out or delete the directory on purpose"
                % (out, len(logged)))
    recipe_path = os.path.join(out, "recipe.json")
    if os.path.exists(recipe_path):
        try:
            with open(recipe_path, encoding="utf-8-sig") as handle:
                previous = json.load(handle)
        except (ValueError, OSError):
            previous = None
        if previous:
            differing = [key for key, value in identity.items() if str(previous.get(key)) != str(value)]
            if differing:
                return ("%s was written by a different corpus (%s differs: %s != %s). Resuming would append one world's games "
                        "to another's; use a fresh --out or delete the directory on purpose"
                        % (out, ", ".join(differing), previous.get(differing[0]), identity[differing[0]]))
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--games", type=int, default=2000)
    parser.add_argument("--games-per-chunk", type=int, default=500)
    parser.add_argument("--matchups", default="AGENT:AGENT:1")
    parser.add_argument("--threads", type=int, default=24)
    parser.add_argument("--max-seconds", type=int, default=0)
    parser.add_argument("--megabytes-per-game", type=float, default=2.2,
                        help="disk budget per game for the raw corpus (measured 1.9 on the played expansions); the generator "
                             "refuses to start when the free space cannot cover games x this + 2 GiB")
    parser.add_argument("--bundle", default=CHAMPION)
    parser.add_argument("--max-rows-per-game-type", type=int, default=8)
    parser.add_argument("--opponent-code", type=int, default=-1,
                        help="a FIXED plan code for seat B only (planCode2): 1 income, 2 non-green, 4 press blue, "
                             "8 build phases; 14 = a phase-3 engine. Matchups default to AGENT:AGENT_V2:1")
    parser.add_argument("--opponent-code-rate", type=float, default=0.5,
                        help="how often the forced plan fires on seat B (1.0 = compulsion, which starves the economy)")
    parser.add_argument("--opponent-bundle", default="",
                        help="a PAST SELF as seat B (its policy, value trio, phase, mulligan): a league corpus, still "
                             "self-play but the opponent varies; matchups defaults to AGENT:AGENT_V2:1")
    parser.add_argument("--prefer-corporation", type=int, default=-1,
                        help="take this corporation whenever offered (an exploration arm for a delayed-reward choice, L629)")
    parser.add_argument("--prefer-cards", default="",
                        help="card ids the arm forces when offered (with --plan; the style rotation calls this)")
    parser.add_argument("--plan-nudges", type=float, default=-1.0,
                        help="planRandom + planNudges with this rate (0..1); -1 = off. A rate of 1 turns the code into a "
                             "compulsion (an unconditional 'call phase 1' starves the economy), so the plan rotation uses "
                             "a partial rate and the code stays a preference")
    parser.add_argument("--explore", default="",
                        help="generator exploration, e.g. BUILD_CARD:0.1 (a property, not a corpus flag)")
    parser.add_argument("--prefer-phase", default="",
                        help="phase ids the GENERATOR leans to, e.g. '1,2,5' (a plan-profile corpus; nothing is added to "
                             "the observation, so at play the player must have learned the profile)")
    parser.add_argument("--prefer-phase-rate", type=float, default=0.35,
                        help="how often the phase preference fires (1 = compulsion, which starves the economy)")
    parser.add_argument("--phase-profile", default="",
                        help="a DISTRIBUTION over legal phases for the generator, e.g. '5:0.4,1:0.25,2:0.2,4:0.15'. This "
                             "is the form that can express a plan; prefer-phase is a priority list and cannot")
    parser.add_argument("--phase-profile-rate", type=float, default=1.0)
    parser.add_argument("--opponent-active-cards", action="store_true",
                        help="seat B builds an ACTION (blue) card whenever one is offered - the engine half of a plan")
    parser.add_argument("--opponent-prefer-phase", default="",
                        help="a phase PRIORITY list for seat B only, e.g. '3' = a caller (needs an AGENT_V2 seat)")
    parser.add_argument("--opponent-prefer-phase-rate", type=float, default=0.85,
                        help="how often the caller takes its phase (1.0 = compulsion)")
    parser.add_argument("--phase-profile2-by-round", default="",
                        help="a plan SEQUENCE for the second seat, e.g. "
                             "'1-4:1:0.40,2:0.35,3:0.10,4:0.05,5:0.10;5-99:3:0.60,1:0.10,2:0.10,4:0.10,5:0.10'")
    parser.add_argument("--phase-profile2", default="",
                        help="a phase distribution for the SECOND seat only (the opponent's own plan), e.g. "
                             "'1:0.25,2:0.35,5:0.25,4:0.10,3:0.05' = an engine player who does not call phase 3")
    parser.add_argument("--phase-profile-when", default="",
                        help="a SECOND distribution played when --phase-profile-condition holds, e.g. "
                             "'3:0.05,1:0.25,2:0.35,5:0.25,4:0.10'")
    parser.add_argument("--phase-profile-condition", default="opponentBlueAtLeast:2",
                        help="the condition on the OPPONENT that switches to --phase-profile-when")
    parser.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                        help="one extra -D property for this world, e.g. ares.agent.search.stopMargins=BUILD_CARD:-400 - the way "
                             "a corpus is written in a region the player does not visit")
    parser.add_argument("--seed", type=int, default=0,
                        help="make the run reproducible game for game (game i draws from Random(seed * 1_000_003 + i)), so two "
                             "runs with the same seed see the same decks and can be compared PAIRED; 0 = off")
    parser.add_argument("--zero", action="store_true",
                        help="THE ZERO SEED: strip the bundle's search/policy/critics/plan nudges and force the layout, so both "
                             "seats decide by UniformRandomAgent - the owner's absolute zero (no AGENT anywhere). The bundle is "
                             "then read for nothing; --zero-layout selects the width")
    parser.add_argument("--zero-layout", default="2026-12a",
                        help="the observation layout a --zero run speaks (default 2026-12a = 1282, the served champion's width; "
                             "the engine's default is 2026-01 = 1256)")
    args = parser.parse_args()
    os.makedirs(args.out, exist_ok=True)  # the lock lives in it, and a lock on a missing directory is a crash, not a guard
    # APPENDED, NOT REPLACED: refuse a directory that another world wrote (15/12, the zero seed - see foreign_output).
    reason = foreign_output(args.out, corpus_identity(args))
    if reason:
        raise SystemExit(reason)
    # ONE WRITER PER OUTPUT DIRECTORY (11/12): two JVMs were alive on the same `curr12chain_0` and the chunk writer's rename would
    # have raced (the class of failure the record already paid for). A lock file with the owner's pid makes the second launch
    # refuse instead of corrupting, and a dead owner's lock is cleared.
    lock_path = os.path.join(args.out, ".run.lock")
    if os.path.exists(lock_path):
        try:
            owner = int(open(lock_path, encoding="utf-8").read().strip() or 0)
        except (ValueError, OSError):
            owner = 0
        alive = False
        if owner:
            listing = subprocess.run(["tasklist", "/FI", "PID eq %d" % owner], capture_output=True, text=True)
            alive = str(owner) in (listing.stdout or "")
        if alive:
            raise SystemExit("%s is being written by pid %d right now - two writers on one chunk name is the rename race this "
                             "record already paid for; wait for it or use another --out" % (args.out, owner))
        print("[GEN] clearing a stale lock from pid %d" % owner, flush=True)
        os.remove(lock_path)
    with open(lock_path, "w", encoding="utf-8") as handle:
        handle.write(str(os.getpid()))
    done = finished_games(args.out, args.games_per_chunk)
    if done:
        remaining = args.games - done
        if remaining <= 0:
            print(f"[GEN] {args.out} already holds {done} games of {args.games}: nothing to generate")
            return
        # A resumed run adds to the existing corpus; the runner's target is a count of games PLAYED, so ask for the remainder
        # (without this, resuming 10 200 of 12 000 generated another full 12 000 - L521).
        print(f"[GEN] resuming: {done} games on disk, generating {remaining} more")
        args.games = remaining
        args.resume = True
    check_space(args.out, args.games, args.megabytes_per_game)


    os.makedirs(args.out, exist_ok=True)
    # THE RECIPE IS RECORDED, not remembered (11/12, L656): `curr11cond` was described in the ledger as "the champion's conditional
    # plan world" while it was that world ALONE at 7.5k games, and `planmix` was the world MERGED with 20k own-play games. A corpus
    # whose generator arguments live only in a shell history cannot be compared with another one.
    flags = json.load(open(os.path.join(args.bundle, "RUN.json"), encoding="utf-8-sig"))["flags"]
    # The recipe is written AFTER the command is built (Review 35, F5): `build_command` rewrites `AGENT:AGENT:1` to
    # `AGENT:AGENT_V2:1` for an opponent bundle, and the recipe recorded the string BEFORE that rewrite - so `cycle3`'s and
    # `cycle4`'s manifests say "AGENT:AGENT:1" while the runs were AGENT:AGENT_V2 (verified in the live JVM and the summary).
    # A reader would conclude the corpora are symmetric; they are not.
    command = build_command(args, flags, classpath())
    recipe_path = os.path.join(args.out, "recipe.json")
    recipe = {"generator": os.path.abspath(args.bundle), "games": args.games, "threads": args.threads,
              "matchups": args.matchups, "max_rows_per_game_type": args.max_rows_per_game_type,
              "megabytes_per_game": args.megabytes_per_game, "seed": args.seed,
              "explore": args.explore, "prefer_cards": args.prefer_cards,
              "prefer_corporation": getattr(args, "prefer_corporation", -1),
              "phase_profile": args.phase_profile, "phase_profile_rate": args.phase_profile_rate,
              "phase_profile_when": args.phase_profile_when, "phase_profile_condition": args.phase_profile_condition,
              "opponent_bundle": args.opponent_bundle, "opponent_code": args.opponent_code,
              "opponent_prefer_phase": args.opponent_prefer_phase,
              "zero": getattr(args, "zero", False), "zero_layout": getattr(args, "zero_layout", ""),
              # The WORLD's rules travel with the corpus (Review 33, finding 14): they arrived through `--set`.
              "set": sorted(getattr(args, "set", []) or [])}
    if getattr(args, "zero", False):
        # A zero run is generated by NOBODY: the bundle supplied the LAYOUT, not the player.
        recipe["layout_source"] = recipe["generator"]
        recipe["generator"] = "zero"
    with open(recipe_path, "w", encoding="utf-8") as handle:
        json.dump(recipe, handle, indent=1)
    print("[GEN] " + " ".join(command[:6]) + " ... " + " ".join(command[-10:]), flush=True)
    try:
        result = subprocess.run(command, cwd=ROOT, text=True, encoding="utf-8", errors="replace")
        return 0 if result.returncode == 0 else 1
    finally:
        if os.path.exists(lock_path):
            os.remove(lock_path)


if __name__ == "__main__":
    sys.exit(main())
