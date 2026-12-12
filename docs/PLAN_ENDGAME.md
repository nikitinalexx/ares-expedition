# The end-game window: the exact terminal read where it is nearly deterministic (plan v2, 14/12)

Status: **resubmitted for signature** after the critic's six conditions. The window is now the engine's own near-end
predicate, the tail is shown, the misfire is priced as a cost, and the cell reads the continuous margin.

## The free pre-screen (existing 466-decision 4-world dump, no new run)

The window is `max(oxygen_left, temperature_left, oceans_left) <= 0.5` - all three globals at least half-advanced (the
observation's own distances, indices 0-2; the game ends when all three are maxed). The cross-fit of the judge's fold-pick
over the **deployed playout's** pick and over the V pick, game-clustered:

| window | over playout | over V | n |
|---|---|---|---|
| **all three globals <= 0.5** | **+2.46 [+1.19, +3.92]** | **+3.11 [+1.75, +4.60]** | 63 (61 games) |
| `round >= 21` (a correlated proxy) | +2.02 [+0.61, +3.48] | +2.99 [+1.70, +4.40] | 72 |
| mid-game (`round < 18`) | -1.31 [-2.94, +0.33] | -0.85 | 351 |

**The tail (the L713 lesson):** the window's mean is not a few plays - winsorised-5 % **+2.29**, drop-top-3 **+1.68**,
drop-top-5 **+1.28**, positive **41.3 %**. (The `round >= 21` proxy is less robust: drop-top-10 +0.15.) The narrower
windows are tail-fragile (`<= 0.30`: n=29, drop-top-5 -0.60), so the pre-registered cut is **`<= 0.5`**, not a sweep.

The same-continuation 2/2 ordering in the window is **+0.363**, argmax **50.0 %** (mid-game +0.079 / 28.5 %). This is
**reported**, not a gate: the treatment is a **value substitution** (the exact terminal read at inference), not a learner,
so the paired value with the tail is the licence.

## The mechanism (game-specific, corrected)

The exact-terminal branch exists (`OnePlySearch.score`, the `copy.gameEndCondition()` block) and returns the exact final
margin for a **game-ending** candidate. The plan's branch is a *different* use: for a candidate that does **not** end the
game, near the end, score it by the **full-game `endMargin`** (`leafValue`/`endMargin` already exist) instead of
`V(afterstate)`. `endMargin` plays to `GAME_END`; a predicate misfire therefore **does not fall back to V - it plays the
game out**, a *cost*, not a wrong value. The game ends the instant `gameEndCondition` holds (oceans && temperature &&
oxygen maxed; infrastructure is not in the played set), so near the end the terminal margin is nearly deterministic, and
the search's `V` error (~1-2 points) is the same size as the candidate differences.

## The instrument

`OnePlySearch.score`: a `terminalWindow` branch before the playout/horizon/value cascade: when
`max(oxygen_left, temperature_left, oceans_left) <= R`, score the candidate by the mean `endMargin` over
`terminalWorlds` determinisations. Flags `ares.agent.search.terminalWindow=R` (0 = off, default 0) and `terminalWorlds=K`
(default 4). **A flag that can do nothing must fail startup** (e.g. set with `tree`/`phasePlayout` in a way that would
be a silent no-op); a `[TERMINAL] window=N fired=M seconds=S` liveness counter; a package-private hook for a test that
the branch changes the score on a fixed near-end state, and that it does **not** fire outside the window.

## Pre-screen (<= 2 h, no cell): the window's decisions, the cost measured

A larger dump: all decisions where the predicate fires in ~300 games, 4 worlds, recording **the actual remaining rounds
(the game's final turn)**, the window's **decision count per game** and the **seconds/game**. The branch is a full-game
playout per candidate, so the cost is the window's decisions x candidates x K full games - measure it; if the window's
`BUILD_CARD`/`STANDARD_ACTION` menus make it too slow, restrict to the global-moving menus and report the share.
Readouts, game-clustered:
1. The window's same-continuation ordering (reported; the larger n tightens the 0.363).
2. The held-out headroom over the playout's pick (the L585 split): mean > 0, positive >= 45 %.
3. The paired gain of the terminal-priced pick over the playout's pick: **mean >= +1.0, CI low > 0**, with
   winsorised-5 % >= +0.5, drop-top-5 > 0.

**Licence:** (3) with the tail guard, and (2). The free pre-screen already reads +2.46 [+1.19, +3.92] with a robust tail
on 63 decisions; the larger dump confirms it on the window's decisions (not the round proxy) and measures the cost.

## Cell (only if licensed)

Mirror 2 000/dir (reject < 49.5) and the league clean; then the level **two independent 16 000-game arms vs NETWORK
(700/701), unpaired, absolute >= 67.0 and the difference CI low > 0** (L574), against the served 65.83 [65.1, 66.55].
**The same games report the continuous winsorised score margin** (free) as the primary effect readout; a straddling
win-rate CI is decided by the margin readout, pre-registered. The expected size is the honest caveat: the window is
~10-18 decisions/seat, at ~0.2-0.4 win-rate points each - ~0.5-1.5 points, at the ruler's edge.

## Failure modes and RULE ZERO

- **The predicate misfires** (the end arrives via a chain not visible at the decision): the full-game `endMargin` is still
  a valid terminal read, so the value is right and the **cost** is the risk - the guard is the predicate's precision, the
  `[TERMINAL] window/fired` counter, and a time check (the branch never runs outside the window).
- **The window is too broad** (13.5 % of decisions): the free pre-screen's R=0.5 is the pre-registered cut; the larger
  dump's cost decides whether the global-moving-menu restriction is needed.
- **The level is inside noise** (~0.5-1.5 points at the ruler's edge): the **margin readout in the same cell** is the
  answer; its validation is the L703 known-effect pair at 4 000 x 2 (~1 day), not a separate instrument. If the win-rate
  CI straddles and the margin excludes 0, the treatment is shipped on the margin evidence; if both straddle, the
  constraint is the ruler and it is priced.

## Why it is not a reheated lever

Not search depth (L702: the mid-game phase menu, 36x); not a playout (L473/L526-531: global, one round); not the horizon
(L715: 2 rounds, terminal margin, mid-game); not worlds/league/exploration/PPO. It is a **rule-scoped estimator
substitution** - the same one the code already makes for game-ending moves, widened to the states where the terminal
margin is computable and close. The trigger is a public rule (the three globals), the outcome is the engine's own
`countWinPoints`.
