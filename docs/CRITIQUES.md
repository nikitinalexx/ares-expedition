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

## Standing rules that came out of the critiques

- A lesson that is not an executable check will be repeated: prose did not stop a one-lap cell, `ml/comparable.py` does.
- The null must be measured in the same run and the same protocol, never borrowed from a row.
- Every cell records its command, both directions, and the paths of both sides' critics.
