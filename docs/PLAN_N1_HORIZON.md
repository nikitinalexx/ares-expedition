# N1 - the horizon: a 2-round phase playout (plan, 13/12; critic's three corrections applied)

Status: **resubmitted for signature.** The phase-Q line is dead (L714: the high-spread licence was selection on the
scored fold). N1 is a search-shape change, no learning, no corpus, no fold selection.

## Why

The deployed phase picker is a **1-round** playout (`roundScore` -> `playRound`, `phasePlayout=true`), scored by V at the
next PICK_PHASE. The judge's terminal margins show the playout is myopic: it picked the candidate with terminal mean
-33.2 while both world-folds picked the +47.0 candidate (L713's spot check). The hypothesis is that the myopia is a
**horizon** artefact, not a selectable state signal - so a 2-round playout should recover part of the terminal signal with
no model at all.

The 2-round leaf is **the candidate's phase + the next round played by the policy**: the first `playRound` stops *at* the
next pick, the second call makes that pick with the policy (not the search) and plays the round. That is the intended
horizon, and it is the object measured.

## Instrument (audit-only; the live pick is unchanged)

1. `roundScore(copy, me, seed, rounds)`: play `rounds` rounds in place; `playRound` is already in-place and a second call
   plays the next round (`OnePlySearch:3051`). The live call keeps the literal `rounds=1`.
2. `-Dares.agent.search.playoutRounds=2` (default 1) makes `auditEndJudge` also record, per candidate at k=0,
   `scores2[c] = roundScore(new MarsGame(copy), me, seed, 2)` **after** `values[c]`. The fresh copy is required because
   **`roundScore` mutates its k=0 argument** (`MarsGame sim = k == 0 ? copy : new MarsGame(copy)`, `:2745`); `endMargin`
   itself **copies** (`:2650`), so the ordering relative to it is irrelevant.
3. `JudgeDump.row` gains `scores2` and `pick2 = argmax(scores2)`.

**The pre-screen is self-contained.** The sampler is `ThreadLocalRandom` (not seeded), so the audited subset differs run
to run; therefore the pre-screen uses **only its own dump** - `pick2` and the 4-world terminal margins live in the **same
row** of the same run - and **no join to the Q dump**. `n` is the actual audited count and is checked `>= 150`.

**Sequence (the property has two roles and they are not conflated).** The pre-screen's property is **audit-only**: the
live `roundScore` gets the literal `rounds=1`. The cell's live wiring (the rank block reads `playoutRounds`) is a
**separate change after a pre-screen pass**, and its liveness is proved by a counter (`[PLAYOUT] rounds=2 flagged=N
overrides=M`); a property that can do nothing must fail at startup.

## Pre-screen (<= 2 h, no cell, no corpus)

Re-run `ml/phaseq_p0_run.py` on 500 games of the served bundle with `playoutRounds=2`, 4 worlds. Then the **paired**
terminal gain of the 2-round pick over the live playout's pick, on the **same 4-world margins**, game-clustered.

- **Licence: mean >= +4.0 margin points per decision, clustered CI low > 0, n >= 150** (the Q0.1 bar, same effect-size
  class).
- **Kill:** <= 0, or a CI through 0. Then the horizon is not the fix; the next attempt is **N2** (the continuation
  teacher: the judge's playout continues with the blind player, so the label prices what our policy can convert - ~2 days
  of Java plus one judged corpus), then **N3** (the ruler, the owner's call).

## If it passes

The cell is an A/B swap, one seat, treatment `.playoutRounds=2` (the live pick becomes the 2-round pick) on the served
bundle; mirror 2 000/dir (reject < 49.5) and the league guard; level = **two independent 16 000-game arms vs NETWORK
(700/701), the unpaired difference CI low > 0 and the absolute >= 67.0** (L574). 23 phase decisions a game, but the first
override diverges the trajectory, so the level delta is 1-2.3x the per-decision gain - pre-register the **sign** and the
absolute bar, not an additive projection. The 2-round playout costs ~2x the 1-round: check the games/s rate before the
cell.

## Failure mode

The 2-round leaf may simply be one round later and still myopic; the pre-screen is the cheapest check, and a null is a
statement about this horizon, not about the goal (RULE ZERO: N2, then N3).
