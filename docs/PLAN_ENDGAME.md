# The end-game stratum: the exact terminal read where it is nearly deterministic (plan, 14/12)

Status: **for the critic's signature.** Built with a fresh co-planner. The phase lever's mid-game nulls (L712-L718) do
not cover this stratum: near the end the deck is nearly drawn and few rounds remain, so the terminal margin is nearly
deterministic, and the exact object the code already computes for game-ending moves (`countWinPoints`) is not used on the
one stratum where it is cheap and exact.

## The free pre-screen (existing 466-decision 4-world dump, no new run)

The cross-fit of the judge's fold-pick over the **deployed playout's** pick and over the `V` pick, by the decision's
`round` (the game is ~23.6 rounds; `>= 21` is the last ~2-3 rounds), game-clustered bootstrap:

| stratum | over the playout | over V |
|---|---|---|
| mid (`round < 18`, n=351) | **-1.31** [-2.94, +0.33] | -0.85 [-2.49, +0.83] |
| 18-20 (n=43) | +0.17 [-1.65, +1.93] | +1.35 [-0.55, +3.45] |
| **end (`round >= 21`, n=72)** | **+2.02 [+0.61, +3.48]** | **+2.99 [+1.70, +4.40]** |

The same-continuation 2/2 ordering on the end stratum is **+0.363**, argmax **50.0 %** (mid: +0.079 / 28.5 %) - below the
0.5/65 % label-reliability bar, but the **value is the licence**, and it is positive out-of-sample with a CI clear of 0.
This is the first positive, game-clustered, held-out signal over the deployed picker in the phase investigation, and it is
**horizon-dependent** - a game-derived prediction, not a rescale of the mid-game nulls.

## The mechanism (game-specific)

The game ends the instant the third global maxes, mid-round. The search already prices a candidate that itself ends the
game by the exact final margin (`OnePlySearch.score`, the exact-terminal branch), but a move that only **shortens** the
game is priced by `V(afterstate)`, a function approximator whose error (~1-2 points near the end) is the same size as the
candidate differences, and whose target is not horizon-conditioned. The observation can already see the near-end state
(`planet:open_at_phase_start_*`, `round/40`) - so this is a **valuation** hole, not a representation hole (L701).

## The instrument

`OnePlySearch.score`: a `terminalWindow` branch beside the exact-terminal branch and before the playout/horizon/value
cascade. When the stratum predicate fires (the third global within a few steps and the round in the last two), score the
candidate by the mean `endMargin` over `terminalWorlds` determinisations (`leafValue`/`endMargin` already exist).
Flags: `ares.agent.search.terminalWindow=R` (0 = off), `terminalWorlds=K` (default 4). **A flag that can do nothing must
fail startup** (set with `tree`/`phasePlayout` in a way that would be a silent no-op); a `[TERMINAL] window=N fired=M`
liveness counter; a package-private hook for a test that the branch changes the score on a fixed near-end state.
The predicate is derived from the engine's own `gameEndCondition` reachability, not a hand count; fire only on
`PICK_PHASE`, `STANDARD_ACTION`, `BUILD_CARD` (the menus that move the globals), one determinisation when the deck is
nearly empty.

## Pre-screen (<= 2 h, no cell)

A larger end-game dump: ~300-500 decisions from the last two rounds (all PICK_PHASE/STANDARD_ACTION/BUILD_CARD), 4 worlds,
recording the actual remaining rounds (the game's final turn), so the predicate is measured, not assumed. Readouts, all
game-clustered:
1. The same-continuation ordering on the end stratum: Spearman and argmax (the 0.363/50 % above is 72 decisions; the
   larger dump tightens it).
2. The held-out headroom over the **playout's** pick (the L585 split): mean > 0, positive >= 45 %.
3. The paired gain of the terminal-priced pick over the playout's pick: mean **>= +1.0**, CI low > 0.

**Licence:** (3) with the CI clear of 0 and (2) positive; (1) reported as the label's reliability, not a gate (the free
pre-screen's 0.363 is below 0.5 but the value is positive).

## Cell (only if licensed)

Mirror 2 000/dir (reject < 49.5) and the league clean; then the level **two independent 16 000-game arms vs NETWORK
(700/701), unpaired, the absolute >= 67.0 and the difference CI low > 0** (L574), against the served 65.83 [65.1, 66.55].
The expected size is the honest caveat: ~10-18 decisions/seat in the window, at ~0.2-0.4 win-rate points each -
~0.5-1.5 points, at the ruler's edge. Pre-register the sign and the absolute bar, not an additive projection.

## Failure modes and RULE ZERO

- **The predicate mis-classifies reachability** (the end arrives via a chain not visible at the decision): the "terminal"
  read is a non-terminal state and silently falls back to `V`. Mitigation: derive it from the engine's `gameEndCondition`,
  fire only in the last two rounds, and the liveness counter proves the branch fired.
- **Cost balloons** if a menu is offered hundreds of times in the window: fire only on the three global-moving menus and
  one determinisation.
- **The level is inside noise** (the expected 0.5-1.5 points at the ruler's edge): the next attempt is the **margin-based
  ruler** - record the engine's own final score margin and estimate the treatment effect on the winsorised continuous
  margin, validated by ordering the L703 known-effect pair at 4 000 x 2 (~1 day + one validation cell). This is the only
  untested instrument that uses more than one bit per game (L703/L710/L711).

## Why it is not a reheated lever

Not search depth (L702: the mid-game phase menu, 36x); not a playout (L473/L526-531: global, one round); not the horizon
(L715: 2 rounds, terminal margin, mid-game); not worlds/league/exploration/PPO (no new corpus, no opponent distribution,
no learning loop). It is a **rule-scoped estimator substitution** - the same one the code already makes for game-ending
moves, widened to the states where the terminal margin is computable and close. The trigger is a public rule (third
global), the outcome is the engine's own `countWinPoints`.
