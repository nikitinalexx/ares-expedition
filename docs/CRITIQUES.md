# Independent critiques: what an adversarial reviewer said, and what was done

METHOD 27/28: every change of plan gets an independent, adversarial critic with a fresh context, and a direction closes
only by its verdict. Full dossiers are in `docs/archive/CRITIC_3011.md` and `docs/archive/CRITIC_BRICKS.md`.

## Review 0 - the earlier exchange (`docs/archive/reviews/`)

Before the two reviews below there was a formal exchange: `LETTER_1.md` (a self-contained brief for an outside model, with
the claims C1, C2, ..., the questions and what would make us drop the plan), `CRITIQUE_1.md` (one block per claim with a
verdict, evidence from our files, the cheapest settling test, and a proposals section), and `VERIFICATION_1.md` (the
reviewer's follow-up). `README.md` there documents the protocol. It is history: the two reviews below superseded it, but
the format is the one still used.


## Review 1 - 01/12, 11:30 (`docs/archive/CRITIC_3011.md`)

Verdicts on the day's claims:

| claim | verdict | the weakest link |
|---|---|---|
| "the style line is CLOSED" (L408) | **OPEN (implementation)** | the rotation packs carried **all 16 plan codes** in the observation while the deployed player runs code 0, and the cell was one-directional |
| the mirror correction / swap (L412) | STANDS on the arithmetic, **OPEN on the instrument** | unchecked exit codes, stale outputs reused, no family-wise accounting |
| "the policy axis is closed at one iteration" (L414) | **REPEAT** | a +-2-point design cannot see a 1-1.5-point per-link gain; the labels are the champion's own choices, so ~50 % is the fixed point by construction |
| the instrument fixes (L410/L415/L416) | **OPEN** | `train_policy_ce` still warm-started in silence; the phase critic never got the L416 treatment; tests asserted flags, not effects |
| the plan screen and its withdrawal (L417/L418) | **withdrawal STANDS** | it must extend to `plan_strength.py`, which measures the same behaviour-only treatment |
| the world pipeline | **OPEN**, six holes | the plan was not expressible (`preferPhase` is a priority list) |

Sixteen silent no-ops were listed. Acted on the same day: `train_policy_ce` counts its warm starts and exits if none
loaded; cell runners delete stale outputs and fail on a non-zero exit; the world's phase critic is trained as the
deployed one (margin + masked); `world_run` refuses to judge a plan with the champion's phase critic; league cells can be
forced after a retrain; the plan became a **distribution** (`-Dares.agent.phaseProfile`, 3 tests).

## Review 2 - 01/12, 14:40 (`docs/archive/CRITIC_BRICKS.md`)

Verdict on the brick audit: **REVISE**. The frame is right and it already stops a cell, but the audit was incomplete and
its quality instrument was wrong.

1. **R2 across two corpora is a distribution statement.** Same held-out rows: champion 0.651 vs candidate 0.488 on
   `fresh20k`; on the candidate's own rows the sign reverses (0.507 vs 0.666). The bar must be same-rows dR2 >= -0.03
   with a clustered CI.
2. **The guard was measuring the instrument.** `check_player.py` searches 3 types, the corpus was written by a 13-type
   search, so the champion's own guard mix sits 0.594 from its own corpus - more than the world-vs-champion separation
   (0.537). Compare per phase against the world player **under the cell's config** (+-0.05), not by a global L1.
3. **Eight bricks were missing**: the encoder hash per critic (the mulligan's is `bc44...`), the corpus itself (row cap,
   exploration, asymmetric corpora, a separate phase corpus), the **generator's commit** (`ea291f2` + 5 dirty files, 375
   commits back), the trio draw (7-9 points), the policy seed, the exploration, the cell artefact.
4. **The chain is the treatment, not a borrowed brick.** Fair isolate: A = champion + k links on PLAN corpora vs B =
   champion + k links on CHAMPION corpora at the same volume; B exists at k=1 (`ft20k_ce`, L414).
5. **Three ways to fool ourselves again**: no control arm (the plan gets credit for a chain link - `policy_diff` vs
   `ft20k_ce` costs 2 min); the plan judged by the champion's critic (`plan_accept.py` has no `--candidate-phase`); the
   guard's protocol offset. And the one the critic would bet on: **chasing the R2 bar** - adding laps until a
   distribution artefact moves.

## Review 3 - 02/12, 18:40 (adversarial review of the day's evidence, L432-L448)

Verdict: **the champion stands, three explanations do not**. The review attacked the arithmetic, the estimators, the
statistics and the instruments of the day. What it changed is recorded in L450-L456; the summary:

1. **"Seat asymmetry" is not a seat** (L450). `SelfPlayRunner` swaps the first seat every game (`gamesAFirst =
   gamesASecond` in every cell file), so 50.8 vs 54.9 is the **AGENT vs AGENT_V2** assignment. The true within-cell seat
   effects have opposite signs (+1.5, +3.7) and are not stable across the day's cells. The acceptance (the average) is
   still the right design; the LABEL was wrong, and the deployable numbers are the two sides.
2. **The `it1` gain is confounded with a critic-quality upgrade** (L451). The swap removed the trio's weakest member
   (`w1_s1`, same-rows R2 0.6071) and installed a better one (`it1_s1`, 0.6234). The gate's dR2 moved from -0.010 to
   +0.007 - exactly that +0.016. The first gain (L432) has the opposite signature (its worst member was BELOW the
   champion), so the two gains are not the same lever. **The diversity claim for `it1` is withdrawn**; the deciding test is
   a quality-matched swap.
3. **"A fourth member adds nothing" was dilution** (L452). The added member was the worst of every member on both packs
   (0.5949 / 0.5929), and the two cells differ in size, operation and quality at once. The general rule is unsupported.
4. **Headline corrections** (L453): direction A **includes 50** (51.43 [49.88, 52.97], z = 1.80); pooling is legitimate but
   the "above parity" is a property of the pool; **+1.4 over `diverse` is not resolvable** (z = 1.49); the league gap is
   **42.4 +- 7.0**, not a member's +-3.7; the "~57 %" arithmetic was wrong (ratio 55.2, logit 59.6).
5. **Card and phase numbers corrected** (L455/L456): every shape difference is a **null** at 200 games once games are the
   resampling unit; the diversity contrast is **59.0/41.0**, not 54.1/34.7; the `it1` corpus is an **8-rows-per-game
   sample** and 35 of 179 green ids were never observed; the phase result is **one compositional axis** (corr(2,4) = -0.75)
   that swings **4.2x inside the same player** between its wins and losses.
6. **Two instrument claims were false** (L454): `cell_log` was wired into `bundle_vs_network` only (the patch that claimed
   `league_run` never wrote the file), and the gate did **not** enforce distinct corpora while `DESIGN.md` said it did.
   Both are now wired and tested by mocking the failure and asserting the JVM is never launched.

**Standing consequences**: quote the two sides, not a "seat"; a same-rows R2 gain in a swapped member is a quality claim
until a quality-matched swap says otherwise; a cell's claim must name the sample it was measured on (capped or not); and a
single game-level bootstrap is worth more than a table of point estimates.

## Review 4 - 03/12 (what the day corrected in its own earlier rows)

No external critic this time: the day ran its own adversarial instruments and four earlier conclusions did not survive them.
Recorded because a correction that is not written down is repeated.

1. **The card-shape story was a 200-game artefact** (L477 against L440/L442/L455). With 1 000 paired games the favourites are
   nearly identical (top-5 rho **0.90**, top-10 0.83; the earlier 0.48 came from counting rare cards), the tail half is
   unchanged (+0.001) and the top-10 % share **grows** (+4.2 points) - so "a flatter middle, a thinner tail, the favourites
   changed wholesale" was wrong in all three parts. What survives is the mid-tail difference and the diversity association
   (**65.8 % [62.6, 69.0]**, now robust to the build-count control).
2. **A +1.8 search gain was rejected by a proper A/B** (L481 against L479). The treatment (build playout + a real opponent
   inside the simulation) read 53.05 % against `diverse` versus 51.28 % plain - and 50.79 % [49.41, 52.17] when the same
   weights played each other with the treatment on one seat. The first number was the harness side effect plus noise; the
   fix is `-Dares.agent.search.treatPolicy`, which keys a treatment to a policy path so a swap of a treatment is possible.
3. **A smart rule was measured to be too rare to matter** (L483). The owner's ocean denial occurs **0.032 times per game**
   and is worth ~0.2 points of win rate even played perfectly, so the 11-13 % take-rate is the right frequency and no search
   change could have shown a gain.
4. **Two instrument lessons.** An anchor is the right ruler for a LEVEL but a treatment about the opponent's plan must be
   measured against an opponent whose plan is being priced (L475: the same flags were flat against NETWORK, whose phase 3 is
   empty). And a `mvn` rebuild while cells are queued can break the next cell's classpath (`ClassNotFoundException`, L480) -
   rebuild only when the queue is idle, or build to a separate directory.

## Standing rules that came out of the critiques

- A lesson that is not an executable check will be repeated: prose did not stop a one-lap cell, `ml/comparable.py` does.
- The null must be measured in the same run and the same protocol, never borrowed from a row.
- Every cell records its command, both directions, and the paths of both sides' critics.
