# v4 - the cheap phase label: a better one-round teacher, with the opponent's policy (plan, 14/12)

Status: **for the critic's signature.** Built with a fresh co-planner. The terminal-playout label is dead at affordable
cost (L712-L717): 4 worlds order at +0.126, 16 at +0.223, 64 at +0.468, and even at 64 the learner's value is ~0. The
next attempt is not more terminal worlds - it is a **cheaper, lower-variance label of the same quantity the search
already trusts**, plus the one game structure the current playout ignores.

## The mechanism (why the game makes it pay)

The terminal margin adds ~22 rounds of shared deck and continuation noise to a phase effect of a few points; that is why
64 worlds reach only Spearman 0.468 / argmax 50 % (L717). The phase's effect is **local** (L715: a second round buys
+0.65). The deployed `roundScore` is already the right local object, the strongest search feature (+5.9), but it is
estimated by **one determinisation with a UNIFORM opponent pick**. Two things only this game has fix that:

1. **The simultaneous phase pick.** `applyPhaseChoice` draws the opponent's phase uniformly (`legal.get(floorMod(seed,
   legal.size()))`, `OnePlySearch:3264`), but the real opponent's pick is concentrated (phase 3 ~30 %, phase 4 ~12 %).
   Uniform overstates "income resolves anyway" when we do not pick 4 and misprices the joint activation when we pick 3 -
   the asymmetry the record names at L501 ("the player does not price the opponent's engine").
2. **The public income clock.** Phase 4 resolves for both seats; the dummy's pick is public. The one-round leaf already
   contains them; the estimator just has to average K samples under the right response.

## The label and the learner

- `y_c = (1/K) Σ_k V(s_{c,k})`, K = 8: apply phase `c` with `applyPhaseChoice`, the opponent's pick sampled from
  `NeuralPolicy.probabilities(opponent's PICK_PHASE menu, strongAnswer)`, the dummy's public pick from the engine, the
  round played by the policy (`roundScore`, `OnePlySearch:2795`). Menu-centred, winsorised ±3 sd for training.
- `d_c` = the engine's actual own-phase payoff (the delta in MC, heat, plants, hand size, blue/red count, TR, forests,
  `countWinPoints` between the state after our phase's own actions and before the opponent's/other phases). It is dumped
  as a diagnostic and added as **6 pre-registered summaries** to the learner's state set (108 -> 144 parameters).
- The learner is the P0-B capacity-matched estimator (ridge on the 6 candidate features x the summaries; 350/150
  game-disjoint), reusing `ml/phaseq_p0.py`.

## Instrument

- `-Dares.agent.search.opponentPick=UNIFORM|POLICY` (default UNIFORM; POLICY with no policy loaded **fails startup**).
- `-Dares.agent.search.phaseYieldDump=FILE` (the cheap rows); `phaseYield` without `judgeTypes=PICK_PHASE` **fails
  startup** (the no-op rule).
- Liveness: `[PHASE-YIELD] n=... mean=... opp4=...`, and a test that the policy response **changes the label** on a fixed
  state (POLICY vs UNIFORM differ).
- `JudgeDump.row` gains `cheap` (the K leaves) and `direct` (d_c); no live-path change (this is a teacher, not a flag
  until the cell).

## Pre-screen (<= 4 h, no cell)

- **Run 1** (~1 h): 300 games, seed 95, **all** PICK_PHASE decisions, the cheap dump (K=8, opponent POLICY), ~6 k
  decisions - the training set.
- **Run 2**: the evaluation truth is the existing 100-decision / 64-world dump (L717). Join by
  `(game, seat, round, ids, obs hash)` and assert 100/100; if the old audit sample was not deterministic (it is
  `ThreadLocalRandom`), re-run those 100 decisions x 64 worlds with the cheap fields in the same run (~2.2 h) - still in
  budget.

Readouts, pre-registered:
1. **Fidelity**: mean Spearman(Q, 64-world terminal mean) >= **0.40**, argmax >= 45 % (screen).
2. **Licence**: the Q's pick inside the pre-registered band (`T` = the smallest with >= 50 treated on train), paired
   terminal gain over the playout's pick on the 64-world margins: **mean >= +0.5 / treated, game-clustered CI low > 0**,
   winsorised-5 % >= +0.25, positive >= 45 %, drop-top-5 > 0.
3. **Divergence**: Q differs from the playout on >= 20 % of band decisions.
4. **Control**: POLICY vs UNIFORM opponent. If their Qs correlate < 0.8 and the POLICY Q has the better gain, the
   response model is the active ingredient (a bonus lever, not the licence).

**Kill:** fidelity < 0.35, or the band gain's CI covers 0 with mean < +0.5.

## Full test if the pre-screen passes

2 000-game cheap dump (~1 h) -> candidate-aware `MlpPhaseModel` 512x256 (~1 h) -> the `phaseQ` + band plumbing from
`PLAN_PHASE_Q` (~1 day) -> gate on `served_net1282`, mirror 2 000/dir (reject < 49.5), league guard -> **level: two
independent 16 000-game arms vs NETWORK (700/701), unpaired difference CI low > 0 and absolute >= 67.0** (L574). Total
~2 days, corpus ~1 h instead of 144 h.

## Failure mode and RULE ZERO

- **Fidelity ~0**: the phase's value is not captured by one round (consistent with L715). The next attempt is the
  **owner's own games** (the only genuinely new information; his rule change + a priced corpus) or the **ruler**
  (sequential stopping / a lower-variance paired design), not another phase label.
- **Fidelity high but band gain ~0**: the learner/features are the limit; a candidate-aware model on the cheap labels at
  the P1 recipe (2 000 games, ~1 h) before the mechanism is called dead.
- **Only the POLICY-vs-UNIFORM control moves**: test the **live search's opponent-response model** directly in a
  mirror/level guard, not via a learner.

## Why not AlphaZero/PPO in disguise

No terminal value-target swap, no policy gradient, no deeper search (L702 killed it), no self-play loop. It is the
player's own one-round phase playout - the strongest phase feature - re-estimated with the two things only this game has:
the simultaneous phase pick (the opponent's policy response) and the public income clock. The label is the engine's own
leaf V, not a hand-written rule; the player learns from self-play and uses a learned Q only inside the playout's band.
