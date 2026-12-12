# N3 scaling pre-screen: can the phase LABEL be made usable? (plan, 14/12; critic's five corrections applied)

Status: **resubmitted for signature.** Both phase lines are dead (L712-L715), and the null (L716) says why: the
4-world judge's same-continuation candidate ordering is nearly random (Spearman +0.126, argmax 32.8 %), so a learner on
that label learns noise. This run asks whether the **label** can be made usable by more worlds - not whether the ruler
is fixed (it is not: the level at 16 000 x 2 still resolves ~0.7-1.0 points).

## The object (named)

The 64-world 32/32 ordering reliability is the **judge's label** - the *teacher's* prerequisite. It is not the ruler and
it does not change the level's resolution. A learner trained on a 0.126-reliability label learns noise (L712's -2.09);
if 64 worlds make the ordering reliable **and** the learner's value clears the level's resolution, a 64-world corpus is
licensed. Otherwise the label is the wrong instrument.

## The extrapolation (corrected: Spearman-Brown, not sqrt)

The two null points are 0.126 at 4 worlds (2/2) and 0.223 at 16 worlds (8/8). Spearman-Brown is the saturation model:
`rho_W = W*rho_1 / (1 + (W-1)*rho_1)`; from the two points the implied per-world rho is **0.035-0.072**, so the 32/32 at
64 worlds is predicted **~0.53-0.71** (the 16-world point's CI implies 0.36-0.69). The **0.50 bar sits at the centre** of
the prediction, not below it - the run tests the model, it does not assume the optimistic branch.

## The run and the readouts

`ml/phaseq_p0_run.py --games 300 --threads 8 --worlds 64 --judge-max 100 --sample 0.03` (~32 000 full games, ~2.2 h; the
dump writer already carries the full [64][5] matrix). Then, on the same dump:

1. **The ordering (necessary):** the 32/32 Spearman and argmax agreement. Bar: **Spearman >= 0.50 and argmax >= 65 %**.
2. **The value (the licence):** the **capacity-matched learner** (P0-B's estimator: 108 parameters, ridge on the 6
   candidate features x the 17 pre-registered summaries, 350/150 game-disjoint) trained on the **64-world** labels, read
   as the **banded paired terminal gain over the playout's pick** - **the same `T` as P0-B (the pre-registered band),
   the live playout unchanged**: game-clustered CI low > 0, mean >= +0.5 / treated, winsorised-5 % >= +0.25, positive
   >= 45 %, drop-top-5 > 0. The ordering reliability is necessary; this value is what the corpus would buy, and without
   it a reliable ordering licenses a teacher whose value is unmeasured (L712 one scale up).

## The corpus decision and the spending order

A 64-world judged corpus is ~16x the 9 h / 5 k plan (~144 h of games). It is worth that only if the learner's value on
the 64-world labels clears the **level's resolution** (0.7-1.0 points). Before the corpus, price the level arm (16 000 x 2,
6-12 h) and the **total** N2 (144 h corpus + ~2 days Java + the level), in that order. If the value check is ~0, the
144 h is not licensed.

## RULE ZERO: the "different label" branch, priced

If the 64-world value is ~0, the terminal-playout label is the wrong instrument. The next attempt's **first task** (1 h,
no new games): the same 108-parameter learner on a **cheap label** at the existing 466 decisions - the phase-start `V` and
the round playout's score, the two quantities the search already computes - and its banded value gain over the playout.
If the cheap label carries value, the design of a phase-effect model without terminal playouts is ~2 days (the Q's input
is fine; the outcome is the noise). If it does not, the next constraint change is the owner's own games, proposed with
its price, not assumed.

## Failure modes

- The 64-world ordering saturates near ~0.3: the label cannot rank phases at an affordable W; the "different label"
  branch runs (1 h first task above).
- The ordering is reliable but the learner's value is ~0: the label is usable, the **learner/features** are not; the next
  attempt is a candidate-aware model on the 64-world labels (the Q's shape at the P1 recipe) - the **build price** is
  ~1 h of training plus a 5 000-game 64-world corpus (~9 h) or a smaller pilot, and the evaluation uses the same 100
  decisions; the corpus is not started until that pilot's value clears +0.5/treated.
- The 64-world run itself is under-powered (100 decisions): the ordering CI is reported; if it straddles 0.50, the next
  run is 200 decisions at 64 worlds (~4.4 h), not a corpus.
