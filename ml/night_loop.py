"""The night: expert iteration that watches itself.

Each iteration plays games with the current policy + critic, packs them, trains the critic (hand identity masked) and the
policy (cross-entropy on the search's choices), then measures. The loop is not allowed to run blind:

* DATA-DRIFT GUARD. The share of "stop" among the BUILD_CARD rows is the canary. In the first manual iterations it fell
  92% -> 63% -> 32% while the player learned to build 24 cards per game (a healthy player builds ~11), i.e. the loop was
  drifting towards "build everything". If the share drops below a floor the next generation adds exploration on
  BUILD_CARD (`-Dares.agent.explore`), so the corpus keeps both outcomes and the critic can see what a decline is worth.
* STAGNATION GUARD. If the best score does not improve for `--patience` iterations, the iteration doubles its games
  (more data for the critic is the only lever that has ever moved value quality) and logs it loudly. Two doublings in a
  row with no gain stops the night early and says so - a night that grinds a plateau is worse than a short honest one.
* DISK GUARD. Corpus on the SSD, raw files deleted as soon as the pack is verified (the pack is the dataset), only the
  last `--keep-packs` packs kept. Models are never deleted.
* Every iteration appends one row to the ledger, so the morning reads one file.

    py -3 ml/night_loop.py --minutes 480 --games 20000
"""
import argparse
import glob
import json
import math
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import action_coverage  # noqa: E402
import bundle_accept  # noqa: E402
ROOT = os.path.dirname(HERE)
CP_FILE = os.path.join(ROOT, "target", "cp.txt")
JAVA = r"C:\Program Files\Java\jdk-25.0.5.0.2\bin\java.exe"
SSD_DATA = "C:/ares/data"
PACK_ROOT = "C:/ares/pack"
RAW_ROOT = "C:/ares/data"
POLICY_ROOT = "D:/ares/runs/policy"
VALUE_ROOT = "D:/ares/runs/value"
LEDGER = "D:/ares/tmp/night_ledger.json"
# The frozen champion the night is judged against. A night used to end in a metric (win rate vs SMART/NETWORK); the ruler
# is a league of past selves (docs/archive/LEAGUE.md), so the last step is a mirror-corrected cell against this bundle.
CHAMPION = "D:/ares/bundles/2026-11-27_five_it1/models"

SEARCH = ["-Dares.agent.search=oneply", "-Dares.agent.search.symmetric=true",
          "-Dares.agent.search.types=BUILD_CARD,DRAFT_CARDS", "-Dares.agent.search.pairs=true"]


def replay_packs(newest, keep):
    """The newest `keep` packs of the same encoder as `newest`, newest first, as a comma list for --packed.

    Training on the newest corpus alone is how a self-play loop loses the styles it abandoned: once a style stops being
    played its data is deleted and nothing pulls the player back (owner's NETWORK, 2026-11-18). Packs of another encoder
    are skipped instead of raising, so a stale pack left on disk cannot stop a night.
    """
    import glob as _glob
    try:
        size = json.load(open(os.path.join(newest, "manifest.json"), encoding="utf-8"))["obsSize"]
    except (OSError, ValueError):
        return newest
    candidates = []
    for path in _glob.glob(os.path.join(PACK_ROOT, "*")):
        if not os.path.isdir(path):
            continue
        try:
            manifest = json.load(open(os.path.join(path, "manifest.json"), encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if manifest.get("obsSize") != size:
            continue
        candidates.append((os.path.getmtime(path), path))
    candidates.sort(reverse=True)
    ordered = [os.path.abspath(newest)]
    for _, path in candidates:
        if len(ordered) >= max(1, keep):
            break
        if os.path.abspath(path) != os.path.abspath(newest):
            ordered.append(os.path.abspath(path))
    return ",".join(ordered)


def search_args(types, critic, phase_critic="", symmetric=True):
    """The search flags for one run. `types` decides which menus the critic ranks - PICK_PHASE included means the critic
    chooses the phase, with `phase_critic` as its own model set (Dares.agent.valueModel.phase)."""
    args = [a for a in SEARCH if not a.startswith("-Dares.agent.search.types=")]
    args.append(f"-Dares.agent.search.types={types}")
    args = [a for a in args if not a.startswith("-Dares.agent.search.symmetric=")]
    args.append(f"-Dares.agent.search.symmetric={'true' if symmetric else 'false'}")
    args.append(f"-Dares.agent.valueModel={critic}")
    if phase_critic:
        args.append(f"-Dares.agent.valueModel.phase={phase_critic}")
    return args


def menu_health(pack):
    """Per-game mulligan discards and the share of games that sell, read straight from the packed corpus."""
    try:
        import mulligan_report
        found = {"mulligan": None, "mulligan_spread": 0, "mulligan_stop": None, "sale": None}
        mulligan = mulligan_report.behaviour(pack, "MULLIGAN")
        if mulligan:
            found["mulligan"] = mulligan["mean_discards_per_game"]
            found["mulligan_spread"] = len(mulligan["by_count"])
            found["mulligan_stop"] = mulligan["stop_share"]
        sale = mulligan_report.behaviour(pack, "SELL_CARDS")
        if sale:
            found["sale"] = sale["games_with_a_discard"]
        return found
    except Exception:  # noqa: BLE001 - a sensor must never stop the night
        return None


def menu_verdict(menus, explore):
    """Why this corpus must not be trained on, from its mulligan and sale behaviour. Empty list = usable.

    A menu that answers the same thing in every game teaches nothing, and self-training cannot notice it on its own: the
    mulligan was declined in 100% of every recorded corpus, and a 30% sale exploration made the generator sell in 89.7% of
    games, which collapsed that iteration to 43.1%. Both checks read the measured numbers, not the flags that were asked
    for - a flag the generator ignores looks exactly like a menu that learned to decline.
    """
    reasons = []
    spec = (explore or "").upper()
    if not menus:
        return reasons
    mulligan = menus.get("mulligan")
    if "MULLIGAN" in spec and mulligan is not None:
        if mulligan < 1.0:
            reasons.append(f"MULLIGAN: the exploration did not reach the rows ({mulligan:.2f} discards per game)")
        if (menus.get("mulligan_spread") or 0) < 2:
            reasons.append("MULLIGAN: every game discarded the same number of cards, so the count does not follow the hand")
    sale = menus.get("sale")
    if "SELL_CARDS" in spec and sale is not None and sale > 0.60:
        reasons.append(f"SELL_CARDS: the exploration sells in {100 * sale:.0f}% of games "
                       f"(measured collapse: 89.7% -> 43.1%)")
    return reasons


def parse_explore(spec):
    """{TYPE: rate} from a "--explore" spec. Unknown shapes are kept as written, so nothing is silently lost."""
    found = {}
    for part in (spec or "").split(","):
        part = part.strip()
        if not part:
            continue
        name, _, rate = part.partition(":")
        try:
            found[name.strip().upper()] = float(rate) if rate else 0.0
        except ValueError:
            found[name.strip().upper()] = 0.0
    return found


def spec_of(found):
    return ",".join(f"{name}:{rate:g}" for name, rate in found.items() if rate > 0)


def drop_explore(spec, names):
    """The exploration spec without the given types. Used when one flag produced a collapsed corpus.

    Why: the gate could otherwise loop. A blocked iteration skipped training, the coverage detector saw the same collapsed
    menu again, added the same exploration, and the night would repeat the block until the budget ran out - the exact
    "grinding without learning" the owner forbade. Dropping the flag means the next corpus is generated without it.
    """
    keep = [part for part in (spec or "").split(",") if part and part.split(":")[0].strip().upper() not in names]
    return ",".join(keep)


def phase_flags(shares, min_entropy=0.92, min_share=0.10):
    """Why the phase mix of a corpus is collapsed. Empty list = diverse.

    The owner's diagnosis (19/11) of the 73% player: "you collapsed into a phase-3 fighter". It was true and nothing in the
    loop could see it - `action_coverage` measures the options INSIDE a decision, not the share of a decision's own answers,
    so a player that picks phase 3 in 40% of turns and phase 1 in 9% looks perfectly covered.

    The measure is CONCENTRATION, not a single max: a share of 40% is not pathological by itself (the champion picked
    26/21/23/15/15), but a plan that is 40% one phase and 9% another has lost its alternative. Relative entropy against the
    uniform mix of the phases actually present catches that; a phase below `min_share` is named separately because "almost
    absent" is what the owner saw at the table (phase 1 at 8%).
    """
    reasons = []
    if not shares:
        return reasons
    total = sum(shares.values()) or 1
    shares = {phase: count / total for phase, count in shares.items() if count > 0}
    if len(shares) < 2:
        return [f"PHASE {next(iter(shares))} takes every pick"]
    entropy = -sum(share * math.log(share) for share in shares.values())
    ceiling = math.log(len(shares))
    if ceiling > 0 and entropy / ceiling < min_entropy:
        named = " ".join(f"P{phase}:{100 * share:.0f}%" for phase, share in sorted(shares.items()))
        reasons.append(f"the plan is concentrated ({named}; entropy {entropy / ceiling:.2f} of the maximum)")
    for phase in range(1, 6):
        share = shares.get(phase, 0.0)
        if share < min_share:
            reasons.append(f"PHASE {phase} is almost never picked ({100 * share:.1f}%)")
    return reasons


def phase_shares(pack):
    """{phase: picks} from a packed corpus, or None when the pack has no PICK_PHASE."""
    try:
        import phase_mix
        phases = phase_mix.mix_from_pack(pack)
        counts = {}
        for value in phases.tolist():
            counts[int(value)] = counts.get(int(value), 0) + 1
        return counts
    except Exception:  # noqa: BLE001 - a sensor must never stop the night
        return None


def catastrophic(best, score, drop):
    """True when a single iteration is so far below the best that the configuration is broken, not noisy.

    Why a separate rule (owner, 2026-11-18): the night of 18/11 produced 43.1% against a best of 60.1%, and the loop logged
    "REGRESSION 1/2" and carried on with the same configuration - it would have repeated it until the budget ran out. A drop
    that large cannot be noise (the iteration-to-iteration spread is +-3 points), so the run stops, keeps every artifact and
    says which knobs had changed.
    """
    if score is None or best is None:
        return False
    return (best - score) > drop


def config_summary(args):
    """The knobs that change what a score means - logged at the start and inside the abort message."""
    types = args.types.split(",")
    shown = f"{len(types)} menus" if len(types) > 3 else args.types
    return (f"types={shown}"
            f" sym_gen={bool(args.generation_symmetric)}"
            f" afterstates={bool(args.record_afterstates)}/{bool(args.critic_afterstates)}"
            f" replay={args.replay_packs}{'+policy' if args.policy_replay else ''}"
            f" phase={args.phase_critic_model or ('new' if args.phase_critic else 'policy')}"
            f"{'+rollout' if args.phase_playout else ''}"
            f" adv={bool(args.policy_adv)} explore='{args.explore}' rows={args.rows_per_type}")


def log(message):
    print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


def classpath():
    with open(CP_FILE, encoding="utf-8") as f:
        return "target/classes;" + f.read().strip()


def chunks_on_disk(out):
    """How many finished chunks a raw directory holds: ONE type's files, not "*.ares".

    Why: `glob("*.ares")` counts the TYPE files of a chunk (16 of them), so the loop believed 16 chunks were done after the first
    one, computed 4 000 games instead of 250, skipped the training and finished the night (19/11, 22:03). A chunk of every type
    is written together, so PICK_PHASE's count is the chunk count.
    """
    return len(glob.glob(os.path.join(out, "PICK_PHASE.*.ares")))


def should_restart(code, done, wanted):
    """Whether a generated chunk must be followed by another run.

    Why: the rollouts (`phasePlayout`, `playout=MULLIGAN`) make the self-play JVM grow past any heap every ~250 games and exit
    with code 6 ("OUT OF MEMORY: the self-play JVM exits with code 6 so the pipeline can restart it after the finished
    chunks"). The finished chunks are on disk, so the honest reaction is to continue from them, not to throw the corpus away -
    measured 19/11: two 2000-game runs died at 93 and 252 games.
    """
    if done >= wanted:
        return False
    return code in (0, 6)


def play(out, games, policy, critic, threads, explore, matchups, types, rows_per_type=8, phase_critic="", timeout=0,
         generation_symmetric=False, afterstates=False, prefer_phase="", prefer_phase_rate=0.5):
    """Generates one corpus. The wall-clock limit scales with the games: the fixed 7200 s was measured on three ranked
    menus, and eight menus (standard projects, blue actions, the sell menus) generate at 2.6 games/s instead of ~5, so a
    20 000-game corpus needs ~2 h 10 m - the night of 18/11 lost two hours to exactly that timeout, with the corpus at
    18 772 of 20 000."""
    timeout = max(timeout, int(games * 5) + 600)
    os.makedirs(out, exist_ok=True)
    args = [JAVA, "-Xmx10g"] + search_args(types, critic, phase_critic, symmetric=generation_symmetric)
    if afterstates:
        # The state one action AFTER a decision is what a critic needs to answer "act or stop": without it,
        # V(state) and V(after the action) are on different scales and the comparison is meaningless (measured 2.88% on
        # fullTypes). The per-type row cap keeps this to at most 8 afterstate rows per game.
        args.append("-Dares.agent.afterstates=true")
    if explore:
        args.append(f"-Dares.agent.explore={explore}")
    if prefer_phase:
        # A PLAN-WORLD corpus (owner, 01/12): the generator leans to the profile at a rate, so the games contain that
        # world and the policy can learn it. Nothing about the profile is in the observation, so at play the player must
        # have learned it - that is what makes the cell a test of the plan and not of the flag (L418).
        args.append(f"-Dares.agent.preferPhase={prefer_phase}")
        args.append(f"-Dares.agent.preferPhaseRate={prefer_phase_rate}")
    chunk = min(250, games)
    args += ["-cp", classpath(), "com.terraforming.ares.selfplay.SelfPlayMain", "--mode", "play",
             "--out", out, "--threads", str(threads), "--games-per-chunk", str(chunk),
             "--count-chunks-from", out,
             "--matchups", matchups, "--max-rows-per-game-type", str(rows_per_type),
             "--models", policy]
    started = time.time()
    log_path = out.rstrip("/\\") + ".play.log"
    # Chunked and restarted: a rollout-heavy generator dies on memory every few hundred games, and the finished chunks are
    # the expensive artifact. `--count-chunks-from` makes the numbering continue instead of overwriting chunk 1.
    played_total = 0
    result = None
    with open(log_path, "w", encoding="utf-8") as sink:
        while True:
            left = games - played_total
            if left <= 0:
                break
            run_args = args + ["--games", str(min(chunk, left))]
            result = subprocess.run(run_args, stdout=sink, stderr=subprocess.STDOUT, timeout=timeout)
            # ONE TYPE's files = one chunk. Counting "*.ares" counts the TYPE files of a chunk (16 of them), so the loop
            # believed 16 chunks were done after the first one, skipped the training and finished the night (19/11, 22:03).
            played_total = chunks_on_disk(out) * chunk
            if not should_restart(result.returncode, played_total, games):
                break
            log(f"generation: {played_total}/{games} games on disk after exit {result.returncode}; continuing from the "
                f"finished chunks")
    seconds = time.time() - started
    summary = {}
    try:
        with open(log_path, encoding="utf-8", errors="ignore") as f:
            for line in f:
                if '"gamesPlayed"' in line:
                    summary = json.loads(line[line.index("{"):])
    except (OSError, ValueError):
        pass
    # The summary belongs to the LAST chunk run (250 games), not to the corpus: report the corpus. Without this the caller's
    # "played < games * 0.5" check threw away a complete 10 000-game night at 00:49 ("played 250 games in 165.1 min").
    if played_total > 0:
        summary["gamesPlayed"] = max(int(summary.get("gamesPlayed") or 0), played_total)
    return result.returncode, seconds, summary


def run(cmd, log_path, timeout=7200, quiet=False):
    with open(log_path, "w", encoding="utf-8") as sink:
        result = subprocess.run(cmd, stdout=sink, stderr=subprocess.STDOUT, timeout=timeout)
    return result.returncode


def tail(path, count=6):
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            return "".join(f.readlines()[-count:])
    except OSError:
        return ""


def number_in(path, key):
    """First number that follows "key": in the tool output (a JSON blob may be nested or preceded by log lines)."""
    import re
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            match = re.search(r'"' + re.escape(key) + r'"\s*:\s*(-?[0-9.]+)', f.read())
        return float(match.group(1)) if match else None
    except OSError:
        return None


def phases_of(path):
    """{"1 build green": 0.11, ...} from the profile log: the phase the player calls, as a share of its picks.

    The owner's hypothesis (2026-11-17): calling phase 4 often hands the opponent production, and rarely calling 5 leaves us
    with a poor hand. Both are visible here, and this is the instrument that has to be checked every iteration.
    """
    import re
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            text = f.read()
        block = text[text.index('"phases"'):]
        return {name: float(value) for name, value in re.findall(r'"([1-5] [a-z/ ]+)":\s*([0-9.]+)', block)}
    except (OSError, ValueError):
        return {}


# Measured on this machine: a 20 000-game corpus writes 27 GB of raw chunks (1.35 MB per game, the candidate padding
# dominates), and its pack is ~0.39 MB per game. A run that asks for both on the SSD without planning overfills it.
RAW_GB_PER_GAME = 27.0 / 20_000
PACK_GB_PER_GAME = 15.4 / 40_000


def choose_disk(games, slow_root, fast_root, reserve_gb=25.0):
    """Where the raw corpus goes: the SSD when it fits with its pack and a reserve, else the HDD."""
    need = games * (RAW_GB_PER_GAME + PACK_GB_PER_GAME) + reserve_gb
    fast_free = free_gb("C:/")
    if fast_free >= need:
        return fast_root, f"raw+pack need {need:.0f} GB, C: has {fast_free:.0f} free"
    return slow_root, (f"raw+pack need {need:.0f} GB, C: has only {fast_free:.0f} free -> the raw corpus goes to the HDD "
                       f"(the pack stays on the SSD)")


def free_gb(path):
    import ctypes
    free = ctypes.c_ulonglong(0)
    ctypes.windll.kernel32.GetDiskFreeSpaceExW(ctypes.c_wchar_p(path), None, None, ctypes.byref(free))
    return free.value / 2 ** 30


def folder_gb(path):
    total = 0
    for root, _, files in os.walk(path):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(root, name))
            except OSError:
                pass
    return total / 2 ** 30


def prune(keep_packs):
    """Delete packs beyond `keep_packs`, newest kept. Never call it below the replay set."""
    packs = sorted(glob.glob(os.path.join(PACK_ROOT, "*")), key=os.path.getmtime, reverse=True)
    removed = []
    for path in packs[keep_packs:]:
        if os.path.isdir(path):
            shutil.rmtree(path, ignore_errors=True)
            removed.append(os.path.basename(path))
    return removed


def reclaim(wanted_gb, min_packs):
    """Free space WITHOUT touching the replay set (owner, 2026-11-18).

    A raw corpus whose pack exists is redundant - the pack is the dataset, and the loop deletes the raw after a verified
    pack anyway - so it goes first, newest first. Packs are cut only beyond `min_packs` = the newest pack plus the replay
    set, so a disk guard can never destroy the anti-narrowing buffer. Every deletion is logged with its size.
    """
    freed, removed = 0.0, []
    if wanted_gb <= 0:
        return freed, removed
    raws = sorted(glob.glob(os.path.join(RAW_ROOT, "*")), key=os.path.getmtime, reverse=True)
    for path in raws:
        if not os.path.isdir(path):
            continue
        name = os.path.basename(path)
        if not os.path.isdir(os.path.join(PACK_ROOT, name)):
            continue  # no pack: the only copy of that corpus, never deleted here
        size = folder_gb(path)
        shutil.rmtree(path, ignore_errors=True)
        freed += size
        removed.append(f"raw {name} {size:.1f}G")
        if freed >= wanted_gb:
            return freed, removed
    packs = sorted(glob.glob(os.path.join(PACK_ROOT, "*")), key=os.path.getmtime, reverse=True)
    for path in packs[max(1, min_packs):]:
        if not os.path.isdir(path):
            continue
        size = folder_gb(path)
        shutil.rmtree(path, ignore_errors=True)
        freed += size
        removed.append(f"pack {os.path.basename(path)} {size:.1f}G")
        if freed >= wanted_gb:
            break
    return freed, removed


def measure(policy, critic, games, out_dir, pack, types, phase_critic=""):
    """The acceptance instruments in order: argmax, profile, and only then the score."""
    argmax = os.path.join(out_dir, "argmax.json")
    stop_share = None
    try:
        with open(argmax, "w", encoding="utf-8") as sink:
            subprocess.run([sys.executable, os.path.join(HERE, "policy_argmax.py"), policy, pack, "BUILD_CARD"],
                           stdout=sink, stderr=subprocess.STDOUT, timeout=1800)
        stop_share = number_in(argmax, "argmax_stop_share")
    except (OSError, subprocess.SubprocessError):
        pass
    profile = os.path.join(out_dir, "profile.log")
    # The profile must describe the player that is being measured: without the phase model it is a different player, and the
    # acceptance gate would be looking at the wrong one (found 19/11, when the phase critic turned out to be worth 4 points).
    profile_args = [sys.executable, os.path.join(HERE, "check_player.py"), "--model", policy, "--games", "60",
                    "--opponent", "SMART", "--no-references", "--search", "--value-model", critic]
    if phase_critic:
        profile_args += ["--phase-search", "--phase-value-model", phase_critic]
    subprocess.run(profile_args,
                   stdout=open(profile, "w", encoding="utf-8"), stderr=subprocess.STDOUT, timeout=3600)
    builds = number_in(profile, "builds_per_game")
    phases = phases_of(profile)
    def versus(opponent, count, label):
        path = os.path.join(out_dir, f"compare_{label}.json")
        args = [JAVA, "-Xmx10g"] + search_args(types, critic, phase_critic) + [
            "-cp", classpath(), "com.terraforming.ares.selfplay.SelfPlayMain", "--mode", "compare", "--a", "AGENT",
            "--b", opponent, "--games", str(count), "--concurrency", "14", "--out", path, "--models", policy]
        with open(os.path.join(out_dir, f"compare_{label}.log"), "w", encoding="utf-8") as sink:
            subprocess.run(args, stdout=sink, stderr=subprocess.STDOUT, timeout=7200)
        try:
            with open(path, encoding="utf-8") as f:
                blob = json.load(f)
            return blob.get("aScore"), [blob.get("aScoreCi95Low"), blob.get("aScoreCi95High")]
        except (OSError, ValueError):
            return None, None

    # The benchmark (SMART) and the floor (RANDOM). The night of 16/11 produced a player at 10.9% vs SMART and 53% vs
    # RANDOM - a specialist that only ever played against a copy of itself - so both numbers are recorded from now on.
    # Card quality: printed points per game and cards built, ours against the opponent. The exchange of 2026-11-17 showed
    # that the money engine is universal (the end-of-round sale raises ~110 MC per game for everyone) and the difference is
    # what the money buys: our card is worth 0.25 printed points, SMART's 0.52. The scorecard is the instrument.
    scorecard = os.path.join(out_dir, "scorecard.json")
    card_points = cards_built = opponent_card_points = opponent_cards = None
    try:
        scorecard_args = [JAVA, "-Xmx8g"] + search_args(types, critic, phase_critic) + [
            "-cp", classpath(), "com.terraforming.ares.selfplay.SelfPlayMain", "--mode", "scorecard", "--a", "AGENT",
            "--b", "SMART", "--games", "60", "--concurrency", "10", "--out", scorecard, "--models", policy]
        with open(os.path.join(out_dir, "scorecard.log"), "w", encoding="utf-8") as sink:
            subprocess.run(scorecard_args, stdout=sink, stderr=subprocess.STDOUT, timeout=3600)
        with open(scorecard, encoding="utf-8") as f:
            blob = json.load(f)
        card_points = blob.get("aPrintedPointsPerGame")
        opponent_card_points = blob.get("bPrintedPointsPerGame")
        cards_built = sum(blob.get("aCards", {}).values())
        opponent_cards = sum(blob.get("bCards", {}).values())
    except (OSError, ValueError, subprocess.SubprocessError):
        pass

    score, ci = versus("SMART", games, "smart")
    random_score, random_ci = versus("RANDOM", max(500, games // 2), "random")
    # NETWORK is the second absolute benchmark, and the acceptance rule reads the WORST of them, not the best: a candidate
    # that wins against the hand-written SMART while losing ground against NETWORK is specialising.
    network_score, network_ci = versus("NETWORK", max(300, games // 4), "network")
    worst = min([value for value in (score, random_score, network_score) if value is not None], default=None)
    return {"stop_share": stop_share, "builds_per_game": builds, "phases": phases, "score": score, "ci": ci,
            "score_random": random_score, "ci_random": random_ci,
            "score_network": network_score, "ci_network": network_ci, "worst_benchmark": worst,
            "games": games,
            "card_points": card_points, "opponent_card_points": opponent_card_points,
            "cards": cards_built, "opponent_cards": opponent_cards}


def policy_training_args(pack, out, previous, args):
    """The policy command of one iteration: fine-tuning the CURRENT policy on the new corpus, not a from-scratch model.

    The deployed champion is a chain: its `ce_metrics.json` records `prev: 1120_clean5000`, i.e. every iteration warm-starts
    from its predecessor, and HANDOFF ("the ladder is fine-tuning, not from-scratch training") says the same. This loop
    used to drop `--prev`, so each iteration threw the previous policy away and trained a fresh one on one 20k corpus -
    which is exactly the recipe that measured 47.0 against a base of 49.9 (L200, "expert iteration does not transfer the
    search"). `--no-policy-prev` keeps the old behaviour as an ablation, and the flag is in every log.
    """
    command = [sys.executable, os.path.join(HERE, "train_policy_ce.py"), "--packed", pack, "--out", out,
               "--epochs", str(args.epochs_policy), "--entropy", str(args.entropy),
               "--adv-weight-clip", args.adv_weight_clip]
    if previous and not getattr(args, "no_policy_prev", False):
        command += ["--prev", previous]
    return command


def champion_parts(root):
    """The deployed bundle's pieces: policy heads, the value trio, the phase and mulligan critics."""
    policy = os.path.join(root, "policy")
    values = ",".join(path for path in (os.path.join(root, f"value_{index}") for index in (1, 2, 3))
                      if os.path.isdir(path))
    return policy, values, os.path.join(root, "phase"), os.path.join(root, "mulligan")


def league_verdict(policy, critic, out_dir, types, games, mirror_games=0, champion=CHAMPION, phase_critic=""):
    """The night's last step: the best bundle against the frozen champion, by the A/B SWAP.

    The candidate plays BOTH seats (forward and backward), so the seat effect cancels instead of being estimated. A
    measured mirror is only a diagnostic: on 01/12 subtracting a 500-game mirror's point estimate turned "no evidence"
    into "ACCEPT" by hiding the mirror's own 2.2-point standard error (bundle_accept.swapped).

    Both seats run the same search and the same PHASE/mulligan critics (those two are global properties, not per-seat), so
    the cell isolates the policy + value pair - what the night actually changed.
    """
    champ_policy, champ_values, champ_phase, champ_mulligan = champion_parts(champion)
    if not (os.path.isdir(champ_policy) and champ_values):
        log(f"league verdict skipped: no champion bundle at {champion}")
        return None
    os.makedirs(out_dir, exist_ok=True)

    def cell(a_policy, a_value, b_policy, b_value, count, label):
        path = os.path.join(out_dir, f"league_{label}.json")
        flags = [f for f in search_args(types, a_value, phase_critic) if not f.startswith("-Dares.agent.valueModel.phase=")]
        if os.path.isdir(champ_phase):
            flags.append(f"-Dares.agent.valueModel.phase={champ_phase}")
        if os.path.isdir(champ_mulligan):
            flags.append(f"-Dares.agent.valueModel.mulligan={champ_mulligan}")
        flags.append(f"-Dares.agent.valueModel2={b_value}")
        command = [JAVA, "-Xmx10g"] + flags + [
            "-cp", classpath(), "com.terraforming.ares.selfplay.SelfPlayMain", "--mode", "compare",
            "--a", "AGENT", "--b", "AGENT_V2", "--games", str(count), "--concurrency", "14",
            "--out", path, "--models", a_policy]
        log(f"league {label}: {count} games, {os.path.basename(a_policy)} vs {os.path.basename(b_policy)}")
        with open(os.path.join(out_dir, f"league_{label}.log"), "w", encoding="utf-8") as sink:
            subprocess.run(command, stdout=sink, stderr=subprocess.STDOUT, timeout=14400)
        try:
            with open(path, encoding="utf-8") as handle:
                return json.load(handle)
        except (OSError, ValueError):
            log(f"league {label}: no result (see {os.path.join(out_dir, f'league_{label}.log')})")
            return None

    forward = cell(policy, critic, champ_policy, champ_values, games, "forward")
    if forward is None:
        return None
    backward = cell(champ_policy, champ_values, policy, critic, games, "backward")
    if backward is None:
        return None
    reading = bundle_accept.swapped(forward, backward)
    mirror = None
    if mirror_games:
        mirror = cell(policy, critic, policy, critic, mirror_games, "mirror")
    verdict = {"champion": champion, "policy": policy, "critic": critic, "types": types,
               "forward": forward, "backward": backward, "mirror": mirror, **reading,
               "time": time.strftime("%Y-%m-%dT%H:%M:%S")}
    json.dump(verdict, open(os.path.join(out_dir, "verdict.json"), "w", encoding="utf-8"), indent=1)
    low, high = reading["ci"]
    log(f"league verdict: as A {reading['as_a'] * 100:.1f}%, as B {reading['as_b'] * 100:.1f}% -> swapped "
        f"{reading['score'] * 100:.1f}% [{low * 100:.1f}, {high * 100:.1f}] -> {reading['verdict']}")
    return verdict


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--minutes", type=int, default=480)
    parser.add_argument("--games", type=int, default=20000)
    parser.add_argument("--threads", type=int, default=14)
    parser.add_argument("--epochs-critic", type=int, default=4)
    parser.add_argument("--epochs-policy", type=int, default=3)
    parser.add_argument("--critics", type=int, default=3,
                        help="critics trained per iteration; the search averages them (ensemble_check.py measured 10.28%% "
                             "against 8.63%% for one, 10 000 games, disjoint intervals)")
    parser.add_argument("--patience", type=int, default=3)
    parser.add_argument("--abort-drop", type=float, default=0.06,
                        help="stop the night when ONE iteration is this far below the best (0.06 = 6 points). The measured "
                             "iteration-to-iteration spread is +-3 points, so a drop this large is a broken configuration "
                             "and repeating it wastes the night.")
    parser.add_argument("--max-flat", type=int, default=8,
                        help="stop when the best score has not improved for this many iterations, whatever the lever list "
                             "says: a night that grinds the same win rate is worse than a short honest one")
    parser.add_argument("--phase-entropy-min", type=float, default=0.92,
                        help="relative entropy of the phase mix below this is a collapsed plan; exploration for PICK_PHASE "
                             "is added for one generation (owner, 19/11: the 73%% player is a phase-3 fighter)")
    parser.add_argument("--phase-share-min", type=float, default=0.10,
                        help="a phase picked less than this is nearly absent from the corpus (phase 1 was at 8%%)")
    parser.add_argument("--auto-explore-rate", type=float, default=0.60,
                        help="rate injected for a menu the coverage detector flags, for ONE generation only. Measured "
                             "19/11: a 0.60 injection left in the spec for every later iteration (COLLECT_INCOME) took the "
                             "night from 63.5%% to 53.0%% - the fix is the rate AND that the injection is not cumulative")
    parser.add_argument("--phase-playout", action="store_true",
                        help="score the phase pick by playing the round out and reading V at the next pick, instead of V at "
                             "the phase's opening gift. Measured 19/11: 72.82%% vs SMART against 66.87%% without it, on the "
                             "same policy and critics")
    parser.add_argument("--rows-per-type", type=int, default=8,
                        help="cap on recorded decisions per type per game. The mulligan needs >= 11: a 10-card hand makes "
                             "up to 10 discards plus the stop, and the cap SAMPLES uniformly, so at 8 the stop row of the "
                             "longest games is dropped at random - a silent distortion of exactly the menu we are teaching")
    parser.add_argument("--keep-packs", type=int, default=3)
    parser.add_argument("--record-afterstates", action="store_true",
                        help="record the state one action after each decision (AFTERSTATE rows). Required before a critic "
                             "can be trusted with the act-vs-stop gate: without those rows V(state) and V(after the "
                             "action) live on different scales. The row cap keeps it to <= 8 extra rows per game.")
    parser.add_argument("--critic-afterstates", action="store_true",
                        help="train the critic on AFTERSTATE rows as well (train_value --include-afterstates).")
    parser.add_argument("--generation-symmetric", action="store_true",
                        help="score the opponent's public view while GENERATING too. Measured 18/11: with it the player is "
                             "63.9%% vs SMART at 2.83 games/s, without it 59.7%% at 4.43 games/s (+56%% corpus per night). "
                             "The measurement stage always keeps it, so a weaker generator does not flatter the bundle.")
    parser.add_argument("--policy-replay", action="store_true",
                        help="also train the POLICY on the replay set, by merging the packs into one first "
                             "(ml/pack_merge.py). The merge costs a few minutes and ~15 GiB of temporary disk.")
    parser.add_argument("--replay-packs", type=int, default=2,
                        help="train on the newest pack plus this many older ones of the same encoder (the anti-narrowing "
                             "replay). 1 = newest only, which is the old behaviour.")
    parser.add_argument("--stop-share-floor", type=float, default=0.18)
    parser.add_argument("--coverage-baseline", default="",
                        help="coverage json to compare the first iteration against (ml/action_coverage.py --out)")
    parser.add_argument("--coverage-floor", type=float, default=0.10)
    parser.add_argument("--regret-every", type=int, default=3,
                        help="every K iterations run the counterfactual regret report on the phase decision (ml/regret_report.py): "
                             "chosen share against best-by-rollout share, i.e. over- and under-use measured by the engine")
    parser.add_argument("--regret-positions", type=int, default=40)
    parser.add_argument("--auto-levers", action="store_true", default=True,
                        help="on a plateau, climb the lever list (docs/archive/AUDIT.md) instead of only enlarging the corpus")
    parser.add_argument("--value-scale", choices=("mean", "max", "max99"), default="max99",
                        help="how the critic scales the observation (ml/train_value.py --scale). Recorded in every ledger "
                             "row, because changing it mid-run silently confounds the comparison")
    parser.add_argument("--value-clip", type=float, default=40.0,
                        help="the clamp for --value-scale mean; ignored by max/max99, which export no clamp")
    parser.add_argument("--entropy", type=float, default=0.01,
                        help="entropy bonus on the policy (0 = off): without it the trainer sharpens the policy onto one "
                             "option every iteration, which is how phase 5 fell to 2%")
    parser.add_argument("--adv-weight-clip", default="0.2,3.0")
    parser.add_argument("--policy-adv", action="store_true",
                        help="weight the policy's rows by outcome - V(s) of the first new critic (train_policy_ce "
                             "--adv-value-model). Off by default because it is a real change of the objective: without it "
                             "an explored row teaches the policy the random action that was taken, which is why exploring a "
                             "collapsed menu (the mulligan) was never safe before.")
    parser.add_argument("--coverage-drop", type=float, default=0.05)
    parser.add_argument("--explore", default="BUILD_CARD:0.15")
    parser.add_argument("--names", default="D:/ares/tmp/names_now.json")
    parser.add_argument("--types", default="BUILD_CARD,DRAFT_CARDS",
                        help="menus the critic ranks. Add PICK_PHASE to let the critic choose the phase - the policy alone "
                             "never calls phase 5 (0% of its picks, and no phase-5 row exists in the corpus)")
    parser.add_argument("--phase-critic-model", default="",
                        help="a FIXED model for the phase pick, instead of the iteration's first new critic. Measured 19/11: "
                             "the same policy and card critics score 63.5%% with the new phase critic and 66.8%% with the "
                             "champion's; the nightly critics pick phases 2 and 3 in 88%% of turns against the champion's "
                             "26/21/23/15/15, so the phase head of a fresh critic is not interchangeable with a good one")
    parser.add_argument("--phase-critic", action="store_true",
                        help="use the first critic of the ensemble as the phase-pick model (Dares.agent.valueModel.phase)")
    parser.add_argument("--matchups", default="AGENT:AGENT:0.85,AGENT:RANDOM:0.15",
                        help="opponents of the training games. 85%% mirror matches taught a player that beats a copy of "
                             "itself: 10.89%% vs SMART but only 53%% vs RANDOM (measured 2026-11-17)")
    parser.add_argument("--seed-policy", default="D:/ares/runs/policy/boot3")
    parser.add_argument("--no-policy-prev", action="store_true",
                        help="ablation: train each iteration's policy FROM SCRATCH instead of warm-starting the current "
                             "one. The deployed champion is a fine-tuning chain (its ce_metrics records prev=...), and the "
                             "from-scratch recipe is the one that measured 47.0 against a base of 49.9 (L200)")
    parser.add_argument("--prefer-phase", default="",
                        help="a PLAN WORLD: the generator leans to this phase profile (e.g. '5,1,2' = draft, then build, "
                             "then blue) at --prefer-phase-rate. The plan then has to be learned - nothing about it is in "
                             "the observation (L418)")
    parser.add_argument("--prefer-phase-rate", type=float, default=0.5,
                        help="how often the profile fires in generation (1 = compulsion, which starves the economy)")
    parser.add_argument("--seed-critic", default="D:/ares/runs/value/v_boot3_mask")
    parser.add_argument("--champion", default=CHAMPION,
                        help="the frozen bundle the night is judged against (mirror-corrected cell, the league's ruler)")
    parser.add_argument("--league-games", type=int, default=2000,
                        help="games PER DIRECTION of the A/B swap, i.e. 4 000 played. The candidate plays both seats, so "
                             "the seat effect cancels and the interval is half as wide as a mirror-corrected cell's for "
                             "the same games (measured 01/12: a 500-game mirror hid its own 2.2-point error and turned "
                             "no evidence into an ACCEPT)")
    parser.add_argument("--league-mirror", type=int, default=0,
                        help="optional diagnostic mirror (games); it does NOT enter the verdict, the swap does")
    parser.add_argument("--no-league-verdict", action="store_true",
                        help="skip the final cell (for a night that is stopped early by hand)")
    parser.add_argument("--smoke", action="store_true", help="one tiny iteration, to check the plumbing")
    args = parser.parse_args()
    if args.phase_playout:
        # SEARCH is the list every play/measure call builds its flags from, so one append reaches generation, the profile
        # check, the benchmarks and the regret report without threading a parameter through five signatures.
        if "-Dares.agent.search.phasePlayout=true" not in SEARCH:
            SEARCH.append("-Dares.agent.search.phasePlayout=true")
    if args.explore.strip().lower() in ("", "none", "off"):
        args.explore = ""
        log("exploration off: the corpus is generated by the player as it plays; the coverage guard adds a type only when a "
            "collapse is measured, because eight explored types at once cost the critic its card signal (0.074 against 0.189)")
    # The spec has two parts: what the run asked for (kept) and what the coverage detector injects (one generation only).
    # Merging the two was the 19/11 failure: an injected 0.60 stayed for every later corpus.
    base_explore = parse_explore(args.explore)
    auto_explore = {}
    if args.smoke:
        args.games, args.minutes, args.patience = 400, 30, 99

    os.makedirs(os.path.dirname(LEDGER), exist_ok=True)
    ledger = []
    if os.path.exists(LEDGER):
        try:
            ledger = json.load(open(LEDGER, encoding="utf-8"))
        except ValueError:
            ledger = []
    started = time.time()
    # Every artifact carries the run tag. Without it, a second run reuses "night01", "night02", ... and overwrites the
    # previous run's models - which happened on 2026-11-17: the 10.89% bundle was replaced by the next run's iteration 2.
    run_tag = time.strftime("%m%d-%H%M")
    policy, critic = args.seed_policy, args.seed_critic
    best = max([row.get("score") or 0 for row in ledger], default=0.0)
    best_policy, best_critic = policy, critic
    best_iteration = 0
    best_random = None
    flat = regressed = no_progress = 0
    tried = []
    games = args.games
    log(f"night starts: policy {policy}, critic {critic}, {games} games per iteration, "
        f"budget {args.minutes} min, best so far {best:.3f}")
    log(f"configuration: {config_summary(args)}")

    prev_name = ""
    def double_corpus():
        nonlocal games
        games *= 2
        return f"corpus {games // 2} -> {games} games per iteration (more data for the critic)"

    def more_entropy():
        args.entropy = min(0.05, (args.entropy or 0.01) * 2)
        return f"policy entropy {args.entropy:.3f} (the trainer must not sharpen onto one option)"

    def more_exploration():
        # Edits the BASE spec: args.explore is recomputed from base + auto at the top of every iteration, so writing it
        # here would be silently discarded (and writing it in one place only was how the 19/11 spec drifted).
        if not base_explore:
            base_explore["BUILD_CARD"] = 0.60
        for name in list(base_explore):
            base_explore[name] = max(base_explore[name], 0.60)
        return f"exploration {spec_of(base_explore)} (keep the alternatives in the corpus)"

    def search_more_types():
        args.types = args.types + ",STANDARD_ACTION"
        return f"the critic now ranks {args.types} (let value decide one more menu)"

    ladder = {"corpus": double_corpus, "entropy": more_entropy, "explore": more_exploration,
              "types": search_more_types}
    used = set()

    def choose_lever(row, levers):
        """The lever whose hypothesis matches the symptom: a collapse is cured by exploration, a policy that sharpens onto
        one option by entropy, a critic that lacks data by a bigger corpus. A fixed order tries the wrong thing first."""
        order = []
        if row.get("collapses"):
            order.append("explore")
        stop_share = row.get("stop_share")
        if stop_share is not None and (stop_share < 0.05 or stop_share > 0.95):
            order.append("entropy")
        order += ["corpus", "entropy", "explore", "types"]
        for name in order:
            if name not in used:
                used.add(name)
                return levers[name]
        return None

    while time.time() - started < args.minutes * 60:
        index = len(ledger) + 1
        name = f"{run_tag}_{index:02d}"
        data_root, why = choose_disk(games, "D:/ares/data", SSD_DATA)
        raw = f"{data_root}/{name}"
        log(f"storage: {why}")
        pack = f"{PACK_ROOT}/{name}"
        out_dir = f"D:/ares/tmp/{name}"
        os.makedirs(out_dir, exist_ok=True)
        args.explore = spec_of({**base_explore, **auto_explore})
        log(f"=== iteration {index}: {games} games, explore '{args.explore}'")

        min_packs = max(1, args.replay_packs + 1)
        if free_gb("C:/") < 60:
            before = free_gb("C:/")
            freed, removed = reclaim(60 - before, min_packs)
            log(f"disk low on C: ({before:.0f} GB free) - reclaimed {freed:.1f} GB "
                f"(the replay keeps {min_packs} packs): {removed}")
        if os.path.isdir(raw):
            shutil.rmtree(raw, ignore_errors=True)

        if args.phase_critic_model:
            phase_critic = args.phase_critic_model
        else:
            phase_critic = (critic.split(",")[0] if isinstance(critic, str) else critic[0]) if args.phase_critic else ""
        code, seconds, summary = play(raw, games, policy, critic, args.threads, args.explore, args.matchups,
                                      args.types, phase_critic=phase_critic,
                                      generation_symmetric=args.generation_symmetric,
                                      afterstates=args.record_afterstates,
                                      rows_per_type=args.rows_per_type,
                                      prefer_phase=args.prefer_phase, prefer_phase_rate=args.prefer_phase_rate)
        played = summary.get("gamesPlayed", 0)
        failed = summary.get("gamesFailed", 0)
        # The engine throws loudly when a menu exceeds MAX_CANDIDATES ("menu has N candidates; the decision is sized for M").
        # That is a rule-level blocker, not a training problem: it appears when the player's style changes and the caps were
        # measured on an older one. Surface it as a first-class event instead of a line of stderr.
        overflow = []
        try:
            with open(raw.rstrip("/\\") + ".play.log", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    if "candidates" in line and ("sized for" in line or "has " in line and "options" in line):
                        overflow.append(line.strip()[:160])
                        if len(overflow) >= 5:
                            break
        except OSError:
            pass
        if overflow:
            log(f"CAP OVERFLOW - the menu caps must be re-measured (ml/menu_sizes.py): {overflow[0]}")
        log(f"played {played} games in {seconds / 60:.1f} min ({failed} failed, {summary.get('rows', 0)} rows)")
        if code != 0 or played < games * 0.5:
            log(f"self-play unusable (exit {code}); skipping the iteration")
            break

        code = run([sys.executable, os.path.join(HERE, "pack_dataset.py"), "--data", raw, "--out", pack,
                    "--candidates"], os.path.join(out_dir, "pack.log"))
        if code != 0:
            # Never delete what a failed pack did not consume. A disk-full or a crash here is recoverable - pack it again to
            # another disk - but regenerating 100 GB of games is an hour of the night. (This used to delete the corpus; on
            # 2026-11-17 an 80 000-game corpus was thrown away by exactly this line.)
            log(f"packing failed (exit {code}); the corpus is KEPT at {raw} (see {out_dir}/pack.log)")
            break
        code = run([sys.executable, os.path.join(HERE, "pack_check.py"), "--pack", pack, "--data", raw,
                    "--limit-chunks", "2"], os.path.join(out_dir, "pack_check.log"))
        if code != 0:
            log(f"the pack does not reproduce the raw chunks; skipping (see {out_dir}/pack_check.log)")
            continue
        shutil.rmtree(raw, ignore_errors=True)

        # Corpus gate: is the menu that the night is about to learn actually varied in this corpus? A collapsed menu is
        # invisible to training (it fits perfectly) and costs the whole iteration, so it is checked before any model runs.
        menus = menu_health(pack)
        if menus:
            log(f"corpus menus: mulligan {menus.get('mulligan')} discards over {menus.get('mulligan_spread')} values, "
                f"stop {100 * (menus.get('mulligan_stop') or 0):.0f}%, sale in {100 * (menus.get('sale') or 0):.0f}% of games")
        blocked = menu_verdict(menus, args.explore)
        if blocked:
            for reason in blocked:
                log(f"CORPUS GATE: {reason}")
            before_explore = args.explore
            dropped = {reason.split(":")[0].strip() for reason in blocked}
            args.explore = drop_explore(args.explore, dropped)
            for name in dropped:
                base_explore.pop(name, None)
                auto_explore.pop(name, None)
            if args.explore != before_explore:
                log(f"exploration dropped for the blocked menu: '{before_explore}' -> '{args.explore}'")
            log("skipping the iteration: training on this corpus teaches the collapse again")
            continue

        # Coverage: did this corpus still use every decision type's options? A self-training loop writes the next corpus with
        # its own greedy choice, so a type can collapse silently (phase 5 went 20% -> 7% -> 2.2% in two iterations and
        # nothing noticed). Any flagged type gets exploration in the NEXT generation.
        coverage_path = f"D:/ares/tmp/coverage_{name}.json"
        previous_path = args.coverage_baseline if (index == 1 and args.coverage_baseline) else \
            f"D:/ares/tmp/coverage_{prev_name}.json" if prev_name else ""
        try:
            current = action_coverage.coverage(pack)
            previous = {}
            if previous_path and os.path.exists(previous_path):
                with open(previous_path, encoding="utf-8") as f:
                    previous = json.load(f)
            collapsed = action_coverage.flags(current, previous, floor=args.coverage_floor, drop=args.coverage_drop)
            with open(coverage_path, "w", encoding="utf-8") as f:
                json.dump(current, f, indent=1)
            for item in collapsed:
                log(f"COLLAPSE {item['decision']} ({item['kind']}): lost {item.get('lost', [])} "
                    f"gone {item.get('gone', [])} coverage {item.get('coverage_before', '-')} -> {item['coverage']}")
                for key in ("decision", "kind", "coverage"):
                    if key not in item:
                        raise KeyError(f"the collapse flag for {item.get('decision')} has no '{key}': the loop and the "
                                       f"detector disagree about the flag format")
            shares = phase_shares(pack)
            if shares:
                total = sum(shares.values())
                log("phase mix: " + " ".join(f"P{p}:{100 * c / max(total, 1):.0f}%"
                                             for p, c in sorted(shares.items())))
                phase_problems = phase_flags(shares, args.phase_entropy_min, args.phase_share_min)
                for problem in phase_problems:
                    log(f"PHASE COLLAPSE {problem}")
                    collapsed.append({"decision": "PICK_PHASE", "kind": "phase-share", "coverage": None})
            added = sorted({item["decision"] for item in collapsed
                            if item["decision"] not in base_explore and item["decision"] not in auto_explore})
            auto_explore = {decision: args.auto_explore_rate for decision in added} if args.auto_explore_rate > 0 else {}
            if auto_explore:
                log(f"exploration for the NEXT generation only: {spec_of(auto_explore)} - one iteration, not cumulative: "
                    f"a random menu left in the spec poisons every later corpus (measured 19/11, 53.0%)")
        except Exception as error:  # noqa: BLE001 - the night must not die on a diagnostic
            collapsed = []
            log(f"coverage check failed ({error}); the iteration continues")

        new_critics = [f"{VALUE_ROOT}/v_{name}_s{k}" for k in range(1, args.critics + 1)]
        critic_ok = True
        training_data = replay_packs(pack, args.replay_packs)
        if training_data != pack:
            log(f"replay: the critic trains on {len(training_data.split(','))} packs, the policy on the newest "
                f"(a policy merge needs ml/pack_merge.py)")
        # ONE CRITIC PER CORPUS, not three seeds of one pack (L432/L435/L437): the ensemble's members were interchangeable
        # while they shared a corpus, and a member trained on a DIFFERENT 20 000-game corpus decorrelates the trio by ~5
        # points on the value axis and ~3.3 as a bundle. With `--replay-packs k` the window already holds k packs, so the
        # critics are spread over them; with a single pack this is the old behaviour.
        critic_packs = [part for part in training_data.split(",") if part]
        for k, new_critic in enumerate(new_critics, start=1):
            member_pack = critic_packs[(k - 1) % len(critic_packs)] if critic_packs else training_data
            if len(critic_packs) > 1:
                print(f"[LOOP] critic {k} trains on {os.path.basename(member_pack)} (one corpus per member)", flush=True)
            code = run([sys.executable, os.path.join(HERE, "train_value.py"), "--packed", member_pack,
                        "--out", new_critic,
                        "--target", "margin", "--epochs", str(args.epochs_critic), "--hidden", "512,256",
                        "--names", args.names, "--drop-prefix", "cards:in_my_hand_", "--seed", str(k),
                        "--scale", args.value_scale, "--clip", str(args.value_clip)]
                       + (["--include-afterstates"] if args.critic_afterstates else []),
                       os.path.join(out_dir, f"critic{k}.log"))
            ok = code == 0 and os.path.exists(os.path.join(new_critic, "weights.bin"))
            critic_ok = critic_ok and ok
            log(f"critic {k}/{len(new_critics)} {'ok' if ok else 'FAILED'}: "
                f"{tail(os.path.join(out_dir, f'critic{k}.log'), 2).strip()}")
        new_critic = ",".join(new_critics) if critic_ok else ""

        new_policy = f"{POLICY_ROOT}/{name}"
        policy_pack = pack
        merged_pack = ""
        if args.policy_replay and training_data != pack:
            # The policy cannot concatenate packs (lazy candidate views), so the replay set is merged into one pack on disk
            # first. It is derived data: deleted right after the training, because the sources stay.
            merged_pack = f"{PACK_ROOT}/{name}_merged"
            merge_code = run([sys.executable, os.path.join(HERE, "pack_merge.py"), "--packs", training_data,
                              "--out", merged_pack], os.path.join(out_dir, "merge.log"))
            if merge_code == 0:
                policy_pack = merged_pack
                log(f"policy replay: merged {len(training_data.split(','))} packs for the policy")
            else:
                log("policy replay: the merge failed, the policy trains on the newest corpus alone")
        policy_args = policy_training_args(policy_pack, new_policy, policy, args)
        if args.policy_adv and new_critics:
            policy_args += ["--adv-value-model", new_critics[0]]
        code = run(policy_args, os.path.join(out_dir, "policy.log"))
        if merged_pack:
            shutil.rmtree(merged_pack, ignore_errors=True)
        policy_ok = code == 0 and len(glob.glob(os.path.join(new_policy, "*", "model.json"))) > 0
        log(f"policy {'ok' if policy_ok else 'FAILED'}: {tail(os.path.join(out_dir, 'policy.log'), 2).strip()}")
        if not (critic_ok and policy_ok):
            log("training failed; keeping the previous pair and continuing")
            continue

        measured_phase = args.phase_critic_model or (new_critic.split(",")[0] if args.phase_critic else "")
        result = measure(new_policy, new_critic, 1000 if not args.smoke else 100, out_dir, pack, args.types,
                         measured_phase)

        regret = None
        if args.regret_every and index % args.regret_every == 0:
            regret_path = os.path.join(out_dir, "regret.json")
            code = run([sys.executable, os.path.join(HERE, "regret_report.py"), "--run", "--type", "PICK_PHASE",
                        "--positions", str(args.regret_positions), "--policy", new_policy, "--critics", new_critic,
                        "--phase-critic", new_critic.split(",")[0], "--types", args.types,
                        "--out", regret_path], os.path.join(out_dir, "regret.log"))
            if code == 0:
                regret = {"positions": args.regret_positions, "file": regret_path}
                log(f"regret report: {tail(os.path.join(out_dir, 'regret.log'), 6).strip()}")
        row = {"iteration": index, "name": name, "games": played, "rows": summary.get("rows"),
               "failed": failed, "seconds": round(seconds, 1), "explore": args.explore,
               "types": args.types, "value_scale": args.value_scale, "phase_critic_model": args.phase_critic_model,
               "phase_playout": bool(args.phase_playout),
               "generation_symmetric": bool(args.generation_symmetric),
               "policy_replay": bool(args.policy_replay),
               "abort_drop": args.abort_drop,
               "record_afterstates": bool(args.record_afterstates),
               "critic_afterstates": bool(args.critic_afterstates),
               "critic": new_critic, "critics": len(new_critics), "policy": new_policy, "menus": menus,
               "rows_per_type": args.rows_per_type, **result,
               "time": time.strftime("%Y-%m-%dT%H:%M:%S")}
        ledger.append(row)
        json.dump(ledger, open(LEDGER, "w", encoding="utf-8"), indent=1)
        mix = " ".join(f"{k.split()[0]}:{v * 100:.0f}%" for k, v in sorted((result.get("phases") or {}).items()))
        log(f"card quality: printed {result.get('card_points')} vs {result.get('opponent_card_points')}, "
            f"cards {result.get('cards')} vs {result.get('opponent_cards')}")
        log(f"vs SMART {result['score']} {result['ci']} | vs RANDOM {result['score_random']} "
            f"| vs NETWORK {result['score_network']} | worst {result['worst_benchmark']} | "
            f"builds {result['builds_per_game']} | phases {mix} | argmax stop {result['stop_share']}")

        prev_name = name
        policy, critic = new_policy, new_critic
        score = result["score"] or 0.0
        if catastrophic(best, score, args.abort_drop):
            log(f"CATASTROPHIC: {score:.3f} against the best {best:.3f} (drop {best - score:.3f} > "
                f"{args.abort_drop}). A broken configuration, not noise - stopping the night with every artifact kept.")
            log(f"the bundle {new_policy} + {new_critic} is kept for diagnosis; nothing is deleted")
            log(f"configuration of this iteration: {config_summary(args)}")
            break
        # A plateau has a ladder; a REGRESSION has a rollback. The run of 2026-11-17 fell 18.45 -> 11.15 over three
        # iterations because each one was seeded from the previous, worse bundle, and nothing compared them with the best.
        if best - score > 0.03:
            regressed += 1
            log(f"REGRESSION: {score:.3f} against the best {best:.3f} ({regressed}/2)")
        else:
            regressed = 0
        if regressed >= 2:
            log(f"two regressions in a row: rolling back to the best bundle ({best_policy} + {best_critic})")
            policy, critic = best_policy, best_critic
            regressed = 0
            continue
        floor = result.get("score_random") or 0.0
        random_score = result.get("score_random") or 0.0
        tie_break = (best_random is not None and abs(score - best) <= 0.02
                     and random_score >= best_random + 0.05)
        if score > best + 0.005 or tie_break:
            best, flat = score, 0
            best_random = random_score
            best_policy, best_critic = policy, critic
            best_iteration = index
            log(f"new best {best:.3f} (RANDOM {random_score:.3f}{', on the RANDOM tie-break' if tie_break else ''}) "
                f"kept as the rollback target")
        else:
            flat += 1
            log(f"no improvement ({flat}/{args.patience})")
        if result["stop_share"] is not None and result["stop_share"] < args.stop_share_floor:
            log(f"the argmax stops on only {result['stop_share']:.1%} of cards: raising BUILD_CARD exploration to keep "
                f"declines in the data (the other types keep their rates)")
            base_explore["BUILD_CARD"] = max(base_explore.get("BUILD_CARD", 0.0), 0.30)
        if flat >= args.patience:
            # A plateau is not an answer. Climb the lever list one step at a time (docs/archive/AUDIT.md), and say which step was
            # taken, so the night produces either a better player or a precise negative result.
            step = choose_lever(ledger[-1], ladder)
            if step is None:
                log("stagnation and every lever has been tried: stopping the night")
                break
            reason = step()
            tried.append(reason)
            log(f"STAGNATION -> next lever by symptom: {reason}")
            ledger[-1]["ladder"] = reason
            flat = 0

        removed = prune(max(args.keep_packs, args.replay_packs + 1))
        if removed:
            log(f"pruned packs {removed}; free on C: {free_gb('C:/'):.0f} GB, D: {free_gb('D:/'):.0f} GB")

        no_progress = 0 if score > best + 0.005 else no_progress + 1
        if no_progress >= args.max_flat:
            log(f"no improvement for {no_progress} iterations: stopping instead of grinding the same score")
            break

    plateau = os.path.join("D:/ares/tmp", f"plateau_{run_tag}.md")
    verdict = None
    if ledger and not args.no_league_verdict:
        # A night ends in a verdict, not a metric: the best bundle against the frozen champion, mirror-corrected. A smoke
        # night runs the same two cells at 40/20 games, so the plumbing is exercised without waiting for 2 500 games.
        league_games = args.league_games if not args.smoke else min(args.league_games, 40)
        league_mirror = args.league_mirror if not args.smoke else min(args.league_mirror, 20)
        verdict = league_verdict(best_policy, best_critic, os.path.join("D:/ares/tmp", f"verdict_{run_tag}"),
                                 args.types, league_games, league_mirror, args.champion)
    try:
        with open(plateau, "w", encoding="utf-8") as f:
            f.write(f"# run {run_tag}: {len(ledger)} iterations, best {best * 100:.2f}% "
                    f"(iteration {best_iteration})\n\n")
            f.write(f"levers tried: {tried or 'none'}\n\n")
            if verdict:
                low, high = verdict["ci"]
                f.write(f"## verdict against the champion ({verdict['champion']})\n\n"
                        f"A/B swap over {2 * verdict['forward']['games']} games: as A "
                        f"{verdict['as_a'] * 100:.1f}%, as B {verdict['as_b'] * 100:.1f}% -> "
                        f"{verdict['score'] * 100:.1f}% [{low * 100:.1f}, {high * 100:.1f}] -> "
                        f"**{verdict['verdict']}**\n\n")
            f.write("| it | SMART | 95% CI | RANDOM | cards | printed card points | phases | collapse flags |\n")
            f.write("|---|---|---|---|---|---|---|---|\n")
            for row in ledger:
                ci = row.get("ci") or [0, 0]
                phases = " ".join(f"{k.split()[0]}:{v * 100:.0f}"
                                  for k, v in sorted((row.get("phases") or {}).items()))
                flags = [c.get("kind") for c in (row.get("collapses") or [])]
                f.write(f"| {row['iteration']} | {(row.get('score') or 0) * 100:.1f}% "
                        f"[{ci[0] * 100:.1f}, {ci[1] * 100:.1f}] | {(row.get('score_random') or 0) * 100:.1f}% | "
                        f"{row.get('cards')} | {row.get('card_points')} | {phases} | {flags} |\n")
    except OSError:
        pass
    log(f"night finished: {len(ledger)} iterations, best {best:.3f} (iteration {best_iteration}), "
        f"levers {tried}, report {plateau}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
