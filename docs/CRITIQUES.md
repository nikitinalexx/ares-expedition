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

## Review 5 - 05/12 (external critic: the night of the phase brick)

Verdict: **the champion stands; one number is inverted and one queued cell cannot run.** The phase contract survives
re-derivation on common rows, and it is the strongest result of the week. The exploit evidence (L494/L497) says the
opposite of what the rows report. The planflat attribution survives the dose check I could compute, but its headline
mixes two experiments. The gate fix is right and non-binding, and the new plan code has three silent no-ops.

1. **The sign of the wife exploit is inverted** (L494, L497). `ml/phase3_feeding.py` prints `won | 3`, then
   `won | NOT 3`, and `difference = rate_three - rate_not`. Its own output on `C:/ares/pack/it3` for "HE is stronger at
   3" is won|3 **21.8 %**, won|not3 **20.4 %**, difference **+1.4**; L497 writes "won when picking 3 20.4 % (+1.4 in
   favour of NOT picking 3)", i.e. it read the first column as the stratum's overall rate and the second as "won when
   3". L494 inverted the same two columns on `h2h_planmix` (table 22.6 vs 20.0, +2.6; row "won 22.6, won when picking
   3 20.0"), while L478 read the same instrument correctly (+0.2). Re-derived with a cluster bootstrap over 39 911
   game-seat clusters (4.0 picks per cluster, one outcome per decision maker): **+1.43 pp, 95 % [+0.79, +2.07]** - the
   advantage of picking 3 is outside zero, not a penalty inside it. The equal stratum is +0.70 [-0.50, +1.84] for
   phase 3; the only negative stratum is our-engine-fatter (-0.08, [-0.73, +0.56], noise). What it changes: the
   premise "we feed his engine and lose" is not in these games. What is in them is that the champion already trims
   phase 3 by 4.9 points when the opponent's engine is up (36.1 % -> 31.2 %) and the residual picks do at least as
   well. The 12 000-game world can stay as a wider distribution, but it may not be justified by L497, and the exploit
   test must be re-read: it asks whether a player trained against a non-caller generalises, not whether it stops a leak.
   (Sample caveat: `it3` holds 8 phase picks per game, 159 992/20 000 - the ledger calls them "160k picks" without
   saying the corpus is capped.)

2. **The phase critic's provenance is misrecorded, and the quoted AUC is the error L493 fixed the same day.** 
   `phase_it3_s1/train_metrics.json` carries `data: C:/ares/pack/it3`; that pack was written 03/12 22:11-22:12 from
   `C:/ares/data/it3`, the corpus `it3_s1` trained on (L485: 20 000 games written by **it2**), and 4.5 h before
   `2026-12-04_planmix` was frozen (04/12 02:49). `mull_it3_s1` says the same. So both refreshes were trained on it2's
   play, not "the current player's own games", and the same corpus that read +0.4 as a value member (L485) was worth
   +3.1 as a phase critic. The quoted `0.9211 vs 0.9130` compares two own-corpus numbers. The accept does not rest on
   it: on the common pack, all rows, the deployed phase reads **0.8826** and the candidate **0.9126** on fresh20k's
   160 000 PICK_PHASE rows (+3.0), 0.8688 vs 0.9057 on planmix's 320 000 (+3.7). The candidate also has *half* the
   training rows (150k against 288k), so this is not a volume effect. What it changes: the claim is "an 18/11 phase
   critic was beaten by one from it2's games", not "refresh the brick on the current player"; L493's promised same-rows
   restatement has no artefact - the numbers above are it.

3. **The phase1 cell is sound; what is missing is the anchor.** 5 000 games, both directions above 50: as A **54.08
   [52.12, 56.03]**, as B **52.20 [50.24, 54.16]** -> 53.14 [51.76, 54.52]. One brick (fingerprints b35f6... ->
   0ac4b...), same policy, trio and mulligan; the phase net is the *deciding* seat's, and the incumbent's is unchanged,
   so the per-seat wiring is not an asymmetry - it is the only correct way to ask the question. The closest "fresh
   data" control already exists: the mulligan refresh, trained on the *same* it3 corpus, moved the result by
   +0.7 (null). But phase1 has **no NETWORK number**; the last level (53.87) belongs to planmix, and a phase critic is
   exactly the brick most likely to move the NETWORK number. One cell (2 x 4 000) before the next brick.

4. **The planmix pool is a replication, not a rescued reject - but it is the fifth test of the night.** Sample 1
   51.11 (51.18/51.04), sample 2 51.24 (52.40/50.08); they agree to 0.13 and all four direction-cells are above 50
   (sign test p = 1/16). Pooled **51.175 [50.20, 52.15], z = 2.35**. So the post-hoc second sample did not bias the
   point estimate. The residual is multiplicity: div, it3, link1 and two planmix samples were decided in one night at a
   nominal 5 %; z = 2.35 does not survive a five-test correction (~0.09). Honest statement: +1.2, range 0 to +2.5; the
   champion order is unaffected because the next brick is already judged against planmix/phase1.

5. **The planflat attribution survives the dose confound, but L492's headline mixes two experiments.** The trigger
   `opponentBlueAtLeast:2` holds in **85 % of phase picks** (it3 pack; the opponent reaches two blues in essentially
   every game), so the conditional world plays the when-mix in ~85 % of picks and the flat world in 100 %. A 15 % dose
   difference cannot produce a 2.7-point swing, so the trigger claim is *stronger* than the row admits. What does not
   hold: L492 compares the conditional world's +1.2 (against it2, **old** phase critic) with the flat world's -1.5
   (against phase1, **new** phase critic), and the plan is about which phase to pick while the phase critic prices
   phases. The one-variable contrast that exists is flat vs phase1 (same everything except the value member): -1.52
   +- 0.71, z = 2.14. Honest claim: "at the same phase critic, the conditional member beats the always-on member by
   ~1.5 points"; the third arm (when on 25 % of games) is still the clean decomposition.

6. **The wife world still has no fatter engine.** The first attempt died because seat B built fewer blue cards than our
   seats; the new one fixed the pick (seat B calls 3 in **3.5 %** of picks over the first 1 000 games, our seat 26.5 % -
   the same order as the smoke's 2.1 %) but not the engine: `blue_cards_count` (played blue cards, the engine) at phase picks
   is **0.241 for the profiled seat, 0.290-0.301 for our seats, 0.263 in normal self-play** (scaled /25; ~6.0 against
   ~7.4 cards). Refusing phase 3 mechanically reduces its own activations, which may explain the direction. So the cell
   named "the champion playing the engine plan" is really "the champion not calling 3", and the exploit test is not the
   exploit. Either raise the engine side (nudge rate 1.0 - the phase profile is independent of that rate, so the
   "compulsion starves" argument does not apply - and a blue-specific preference), or verify the blue stock per seat
   before the 12 000-game run and rename the cell. The "ten games before scale" rule needs this metric, not only the
   pick rate.

7. **The same-rows gate is a legitimate fix that cannot fail, and its baseline is read through the wrong layout.**
   Scoring both sides on one pack is Review 2's rule applied to phase/mulligan, and it admitted a candidate the cell
   then rejected (mull1 50.68), so no false positive was smuggled in. But (a) `TOLERANCE_AUC = 0.05` exceeds the whole
   observable range of the mulligan (0.554-0.578): on fresh20k's 156 128 MULLIGAN rows the deployed reads **0.5555**,
   the candidate **0.5760** (+0.02), so the check is non-binding; (b) `value_rows.score` never reads the model's
   `observationHash`, so the deployed mulligan (`bc449b70`) is scored on a `99e231bd` pack and its 0.5555 is a partly
   scrambled model (L498: r 0.44-0.53 against correct-layout critics, 0.60-0.85 among them). The bar is the champion
   *through the bug*. (c) phase1 and planflat were gated at 17 checks, before this fix; only mull1 had 19. Fix: refuse
   or loudly flag a hash mismatch in `same_rows_auc`, and scale the tolerance to the brick's measurable range (or
   require dAUC >= 0 with a clustered CI).

8. **Three silent no-ops in the new plan code.** (a) `phaseProfile2` is read only for
   `PlayerDifficulty.AGENT_V2`; `gen_corpus` does not require such a seat, so `--phase-profile2` alone (default
   matchup `AGENT:AGENT:1`) is a flag that does nothing, and `test_plan_flags` only asserts the flag reaches the
   command. (b) `phaseProfileRate=0` is silently clamped to a no-op and the only print is at class load; a profile that
   is set and never fires looks exactly like one that fires. (c) The queued `junkMargin=0` cell (L496) cannot be
   "keyed to the candidate's policy": `junkMargin` is a global property and `treatedSeat()` gates only
   horizon/playoutOpponent/leaf, so `run_cell(extra=["...junkMargin=0"])` sets 0 for **both seats in both directions** -
   the swap compares a treated player with itself. Add a per-seat effective margin and a test that the two seats see
   different values before that cell runs. Also: `--opponent-code` silently rewrites the matchup to AGENT_V2, which
   switches on `heuristicPhase` for seat B - a second behaviour bundled into "the opponent's plan"; and
   `planNudgeRate=0.5` is per decision, so "press every blue action" is half-strength.

9. **The read-side trap that cost me a pass.** `DecisionLogs.seatOf` writes 0/1 for our AGENT seat, 2 for a non-agent,
   **3 for AGENT_V2**, while the pack docstring says 0/1. My first count over seats 0 and 1 read both at 26.5 % and
   would have called `phaseProfile2` a no-op. Any per-seat instrument in the wife world must use the marker, and the
   docstring must be corrected.

**Standing consequences**

- `phase3_feeding.py` prints `won(pick3) - won(not3)` with named columns and a **game-clustered** interval, and carries
  a unit test on a 5-pick synthetic corpus with a known sign. A row may not quote the table without the sign in words.
- every ledger row copies the `data` path and date from `train_metrics.json`; "the current player's corpus" is checked
  against the pack's mtime versus the player's freeze time (here: it3 < planmix by 4.5 h).
- a brick's quality is quoted **same-rows, all rows**; an own-corpus AUC may appear only beside the same-rows number.
- a new champion is not the champion until it has an anchor cell in the same design (phase1: none yet).
- a JVM-property treatment must be shown to reach the seat it claims: `treatedSeat()` gates horizon/playout/leaf only;
  `junkMargin` needs the same gate and a test that the two seats see different margins.
- a generation with a per-seat plan flag fails at startup unless the matchup contains that seat's difficulty, and prints
  a fired/asked count at shutdown; `phaseProfileRate=0` with a non-empty profile is an error.
- the `seat` field is documented as 0/1/2/3 with its meaning; a per-seat reader that sees only 0/1 fails loudly.
- an accept that would not survive the night's family is written as "point estimate, not resolved"; the family size is
  recorded with the accept.

## Review 6 - 06/12 (external critic: the night of five nulls)

Verdict: **the phase1 champion stands; the world family is not five nulls, it is one underpowered experiment with a
quality confound, and one row names the wrong member.** The count is redundant, not informative: the per-card bits carry
the signal and the model already uses them more than the count. L511 is a statement about one retrained member, not about
information. The one positive (planmix +1.2) is not immune: it is the same one-member swap, it installed a better member,
and it used twice the world dose. The wife cell did not replace the member L503 says it did.

1. **The wife cell removed the planmix member, not the oldest one.** `2026-12-05_wife/RUN.json` has
   `built_from.value = [wife_s1, phase1.value_2, phase1.value_3]`; `phase1.value_3` is `rot_nocode_s1` (data
   `nocode/rot0..9`), and the member that disappeared is `phase1.value_1 = planmix_s1` (data `planmix`). L503's
   "`value_3` (the 27/11 `rot_nocode_s1`) was replaced" is false: the oldest member stayed and the +1.2 world winner was
   removed. The other four cells replace `value_3`. So the five are not the same treatment, and L503's "the oldest-brick
   hypothesis takes a hit" tests a swap that did not happen. L503 also calls `rot_nocode_s1` "the 27/11 member"; its
   `train_metrics.json` is dated 01/12 13:02 and trained on `nocode/rot0..9` - the age label is wrong too. Fix the row
   before it is cited again.

2. **The member the four non-wife cells replace is the trio's strongest, and every new member is weaker on the gate's
   own measure.** Same rows, `fresh20k`, mean R2 over types (the gate's `same_rows`, 10k rows/type): `rot_nocode_s1`
   **0.6468**, `planmix_s1` 0.6286, `it2_s1` 0.6255, `it1_s1` 0.6234; wife 0.6081, engine2 0.6354, nocount 0.6223,
   income 0.6314, myengine 0.6363; the gate's 27/11 ruler is 0.6167. All five world members are below the member they
   replace, and the trio mean falls by 0.0035-0.0081. The gate compares each candidate member with the *opponent's*
   `value_1` (0.6286 - 0.03 = 0.5986), not with the member actually replaced (0.6468 - 0.03 = 0.6168); the wife member
   (0.6081) would fail its own tolerance against the replaced member but passes against the wrong baseline. The one
   positive is the mirror image: planmix replaced `it1_s1` (0.6234) with `planmix_s1` (0.6286), a **quality upgrade**,
   and the five nulls are quality downgrades. The sign of every cell follows the sign of the member-quality change; the
   night cannot separate "the world" from "which member was swapped". This is Review 3's L451 confound, repeated five
   times. A quality-matched swap is still missing.

3. **The worlds trained the value member; the plan lives in the phase critic, and the phase critic was not trained.**
   The 1-2 world's "1+2 = 60.5 %" is the *generation* distribution (L512), not the candidate's play: every candidate
   deploys the champion's per-seat phase critic (`members.json`), so the player's phase mix in the cell is the
   champion's, not the world's. The same holds for the caller/non-caller/engine worlds: the world's plan is in the
   generated opponent, not in the candidate. The one brick that paid (+3.1 self-play, +2.8 vs NETWORK) is a full-weight
   **phase critic**, the brick that decides the phase; the five worlds changed a value member, which is a 1/3 vote in
   an ensemble and only pivotal when the other two disagree. The owner's "play 1-2 more / do not call 3" is a phase
   choice; a value member cannot implement it. The correct test is a phase critic (and/or policy) trained on the
   world's `PICK_PHASE` rows, or a whole-trio swap, not one member. Until that runs, the five nulls do not test the
   owner's plan hypothesis.

4. **The count is redundant with the bits; L511's "the count is information" is not a valid test of the owner's
   claim.** On `it3`'s 159 992 `PICK_PHASE` rows, `popcount(cards:opponent_blue_*) == round(op_blue_cards_count*25)` on
   **90.0 %** of rows; the other **10.0 %** are exactly **one higher in the count, never lower** (the count sees one
   BLUE-coloured played card that is not in the 83 project-card bits - a blue corporation is the likely class). Linear
   nested R2 on `margin/20`: opponent count **0.0616**, 83 bits **0.2247**, both **0.2254** - the count adds 0.0007.
   Permutation on the deployed trio (40k rows): zeroing the opponent count costs **-0.0032 R2**; shuffling the 83-bit
   identity while preserving each row's popcount costs **-0.037 to -0.067**; zeroing
   `ctx:opponent_activated_blue_cards` costs **-0.0003**. The trio uses composition 12-20x more than the count. The
   famous "-1.36 on the count, -0.06 on activation" is a regression of the trio's *output* on four aggregates with
   the 83 bits omitted; adding the bits raises that R2 from 0.568 to 0.635, and the bits add 0.067 - it is a
   descriptive coefficient, not the network's weight. `ctx:opponent_activated_blue_cards` is
   `(activatedBlueCards.size + activatedBlueCardsTwice.size)/10` (ObservationBuilder), reset by
   `clearRoundResults`: a **round-reset count of activation events** (45.5 % zeros at phase picks, mean 0.73 -> 3.23
   from rounds 1-4 to 13+), not activation depth. The 7-9 pp split is composition/timing, not a separate quality axis.
   L511's member was retrained without the count but with the bits; it is worse on the champion's distribution
   (0.6223 same-rows) - a fit/ensemble statement. A same-rows R2 comparison settles the *information* question (the
   bits win); it cannot settle the *play* question, and L515's bits-only member (0.6288) is an R2 result, not a cell.

5. **Five arms, one experiment: the nulls are jointly negative, and the one positive is not immune.** The five cells
   read 49.18 [47.80, 50.56], 49.45 [48.07, 50.83], 47.08 [45.70, 48.46], 48.69 [47.31, 50.07], 48.31 [46.93, 49.69]
   - all below 50; the joint mean is 48.5 %, the sign test is 5/5 (p = 1/32), and if treated as independent the
   combined z is about -4.6. They share the champion, the phase critic, the mulligan, the replaced slot, the training
   seed and the own 20k corpus, so they are not five zeros; they are one common negative. The reported CIs are game
   noise only; the between-trio draw is +-4 points (L173/L204), so "worlds do not work" generalises over a ruler that
   can move 8 points. The planmix +1.2 is z = 2.35 (p = 0.019); over the six world cells the Bonferroni threshold is
   0.0083 and the family-wise error at nominal 5 % is **26.5 %**, so it is not resolved - and it is confounded by the
   quality upgrade (finding 2) and by the dose (20k world + 20k own = 50 % world, against 12k + 20k = 37.5 % in the five
   nulls). The phase1 result is a different test: one full-weight phase brick, **53.14 [51.76, 54.52]**, i.e.
   +3.1 [+1.76, +4.52], on 5 000 games (z ~ 4.5) and +2.8 [1.3, 4.4] on the NETWORK anchor; the engine source is unchanged
   (`git diff --name-only 037a8098 5f53f3bc -- src/main` is empty), so the anchor is a real replication. It survives
   the family; the planmix point estimate does not.

6. **The candidate is not fresh, and "gate green" is a floor, not a quality match.** All five deploy the champion's
   `models/mulligan` (18/11 packs, layout `bc449b70`; every other brick `99e231bd`), the value members are 01/12, 03/12
   and 04/12, the policy is 02/12. L514 concedes the mulligan; what it understates is that the world corpora were
   *generated by that same misaligned player*, so the member is trained on games whose mulligan decisions came from a
   scrambled critic. The gate's phase and mulligan same-rows checks are self-comparisons for these candidates (the
   bytes are the champion's own), and its mulligan layout warning is non-fatal for a copied brick; the "19 checks" is
   not 19 independent quality checks. The cells are valid as "one fresh member inside this partly stale player"; they
   are not a current player in a world.

7. **The abuser world was never built, and the proposed engine column needs new data.** The only world with a fat
   opponent engine would teach the owner's concept; none of the five has one. The wife world's blue stock is 0.241
   against our 0.290-0.301; the caller world's is **0.179** against 0.249; `preferActiveCards2` makes the opponent
   build *less* (0.202 against 0.258, L509). A caller spends the turns that build the engine, so `preferPhase2` cannot
   produce the abuser. The queued `engine2` "abuser" is a caller with a thinner engine, not the abuser; the knob that
   would build a fat engine without competing with the economy does not exist. The proposed
   `opponent_engine_score = sum(activations last round + 1)` cannot be computed from the packs: the observation has
   only the round-reset count, not per-card activation history, and the raw corpora are deleted (only `itprobe`,
   `opp_engine`, `plancond2`, `engine` remain under `C:/ares/data`). "No new data step, because the encoder change
   re-derives the observations" is false; a new column needs new games.

8. **Two smaller artefacts.** (a) `2026-12-05_phase1/RUN.json` still says the phase critic was "trained on 20 000 games
   written by 2026-12-04_planmix"; it was trained on `it3`, written by `it2` (L500 corrected the ledger, not the
   bundle). (b) The engine-twin cell (L508) is 50.19 [48.8, 51.6] - a null, not a demonstration that a plan code is
   strength-neutral; a +-1.4 style effect is not excluded. (c) `ml/phase_gradient.py --seat our` still filters seats
   0/1, while `AGENT_V2` is seat 3 (Review 5, item 9); in a normal corpus it silently drops the strong seat's rows. The
   wife-world read is unaffected (our seat is 0/1), but the instrument is one corpus away from a no-op.

**Standing consequences**

- A value-member swap is a 1/3 vote and a quality statement, not a world test. Test a plan by training the **phase
  critic** (or the policy) on the world's `PICK_PHASE` rows, or swap the whole trio; report the candidate's own phase
  mix, not the generation corpus's.
- The gate compares the new member to the member it **replaces** on the same rows, and the candidate trio to the
  incumbent trio; "gate green" means "not broken", never "quality-matched".
- The five world cells are one family: quote the joint estimate and the sign test, state an equivalence bound, and give
  a +1 effect the games it needs (10-20k, not 5k). "Null" means "not resolved"; five point estimates below 50 are a
  negative, not five zeros.
- The count is redundant with the 83 bits; never quote L511 as "the count is information". The next test is a
  full-trio bits-only cell (mask all eight aggregates) and a play cell, not one member; L515's R2 is the information
  check, not the verdict.
- The engine-strength column needs a new encoder and new games; the abuser world needs a blue-specific build
  preference that does not compete with the economy. `preferActiveCards2` is not that knob.
- Every per-seat instrument uses the 0/1/2/3 marker; a copied foreign-layout brick is a warning, not a clean baseline.
  Fix `phase_gradient --seat our`, the wife row, and the phase1 `RUN.json` provenance before the next night cites
  them.

## Review 7 - 06/12 (external critic: the phase brick pays twice)

Verdict: **the phase brick probably pays, but not for the reason the row gives; the row's central evidence is a
cross-corpus comparison that reverses on the same rows, the plan-world "replication" swapped the wrong member, and the
gate was loosened on a calibration that is off by 3-5x.** I re-derived on `fresh20k` PICK_PHASE (20 000 rows, 2 500 games,
game-clustered paired bootstrap, 2 000 draws) and on `planflat`/`plancond2mix` (packs none of the audited members trained
on). Nothing here required a JVM.

1. **"The new phase critic reads WORSE on its own corpus" is false on the same rows.** L528/NOTES/KNOWLEDGE compare
   R2 0.5572/AUC 0.9132 (`phase_plan2_s1`, val rows of `plancond2mix`) with 0.5811/0.9211 (`phase_it3_s1`, val rows of
   `it3`) - two different corpora, two different validation splits, exactly what Review 5's standing consequence banned.
   Scored on the same 20 000 PICK_PHASE rows of `fresh20k`: **0.6271 / AUC 0.9142 (replaced) vs 0.6413 / 0.9184
   (candidate)**, dR2 **+0.0142 [+0.0097, +0.0186]**, dAUC **+0.0041 [+0.0017, +0.0067]**, 2 000/2 000 bootstrap draws
   positive (10 000 rows: +0.0129 / +0.0031, same sign). The gate printed this same-rows AUC. Consequence: strike the
   "uncomfortable part" - the phase2 accept is a plain quality upgrade plus a play gain, and it is **evidence that the
   phase brick's quality does predict its play**, not the "strongest form of L524". The false claim is already on the
   front page (`KNOWLEDGE.md` line 10) and in the bundle NOTES; it must be corrected before it is cited again.

2. **The accept is one cell, and the day's own later rule forbids adopting on one cell.** L528 (18:06) moved the pointer
   on as A **50.64 [48.68, 52.60]** (covers 50), as B **53.38 [51.37, 55.38]**, pooled **52.01 [50.63, 53.39]**,
   z = 2.84, p = 0.0045. At 19:22, L529 wrote: "a single cell above 50 is never a candidate for adoption ... only the pool
   (or an independent replicate) decides". Over the day's seven cells (plancond2, bits + its hand reverse, aligned,
   projectbuilds, blueplayout A and B, phase2) the Bonferroni threshold is z = 2.69: the corrected interval is
   **[50.11, 53.91]** - it survives by 0.11 points, and dies at a twelve-cell family ([49.98, 54.04]). The prior that the
   phase brick pays is real, but a prior is not this cell. Consequence: either the pointer move is recorded as
   **provisional** and a pre-declared 2 x 2 500 replicate runs, or L529 is applied retroactively. The "pays twice" pattern
   is 2/2 with the second test selected after the first paid; it is not a law yet.

3. **The world's contribution to the second payment is unidentified.** `plancond2mix` is 20 000 `it3` games - the replaced
   critic's own training corpus - plus 14 000 world games (59 %/41 %; `train_metrics.json`: 33 543 games, data
   `plancond2mix`). The marginal arm is therefore 14k world games, and the cheap control (a phase critic on the same 14k
   world alone, or on 34k of the champion's own play) was not run. What the cell licenses is "**another refresh of the
   phase critic pays**", which is a data-volume / on-policy statement, not "the plan world teaches the phase critic".
   `plancond2mix` is also the corpus that had already failed as a value member (L523) - a second shot at the same
   corpus, which is legitimate only if the "phase brick owns the plan" logic is stated before the shot (it was, in
   Review 6), but it must be counted in the family.

4. **L523 swapped the wrong member and is not a replication of L488.** `2026-12-06_plancond2/RUN.json` has value
   `[phase1.value_1, phase1.value_2, plancond2_s1]`, and `phase1.value_3` is `rot_nocode_s1`: the row says "value_1
   (`planmix_s1`) replaced" - false, again (the L503 defect, repeated). On `fresh20k` (10k rows) the new member reads
   **0.6295 against rot's 0.6468: dR2 -0.0173, clustered 95 % [-0.0197, -0.0153], 200/200 negative.** The trio-mean gap
   is exactly one third of that (-0.0058). So the cell is a **resolvable quality downgrade** (both directions below 50:
   49.6 and 48.0), and it is not the L488 swap, which replaced `it1_s1` (0.6234) with `planmix_s1` (0.6286), an upgrade.
   Consequence: "the plan world does not replicate" and "the one positive does not reproduce" are not supported; the +1.2
   stays *unresolved* (as L523's own last line says) and the row must name the slot and the quality gap.

5. **The trio bar was loosened on the wrong noise, and it dilutes a one-member swap 3x.** The stated calibration
   ("0.004-0.006 at 10 000 rows: 0.6221 at 5k vs 0.6286 at 10k") is the *level* noise of one member on a nested subsample,
   not the noise of the paired difference the gate measures. Paired, game-clustered dR2 between two different members at
   5k rows is ~0.0012 (`it1` vs `it2` +0.0034 [+0.0011, +0.0059]; `planmix` vs `it2` -0.0023 [-0.0046, +0.0001]) - so the
   -0.0173 above was resolvable, and the 0.005 bar was right. Worse, the gate compares **trio means**, so a one-member
   swap reports one third of the member gap: a 0.01 trio bar admits a **0.03 member downgrade** - exactly the wife-type
   downgrade (-0.02) that L518 said the old gate wrongly allowed. Fix: compare the swapped member to the member it
   *replaces*, paired and clustered; keep the trio mean as a secondary check; derive the bar from the paired SE; and
   record a bar change as a **protocol deviation** applied to the cell it was blocking and to the accept it now allows.

6. **The layout refusal->warning does not distinguish the inherited defect from the candidate's own.** `same_bytes` is
   already computed in `same_rows_auc` and is not used for the decision. The correct rule is one line: a brick that is the
   champion's own bytes (inherited) is a warning; a candidate's **own** brick on a foreign layout is a refusal. As written,
   a future candidate can ship its own stale-layout brick and pass with a print. The phase2 gate itself is fragile on the
   same check: with the 27/11 ruler it passes the mulligan by **0.0007** at 10k rows (0.5571 vs 0.5664) and **fails** at
   2k (0.5420 vs 0.5749) - on a brick whose bytes are identical to the champion's (full pack: 0.576 vs 0.5555, so the
   gate's 10k head of the pack even has the sign reversed).

7. **The brick audit and the gate's common pack are contaminated by the member that trained on them.** `bits_fresh_s1`
   has `data: C:/ares/pack/fresh20k` and is ranked on `fresh20k`: 0.6625 (5k) / 0.6671 (10k), "the strongest member".
   On packs it did not train on the order reverses: `plancond2mix` - planmix **0.6259**, it2 0.6029, bits_fresh 0.6013,
   it1 0.5980, rot **0.5937**; `planflat` - planmix 0.6136, it2 0.5851, rot 0.5761, bits_fresh 0.5810.
   "The champion deploys its 5th and 7th strongest critics" (L520) is a property of the pack, not of the members, and the
   audit's own `data` column showed it. Consequence: `brick_audit`/`same_rows` must read each member's `train_metrics.data`
   and refuse or flag the common pack (METHOD 4); the queued `bestof` must not be built from this ranking; and "rot is the
   strongest member" (L518) is a single-pack statement too - on `plancond2mix` it is the weakest of the five.

8. **L524's premise is a tie, and its rule is contradicted by the day's accept.** The bits trio reads 0.6393 vs 0.6336 on
   `fresh20k` - with the in-sample `bits_fresh` inside it. On neutral packs it is a tie: **0.5920 vs 0.5916** (`planflat`,
   nobody trained on it) and **0.6095 vs 0.6075** (`plancond2mix`, where `view_bits` is even partly at home). So the bits
   trio was not "better on the same rows"; it was equal, and the -4 points (45.84/46.16 -> 46.0 [44.6, 47.4]) is "equal
   corpus quality, worse play", which is still a real finding about the states the search evaluates but is **not** "quality
   inverted". The phase2 accept is the counterexample: a same-rows quality upgrade that paid. The defensible rule is
   per-brick: same-rows R2 is a **floor**, equal-quality bricks can differ by 4 points in play when the input view changes
   what the leaf can see, and the phase brick's quality has predicted its play twice. `NOW.md` rule 3 also still says "the
   bits class is the deployed form of that" - the deployed trio is `{planmix, it2, rot}`, full model.

9. **The `aligned` link makes the second payment conditional, and the merged headline is not the served seat.** `aligned`
   is 50.21 [48.82, 51.60]: the link's *level* is +-1.4, so phase2-vs-phase1 is **+2.2 +- 1.0** (not +2.0 +- 0.7), and if
   `aligned` were at the top of its interval the second payment would be +0.4. The adoption is defensible as correctness
   (the hash mismatch is real; the fix is one brick), but the ledger must mark the link "level not measured, defect
   fixed" and not sum it as a gain. And `PLAY.md` says Test = **AGENT_V2** = the strong seat, which serves `phase2` on
   that seat: the served player's measured number is **53.38 [51.37, 55.38]**, not 52.01; the other seat reads 50.64.
   Quote the seat in the ledger, the bundle and `PLAY.md`.

10. **`brick_gate.gate()` sends the champion into `allow_extra_mask`, and the "19 checks" is not reproducible.** The
    documented command `py -3 ml/brick_gate.py <bundle> --champion <models>` calls `gate()` -> `gate_pieces(..., common_pack,
    max_rows, champion, ...)`; the 7th positional parameter is `allow_extra_mask`. Demonstrated: `check()` receives
    `allow_extra_mask='MY_CHAMPION_MODELS'` and `champion=<the pinned 27/11 ruler>`, while main prints the champion you
    asked for. Consequences: `--champion` is a silent no-op, extra masks are always allowed, and any freeze that used the
    documented command (the only caller of `gate()`) judged the phase2 bundle against the 27/11 phase and the **misaligned
    27/11 mulligan** - which is why that check passes by 0.0007. `test_brick_gate.py` mocks
    `gate_pieces`, which is why it cannot see this. This is the fifth silent no-op of the week and it sits in the
    instrument that decides every accept.

**Standing consequences**

- A brick's quality is quoted **same-rows, on a pack the brick did not train on**, with the pack named; a member whose
  `train_metrics.data` is the common pack is a leak, not a quality. Own-corpus val numbers of two bricks are never
  compared (this is L528's defect and it reached `KNOWLEDGE.md`).
- The value gate compares the **swapped member to the member it replaces**, paired and game-clustered; the trio mean is a
  secondary check. A change of tolerance is a protocol deviation: state the paired noise it is derived from and apply it to
  the cell it was blocking.
- No accept on one cell: pre-declare the replicate (2 x 2 500) or write "provisional, pointer NOT moved". L529 applies to
  L528 retroactively unless the replicate is already running.
- A cell that changes four bricks (the bits class) is not a verdict on a class; it bounds. One cell per axis means
  "bounded below ~1.4" (`projectbuilds` 49.3 [47.9, 50.7]) or "~1.3" (blueplayout pool 50.36 [49.38, 51.33]), not "the
  axis is closed".
- `brick_gate.gate()` must be fixed and pinned by a test that `comparable.check` receives the champion it was given;
  `same_bytes` must separate an inherited layout defect (warn) from the candidate's own (refuse).
- The plan-world row L523 must be rewritten (slot, replaced member, quality gap), and "does not replicate" withdrawn; the
  +1.2 remains unresolved.
- Correct `KNOWLEDGE.md`, `NOW.md` rule 1/3, the phase2 `NOTES.md` and `PLAY.md` (served seat, the false own-corpus
  comparison, "the bits class is deployed") before the next night cites them.
- The NETWORK anchor is still missing for `phase2`; at 2 x 4 000 games it resolves only +-1.1, so it can catch a large
  loss but cannot confirm +2.0. It should be run before the next pointer move, not after.

## Review 8 - 07/12 (external critic: the contrast story and the flat anchor)

Verdict: **the +2.0 is a real game-level result (z = 4.0 over 10 000 games) and survives multiplicity, but "contrast" is
not identified: the L1 statistic is measured on the wrong object against a stale constant, the ordering is not monotone
in the outcome, the winning and the null critic are tied on the common pack, and the champion's own phase-3 rate fell 2.9
points. The flat anchor plus that behaviour change is the signature of a matchup/calibration effect, not a general
strength gain.** Re-derived from the two bundles' `RUN.json`/`NOTES`, the cell JSONs, the chain files, and the packs
(`world4own`, `onpolicy3`, `phaseworld4/5/6`, `plancond2`, `it3`); `brick_audit --select-slot`, `world_probe.py`,
`bundle_accept.py`, `DecisionLogs.sampled`, `profilePhase`/`forcedPhase` were read in code. No JVM was run.

1. **The L1 table is wrong by construction, and the on-policy baseline is the instrument's own error.**
   `ml/world_probe.py` carries `CHAMPION_PLAYER = {1:0.135, 2:0.270, 3:0.223, 4:0.119, 5:0.254}` ("row 373, deployed
   flags"). The champion (`2026-12-06_phase2`), as measured in `onpolicy3` вЂ” 12 000 games it wrote itself, 96 000 picks,
   `seatphases_onpolicy3.json` вЂ” calls phase 3 at **0.277**, not 0.223. The on-policy corpus's "L1 0.109" is exactly the distance between
   that stale constant and the champion (0.024+0.005+0.054+0.000+0.026); its true distance to the player's mix is
   **0.000** within sampling. Re-derived against the measured champion mix: **0.000 / 0.364 / 0.539**, not
   0.109/0.259/0.461 (phaseworld5 0.231, phaseworld6 0.545). The verdicts survive by luck (world4 > 0.35), but every
   quoted distance and the pre-declared 0.35 bar were calibrated on a reference that is not the champion. This is the
   silent-no-op class the project fights: the probe is structurally unable to report the player's own mix as 0.

2. **The "dose" is the wrong object, and the ordering is not monotone in the data.**
   The member is trained on *world + it3*, not on the world. The training mix's phase-3 share is **0.311 / 0.236 / 0.232**
   (`onpolicy3mix`, `plancond2mix`, `phaseworld4mix`), and its L1 to the champion's mix is **0.105 / 0.158 / 0.184** вЂ” not
   0.109/0.259/0.461. The cells are 49.0 / 52.33 / 52.01: the **farther** world paid **less** than the nearer one, so
   L538's "the ordering is exactly the hypothesis's" is false. The two paying *mixes* are within 0.004 of each other in
   phase-3 share and differ by 0.043 in phase 4 and 0.037 in phase 2 (their worlds differ by 0.12 in phase 4: 0.128 vs
   0.244); the three corpora also differ in writer (plancond2 by `phase1`, the other two by `phase2`) and date. What the
   three cells license is "a phase critic trained on a mix whose phase-3 share is ~0.23 beats one trained on 0.31" вЂ” a
   calibration statement, not "the worth of the avoided phases". The controls that would separate them are missing: a
   world at the same mix share with a different phase 4 (`4:0.10` instead of 0.24), and the phase-3-heavy mirror (a
   demonstrator that calls 3 *more*, the direction `it3`'s 0.331 came from).

3. **The "own-corpus better, plays worse" paradox is the Review 7 error repeated, and the same-rows numbers destroy it.**
   L535 compares the on-policy critic's own-corpus R2 0.6020/AUC 0.9213 with `phase_plan2_s1`'s 0.5572/0.9132 measured on
   *its* corpus вЂ” the exact cross-corpus comparison Review 7 item 1 banned. On 10 000 `fresh20k` PICK_PHASE rows
   (`value_rows.score`): **phase1_it3 0.9105, plan2_s1 0.9136, onpolicy3mix_s1 0.9142, world4_s1 0.9138, world6_s1
   0.9118**. The winner and the null are tied at 0.0004, and the winner is *worse* on its own corpus (0.5687 vs 0.6020).
   The paradox is an artefact; what is left is a behavioural difference, not an accuracy difference.

4. **The champion's own phase-3 rate moved, and the anchor excludes a transfer.** `world4own` (400 games written by the
   frozen champion, both seats) calls phase 3 at **0.2484** against `onpolicy3`'s **0.2771**: **-2.85 pp [-4.28, -1.39]**
   (game-clustered bootstrap, 400 games). The training mix it learned from was 0.232. So the brick did not only "teach the
   worth of avoided phases": it shifted the induced policy toward the demonstrator's mix. The anchor is
   **62.65 [61.59, 63.71]** against 63.00 [61.94, 64.06], difference **-0.35 +- 0.76**; if the +2.0 were a general gain the
   anchor would read 65.0, which is 3.1 SE above what was measured. L542's "(2) the gain is in the region the anchor
   cannot see" is a rationalisation: the data say the gain is specific to the opponent. The separating experiment is cheap
   and not run: a 2 x 2 of the opponent's phase-3 call rate (high: `-Dares.agent.phaseProfile2=3:0.6` or
   `preferPhase2=3`; low: `3:0.05`) x the critic, logging both seats' picks and the winner. If the edge is letting the
   old seat call 3, it should vanish or reverse against a non-caller (`2026-12-05_wife` is one) and grow against a caller
   (`engine2`). Quote the served seat too: the cell's seat B reads 53.16 and 52.20, not the pooled 52.01.

5. **The arithmetic survives multiplicity; the replication unit does not.** Pooled 52.005 over 10 000, SE 0.4975,
   z = 4.03. The night ran six self-play cells (phase2 A/B, phase3, value3b, world4 A/B) plus two anchors; Bonferroni
   k = 6 (z = 2.64) gives **[50.69, 53.32]**, k = 20 (z = 3.02) gives [50.50, 53.51] вЂ” ">= 50" survives, and I withdraw
   the "multiplicity kills it" attack. The weakness is different: the interval is a **game** interval conditional on one
   training run (seed 1, one corpus draw). L173's seed lever is ~7-9 points between identically trained trios; no second
   training seed was run, and two cells on the same member cannot estimate that variance. The prediction was pre-declared
   (chain docstring at 02:26, before the corpus), but the replicate chain (`phaseworld4b_chain.py`) was written at
   **04:20:38, 32 s after cell A finished at 04:20:06** вЂ” the rule pre-declared a replicate, not a blind second sample.

6. **The two nulls are one corpus, two bricks; and the value "loss" is a null.** `phase_onpolicy3mix_s1` and
   `ownplay3_s1` are trained on the *same* `onpolicy3mix` (12 000 own + 20 000 it3), against the same champion, in the
   same night: independent as bricks, not as corpora. The value cell is **48.94 [47.56, 50.32]** вЂ” the CI covers 50, so it
   is a null, not a -1.1 loss, and L539's "the contrast rule holds for the VALUE brick as well" is unsupported because
   the value brick was never tested on a far corpus. The gate's +0.0058 is a per-slot comparison on the same pack that
   *chose* the slot (the chain re-implements `--select-slot` inline), a mild winner's curse: the weakest of three slots is
   identified with noise. Quality remains a floor; it is still not a predictor.

7. **The card-narrowness answer should have been "not measurable at 400 games", not "slightly wider".** Re-derived: HHI
   **0.00911** (new) against **0.00973** (block SD 0.00022 over 200 four-hundred-game blocks of `onpolicy3`); the
   correct two-sample z is **-2.0 to -2.4**, not -3.4. Top-10 0.171 vs 0.182 (SD 0.005, z -1.4), top-20 0.316 vs 0.329
   (SD 0.008, z -1.1), effective cards 109.7 vs 102.9 (SD 2.3, z +2.1). The 8-row cap is not neutral: 33.0 % of the new
   games and 30.6 % of the old are at exactly 8 builds; on uncapped games only the gap is 0.00925 vs 0.00941 (a quarter of the
   headline), and *within* capped games the new player is **more** concentrated (0.00980 vs 0.00942). Rank correlation
   0.946 and top-20 17/20 are at/above the same-player null (0.897, 15-16/20 for old-block vs old-block), i.e. they say
   "the same ordering", not "wider". Provenance: `world4own` is one chunk of an 800-game run (pack written 09:37:31, run
   finished 09:44:07; the second 400 games were never packed), generated after the question, with the phase critic changed
   вЂ” which changes the phase mix and therefore which cards are acquired. **Answer: no evidence of narrowing; the apparent
   widening is within noise and mostly the row cap; it needs >= 2 000 games and a count that is not capped at 8.**

8. **The instrument fixes: two verified, one probe with three silent no-ops, and "cannot be expressed" is false.**
   `brick_audit --select-slot` runs and picks `value_2` (0.6221/0.6198/0.6425 at 5 000 rows; 0.6286/0.6255/0.6468 at
   10 000), matching the chain; the per-slot gate is in `comparable.check` (-0.01 slot, -0.005 mean) and
   `test_gate_review7.py`, and `gate()` now passes `champion` as a keyword. `phaseworld5`'s probe did stop the lap. But the
   probe is not a playability check: `rounds_per_game = phase_rows/games` is **8.0 for every pack** because
   `--max-rows-per-game-type 8` samples 8 of ~24 PICK_PHASE rows (`DecisionLogs.sampled`; the generator's own log says
   rounds mean 26.9, min 17, max 40), so a world that ended at round 8 would pass "rounds >= 7". `capped_rows` reads
   `chunkLimit`, which is 0 for every full pack, so it is dead. The distance constant is stale (finding 1). There is no
   seat split, so a seat-B demonstrator is averaged with seat A. And the mirror **is** expressible: `forcedPhase`
   (`-Dares.agent.preferPhase2`, used on 05/12 for `engine2` at 0.85) bypasses `profilePhase`'s usefulness gate, and
   `train_value` reads both seats (`--seat` default -1). `3:1.0` on our seat plus `--prefer-cards` (blue action ids)
   raises our own rate; a seat-B caller is one command: `gen_corpus --bundle champ --opponent-bundle champ
   --opponent-prefer-phase 3 --opponent-prefer-phase-rate 1.0`, then `world_probe` with a seat split. The 0.242 is not a
   ceiling: it is *below* the champion's own 0.277, so `phaseworld5` was never a mirror.

**Standing consequences**

- `world_probe.py`'s `CHAMPION_PLAYER`/`CHAMPION_CORPUS` must be measured from the current champion's pack, printed, and
  refused if the champion's measured mix differs by more than 0.02; a hard-coded reference is a stale ruler.
- The probe must read the game's rounds (the round column's max, or the generator summary), not sampled rows, and
  `capped_rows` must test the per-game row cap; a world with < 7 rounds, or whose "mix" is an average of two seats, must
  fail.
- Every world claim quotes the **training mix** distance (world + base) and its phase-3 share, not the arm's; a "dose"
  needs a monotone outcome, and with two paying corpora at the same share the honest statement is "a low-3 mix pays",
  not "distance orders the gain".
- A phase-critic claim is a claim about the induced phase policy: report the champion's phase mix on >= 400 fresh games
  before/after, the opponent's phase-3 rate in the cell, and the seat. A same-rows AUC tie plus a rate shift is a
  calibration/convention change, and the anchor must move a second fixed opponent before "stronger" is said.
- The replication unit is the training run: a second seed on the same recipe + one cell. A 10 000-game pool is a game
  interval, not a recipe interval.
- A cell whose CI covers 50 is a null; do not write "lost 1.1", and do not extend its verdict to a different brick (the
  value brick was never tested on a far corpus).
- Card-shape answers need >= 2 000 games, the cap-free build count, and the same-player resampling null; a 400-game pack
  (half a run) can say "not narrower", not "wider". `world4own` is not a pre-declared corpus.

## Review 9 - 07/12 (external critic: three claims in one day)

Verdict: **the +2.0 mirror result stands; the two readings built on it today do not.** The caller reading rests on two
forced-phase cripples and one significant arm, and the cell meant to test it trained on callers but was played against the
champion - so "cannot be manufactured by training against callers" is not what was measured. The build-share table is one
clean pair plus two confounded points against four incumbents. The frozen NOTES still calls the withdrawn distance rule a
"mechanism", and the sweep deleted two corpora the live hypothesis rests on. Re-derived from bundles' RUN/NOTES, cell
JSONs, chain scripts, `onpolicy3`/`it3`/`phaseworld4`/`plancond2` and `disk_audit.py`; no JVM.

1. **L547's cell is a mirror, not a caller: the central sentence is unsupported.** `callerworld_vs_champ/members.json` names
   `champ = 2026-12-07_phaseworld4`, `caller = 2026-12-07_callerworld`; the chain log reads "CALLERWORLD vs
   2026-12-07_phaseworld4 ... swapped 0.477 [0.463, 0.491]". The corpus was the champion vs `phase2` clamped to 3 at rate
   0.85; the *cell* is the caller-trained member against the champion in both seats. No cell has the candidate against a
   caller. The test is L545's design with the candidate in the candidate slot; what the data say is "a critic trained on
   caller games and evaluated in the mirror is 2.3 worse, one seed"; the caller matchup is untested. The L173 seed lever is
   larger than 2.3, so even the mirror loss is one recipe draw.

2. **The "caller" arms are forced-phase cripples, and the pre-declared rule failed before the caller reading was adopted.**
   `AgentDecisionService.forcedPhase` bypasses the usefulness gate; `preferPhase2=3` forces phase 3 at the given rate, and
   `callerworld_seat3.json` shows the clamped opponent's mix is 1:0.057, 2:0.175, 3:0.491, 4:0.108, 5:0.169 - it spends half
   its picks on 3 and 0.232 on build (the champion: 0.413), so it is not the wife's fat-engine caller. The non-caller clamp
   `1,2` forbids 3, 4 and 5. The 2x2's own verdict says "NOT separated: an advantage in one clamp is a matchup effect";
   +3.56 against one cripple, -0.78 against another, +1.98 (z 1.45) against a second cripple. The champion's lower phase-3
   rate (0.248 vs 0.277) is a simpler explanation: when the opponent calls 3 the phase runs anyway, so a low-3 policy is
   nearly free against a caller and costly against a non-caller. The rescue (the non-caller arm is saturated; NETWORK is the
   substitute) changes the opponent class and was not pre-declared: a new test, not the failed one.

3. **The 88 % arm and the NETWORK anchor cannot carry "no gain against non-callers".** 88.06 [86.73, 89.27] vs 88.84
   [87.55, 90.02] is -0.78 +- 0.90 at a ceiling; the clamp removes 3/4/5, so the arm is a manipulation check. NETWORK is a
   different opponent family (62.65 vs 63.00, -0.35 +- 0.76): it says "the gain does not transfer to NETWORK", not "it is
   specific to phase-3 callers". The honest statement the record may make: **"the only measured
   positives are +3.56 and +1.98 against two forced callers, significant only against the first; against NETWORK the champion
   is indistinguishable from its predecessor; no comparable strategic caller or non-caller arm exists."**

4. **The callerworld corpus is not the wife's shape, and the mechanism offered for the loss is untested.** The opponent
   builds 0.232 against our 0.413 and was never checked for blue stock at the pick (the `phase3_feeding` check exists); the
   "wife's shape" label is an assertion, and the pack is now deleted (finding 9). It passed the gate on `fresh20k` (23/0);
   its own-corpus R2/AUC (0.6055/0.924) is not cross-pack comparable (Review 7), so the loss is behavioural. The offered
   mechanism - "our call is priced against our engine, the opponent's call changes the payoff of a call already made" - is one
   story; the free-rider story (the phase runs because the opponent calls it, our call buys only our bonus) is simpler. In
   `it3` our seat's margin when calling 3 is positive whether or not the opponent calls 3 (+2.90 vs +3.32 conditional;
   selection uncontrolled), which does not support the claim that the opponent's call reverses the price. The missing
   observable in every cell today is the candidate's own phase mix: a price change and a rate change are indistinguishable.

5. **The four-point build-share table is not identified: four incumbents, one clean pair, two 5k nulls.** The cells:
   `onpolicy3mix` vs `phase2` (5k, 49.0), `plancond2mix` vs `aligned` (10k, 52.33), `phaseworld4mix` vs `phase2` (10k,
   52.01), `phaseworld6mix` vs `phaseworld4` (5k, 49.42) - so the deltas are not on one scale, and the nulls are the later
   tests against a champion whose phase critic was already world-trained. Mix build shares 0.372/0.395/0.421/0.455; mix
   phase-3 shares 0.240/0.311/0.232/0.236. **Both** separate the nulls from the winners (phase 3 by 0.004, build by 0.026),
   so "the only monotone statistic" overstates a four-point table. The clean pair (onpolicy3 vs world4, same incumbent and
   writer) varies build and phase 3 together; the pair holding phase 3 ~0.24 (world4 vs world6) has different incumbents.
   Not excluded: phase-3 share, incumbent/saturation ("the first refresh pays, the second does not" predicts the same
   order), seed, cell size, the member's own phase mix. Excluded: distance, income alone (not monotone), member quality
   (same-rows AUC 0.9136-0.9142), writer alone (world4 vs world6 pair).

6. **The running buildworld is a fair test of build vs phase 3, but its null is pre-declared too strong and its pay needs
   the candidate's own phase mix.** The profile gives a mix of about build 0.461, phase 3 0.252, phase 4 0.106: +0.006 above
   the highest build point (0.455), inside the phase-3 range (between the nulls 0.240 and 0.311) and at the low end of income.
   So a pay would be evidence against the "low phase-3" reading, which makes this a better test than L543 implied; but it is
   one cell, one seed, one incumbent, and the pre-declared probe thresholds are on the *world* (`P(1)+P(2) >= 0.45`), not the
   mix (the L544 lesson). The chain's "if the gain is really about avoiding phase 3 ... this world is a null" is too strong
   for one cell: a null is also consistent with a seed draw or with saturation. Report the candidate's own phase mix, or a
   pay is compatible with a rate change, not with a better price.

7. **The frozen record still asserts the withdrawn mechanism, and the index and play page are stale.** `2026-12-07_phaseworld4/
   NOTES.md` still says "+2.0 here ... was **predicted** by the mechanism the previous two implied, which is why the ledger
   calls it a mechanism rather than a survivor" and "the world calls phase 3 at 0.068, the champion still calls it" (the
   champion's rate fell to 0.248, -2.9 pp, toward the world). It has no L545-547 and no "self-play/caller only" caveat.
   `docs/KNOWLEDGE.md` line 10 still says "the mechanism: the phase brick pays for CONTRAST ... far from the player's own mix
   (L1 0.461)" - withdrawn by L543/L544 - and "the champion is better exactly where phase-3 calls are contested", citing only
   +3.6. `docs/PLAY.md` presents the contrast world and +2.0 without the caveat, its "Serving:" example is `phase2`, and it
   says the new champion's NETWORK measurement is "in the queue" although L542 measured 62.65. `docs/NOW.md` says
   "Updated 02/12", its 07/12 section presents the 2x2 as the *next* test, and "The line" quotes "+3.1 self-play / +2.8
   NETWORK" - the phase1 brick's numbers, not the current champion's flat anchor. `RUN.json` is the most honest but has no
   caller caveat. The artifact a context reset reads asserts the largest version of a claim that shrank twice.

8. **The instruments: round span and select-slot verified; three stale or dead checks and one untested fix.** (a)
   `world_probe.py` now takes the max round over all types: 25.89 on `phaseworld4mix`, a real span; but `capped_rows` still
   tests `manifest.chunkLimit`, which is 0 on `phaseworld4` and `fresh20k` (verified), so it can never be true. The default
   `REFERENCE_PACK` is `onpolicy3`, written by the *predecessor* `phase2` (0.277), while the current champion measures 0.248,
   and `CHAMPION_CORPUS` is still a hard-coded constant (0.33 phase 3, close to `it3`'s 0.331) printed as
   `distance_to_champion_corpus`. A stale ruler survived by being renamed; the check cannot fire because the reference is
   used whenever its manifest exists, with no author/freshness test. (b) `brick_audit.py --select-slot` is real: it scores
   on `--pack` (default `fresh20k`) and picks the minimum; the 0.6286/0.6255/0.6468 numbers match L537. (c) `forcedPhase` is
   per-seat by `player.getDifficulty() == AGENT_V2`, not by seat, and has no test (the only phase test is
   `PhaseForkCaptureTest`): the leak can return silently, and a run seating the candidate as AGENT_V2 in seat A would ignore
   `preferPhase`. (d) `gen_corpus.check_space` reserves 25 + 2 GiB and estimates 2.2 MB/game: 12 000 games is 52.8 GiB, not
   the 49 in the commit/L548; if `free_bytes` returns None (non-Windows/unreadable parent) the check returns silently, and
   the estimate ignores the world's game length. A preflight that can return None is the silent-no-op class.

9. **Retention deleted the live experiment's controls, and the audit cannot see provenance through a mix.** `callerworld` and
   `callerworldmix` are gone although L547 says "Corpus kept"; `phaseworld6` (the null that defines the build-share table)
   and `world4own` are gone (L548 lists phaseworld6). The audit reports 6 provenance packs (32.8 GiB), 6 pinned (41.2),
   0 experiment, 20.6 GiB raw (`buildworld` in progress; `itprobe`, 4 days old, is labelled "in progress" - no age check);
   L548 says 7/48.0, which does not reproduce. Eighteen referenced pack names are missing - most are
   mixes, but the non-mix `it1`, `it2`, `div20k`, `plancond` and `1118-*` corpora too: `referenced_packs` reads a member's
   direct `train_metrics.data`, so for the normal path (train on a *mix*) it sees the mix, which the MIX class deletes by
   rule 7, and never the constituents. The provenance check cannot fire for most frozen bricks. `PINNED` is hard-coded: the
   next champion's world will be an EXPERIMENT and deleted after a day, while the old world stays pinned forever. The floor
   is 74 GiB, of which ~9.2 GiB (`w10-w13`) is for the old `w1` bundle and ~6.5 GiB (`plancond2`) for a historical champion;
   "every frozen bundle's pack forever" is O(#bundles). Policy that keeps the intent: **models and bundles forever (the
   bricks); rulers (`fresh20k`, `planflat`, `it3`, `onpolicy3`) pinned by config; the current champion's mix inputs forever
   and the previous champion's for one generation; every other pack replaced by a manifest (name, rows, sha256, recipe,
   member) and moved to D: (465 GiB free) or deleted when its row closes; an OPEN-QUESTION class with a TTL tied to the
   row; raw deleted on verification with a lock/age check; the audit resolves mixes and fails if the champion's inputs are
   missing.** "Never lose a champion's bricks" is met by the models; the packs are not bricks, and treating them as such is
   the hard floor.

**Standing consequences**

- L547's sentence is withdrawn to "a caller-trained critic is 2.3 worse in the mirror, one seed; untested against a caller".
  The next cell is the candidate and the champion each against the clamped caller (2 500 each), not the mirror. A caller arm
  needs a caller that builds (`engine2`/the wife) and a non-caller that still plays 4/5; every cell logs both seats' phase
  mixes and the blue stock at the pick.
- The build-share table reports the incumbent, cell size, seed, and the member's own phase mix; the two nulls are 5k one-cell
  estimates. The buildworld null is not a refutation unless the member is quality-comparable and the cell replicates.
- `world_probe` uses the current champion's latest own-play pack as the reference and refuses a pack older than the
  champion; `CHAMPION_CORPUS` goes, and `capped_rows` is fixed or removed.
- `forcedPhase` gets an executable two-seat test and keys on the seat, not the difficulty name.
- The frozen bundle's NOTES/RUN, KNOWLEDGE, PLAY and NOW carry the final claim (self-play +2.0, flat NETWORK, caller arms
  positive but one significant) and the withdrawn contrast mechanism; L547's "corpus kept" is corrected.
- Retention gets the OPEN-QUESTION class, provenance through mixes, pins driven by the champion pointer, a raw age/lock
  check, and an archive on D:; the current-champion provenance is the only pack set that must stay on C:.

## Review 10 - 07/12 (external critic: is the caller test honest?)

Verdict: **the cell is real, the corpus is not the experiment the record says it was.** A phase member trained on
`callerworldmix` really reads 3.6 points below the champion against the clamped caller, one 2 500-game cell. But that mix
was 37.5 % callerworld and 62.5 % the champion's own `it3`, and inside callerworld **half the rows are the caller's own
decisions**, labelled with the caller's losses, because `train_value` ran with the default `--seat -1`. That is a
mixed-seat pool - the one thing the flag's own help says not to do - not "training against a caller". The owner's
alternative is queued, but as coded it is self-distillation with an unrelated outcome-balance step. No sentence about "the
caller ability" can rest on either cell. Re-derived from the stored seat probe, the pack log, `train_metrics.json`,
`fresh20k`/`it3`/`phaseworld4`/`phaseworld*` rows, both critics' exported weights, and the cell JSONs; no JVM.

1. **What is in the corpus, by seat.** `callerworld` PICK_PHASE = 96 000 rows (11 992 games, 8 rows/game): caller seat 3
   **48 287** picks (mix .057/.175/**.491**/.108/.169, build .232, score .369), our seat **47 649** (.131/.282/**.241**/.122/.224,
   build .413, score .631). The training pool was 239 653 rows - callerworld **37.5 %**, `it3` **62.5 %** - so **18.9 % of the
   critic's training rows are the cripple's own decisions**, and the label is the decision maker's final margin
   (`ares_data`: "win points of the decision maker minus the opponent"). Under a two-seat mix the phase-3 label is biased by
   `-0.54 m` (m = our mean margin): **-2.7 to -4.9 points at m = 5..9**, against **+2.9** measured within our own seat in
   `it3` (+2.00 when calling 3, -0.87 otherwise; selection uncontrolled). The label mean **0.005** (0.1 point) is what an
   even two-seat mix produces by construction; a our-seat-only pool would have to average < 0.2 points to read that, which
   the 63.1 % score rules out.

2. **Every other phase critic is single-seat, and this is the only corpus that is not.** `phaseworld4`, `plancond2`,
   `buildworld`, `buildworldmix`, `onpolicy3`, `phaseworld4seedmix`, `planmix` carry **only seats 0/1** (verified on the
   packs). So the caller cell varies **two** things: the opponent's behaviour and whether the pool contains the loser's
   rows. `train_value --seat`'s help says "the critic of the player under training must be read from the player's own seat
   only"; the run used the default. The paying recipe (L538/L540) moves **our** seat's mix; the caller world moves the
   **opponent's** - the opposite intervention, and nobody in the record argued for it.

3. **What the critic learned is small and not localised in the opponent's weakness.** Same rows, `fresh20k` PICK_PHASE (160 k):
   caller member **R2 0.6336 / AUC 0.9158** against the champion **0.6334 / 0.9159** - a quality tie; on `it3`
   0.6765/0.9270 vs 0.6800/0.9293. The two value functions correlate **0.98**, mean difference -0.05 (-0.9 margin points),
   sd 0.32 (**6.3 points**), and the difference is flat in the opponent's blue count (-0.04 at 0, -0.07 at 1). So the cell is
   **not** a worse critic; it is a price change of about one candidate-gap - and the probe does **not** find the
   "opponent's weakness" term the seat confound predicts. The confound is a defect of the design, not a demonstrated
   mechanism - and it can no longer be measured: the pack was deleted (L548/L549), so only the stored probe and the
   train_metrics remain.

4. **"Mirror image, twice as cleanly" is arithmetic, not a second fact.** The candidate's 61.50 is the predecessor's 61.50
   to four decimals (1522/947/31 vs 1524/949/27; the identical CI is the Wald formula on the identical p), so +3.56/-3.56 is
   **one number computed twice**. What the cell shows is "the caller-trained critic erases the champion's caller edge and
   lands on its predecessor", one 2 500-game cell, +-1.36. Nothing about a mechanism follows, and "twice as cleanly" is false:
   both are 2 500-game cells with the same error.

5. **The owner's alternative is close to the paying recipe, and the queued version is not it.** Restricting to the winner
   removes the loser's rows (the real defect), but the winner **is the champion**, and 62.5 % of the pool is already its own
   `it3`: it is self-distillation, which the league measured as a null twice (onpolicy3 49.0, `ownplay3` value 48.94).
   As coded (`callerwinner_chain.py`) it adds two unrelated changes: `--seat 0` is a **position**, not the player
   (`seat_phases`: our agent alternates 0/1 every game), so it **halves** our rows; `--balance-outcome` then deletes winning
   games to match the loss count. It does remove the caller's rows, but a difference could come from any of the three. The
   one-variable A/B is a `--seat 0,1` (or `--exclude-seat 3`) with the same recipe and no balance: same rows, no confound.

6. **The conclusions (L547/L554).** L547's "the caller ability cannot be manufactured" is still unsupported - and the mirror
   already read 47.73, so the member is worse everywhere, not specifically against callers. L554's "hurts exactly where it
   was supposed to help" is weaker than stated and not "where": the record may say "**a phase member trained on
   callerworld+it3 (37.5 % callerworld, half of it the caller's own rows) reads 61.50 % against the clamped predecessor where
   the champion reads 65.06 %, one 2 500-game cell, +-1.36; the pool's seat composition is an uncontrolled confound and the
   corpus was deleted**". The mechanism story ("our call is worth our engine and the round, the opponent's behaviour is not
   our price") is a just-so story: it fits the loss, and so do the seat confound, self-distillation and a 5 k draw; and no
   cell logged the candidate's own phase mix, so a price change and a rate change remain indistinguishable (review 9,
   still open).

7. **The next move is not one seed test.** The running seed test is the declared replication unit and is worth having, but a
   5 000-game mirror has SE **0.7**, so the rule "|score - 50| <= 2 => seed-dominated; >= 52 reproduces" cannot reject a real
   +1.5 and would call a 1.4-SE result a reproduction; pre-declare the **CI of the seed-2 mirror against the champion**
   instead. The six-corpus table is not one distribution either: **five 5 k cells and one 10 k cell against four different
   incumbents** (the `it3` point is the phase1 era), and a 5.3-point spread across 5 k cells is ~3x what six draws of a
   common effect give (max-min ~ 2.53 x 0.707 ~ 1.8). So "the +2.0 is one draw" is not what the table shows: something does
   differ, and the mix does not order it. Cheapest comparable addition: the existing `phase_plan2_s1` member in the champion
   skeleton against the champion (no training), which puts +2.3 on the champion's frame; and log the member's own mix.

8. **The instruments: three that work, five that cannot fire.** Works: `run_cell` fails on a missing result and keeps the
   JVM log (verified in code); `members-<a>-vs-<b>.json` is written per cell; `disk_audit` resolves provenance through the
   mix (`phase_world4_s1`'s `phaseworld4mix` protects `phaseworld4`), `PINNED` holds only rulers. Cannot fire: (a) the gate
   checks the flag **string** and the audit checks the **bundle name**, never the measured behaviour or the brick under test
   - a callerworld bundle with the champion's phase critic inside audits clean, and the clamp's firing is evidenced only by
   the `[PLAN] phase priority for the second seat -> [3] at rate 1.0` line in the cell log. (b) `validate` returns `[]` for a
   cell that clamps **both** seats (`preferPhase=3` + `preferPhase2=3`): no rule against crippling the candidate.
   (c) `design.json` is per DIRECTORY - the defect just fixed for members; `retro_designs` writes one design for `caller2`,
   so `audit('caller2')` now fails ("seat A played phase2, the declaration says phaseworld4") and `audit(out, a, b)` fails
   for all twelve pre-gate cells (no per-cell members file), and the retrofit declares `opponent_behaviour: "none"` for the
   one cell that carried `preferPhase2=3`. (d) `callercell2/verdict.json` records a **failing** audit (both seats `''`) while
   L554 says it passes - it passes only after the post-verdict code fix, so the artifact does not support the sentence.
   (e) `train_value --seat` takes one integer, so it cannot express "our player" (0 **and** 1); the chain's comment "seat 0
   is OUR seat" contradicts `seat_phases.py`.

**Standing consequences**

- Withdraw, again: "the caller ability cannot be manufactured", "mirror image", "twice as cleanly", "a negative result with a
  mechanism", "the opponent's behaviour is not our price". The one cell is: 61.50 vs 65.06 against the same clamp, +-1.36.
- Re-run the caller member on seats 0 **and** 1 only (drop seat 3), same recipe, no balance, same cell. If it recovers to
  65+, the loss was the pool; if it stays 61.5, our games against a caller are what hurt. Delete the callerwinner chain's
  `--seat 0` and `--balance-outcome`; they answer a different question.
- `gen_corpus`/`pack_dataset` must refuse (or drop) a league member's rows for a single-seat brick; until then a "corpus
  against X" is a mixed-seat corpus.
- The design gate and audit compare the measured opponent behaviour (the probe's phase rate) and the **member paths**, not
  the flag string and the bundle name; `design.json` becomes `design-<a>-vs-<b>.json`.
- The seed test's rule becomes the CI against the champion; the six-corpus table prints incumbent, size and the member's own
  phase mix, and is not called six draws.
- The callerworld pack is regenerated before any further claim; a corpus that a live question depends on is OPEN-QUESTION,
  not EXPERIMENT.

## Review 11 - 08/12 (external critic: the swap and its pre-declarations)

Verdict: **the lever is real, the bundle is the best-evidenced artifact in the record, and the promotion's paperwork is still
wrong.** A teacher that disagrees with the policy in 34-47 % of decisions and a student that moves toward it is a mechanism,
not a story; the mirror is significant (z 3.4); P4's loss stands. But the number the champion is frozen on is a mean over two
seeds, one of which is a **byte-identical copy of `link1`, rejected in the mirror on 04/12 (49.2 %)**; the frozen seed's own
anchor difference is **z 1.85**; the mirror verdict printed a failing audit and said ACCEPT anyway; and the anchor cells carry
no declaration, no members file and no log. Re-derived from the cell JSONs, the 14 policy heads of five runs (sha256), both
bundles' weights, `it3`'s rows scored against both policies, `train_policy_ce.py`, `cell_design.py`, `league_run.py`; no JVM.

1. **The frozen champion's twin is a candidate the record already rejected, and it is inside the number that froze it.**
   `C:/ares/runs/policy/policy_it5_seed1` and `C:/ares/runs/policy/it4_ce` (the policy of `2026-12-04_link1`) are
   **identical in all 14 heads** (sha256), and `2026-12-02_it2`'s policy is identical to `2026-12-07_phaseworld4`'s - so the
   champion's policy has not been retrained since 02/12, and "seed 1" of P5 *is* L487's bundle. L487 reads **49.24 %
   [47.9, 50.6] in the mirror, REJECT, "imitation of the champion's own choices is a fixed point"**. Today the same recipe,
   seed 2, reads **52.41 % [51.03, 53.79]** in the mirror. Two readings of one artifact: the lever's mirror estimate is
   **50.8 +- 0.5 (z 1.65)** and the seed-to-seed difference is **3.17 +- 1.00 (z 3.2)** - larger than the +2.4 that was
   promoted. L564/L565 never mention that seed 1's mirror was already known and negative, and `NOTES` says "both rulers
   agree ... the first time in this record", which is true only of the seed that was frozen.

2. **The pre-declared rule was met as written - the sin is the statistic, and the sequence.** L563 pre-declared "the pooled
   difference >= +1.0 with its interval clear of zero": +1.45, CI **[0.15, 2.74]**, met. L564's restatement ("the interval
   excludes the champion") is met too, literally: 63.35 > 62.65. The user's worry that the strict interval-overlap form
   failed is not the rule that was written, so this is *not* arithmetic cheating. What is wrong is which object the number
   belongs to: **the frozen bundle never produced 64.10 %.** Its own 8 000-game anchor is **64.06 [63.01, 65.11]**, delta
   **+1.41 +- 1.49, z 1.85, CI [-0.08, +2.91]** - it includes zero. The promotion of *this* artifact is carried by the
   mirror, not by the anchor, and `RUN.json.measurement.against_network` must not be read as "this model's level". The
   sequence violation is real and costs more than it looks: the next corpus is written by a model whose anchor gain is
   1.85 sigma and whose twin loses the mirror, and every future corpus inherits that.

3. **What the NOTES may carry: not 64.62, not 66.09.** Those are one 4 000-game sample and its upper bound. The seeds pool
   to **64.13 (seed 1) and 64.06 (seed 2)** over 8 000 each - **a tie, with seed 1 nominally ahead** - so on the anchor the
   freeze did not pick the better seed at all; it picked the better **mirror**, and the mirror was measured after the choice.
   The selection bias on the anchor is therefore **~0.04 points** (harmless), while on the mirror it is the whole +2.4 (the
   max of 49.24 and 52.41). NOTES may say: "the recipe (2 seeds, 16 000 games) reads 64.10 [63.35, 64.84]; the frozen
   artifact reads 64.06 [63.01, 65.11]; the other seed, byte-identical to `link1`, read 49.2 in the 04/12 mirror." Anything
   phrased as "the champion is 64.1 %" borrows a mean of a seed that was not deployed.

4. **What was distilled: one search-distillation step from a fixed policy, with a four-day-old teacher - and not 58 %.**
   For `--objective ce` (the default used) `--prev` only warm-starts and copies untouched heads; the label is `chosen` and
   every row weighs 1.0 (`outcome_weight` 0). Since the corpus's generating policy, the `--prev` argument and the parent are
   the same weights, the only thing that differs between "distil the old player" and "distil the current one" is the search's
   critic - so the user's caveat is right about the teacher and **wrong about the player**, and the "the policy drifted from
   the searcher's data" rescue is false: nothing drifted, the policy never moved. Measured on `it3`'s own rows (strided
   sample, 10-12 k rows per type, parent vs student top1 against the recorded action): **PICK_PHASE 0.533 -> 0.589 (teacher
   disagrees in 47 %), BUILD_CARD 0.659 -> 0.756 (34 %), MULLIGAN 0.531 -> 0.583 (47 %)**. So the labels are not the
   policy's argmax (L487's premise is refuted by the artifact) and the distillation really works - but the **"58 %" is in no
   artifact**: the only 0.578 in the record is the CE *agreement* (`ce_metrics`, PICK_PHASE top1), the opposite quantity, and
   the pack does not record the flags it was generated with. The behaviour change is real and in the search's direction:
   the student's PICK_PHASE argmax moves phase 3 **0.478 -> 0.435** and phase 5 **0.086 -> 0.121** (the labels: 0.329 /
   0.156). "Policy iteration" is the wrong name until a corpus is written by the improved policy; one distillation from a
   frozen generation policy is AlphaZero's improvement step, and that is what was measured.

5. **The mirror: the gate-off is defensible, the record of it is not.** `p5_mirror/verdict.json` says
   `"verdict": "ACCEPT"` and carries `audit: ["the declaration says only 'policy' changed, but the bundles differ in
   ['mulligan','phase','policy','value']"]`. The five "differing" bricks are **byte-identical** (sha256, verified): the audit
   compares `built_from` path strings, so it fires for every bundle whose `RUN.json` lists its own member copies - a check
   that always fires carries as little information as one that cannot fire, and here it was overruled by a verdict nobody
   recorded the rule of. What the mirror measures is sound (identical critics, both seats search on, so the only difference is
   the proposal the search sorts): **52.41 [51.03, 53.79], z 3.41**, but the two directions are **53.66 and 51.16** - 2.5
   apart, 1.25 sigma of their difference - so the honest line is "pooled 52.4, direction-dependent, one seed".

6. **A cell declared "not promotable on its own" produced an ACCEPT and was then used as a ruler.** That is the same move as
   L547/L561 with better hygiene: the declaration text itself says "recorded with the anchor of L564, not promotable on its
   own", and it was one of the two agreeing rulers that promoted. A league cell with the gate off may be *evidence*, but the
   promotion rule must then name it as the carrier (finding 2), not present the two rulers as independent confirmations of
   each other when one is a seed-selected mirror and the other a seed-pooled anchor.

7. **The instruments: what was added, and what can still never fire.** Verified in code: `run_cell` refuses a declared cell
   that mismatches and writes `design-<a>-vs-<b>.json`; the reverse leg now carries `design` (commit 2415092c - *after*
   `p5_mirror` ran, which is why that directory has `design-cand-vs-champ.json` and **no `design-champ-vs-cand.json`**, so
   L565's "declaration attached" is true for one of two cells); the JVM log is kept and a missing result raises inside
   `run_cell`; `disk_audit` refuses `--min-age-days < 1` without `--i-know-it-is-fresh` and classifies
   PROVENANCE/PINNED/EXPERIMENT; `train_value --seats` takes a set; `cell_design`'s 9 tests pass. Still dead: (a)
   `cell_design.audit` checks the seats **only for `kind == "vs_opponent"`** - a mirror, which every league cell is, can never
   fail on who played; (b) nothing calls `audit` except a printed instruction in `retro_designs`; (c) `league_run`'s CLI has
   **no `--design`**, so the documented way to launch a cell cannot declare one and gets a warning, not a refusal - the gate is
   opt-in and the default path is the L547 path; (d) `validate` refuses `swap=True` + `vs_opponent` on the reverse leg, i.e.
   *after* the forward 2 500 games have run; (e) `retro_designs` still writes one design per directory, so the twelve
   pre-gate cells still cannot be audited per cell; (f) `changed_bricks` is path-based, which is finding 5.

8. **The anchor has none of the instruments.** `C:/ares/tmp/p5_policy` holds four `SelfPlayMain --mode compare` JSONs and a
   hand-written `verdict.json`: **no members file, no design, no log**, and the JSONs name the seats only as "AGENT"/"NETWORK".
   The 16 000 games the champion is promoted on are the least recorded measurement of the day, produced by the one path
   (raw SelfPlayMain) that the gate, the declaration and the audit do not cover. A bundle is not a brick until the cell that
   froze it can be re-read.

9. **The day's only robust result is the one that was closed.** P4 is the one seed-consistent effect: 60.34 (z -2.45) and
   60.05 (z -2.75) against the champion's 62.65, both intervals clear; the same corpus as a phase critic sits at 0.0. That
   is the strongest sentence in L560-L565 and it is a loss. Meanwhile the two "wins" are a pooled anchor (finding 2) and a
   seed-selected mirror (finding 1). The record should say so in that order.

10. **The plan and the acceptance rule.** With `it3`'s teacher four days old and the critic that grades a move unchanged, a
    second lap on a corpus written by the champion is the right next step - but accept it on the **frozen artifact's own
    anchor difference (both errors, z >= 2)**, not on a pooled mean over seeds, with **k = 3 seeds, 8 000 games each**,
    reported as mean and spread, and with the mirror reported **per seed** (the 3.2-point seed spread in the mirror must be
    visible, not averaged away). The bar "65.10" is 64.10 + 1.0, i.e. it inherits the pooled mean: state it as "the frozen
    seed's 64.06 + 1.0" or the next candidate is measured against a number no model produced. On "the better of two seeds":
    name the seed before the cell (or freeze the mean and quote the max-of-k bias, ~0.3 points at 8 000 for k = 2). As long
    as the freeze is the best of k, every later bar is one selection wide, and the record's headline is a maximum of noisy
    draws - the L173 lesson, applied to the deployment pointer instead of to a cell.

**Standing consequences**

- The champion's headline becomes "the recipe reads 64.10 [63.35, 64.84] over 16 000 (2 seeds, tied at 64.13/64.06); the
  frozen artifact reads 64.06 [63.01, 65.11]; the mirror is 52.41 [51.03, 53.79], one seed, 53.66/51.16 by direction; the
  other seed is `link1`, 49.24 in the 04/12 mirror". `RUN.json`, `NOTES`, `KNOWLEDGE`, `PLAY`, `NOW`, L564/L565 corrected.
- L487's premise ("the labels are the champion's own choices, a fixed point") is withdrawn and re-stated as "the labels are
  the 03/12 searcher's, and they differ from the policy in 34-47 % of decisions (measured)"; the "58 %" is deleted everywhere
  until an instrument prints it, and `gen_corpus` records the flags a pack was generated with.
- A promotion names **which seed** and quotes **that seed's** anchor with both errors; the pooled mean may be quoted only as
  "the recipe", never as "the champion".
- `cell_design.audit` checks the seats for mirrors too, compares **content** (sha256 of the heads) instead of `built_from`
  paths, is called by `run_cell`/chains rather than by advice, and `league_run` gains `--design` so the CLI cannot launch an
  undeclared cell. `validate` accepts a `swap=True` `vs_opponent` pair by flipping the declaration, or refuses before the
  first game. The anchor cells get the same record: `members-<a>-vs-<b>.json`, a design, and the runner's log.
- Retention does not delete `C:/ares/tmp` cell output: a cell is the primary evidence of a row, and every cell before 06/12 is
  already gone (L487's included), so the twin fact of finding 1 survives only as prose.

## Review 12 - 08/12 (external critic: the plan before the work)

Verdict: **the order is defensible, the sizes are not: two of the four items ask a question the record has already
answered, at lower power, and P9's stated mechanism does not exist in the code.** P6 is a real (small) question - P4's
-2.4 leaves "was it the foreign half?" open - but its rule cannot be met by the effect it looks for, and the corpus it
would write is already on disk twice. P7 repeats a measured null on a brick whose model has a *negative* R2. P9, at
corpus scale, costs a week and labels with the teacher it claims to replace. Re-derived from the packs, the three
members' `train_metrics.json`, the champion's `RUN.json`/`verdict.json`, `RelabelQ`/`SelfPlayRunner`/`DecisionLogs`/
`SimulationProcessorService`/`MarsGame` and the ledger's power numbers; no JVM, no cells.

1. **P6's "fresh" corpus is a copy of two packs already on disk, and the LABEL - not the states - is what changed.**
   `policy_it6` (12 000 games by `policyit5_s2`, 96 000 `PICK_PHASE` rows) reads phase mix 0.117/0.266/0.263/0.133/0.221;
   `onpolicy3` (the corpus of L539) reads 0.111/0.265/0.277/0.119/0.228, **L1 0.041** (round distribution 0.013), where
   every corpus pair that has ever produced a difference is 3-16x farther apart (`it3`-`planmix` 0.234,
   `phaseworld4`-`planmix` 0.467). At the state level nothing separates them: median nearest-neighbour distance over
   2 000 sampled `PICK_PHASE` observations is **9.33 within** a pack and 9.34-9.44 across packs (1 %), so the record's
   "distance" language has no state-level metric at all. The label does differ: margin sd **38.8** for the champion's
   games against 42.4 (`it3`) and 43.7 (`planmix`) - a fresh corpus predicts better and plays the same (L524).

2. **P6 is the sixth draw of an axis whose last three draws read 0, -1.1 and -2.4.** The member it replaces is `value_2`,
   trained on `it2` (own play of `it1`, 20 000 games, own-rows R2 0.6155) - the trio already carries an own-play member,
   so P6 swaps own play for own play. It trains on `corpus + it3`, i.e. **62.5 % `it3`** - the same base as P4
   (`phaseworld4mix` = 12 000 foreign + 20 000 `it3`, slot 2, **60.34/60.05**, L562) and as `ownplay3mix` (12 000 own play
   + 20 000 `it3`, slot 2, **48.94 [47.56, 50.32]**, L539). The only new ingredient is the writer's strength, one
   distillation step (+0.86). The best reading P6 can support is "the -2.4 was the foreign half", i.e. a *recovery to the
   incumbent's level* - worth saying before the 5 h, not after.

3. **The bar is not "deliberately demanding", it is undecidable at the n it is measured on.** 65.70 is the incumbent's
   95 % upper bound; against a fresh 8 000-game seed (SE 0.53) it sits **1.39 SE above 64.96**. Exact power: a null member
   passes both seeds with probability **0.7 %**, a true +0.5 with **10.6 %**, +0.75 with **25.8 %**, +1.0 with **47 %**.
   At 80 % power an 8 000-game sample resolves only +1.33; +0.75 needs 25 000 games and +0.5 needs **56 000**. The rule
   therefore rejects a real half-point nine times in ten and, when it passes, is a coin flip at +1.0 - the selection
   review 11 found on the mirror, one size smaller. The 5 000-game mirror (SE 0.71) cannot see anything under 1.4, and
   the mirror is the ruler the record calls saturated (L535/L540).

4. **One slot of three is a dilute instrument, and the oracle bound says the ranking has little left to give.** The
   members' value functions correlate **0.98** (L556) and the ensemble averages the three, so a member's change reaches
   the decision at 1/3 weight against a within-menu candidate spread of 19-22 points (L341): a member must differ by a
   dozen points of prediction to flip a third of the menus. The record's upper bound is direct: at `PICK_PHASE` an
   **out-of-sample outcome judge** - an oracle that knows the end of the game - beats the deployed value by
   **-0.26 +/- 0.79** game points ("no headroom within ~1.6 points", L49); at `BUILD_CARD` the arms are statistically
   indistinguishable (F 0.881, true between-arm SD <= 4.5 at 95 %, L344/L354) and the deployed pairwise accuracy on them
   is **0.438 [0.373, 0.503]** (L341). The ranking is worth +15.5 over *uniform* (L227); a *better* ranking on those
   menus is not what the labels can teach. That is the number that sizes P6, not "would a perfect critic help".

5. **Every critic change that ever paid moved a PRICE, not an accuracy - and P6 has no disagreement to exploit.** The
   phase brick's +3.1/+2.8 is a change in the price of calling 3: visible only against a caller (L545 +3.56, L546 +1.98,
   L542 anchor flat), taught by a demonstrator that *avoided* phase 3 (L552/L560). A corpus written by the player agrees
   with the player by construction - L539's sentence ("rows the player produced teach a critic nothing the player does not
   already know") now has three instances: L539, L484's past-champion sample 50.6, L562. P6 is in that family; the plan
   calls it "the ranking" and treats it as new.

6. **P7 is a second draw of a measured null on a brick whose model has a negative R2.** The deployed mulligan is
   `mull_it3_s1` (`it3`, 19 999 games, 98 839 rows, **val R2 -0.2144**, AUC 0.5788, trained 04/12): the target (final
   margin from an opening hand) carries no signal, and L496 says so (AUC 0.554/0.552/0.558 on three packs). The last
   same-family refresh read **50.7 [49.3, 52.1]** (L495). P7 re-asks it on the same fresh corpus. Its reach is small - the
   opening hand decides once per player per game, and the deployed `junkGate` screens builds with the same critic at a
   fixed margin 50 - against 1 151 value rows a game (L568). The worst buy in the plan.

7. **P9's mechanism does not exist as written.** `RelabelQ`'s continuation is `-Dares.relabelq.difficulty` (default
   AGENT = the deployed one-ply search, the rest weaker rule-based players) - **no depth or budget knob**
   (`RelabelQ.java` 308-319), so "relabel with a deeper/higher-budget search" is either the same teacher averaged over
   more worlds (a *variance* reducer) or a teacher that must be built out of parts the record closed (depth-2 line is
   dead code, L279; depth-3 worse, L271; both sequence instruments null, L531). It labels afterstate Q: one
   terminal-margin playout per (arm, world), K worlds, one seed per state. **Cost**: 12 000 positions x 4 arms x 2 worlds
   = 96 000 search-enabled playouts = 8x a 12 000-game corpus (~40 h) before training or a cell, and the policy half
   needs the argmax, not the Q. **And the label is the weak object**: within-arm SD across worlds 20.1 points (L344), K=4
   gives reliability 0.80 (L354), so resolving a 4.5-point true arm difference needs ~40 worlds per arm (~800 h at corpus
   scale). The record has run the relabel-vs-original comparison once: **51.1 % vs 48.9 % (z 0.98, 2 100 rows, L259)** - a
   null the plan must exceed 50x in rows to overturn, with the teacher it says it is replacing.

8. **The order spends the two nights before P9 on the two axes with the most prior nulls.** 12.5 h (5 + 2.5 + 5), and
   P8's target (+0.5 on 16 000) is below the resolution of the 16 000 that measured +0.86, so a positive P8 cannot be read;
   making the sequence depend on P6's 10 %-power coin flip adds a path that cannot be interpreted. Instead: (a) P6 as a
   **bounded probe with a decidable rule** - pool both seeds to 16 000, pre-declare "delta >= +0.75, one-sided z >= 1.65,
   both seeds the same sign", drop the 5 000-game mirror (saves ~1.2 h and cannot see the effect); (b) a **2-look futility
   boundary** on every null cell (measure 4 000, stop if below the incumbent: expected 6 000 instead of 8 000, -25 %, power
   loss 3 % at +1.0); (c) P7 dropped; (d) P9 re-scoped to a 300-position pilot at K >= 10 whose only questions are "does
   the K-averaged argmax differ from the deployed argmax" and "is the label's reliability >= 0.8" - one evening that
   decides whether 40 h of corpus is worth anything.

9. **What the plan does not have: a positive screen, and a ruler that can see the change.** (a) The gate cannot fail a
   value member (same-rows R2 is a floor, L524/L530 - the champion's own trio passes at +0.006), and P6 has no pre-check.
   The record owns the instrument and never uses it for acceptance: **paired-arm accuracy** on `RelabelQ` labels at
   120-300 states (`pair_check.py`, 2 h, incumbent **0.438**), the object the search actually consumes (argmax inside a
   menu). A member that does not beat 0.438 + noise on the menus it will rank should not buy an 8 000-game cell - that
   screen alone would have saved P4's two seeds. (b) P6/P7 are graded on NETWORK, the ruler blind to the last two gains
   (L542: +2.0 self-play, -0.35 anchor), and on a saturated mirror. The one arm where a critic change has ever been
   *visible* is the clamped phase-3 caller (champion **65.06**, L545): 2 500 games, ~40 min, and a ranking change should
   show there first if anywhere. (c) Nothing tests the ranking **as a ranking**: `ml/train_pairs.py` (state-split,
   pairwise softplus, export-validated, L335) has never produced a deployed member while all three are pointwise margin
   MSE - and `best_epoch` is **1 of 4** in every `train_metrics.json`, so the "4 epochs" recipe is early stopping at
   epoch 1. That is the one untested change to the thing the plan calls the ceiling, and it costs two minutes.

10. **The pairing item: the named suspect is contradicted by the code path.** Row sampling runs inside the game's own
    pinned scope: `DecisionLogs.finish` is called on the game's virtual thread (`SelfPlayRunner` 183) and calls
    `sampled(...)` there (`DecisionLogs` 370/394), drawing from `ScopedRandom.current()` (481); `processSimulation` is a
    synchronous loop on the calling thread (`SimulationProcessorService` 85-103), and there are **no parallel arms** in the
    search (no pool/`parallelStream` in `services/agent`), so L567's "thread-local scope does not cross into worker
    threads" has no worker thread to cross into. A differing corpus fingerprint therefore implies differing *games*, and
    L569's `--max-rows-per-game-type 0` test will not make two runs match - it will (usefully) kill its own hypothesis.
    Cheaper and decisive: **one game, one thread, cap 0, seed 7, twice**, comparing the first `PICK_PHASE` observation
    vector (1 256 floats), then the same at 2 threads; a difference at one thread localises the leak to the game, not the
    writer. The unseeded source never named is **player identity**: `MarsGame.java:89` builds uuids with
    `UUID.randomUUID()` (`SecureRandom`, outside `ScopedRandom`) and `playerUuidToPlayer` is a `HashMap` keyed by them
    (104), whose `values()` order drives `assignMilestones`/`assignAwards` (307/315-322) - the tie-break between two
    simultaneously qualifying players changes every run. Two lines (`new UUID(ScopedRandom.nextLong(), ScopedRandom
    .nextLong())`, or a `LinkedHashMap` in seat order) plus the existing test. Even then, two *different* policies diverge
    within a few decisions (L29, "pairing does not survive divergence"), so the cut is 1/(1-rho): 3-5x needs
    rho 0.67-0.80, which nothing measures. Measure rho on 500 paired games before quoting a saving.

**Standing consequences**

- P6's rule becomes "pooled 16 000, delta >= +0.75, one-sided z >= 1.65, both seeds the same sign"; the 8 000-game
  "both >= 65.70" rule is withdrawn as undecidable at that n (0.7 % under the null, 10.6 % at a true +0.5), and the
  5 000-game mirror is not run for sub-point questions.
- P6 is recorded before it starts as "the own-play half of P4's mix, on the slot that already holds own play", with the
  expectation "at most a recovery to 64.96"; a null is read as a bound on the own-play corpus's value for a critic, not
  as a fact about the ranking.
- P7 is dropped until the mulligan's *target* is fixed: its deployed model reads val R2 -0.2144 / AUC 0.5788 on `it3`
  and L495's same-family refresh was 50.7 [49.3, 52.1] - a corpus is not the missing ingredient for a brick whose label
  is not predictable.
- P9 is re-scoped to a 300-position, K >= 10 pilot printing (a) the agreement between the K-averaged argmax and the
  deployed argmax and (b) the label's reliability; "deeper/higher-budget search" is deleted until a teacher with a
  horizon or a budget exists (`RelabelQ` has only `-Dares.relabelq.difficulty`; the depth-2 line is dead code, L279).
- Every value/mulligan member is screened on paired-arm accuracy (`pair_check.py`, incumbent 0.438) before any cell, and
  every critic change is celled on **two** fixed opponents (NETWORK and the clamped caller, 65.06), because the anchor
  has been flat through the last two gains. Reproducibility starts with the 1-game/1-thread observation comparison and
  the player-uuid/`HashMap` order, not the chunk flush; a pairing claim quotes a measured rho on 500 paired games.

## Review 13 - 08/12 (external critic: signing the revised plan)

**Re-derived cheaply (no JVM, no cells).** Numbers below are mine unless a row is cited.

- `paired_cell.py` computes what its docstring claims (paired bootstrap over per-game differences, discordance, dividend =
  var_unpaired/var_paired). **The pairing is not real.** `--seed` reaches `SelfPlayMain` and is dropped: `compare()`
  (SelfPlayMain:462) reads out/games/a/b/concurrency, and `runCompare` (SimulationCompareController:106-238) never pushes a
  `ScopedRandom` - decks, dummy hand and planet come from `ThreadLocalRandom` (`DefaultGameFactory:31-41` ->
  `CardService`/`ShuffleService`). L571 pinned draws *inside a scope*; compare mode has no scope. So two arms at `--seed 7`
  play different decks, `perGame[i]` lines up by index alone, and the guard that should catch it is dead code: both files
  always contain 0..games-1, so `len(common) < 0.9*games` can never fire. (The docstring's own `--opponent NETWORK` also
  exits: `run_arm` makes it `<NETWORK>\models`, which `member_models` rejects.)
- Two more silences in the same 93 lines: `perGame[i]` is 0 for a DRAW and for a FAILED game (`int[games]` starts zeroed;
  a failed game never writes), and `score_a` counts wins only (`a[i] > 0`) while the cell scores 0.5 for draws - so
  `paired.json` will not reproduce the cell beside it, and failures-as-draws shrink `var_paired` and *inflate* the dividend.
- **Power.** p = 0.65: SE is 0.53 pp at 8 000, so "+1.5 on both seeds (4 SE at 16 000)" is 4.0 SE *pooled* but 2.8 SE per
  seed. A true +2.0 clears the conjunction 68 % of the time, a true +1.5 only 25 %. "A null closes capacity" is not
  licensed at 8 000/seed.
- **How big can the dividend be?** var(diff) = 2p(1-p)(1-rho), so dividend = 1/(1-rho). "A third of the old cost" needs
  rho = 0.67; "2 500 paired = 16 000 unpaired" (what P4 implies) needs rho = 0.84. The record's only estimate of how much of
  a game the cards decide is L496 (predicting the margin from the opening, AUC 0.554-0.567): rho = sqrt(2)*Phi^-1(AUC) =
  0.24 -> **dividend ~1.3**, i.e. 2 500 paired is worth ~3 300 unpaired (SE 0.87 vs 1.00 pp). A 3-5x dividend (L571's
  wording) is a symptom of coincident failures/draws, not of a cheap ruler.
- **Costs.** L553: 2 500 games in 1 189 s = 0.48 s/game at 14 threads -> 20 000 games ~2.6 h; 32 000 anchor games ~4.3 h
  (P2's "~4 h" is honest). `RelabelQ` forks 4 candidates x 2 worlds = **8 whole-game playouts per position**: 150 000
  positions = 1.2 M games = 60 corpus laps = **~156 h**. `RelabelGreedy` (5 games/position) ~100 h. P3's bar ("cheaper than
  the 40 h a full corpus") is measured against a phantom: the alternative is a 12 000-20 000-game corpus at 2.6-5 h.
- **Capacity.** obsSize **1 256**; 512-256 = **777 681** weights (model.json), 1024-512 = **1 812 481** (2.3x); 20 000 games
  = 1 545 803 train / 171 784 val rows, and `best_epoch` is **1** on every 20 000-game member I opened (it1/it2/it3,
  fresh20k, fresh50k). With best-checkpoint selection 6 epochs is usually a **no-op**, else early-stop surface: L367
  measured 8 epochs costing 93 % of the matches. "Never varied" is also false - **L11**: wider 768x384 at 2 000 games read
  69.55 %, "capacity without data is worse", STANDS; `PLAN_V4` В§H posed this exact probe at 10k. What is true is narrower:
  never on this critic at 20 000 games.
- **P3's labels.** BUILD_CARD is where the deployed value already ranks at **0.438** (L341), and the only paired set that
  exists (`C:/ares/runs/pairs/p120`, 96 states / 401 rows) trained to **0.3706 vs the deployed 0.3770** in 3.2 s. A
  depth-2 teacher whose leaf is that critic cannot label better than the 1-ply ranker (L531's two explanations, and L473's
  build playout +0.6 +- 0.8 is neutral *as a player*).
- **P4's ruler.** L560: four seeds of one corpus = 52.01 / 50.22 / 49.40 / 49.25, mean 50.2, spread 2.76. L49: at
  PICK_PHASE an out-of-sample oracle beats the value by **-0.26 +- 0.79** ("no headroom within ~1.6 points"). Pairing
  shrinks the evaluation error, not the between-training spread of 2.76.

### P1 - pair the ruler: **CHANGE** (keep it, first)
The intent is right and it is the only item that lowers the price of everything after it. As written it measures nothing
new: the seed is dropped on the exact path it is claimed to pin, the lineup guard cannot fire, draw and failure are the
same code, the score is wins-only, there is no test, and "the champion against the bundle it replaced" describes a
head-to-head, which can never be paired (one game, one result). The script can only play two arms against a **third**
bundle. Name the design and the fixes (below); pre-register the dividend at 1.2-1.4 and treat >2 as a bug hunt.

### P2 - capacity: **CHANGE** (keep, it is cheap and it is the last structural knob)
Four things must change. (1) The premise: "never varied" is contradicted by L11 - say "never probed on this critic at
20 000 games; the one probe was the old line at 2 000 games and it lost 3.6 points". (2) One knob at a time: width at 4
epochs; run the 6-epoch arm only if width pays, because 6 epochs is a near-no-op under best-checkpoint selection. (3) A
whole **trio** of 1024-512, not one member - L511/L515: one member with a different view cost 2.5 points at equal quality,
and a single larger slot measures ensemble disagreement, not capacity. (4) The rule: pool 16 000, delta >= +1.0 with the
interval clear of zero and both seeds positive (power 0.68 at +2.0 instead of 0.25), and accept on **both** rulers -
L542 is a +2.0 self-play champion whose anchor did not move (-0.35 +- 0.76). Expect same-rows R2 to rise; if it does not,
capacity is inert and the anchor is uninformative.

### P3 - an offline teacher: **CHANGE** (a 300-position pilot, not 150 000 relabels)
The mechanism is the one that has paid (the policy lap, L564/L570), which is why it deserves a stage - but not this one.
150 000 positions is 100-156 h, i.e. 20-50x the corpus it claims to undercut, and the student's fit on exactly these
labels is already measured at 0.438 deployed / 0.371 after the only pairwise training. And "depth-2" names three different
instruments (a 2-ply opponent-reply lookahead: cheap, untested; a per-candidate round playout: L473, neutral as a player;
the line tree: L531, 49.37). With a 0.438 leaf the first two cannot beat the 1-ply ranker. The one-day clause is an escape
hatch as written: it must say what the day buys *and* what runs if the knob is not built (the pilot, not nothing).

### P4 - the phase decision: **CHANGE, to DROP**
Three independent kills. (i) The axis is closed by L560 and the plan names no seventh corpus. (ii) The decision has <=1.6
points of headroom against an oracle (L49), so a bar of +1.5 sits **at the ceiling**: even a perfect corpus is a coin flip.
(iii) "A third of the old cost" needs rho = 0.67 and the spread that closed the axis (2.76) is training-side, which pairing
does not touch.

**What I would sign**

1. **P1, as an instrument, with six fixes.** Push the game seed into `runCompare` the way `SelfPlayRunner.gameRandom` does
   (`Random(seed*1_000_003 + i)` per game index); write a deck fingerprint (the player uuid is already derived from the
   pinned stream) into each per-game line and pair on **that** so a mis-pair fails the run; distinguish draw (0) from
   failure; score 0.5*draws so `paired.json` matches the cell; add the self-pair test (same bundle twice, 200 games: zero
   discordant, dividend `None`; and bundle vs same bundle at a second seed: delta ~0, dividend ~1.0) plus a
   `test_paired_cell.py`; state the design (`--a champion --b predecessor --opponent predecessor`, so arm B is the
   same-deck mirror control) and pre-register dividend 1.2-1.4. Deliverable: "a 2 500-game paired cell resolves X", nothing
   accepted on it.
2. **P2, bounded:** full trio 1024-512, 4 epochs, 2 seeds, pooled 16 000, both rulers, both seeds same sign, pooled
   >= +1.0. 5-6 h. A null is recorded as "capacity at 20k is inert", not as "capacity closed".
3. **P3, gated by one evening:** 300 positions, K >= 10, three prints - label reliability across worlds (>= 0.8), does the
   K-averaged argmax differ from the deployed argmax, and can the student fit it (`train_pairs` pairwise accuracy against
   the 0.438 incumbent). Only then a costed relabel, with its own number (not "40 h").
4. **Drop P4.** Its corpus axis is closed, its headroom is 1.6, its cost claim is the one review 12 forbade.
5. **Add: the free corpus from the ruler.** `-Dares.compare.record=DIR` exists in the controller (126-133) and **no ml
   runner uses it**; the 32 000 anchor games P2 buys can write the player's decisions in the exact deployment distribution
   at no extra generation - the lever class that has paid (+2.4 / +2.8) from states self-play never visits. Two conditions:
   filter seats (L556/L559) and check that the recorder's draws do not come out of the game's stream, otherwise it
   perturbs the cell it annotates; and retire the pack per rule 7.
6. **Keep it at three lines plus one instrument.** The opponent-engine column is the best structural idea in NOW, but it
   retrains every brick: it gets its own night with the proxy test in NOW as its admission ticket, not a corner of this one.

**Verdict: I would sign 1, 2, 3 (gated), 5, and the drop of P4 - i.e. the plan with P2 reframed, P3 demoted to a pilot and
P4 deleted. As written (P1 with a false pairing claim, P2 on a false premise with two knobs, P3 at 100-156 h, P4 on a closed
axis) I would not sign it.**

## Review 14 - 08/12 (external critic: SIGNED plan v3)

**Verified on disk, not from the hand-off.** `C:/ares/tmp/selfpair`: 300 games, seed 31, the two per-game files are
byte-identical (sha256 `17891b7b308a978d`), **300/300 distinct deck fingerprints**, 6 draws written as 0, `discordant 0/0`,
`games_needed_ratio null`. That is the evidence review 13 asked for: `league_run:219` sets `-Dares.compare.seed` and the
compare path pins `Random(seed*1_000_003+i)`; the fingerprint varies per game (a constant hash is dead); two runs at one
seed are identical game for game. **The pairing is real**, and `paired_cell` filters on (failure, fingerprint) and scores
draws 0.5, matching the cell beside it.

Three defects, two of them one edit each, none of them a change of shape:

- **A cell-wide count reads a per-game zero.** `int outcome = failed.sum() > 0 && perGame[index] == 0 ? 2 : perGame[index]`:
  one failure anywhere turns **every draw in the cell** into "failed" and drops it from the paired set. The self-pair
  survived only because it had 0 failures (its 6 draws are the proof the draw path itself works). Fix: sentinel-initialise
  `perGame` and write `2` explicitly in the `catch`.
- **The calibration now running cannot report a dividend.** Arm A's `pergame_a.csv` (16:35) has **2 columns**: its JVM was
  launched 16:07, before the 16:29 rebuild; arm B was launched 16:36 and writes 3. The intersection is empty, so the tool
  will print "the pairing is not real" - the wrong diagnosis - then divide by zero on `sum([])`. Re-run from one clean
  build, and make `paired_cell` count fingerprint-less lines per arm and exit with a reason instead.
- **P2's trio cannot be "three seeds".** `comparable.py` refuses duplicate corpora ("adds a seed, not a sample", L438/L444),
  so the gate stops the cell before a game: train the champion's **three corpora** at 1024-512, which also holds the corpus
  fixed - the only thing a capacity probe may vary. `ml/arch_probe.py` already A/Bs architectures on one packed corpus at one
  split and seed: a 10-minute pre-screen before the 32 000-game spend. Give "the anchor must not fall" a number
  (>= champion - 0.5), and let the null quote its bound (<= +1.1 at 16 000) rather than "at its ceiling".
- **P5 is a plan line, not a runner.** `git grep compare.record` finds the controller, one Java test, NOW and CRITIQUES and
  no ml file (NOW says so honestly; the hand-off does not). The edit belongs in `bundle_vs_network.py` - the NETWORK anchor
  path, which also passes no `-Dares.compare.seed` - not `paired_cell.py`. Recording cannot disturb the cell it annotates:
  `decisionLogs.finish` runs after `processSimulation`, so no game draw is perturbed.

P3 (300 positions, K >= 10, three questions) and the P4 deletion are as demanded. **SIGNED**, two conditions:

1. **Instrument, before any cell is quoted.** The sentinel fix above; `paired_cell` exits with a reason (and the per-arm
   count of fingerprint-less lines) instead of dividing by zero; the self-pair stays the acceptance gate, read as
   `discordant 0/0` and 300/300 distinct fingerprints; the dividend is read off a calibration re-run from one build - it is
   a measurement (expect ~1.2-1.4 from the deck share), never a claimed saving.
2. **P2/P5 specification.** Trio over the champion's three corpora (not three seeds); `arch_probe.py` pre-screen, drop the
   arm if held-out fit does not improve; anchor floor named as a number; the ACCEPT pair named - a mirror has one result per
   game and cannot be paired, so it is `--a candidate --b champion --opponent champion`, arm B being the same-deck mirror
   control; P5 shipped as `--record DIR` plus `-Dares.compare.seed` in `bundle_vs_network.py`, with the seat filter named
   (L556/L559) and the pack retired per rule 7.

## Review 15 - 08/12 (external critic: plan v4, the representation)

**Re-derived on disk, not taken from the hand-off** (champion `2026-12-08_policyit6`).

- **L208 reproduces, and the inversion survives four weeks of training.** `card_value_check.py --pack it3 --source table`
  on `models/value_1`, 12 000 rows: corr(printed points, dV of the table bit) = **+0.148** (L208: +0.093); a 0-point card
  **+0.01261** (n=62) against a scoring one **+0.01211** (n=21) - the same n and the same sign of inversion as L208.
- **The hand mask is literal.** `--source hand`: dV = **+0.00000** for all 268 `cards:in_my_hand_*` columns (mean V 0.3985).
- **The hand's printed points are already computable from the pack.** 64 of 268 cards (24 %) print points, max 4;
  `sum` over the pack's own hand bits has mean 3.87, sd 2.33, 94.9 % of rows nonzero.

**A. The feature: real mechanism, wrong half, and the chosen half is the one the record warns against.**
The **table** columns are not information. `score:my_winning_points` is TR + forests + ОЈ`getWinningPoints` + resource
points + milestones + awards (`WinPointsService` 26-48), and `OnePlySearch` reads V on the **one-action afterstate** - so a
candidate's printed points are *already* in the score column the search compares, in the same vector, per candidate. A
decomposition of a column that is already there cannot repair an attribution error; if it could, the score column would have.
The **hand** columns are genuinely missing, and the code says so: `ObservationBuilder` 168-176 promises the block carries
"printed points (sum and max)", while `HAND_SUMMARY_SIZE = 20 = 1+4+11+3+1` and `names()` writes counts, colours, tags,
prices and affordability - **the owner's design of 16/11 was never written**. That half is a debt, not a hypothesis.
But it is the most dangerous form of the hand's un-mask: L239's mechanism is *exactly* "holding looks better than building"
(+29 points in the product config), the mask is a measured win (+1.6 own decisions, L195/L416), and "sum of printed points
in my hand" is the most direct hoarding feature in the catalogue. **Prediction to pre-register: hoarding rises.** If the
hypothesis is the hand's wording, the test was designed on 29/11 and never run - L298's program (sell-floor decay target,
`symmetric=false` arm, 3 unmasked + 3 masked seeds on one pack, 10 000 games, 1.5 margin). The aggregate is a weaker,
untargeted version of it, and L524 is the warning that hand visibility at equal quality cost 4 points in play.
Reach, measured on the pack's candidate one-hots: **46.6 % of BUILD_CARD menus have every candidate at 0 printed points**;
where cards score, the chosen card is the menu's max-points card in **46.0 %** of menus against **42.5 %** for a uniform pick.

**B. The probe size: the bar is inside the noise and the closure is a coin flip.**
A 4 000-game anchor carries SE 0.75 (the record's own: `60.34 [58.81, 61.84]`, L562), i.e. +-1.47 at 95 %: a true +1.0
clears a +1.0 bar **half** the time, and as a test against zero it has **26 % power** (L572's own model gives 47 % at 8 000).
Worse, the declared headroom is *smaller than the bar*: L49/L50 put the one-step oracle at PICK_PHASE at -0.26 +- 0.79 and
at **BUILD_CARD at +0.01 +- 0.62** - "no headroom within ~1.6 points". Plan v3 dropped P4 for that very sentence ("a +1.5
bar would sit at the ceiling"); v4 sets +1.0 on the same critic one day later. A null at 4 000 cannot close a 1.6-point axis,
and "anything else closes the representation line" would close it on that coin flip. **Require:** the offline A/B first, and
play only at 16 000 pooled over two seeds, each with its own anchor, bar = the interval clear of the champion's *re-measured*
anchor in the same session, plus the sentence that a 4 000-game null is not a closure.

**C. Regeneration: avoidable, and the plan's order is inverted.**
The hand columns are an exact function of columns every pack already carries (268 one-hot hand bits;
`hand_block_check.py` depends on them). Built in minutes, fitted as a linear read on it3's BUILD_CARD rows: RВІ **0.2598**
(existing hand block + scores + round) -> **0.2616** (+sum) -> **0.2643** (+sum, count, max), against **+0.0000** for a
random column of the same scale. So the signal is real and small: 0.4 % of a variance whose margin sd is 42 points;
corr(hand sum points, margin) **+0.071**, while corr(**hand cards**, margin) is **+0.106** - the count of cards says more
than their points. Therefore the 4 000-game corpus, the 3 h and the layout-hash argument buy nothing a probe needs: train the
same recipe on the same pack, with and without derived columns, at the same seed - the only form that isolates a
representation. The hash is for deployment. The layout change also carries a live hazard: `buildPublic` zeroes private
columns by a hard-coded window (`obs.length - PLAN_SIZE - HAND_SUMMARY_SIZE`, 645-659), so columns appended after the plan
region are **not** zeroed, which is the 2026-11-15 peek in its exact shape.

**D. What is missing.** (1) The two measurements that bear directly are not cited: **L228** (a printed-points decision rule
reads 64.45 % where the critic reads 75.45 % - the feature's ceiling as a *rule* is +4.5 over random and 11 points below the
critic) and **L50** (BUILD_CARD one-step oracle +0.01 +- 0.62). (2) The competing representation is still OPEN in NOW
(51-61, the engine-strength column) with a pre-registered proxy test; v4 picks the other candidate without a reason and
gives its own no proxy test. (3) No usage check: nothing forces the new columns to be *read* (nonzero weight, sensitivity in
the predicted direction) - the silent-no-op class, METHOD 4; `hand_decay.py` is the instrument. (4) Isolation: one member on
a fresh corpus moves representation, corpus freshness and one-of-three dilution at once - L518/L523/L524 all three have
burned this record. (5) Two instrument bugs found on the way: `card_value_check` exits 1 with `correlation +nan` when the
masked columns have zero spread (a true result reported as a failure), and `card_usage.py` 4-5 still calls the last
candidate feature "the card's own points/10" - it is the STOP flag (`CardFeatures` 26-31), so its "printed points per game"
has been wrong since 16/11.

**What I would sign** (the line, not this shape):

1. **Hand only, and as a debt paid.** Ship the printed-points summary the javadoc already promises (`sum`, `max`, count of
   scoring cards), computed as *points the card would score now* from `WinPointsService` - not a static literal, which reads
   Livestock as 0 for a card that scores per animal. Drop the table half or justify it over `score:*` with a measurement.
2. **Derive, don't generate.** The columns as offline functions of the pack; the seven columns' RВІ, a real-state sensitivity
   test (`hand_decay.py` style: toggle the hand-points column, require dV in the predicted direction), and a hoarding check
   on build-vs-hold afterstates. Only if all three pass does a corpus or a layout change get written.
3. **The A/B is the experiment:** one pack (`it3`), one recipe, one seed pair, columns on/off. The play cell is confirmation,
   at 16 000 pooled, two seeds, own anchors, interval clear of a re-measured champion anchor; a 4 000-game null is recorded
   as "underpowered", never as a closure.
4. **Pre-register the hoarding prediction and the rival:** if the hand-visibility gain needs the sell-floor target and
   `symmetric=false` (L298), the aggregate fails the hypothesis and the line continues with L298; and say whether the
   engine-strength column (still OPEN) is before or after this, with its proxy test.
5. **Fix the two instruments above, and the public-column window contract test.**

**Verdict: REFUSED as written.** The mechanism is real and reproduces (I measured it), but half the feature is a column
that is already in the vector, the probe's +1.0 bar sits inside its own noise *and* above the axis's measured headroom, the
corpus it pays 3 h for is derivable in minutes, and the half that is genuinely missing is the one L239 measured at -29 points
and L298 designed a test for. Signed with 1-5 above, this is a cheap and honest night; as written it is a 4 h bet whose null
could not be distinguished from a win of the size the record says is the most the critic is worth.

## Review 16 - 08/12 (external critic: the economy probe)

**What I verified in the code and on `it3`** (the label arithmetic is from the pack's own `breakdown`).

- **The gap the probe attacks cannot be read from the corpus it trains on.** `it3` holds exactly **8.0 PICK_PHASE and 8.0
  BUILD_CARD rows per game** - the `--max-rows-per-game-type 8` cap of L387, not a rate - and my count of build decisions is
  6.50 rows/game both seats, i.e. 81 % of the cap. The honest rates (24.6 vs 41.7 builds/player, L232) come from the uncapped
  scorecard. **The phase half of the premise does not reproduce at all:** the ledger's own mix (L54) has NETWORK on phases 2+3
  at **39.7 %** and the champion at **69.2 %** - the opposite of "41 % against NETWORK's 72 %" - and `it3` reads 61.7 %.
- **The myscore label is real, and bigger than the margin label.** Final own score mean **84.60, sd 23.98, max 208**; margin sd
  **42.34**; corr(self_score, margin) **+0.883**. At `--score-scale 20`: target sd **1.10** against the margin's **1.88**, i.e.
  **0.58x**, and **7.5 %** of rows sit above 120 points and are clipped at 6 (the deployed margin target clips **15 %** at
  +-3, so both recipes truncate).
- **The stop baseline is in V units while every candidate is in milli-units.** `bestOfStop = logit(stopObs)` (OnePlySearch
  1677) returns V, and `score(...)` returns `round(V * 1000)` (2139); the horizon branch converts (`1692`), the plain one does
  not. It is harmless only because a margin critic's *level* is ~0 (mean margin 1.93/20 = 0.10) - so "candidate vs stop" is
  today really "candidate vs zero". A myscore critic's level is **+4.23** (84.60/20): the comparison stays degenerate, and
  every milli threshold changes meaning by the scale factor below. **Any target swap lands on the one comparison in the search
  that is already uncalibrated.**

**A. The AUC gate - legitimate as a floor, insufficient as the quality claim.** `same_rows(metric="auc")` re-scores the
champion's trio on the same pack with the same metric (`comparable.py` 227-231), the tolerance is *tighter* than the R2 one
(0.005/0.0025 vs 0.01/0.005), and the metric choice is recorded in the candidate's own `train_metrics.json`: not a bar
lowered to admit the idea. But pooled AUC ranks across games while the search ranks **inside one state**, and the record has
measured that gap (L524: same-rows quality up, 4 points of play down). Require on top: `pair_check.py`'s within-state
|dM|-weighted pairwise accuracy and argmax regret on the probe's own type against the champion's, with the world-to-world
reliability ceiling it prints; `value_rows.score` already prints per-type AUC, so a pooled-only pass is not enough either.

**B. The scale is wrong in both directions, and `symmetric=true` is what breaks it.** `symmetricScore` averages
`(V(me) - V(opp))/2`. For a margin critic that is `margin/20` by construction; for a myscore critic it is `(my - opp)/40` -
**half**, and 0.58 x before that, i.e. **0.29x** of the tuned candidate scale (a one-slot swap: 0.76x). So `junkMargin=50`
(1 point of margin today) becomes 1.3-3.4 points, silently; `stopMargins` likewise. And the mechanism cannot do what the
design says: the champion's flags (`rank=true` default, `fullTypes` empty, no `stopMargin`) make `rankThis` true for every
type, so **V only re-ranks cards - the build-or-stop decision is the policy's**. A target swap can change *which* card is
built, and (indirectly, via draft/keep/sell) what is in hand; it cannot raise builds per game to NETWORK's 42.

**C. The anchor is the wrong primary endpoint.** The claim is about the economy, and the anchor is the noisiest quantity
available (`+-1.1` at 8 000) for a claim that is cheap and precise: builds/player and the phase mix are per-game counts, and
the record already pairs per game (`-Dares.compare.seed` + `-Dares.compare.record`). Read builds/player, phase mix, cards
drafted/sold and printed points/game from the **same games** on an **uncapped** corpus; the anchor is a guard ("not below the
champion - 0.5"), not the accept bar - 65.9 at 8 000 is 1.8 SE, a coin flip for a true +1.0 (L572's power model).

**D. If this is null, the two next things.** (1) **The build-heavy teacher, distilled.** The only lever that has paid twice
is policy CE on the searcher's own rows (+1.45, L564). Generate ~12 000 games with the search's *stop dial* on
(`-Dares.agent.search.stopMargins=BUILD_CARD:N`, N swept in a 1 000-game pre-screen until builds/player moves by >= +5),
then `train_policy_ce` on those rows. Pre-register: builds/player up, printed points/game up, anchor >= champion - 0.5 (2
seeds, mirror). This attacks the economy at the decision that owns it, with the lever that pays. (2) **A hand-visible critic
for the card menus** (`DRAFT_CARDS`, `BLUE_INPUT`) on the mulligan recipe - the one brick that already sees the hand (L296) -
aimed at L232's second number, **0.24 vs 0.42 printed points per built card**; measure draft-to-build conversion and printed
points/game on uncapped games, then the gate and the anchor.

**What I would sign:** the same probe with four edits. (i) Fix the unit bug first (`bestOfStop = round(logit(stopObs)*1000)`,
plus a shift-invariance test: a critic with V+K must produce identical decisions and identical junk/stop gaps), then re-read
`junkMargin` under the fix - its 50 was tuned under a zero baseline. (ii) Declare the scale, not just the divisor: |dV| per +1
printed point on 200 fixed states, candidate against champion, within 10 %, else recalibrate every milli threshold by the
measured ratio; state the 7.5 % clip. (iii) Full trio or none - a one-slot myscore member makes the ensemble a mixture of two
quantities that no AUC can see. (iv) Primary endpoint = the economy on uncapped, paired games; anchor as a guard; `pair_check`
on top of the AUC floor.

**Verdict: REFUSED as designed** - the gate change is fair, but the probe as specified would spend its evening on a scale
change, a truncated top tail and a decision the value does not make, and would file a null as evidence about the economy.
Edits (i)-(iv) make it signable tonight.

## Review 17 - 08/12 (external critic: the build-heavy world and the opening)

**(1) The build-heavy world as a VALUE corpus: REFUSED.** Two independent reasons, both from the code and the record.

- **The channel does not exist.** `rank=true` is the default (`OnePlySearch` 504) and `fullTypes` is empty, so `rankThis` is
  true for BUILD_CARD: V orders the cards in the menu and `neuralPolicy.choose` decides **build-or-stop** (1838-1852). The
  champion's `RUN.json` sets no `stopMargins`, no `mustBuild`, no `fullTypes`. So "the critic values a big engine better and
  **the search builds more on its own**" is not a possible outcome of a value member; the only channel is draft/keep/sell
  changing what is *available and affordable*, whose sign is unknown and whose size is second-order. A critic cannot move a
  variable it never reads.
- **The directly analogous measurement is on the record with the sign against it.** The contrast world as a **value** member
  was a seed-consistent **loss: 60.34 / 60.05 against 62.65** (L562) - from the *same* corpus that was the phase critic's
  world, and the record's own sentence names the mechanism this proposal repeats: a forced world distorts the outcome labels
  for every other decision in its games. States vs mistakes: L114 is the criterion case (imitating a preference-driven player
  teaches the plan's incompetence), and L203 shows even an **honest** generated corpus teaches "who snowballed" rather than
  "what a position is worth". What entitled the phase world is not a general licence: it changed the distribution of rows at
  the **one decision its critic owns** (phasePlayout). The value owns *which card*, not *whether* - so the analogous world is
  one whose demonstrator **chooses different cards**, and the analogous readout is printed points per built card
  (**0.24 against 0.42**, L232), the share of the 64 scoring cards built, and within-state pairwise accuracy - not builds.
- A build-heavy world would move the *table composition* distribution, which is an input to the value; it would not move the
  decision the value makes, and its labels come from a player forced into a style the critic cannot price - the owner's own
  objection to distilling the same forcing applies to the value rows, because the value's label is that player's margin.
- **What would make it legitimate:** the forcing must be *free* - L378's precedent (-0.03 [-5.97, +7.09]) - and must move the
  demonstrator's *choices*, not just their count. The running build-count pre-screen answers the first half of "did it move";
  the missing half is the **margin cost of the forcing on 1 000 paired games**, and it must come before any corpus.
- **The accept rule is a coin flip.** "Two seeds, 8 000-game anchor each, both clear of 64.96" asks for about +1.0 at 8 000:
  ~47 % power for a true +1.0 (L572's own model), against a value axis whose one-step headroom at BUILD_CARD is **+0.01 +-
  0.62** (L50) and whose last four worlds read 0, -1.1, -2.4 and null (L503/L510-L513/L562). The value's own readout must be
  primary; the anchor is a guard (>= champion - 0.5).

**(2) The opening: the AUC is the wrong question, and the cheap numbers answer it anyway - the state is empty, not the data.**
On `it3`, five types, 350 k rows (round from the pack, label and summaries from the observation):

| band | rows | sd(label) | sd(score diff) | mean abs diff | AUC(diff alone) | coarse-state ceiling R2 |
|---|---|---|---|---|---|---|
| 1-3 | 34 546 | 42.4 | **1.42** | 0.95 | **0.408** | **0.090** |
| 4-6 | 34 873 | 42.0 | 2.32 | 1.75 | 0.348 | 0.149 |
| 7-10 | 49 493 | 42.1 | 3.36 | 2.56 | 0.402 | 0.130 |
| 11+ | 230 981 | 42.4 | **16.83** | 11.43 | **0.834** | 0.460 |

The critic reads R2 **0.10** in rounds 1-3; the ceiling of **four visible summaries alone** is **0.090**. The whole scored
difference in the opening is **1.4 points wide against a 42-point label**, and the points leader at round 2 is *less* likely
to win (AUC 0.408). So the early error is not a row count: 34 k rows is 15 % of the sample for ~15 % of the rounds, and
up-weighting them would fit the corporation and the hand harder than the result. But "irreducible" is not proven either - my
ceiling uses four summaries, not 1 256 columns, and AUC/R2 are cross-game numbers, while the search only ranks **inside one
state**. The record's own measurement of "how much of this decision is already decided" is the world reliability (L575: 300
positions, K = 10, 5 minutes). That is the separator, per band:

- `SelfPlayMain --mode relabelq --type BUILD_CARD --positions 300 --candidates 3 --worlds 10` on **rounds 1-3** and again on
  **11+**, same seeds; read the median within-candidate world sd of the margin and the best-vs-second gap.
- Pre-registered: early world sd **>= 1.5x** late **and** gap/sd **<= 0.2** (L575's pooled value was 0.125) -> the opening is
  decided *after* the decision, the early error is the game's, the opening closes as a **critic** lever and the lever there is
  the policy. If the early sd is comparable to late and gap/sd >= 0.4, the early error is the model's and **one** round-weighted
  arm is worth training - not before.
- Cost: ~10 minutes of the existing pilot mode, no corpus, no cell, no new instrument.

**What I would run first: (2).** It costs ten minutes and its answer decides whether the opening is a lever at all - and
whether a world should aim mid-game rather than at the build count. (1) as designed needs a redesign (card choice instead of
build count) and a 1 000-game forcing-cost cell before it can produce anything worth training on.

**Verdict: (1) REFUSED - the value cannot move the variable it is aimed at, and the analogous experiment is already a
seed-consistent loss. (2) SIGNED as the pilot above, with its rule declared before the numbers land.**

## Review 18 - 08/12 (external critic: plan v5)

**Verified in the code.** (a) The line tree is still dead, and by **two** bugs: `TreeDriver.root()` returns
`pathList.get(0).node` and `backup()` clears `pathList` (159-167), so after the last backup `treeTurnChoice` returns -1; and a
**new** `TreeDriver` per iteration (1176) means no visit statistics survive the loop either. (b) `DRAFT_CARDS` rows in `it3`:
**4 candidates, no stop chosen in 159 990 rows** - so the search, not the policy, picks the card: the draft is the one menu
where a per-type critic is load-bearing (a value aimed at *builds* is not, Review 16/17). (c) The hand-visible precedent is
weaker than S2 claims: the deployed mulligan reads **AUC 0.5664** on current rows (L493), its refresh was a **REJECT at
50.68** (L495), and it is the one brick on a different layout hash (`bc449b70`). (d) Plug 2's arithmetic: the fix shifts the
stop-vs-candidate gap by about `+1000*V(stop)` ~ **+50 milli, i.e. exactly `junkMargin`** - so the fix re-values a *tuned*
threshold, and **400 games carries SE 2.5**, so it can only report noise and will "re-open" the last cells on a coin flip.
(e) Plug 1's bar: SE at 5 000 is **0.71**, so 50 + 2 SE is **51.4**, not "about 52.0".

**A. Plug 1 - the filter is sound; it is applied to the wrong levers.** A lever can be revived by a policy shift only if the
policy is *inside* it: the blue round playout (continuation played by the policy), `projectBuilds` (`projectToNextDecision`
plays with the policy), the blue tree (`neuralPolicy.probabilities` is the prior and the opponent). **`pairs` + `junkGate` are
V-and-threshold levers with no policy term** (1838-1863), and `junkGate=MULLIGAN` is already on in the champion - re-probing
them is a repetition of L526 under a new opponent, not a revival. Unnamed in the plan and genuinely policy/opponent-dependent:
`playoutOpponent` with a frozen past self (L471's +0.5 +- 0.8 was measured against the *old* league; two newer frozen selves now
exist). **Mirror or anchor: neither resolves 1 point** - the mirror is saturated (L574: +2.5 through zero) and the anchor is
+-1.1 at 8 000. So the primary readout must be the **decision divergence** (how often the flag changes the search's pick on
1 000 recorded states) plus the judge on the divergent ones; the cell is a guard. A "player-independent" null without a
divergence number is a label, not a measurement.

**B. S1 is real, and the liveness test is not sufficient.** "Repairing the line" means four things, not one: hoist the driver
out of the loop; keep the root node across `backup`; seed unvisited candidates with `V(afterstate)` instead of `V(now)` (the
current code gives every unvisited child the same mean, so the exploration bonus decides); and **report the pruned share**,
because breadth-by-prior means the line can only ever confirm the policy's top 3 - a search whose purpose is to correct the
policy. The substantive design point: the depth-2 leaf today is the **mid-turn afterstate**, which the code's own comment
(1839-1841) calls off-distribution - use `projectToNextDecision`. And "chooses differently from the flat PUCT" is necessary,
not sufficient: different is not better. **Falsifier as written is undecidable**: a 5 000-game mirror cannot resolve +-1.0
(L574). Required instead: driver decisions > 0, divergence on 400 real states, and on those states the **judge** (L49/L50
protocol, K = 8 worlds) says the line's pick is better, paired; the cell confirms.

**C. S2 is the right brick aimed with the wrong ruler.** `card_advantage.py` computes `margin - V(decision)` (line 41), so its
per-card advantage is **defined by the critic under judgement** - a new critic gets a new yardstick, and its +0.415 split-half
is a property of the corpus, not of the picker. Using it as S2's falsifier repeats L524's error (same-rows quality up, 4 points
of play down). The right ruler is the one that closed PICK_PHASE and BUILD_CARD: `-Dares.agent.search.judgeAudit=true
-Dares.agent.search.judgeTypes=DRAFT_CARDS` + `judge_report.py`, 200-400 decisions, split-sample as L49 demands. Power at 400
states: the judge's per-state sd is ~20 margin points (L575), so the resolution is **~2.5-3 margin points**; a 1-point effect
needs ~2 500 states. And the plumbing is `-Dares.agent.valueModel.types=DRAFT_CARDS:DIR`, not a `valueModel.draft` property.

**D. S3 is a repetition under a worse confound.** L203's stated mechanism is that a generated corpus is **more lopsided, so the
critic learns who snowballed**. The free corpus is the anchor's games against NETWORK at **65/35** - *more* lopsided than
L203's self-play corpus whose label spread was already 3.59 against 3.22. Nothing about the current player changes that
mechanism; only the states are fresher. If kept: `--seats 0,1` **and** `--balance-outcome` are mandatory (L555/L559), the label
spread must be reported against `it3`'s sd **42.3** before training, and the anchor is a guard, not the readout.

**E. Missing, and what I would cut.** Missing: (1) **the opening pilot** signed in Review 17 (relabelq by round band, ~10
minutes) - the owner's question, absent from the plan, and it decides whether a world should aim mid-game at all; (2) **a
pre-screen for every item**: the plan still buys a cell first, and at 2 500-4 000 games per 1-1.5 point question (L574) six
items is a week - the divergence/judge/oracle pre-screens would kill two of them in an hour; (3) **the fresher teacher**
(`determinizeSamples=2`, deferred since 02/12) - the only line that extends the one lever that paid twice (L564/L570), and it is
a flag. Cut: S3, `pairs`+`junkGate` from plug 1, and plug 2's 400-game smoke test.

**What would make me sign:** plug 1 without `pairs`/`junkGate`, with the 51.4 bar and a divergence pre-screen as the primary
readout; plug 2 as an offline decision-change count at 1 000 states plus a `junkMargin` re-tune, then one 8 000-game cell if
material; S1 with the four repairs, the `projectToNextDecision` leaf and the judge as its falsifier; S2 with the judge audit
at DRAFT_CARDS as its pre-screen and the anchor as a guard; S3 cut (or kept only with seat+balance+spread); and the opening
pilot added as plug 0.

**Verdict: REFUSED as written** - the plan's shape is right (plugs, then three lines with mechanisms and falsifiers) and S1/S2
are the best-aimed items on the record, but three of six items would spend their night measuring the wrong quantity: a
threshold re-tune as "a level move", a difference-in-choices as "a better choice", and a corpus statistic as "a better player".
Edits A-E make it signable; with them it is the first plan of the week I would sign in one pass.

## Review 19 - 08/12 (external critic: SIGNED plan v5.1)

**Verified.** (1) Both tree bugs are real as stated: `TreeDriver.root()` returns `pathList.get(0).node` and `backup()` clears
`pathList` (159-167), and a new driver is built per iteration (OnePlySearch 1176) so no visits survive either; the
`projectToNextDecision` leaf is the right replacement. (2) `DRAFT_CARDS` on `it3`: **159 990 rows, 4 candidates, zero stop
choices** - the search, not the policy, picks, and since the opponent's term of `symmetricScore` is constant across a draft's
candidates, the hand-visible model's level shift **cancels**: S2 is well-posed at that menu. (3) `valueModel.types`,
`judgeTypes`, `playoutOpponent` (phase playout only) and `determinizeSamples` all exist where the plan says. (4) `L583/L584`
support plug 0 (early-build gap 4.85 in a 32-point world sd; the critic agrees with K=200 worlds **62.8 %**). (5) **Plug 2's
number is wrong, and it changes the edit.** Measured from `it3` with the deployed trio, `1000*V(stop)` - the offset the fix
introduces - is **-67 milli on MULLIGAN** (the only junk-gated menu), **+186 on BUILD_CARD**, **+375 SELL**, **+437 DISCARD**:
the gate moves from `junkMargin=50` to `50 + offset`, i.e. **looser** on the one menu it governs and 4-9x stiffer elsewhere.
Not one re-tune, and not "about +50".

**The plan as signed.** Plug 0 as written (the opening is skilled, the teaching path is too expensive, the instrument stays).
Plug 1 as written - the four levers are policy-dependent, `pairs`/`junkGate` out, bar 51.4, divergence + judge primary, cell as
guard. Plug 3 as written - gated on `--seats 0,1` + `--balance-outcome` + spread against `it3`'s **42.3**. S1 as written (five
repairs, pruned-share report, judge falsifier). S2 as written (`valueModel.types=DRAFT_CARDS:DIR`, judge pre-screen,
`card_advantage` demoted to a diagnostic). S3 as written except condition 2. S4 cut.

**Order** (the plan lists items but no sequence): the running playout cell is a **guard** and must report its divergence count
when it lands; then plug 2 (condition 1); then **S2's judge audit** - it needs no code and its brick trains on rows that
already exist, so it is the cheapest serious item; then S1's repair (a day of Java); then S3 (a night).

**The two conditions**

1. **Plug 2 is per-type and ships as a candidate.** The offset is -67 (MULLIGAN) to +437 (DISCARD) milli, so the re-tune must
   be per menu (`stopMargins` is per-type; `junkMargin` is global) and its readout is the **removal rate** on fixed states
   under both thresholds, not a divergence count alone. It must ship **inside a candidate**, never silently under the frozen
   champion, or 64.96 stops being a baseline: on MULLIGAN the gate gets looser by 1.3 junk-margins, i.e. the deployed player's
   pre-game discards change.
2. **S3's pre-screen is a 200-game recorded diff at `determinizeSamples` 1 vs 2**, reporting the share of *deal-sensitive*
   decisions. `determinizeSamples` only bites where the candidate's action deals cards (1729-1756: `drew = dealMark() > 0`),
   so a divergence count over all fixed states is a test that cannot pass - the line would die of a silent no-op (METHOD 4),
   not of a null.

**SIGNED** - plugs 0/1/3, S1, S2, S3 with the two conditions, S4 cut, and the order above.
## Review 20 - 09/12 (external critic: plan v6)

**Verified in the code.** (1) `gen_corpus --opponent-bundle` sets ONLY four model paths (gen_corpus.py:124-127): seat B runs
today's GLOBAL flags (`pairs`, `phasePlayout`, `junkMargin=117`) with a past self's bricks, so the "past champion" is a
chimera whose level nobody measured. (2) `--bundle` defaults to **2026-11-27_five_it1** (gen_corpus.py:17,224), not the
pointer: the plan's first command writes a corpus by a 41.8 % player. (3) The junk gate's `gated` has no seat term
(OnePlySearch:1997; `rankThis` 1792) and `junkGateTypes` is ONE global set - no `junkGateExtra` exists. (4) The round
primitive is DEPLOYED: `playRound` stops at the next `PICK_PHASE` (2800-2814), `roundScore`/`phasePlayout=true` already price
each phase candidate's round, and after the root exists `TreeDriver.chooseIndex` expands ANY of our decisions (137). (5)
`--seats 0,1` is right: `seatOf` keeps our seat 0/1 and a non-agent opponent 2 (DecisionLogs:325-333). (6) `--balance-outcome`
is `train_value`, not `bundle_vs_network`; it keeps n won + n lost GAMES (train_value:1029-1046), 70 % of a 65/35 corpus, and
leaves every margin untouched.

**A. L1 is L203 under a new name, and its one novelty was measured neutral.** It IS self-play by rule 6 (both seats ours), so
the plan is right about the rule and wrong about the bound. L471 is not an opponent corpus at all - it is
`playoutOpponent=AGENT_V2` in the search - so "closed only for the OLD league (L471)" rests on a miscitation. L1 is a corpus
written by the deployed search player whose games are MORE lopsided than a mirror: L203's stated mechanism (lopsided labels,
learns who snowballed; 39.2 % in play), the content axis closed twice (L437 "the corpus's content does not matter"; L560 four
seeds 52.01/50.22/49.40/49.25) and the last three corpus draws reading 0, -1.1, -2.4 (L572). The pre-screen as written is
invalid: "AUC on the league rows against fresh20k's" compares two row sets - the error `comparable.py` refuses (113-120, L578:
both sides on ONE pack) - and same-rows quality does not predict play (L524); L500 says staleness did the work, not freshness.
The executable gate for the named mechanism is `ml/corpus_audit.py --base it3` (marginStd, closeShare, per-type delta), and
the plan's own "wider -> cut" will very probably REFUSE L1 (a weaker opponent is more lopsided). Say that in advance: L1 is a
30-minute check that closes on L203, not a line.

**B. L2 is real, but the novel part is three lines and the falsifier is aimed at a menu the record closed.** Not S1 renamed:
the round playout exists and is on, so what is new is SEARCH inside the round (the builds chosen by the tree, not the policy).
The engine offers it - add a round-boundary stop to the tree's stop lambda (the `playRound` predicate, 2804-2806) and let
`tree.depth` cover the round's decisions; the driver expands those already. The cost claim is wrong twice: a phase pick is
offered ~52 times a game, not ~23 (10 462 PICK_PHASE rows / 200 games, L399), and "~30x" divides by the menu count while
ignoring that a line now spans a round; measure it (`ml/tree_cost.py` - whose `CHAMPION` is hardcoded to
`2026-12-08_policyit6`; fix to the pointer before using it as a gate). The `PICK_PHASE` judge is affordable (5 candidates x 8
worlds, policy continuation; L585 read 174 decisions in ~10 min) but NOT a gain test: L49/L50 measured that menu's oracle
headroom with a split sample as -0.26 +- 0.79 and +0.56 +- 0.75. A null there says nothing about the line. Read divergence and
the judge at the intra-round decisions the line CHANGES, or a held-out round-end comparison.

**C. L3's gate is insufficient and its bar is looser than L1's.** (i) `--balance-outcome` equalises GAME classes by deleting
majority games; it does not touch the margin spread that is L203's mechanism. (ii) The measured selection defect in a
vs-NETWORK corpus was PER TYPE (L262: 85 % of BLUE_INPUT rows were winners) and the instrument is `ml/balance_pack.py` -
unnamed. (iii) A NETWORK corpus is also the wrong opponent for the engine axis: L475 measured that NETWORK builds almost no
action cards, so its phase 3 has no engine to price. (iv) "`bundle_vs_network --record` + `--seats 0,1` +
`--balance-outcome`" is not a command (the last two are `train_value` flags). (v) "both seeds inside the champion's interval"
is not a gain bar and is ~1.4 points looser than L1's ">= champion - 0.5"; use L370's acceptance (two fresh seeds, own anchor
clearing 65.8's interval, mirror > 50). (vi) At 65/35 the balanced corpus is ~2 800 games against the recipe's 20 000 (L572).
Name the column: L203's 3.59 and it3's 42.3 are different units and the gate as written compares two quantities.

**D. The gate reaches the sale, but a one-seat cell is invalid as written.** The path exists: `fullTypes` is empty in the
champion, so `rankThis` is true for SELL; STOP is offered once the hand limit is reached (HandCardDecisions:112-114) and
`applyOn` credits the +3 MC (2180-2188). But `gated` does not read `treatedSeat`, so `treatment_cell.py` (champion copy +
`treatPolicy` + `junkGate=MULLIGAN,SELL_CARDS_LAST_ROUND`) treats BOTH seats; `cell_design.validate` will not refuse it (the
bundle names differ) and the cell reads ~50 % by construction - the L588/L590 class, a fifth time. `treatedSeat` on `gated`
is not the fix either: it would strip MULLIGAN from the control, which is the champion's own behaviour - the reason L601
introduced `playoutExtra`. Plug (a) needs `ares.agent.search.junkGateExtra` (additive, one-seated) plus the
`aTreatmentKeyedToTheOtherSeatChangesNothing` test BEFORE the cell. +375 is a threshold fact, not the quantity: at
`junkMargin=117` the sale needs 117 milli in the corrected units (~492 vs the old zero baseline), and a sale ("money for a
card") is not a mulligan ("removal costs nothing"), so the threshold must be derived for THIS menu. Pre-screen: override
count and sale rate on fixed states at two thresholds, then a cell only if material.

**E. Missing, and what I would cut.** Missing: (1) the lever review 18 named and v5.1 never ran - `playoutOpponent` against a
NEW frozen self (L471 used `2026-12-02_diverse`; the seat gate now reaches it, 2778). The plan's opening ("every plug is
measured") is false, and this is a 5 000-game `treatment_cell.py` cell with a valid instrument. (2) L1's command hygiene:
`--bundle` (pointer), `--seats 0,1` for the value, `--drop-seat 3` for the policy, and the named opponent(s) with their
measured levels. (3) An order and a stop rule per line. (4) Rule 7 for the new corpus (L548): `disk_audit.py` first,
pack-and-delete, class named. Cut: L1; L3 as a line (demote to the gated pre-screen with a pre-declared cut); plug (b) (it is
L2's falsifier restated); plug (a) until `junkGateExtra` exists.

**Top 3.** 1) Replace L1 with `playoutOpponent` against a new frozen self (one seat, swapped, 5 000, divergence count) and
correct "every plug is measured". 2) L2: mechanism = intra-round search; round-boundary stop + test; read divergence and the
judge at the intra-round menus the line changes, not at PICK_PHASE; replace "~30x" with a measured, pointer-fixed cost. 3)
Plug (a): `junkGateExtra` + liveness test + a two-threshold pre-screen; make L3's gate an executable `corpus_audit --base`
with a pre-declared cut and the standard acceptance bar.

**REFUSED** - the shape is right and L2 is the one item with a real mechanism, but L1 is a measured axis renamed and its
pre-screen cannot answer the question it is asked, L3 is a nightly brick behind a gate the record predicts will cut, plug (a)
is a symmetric mirror as written, and "every plug is measured" is false on the one plug review 18 named.
## Review 23 - 09/12 (external critic: SIGNED plan v6.3)

**Verified.** The three edits are exactly what review 22 refused over, and L604 states the mechanism correctly: the flag bites
only without a live `AGENT_V2` seat (the NETWORK anchor, +0.5 +- 0.8 L471 and +0.2 L474), a live second bundle makes it a
no-op (L466), and the live-clone/frozen-simulation design needs a third model set (L466). P1's readout is now the chain (STOP
offers 1.61 a game, 19 330 of 19 330 taken, N 12/17/34) with its drop rule in decisions per seat per game; L2's units are
23.4 per seat with the `decisionsMade() > 0` guard and the depth-1 control. `junkGateExtra` is wired (`gatesMenu` 2894,
`gated` 2009, the `rank=false` guard 672) and `parseMargins` (975) is the parser `junkMargins` needs.

**The implementation question, answered from the code.** (1) **Same units, yes**: both sides are `round(V*1000)` in the
critic's margin/20 units and `junkMargin` is added to `bestOfStop` in that scale (2015), so `junkMargins=SELL_CARDS_LAST_ROUND:N`
is the same unit as the mulligan's 117. But the two sides are DIFFERENT estimators: a candidate goes through `valueAt` ->
`symmetricScore` (trio mean of `(V_me - 0.85*V_opp)/2`, 923), while `bestOfStop` is `logit(stopObs)` (trio aggregate of V, no
opponent term, 907). The mulligan's 117 is calibrated to exactly that mismatch - do not "fix" one side inside this item, or
117 stops meaning what the deployed player was measured with (L580/L591). (2) **Baseline: `bestOfStop`**, and for a sale that
IS the "keep" value: the stop's afterstate is the current state (`stopObs = decision.observation()`), and stopping keeps the
hand. No separate keep-model is needed, and the comparison `V(sell c) - V(keep)` is what the gate is for. (3) **Two hazards.**
The mulligan shift (1835) now keys on `gatesMenu`, so a sale with a non-empty `mulliganQueued` would get a
draw-replacements baseline - it cannot fire today (the queue is cleared in every `choose` finally, 1470), so pin the block to
`MULLIGAN` with a test. And `applyOn` credits a flat +3 MC (2186) while the engine pays `getCardPrice` (3 + sell-price
effects), and the critic cannot see the candidate's payout feature - so `bestCardScore` understates a sale by ~1-2 MC ~
15-30 milli when an effect is live. Report that bias, or credit `getCardPrice` as a declared behaviour change.

**Two conditions.**

1. **The threshold is an OUTPUT of the first run, and the cell has a stated bar.** Take the two thresholds from the sale's
   own gap distribution (run (b) with `junkMargins=SELL_CARDS_LAST_ROUND:0` or a sweep, read the per-type `[JUNK]` min/mean/max),
   never 117/234 by analogy. P1's cell is `ml/bundle_vs_network.py --set` on the anchor (the sale gate is one-seated through
   `junkGateExtra`; the mirror is saturated, L574), 4 000 games against **65.8 [64.3, 67.2]**: it holds at >= 64.3 and only
   claims a gain above 67.2.
2. **Close on the right number, with the ceiling written first.** The drop rule is in sale decisions changed per seat per game
   (>= 0.2); the item's ceiling is ~0.8 stop decisions per seat per game (the chain can release more), so the cell and the row
   must report **cards sold and MC raised per game** and file a null as a statement about a small lever, never as "the junk gate
   does not work".

**SIGNED** - P1 as written with the two conditions, P2 cut as L604, L2 and L3 as written, and the order (P1's instrument a/b/c ->
pre-screen -> cell -> L2) starting with the per-type counters and the isolated run.

## Review 24 - 09/12 (external critic: plan v6.4)

**Verified in the code and in the packs, and the premise fails.** (1) `ObservationBuilder.names()` ends with
`plan:my_code_bit_0..3` (387-389) and `build()` writes `PlanCodes.code(player)` into them (638-641);
`GameService.createNewSimulation` assigns a code only under `-Dares.agent.planRand` (42-46) or a fixed `planCode`/`planCode2`
(48-66), and the nudges need `planNudges` (`PlanCodes` 65-66, 108-110). `2026-12-09_j117/RUN.json` sets neither, so play is
code 0. (2) `gen_corpus.build_command` adds `planRandom` only with `--plan-nudges` or `--prefer-cards` (48-53); `plan_gen`
appends `--plan-nudges` ONLY on the pure-rotation branch, so a `--phase-profile` world takes the other branch (78-87) and
carries no code. (3) I read the last four observation columns of the packs directly: `it3`, `plancond2`, `planmix`,
`onpolicy3`, `fresh20k`, `planflat`, `nocode/rot0` - BUILD_CARD, 16-24k sampled rows each - have **one unique value, 0**, in
every one of the four columns. L611 (and L330) reproduced independently. (4) The deployed trio's `train_metrics.json`:
value_1 = `planmix` (merged from `plancond + it3`), value_2 = `it2`, value_3 = `nocode/rot0..9`, every member
`dropped_columns: 268` (the `cards:in_my_hand_` mask, not the plan bits). Only the raw rotation carried codes (L420), and
the deployed member is its **zeroed** copy (`ml/zero_plan_columns.py`). The `it2` and `plancond` packs are gone from disk;
`planmix` is the merged survivor, so even the deployed trio cannot be retrained as it was.

**A. The mechanism is false as written.** There is no "code-0 slice" and no variance in "the other fifteen": the four
columns are constant zero in the pack the plan names (`it3`) and in every pack the deployed trio was trained on. "The
corpora were generated WITH random codes" is true of the raw rotation of L408/L411 and of the 2 000-game style arms, and
false of `it3`, `it2`, `plancond2` and the zeroed arm. A constant input is absorbed by the bias; it cannot bias a critic.
The "PROVISIONAL" tag the plan sets out to clear is already cleared: KNOWLEDGE item 7 carries the correction (L611), and
the style closure was re-tested with the mask fixed and the code removed (L427/L429: 54.8 % against a 54.2 % control =
diversity, not style).

**B. The command is right; the intervention is a no-op.** `--drop-prefix plan:my_code_bit_` exists (`train_value` 881-884,
788-797) and requires `--names` (996). It is a **mask**, not a column delete: `mask_features` (75-96) zeroes the first-layer
weights, mean and std so the export is provably invariant (the plan's `--drop` and a Java zero would otherwise be different
things; here they are the same). But the columns are already zero: the weights get no gradient and contribute `w*0 = 0` on
every row and at play, so same pack + same seed gives the same function. `trio_keep` vs `trio_drop` is an exact tie, the
same-rows screen is a tie by construction, and the 5 000-game swap reads 50.0 - hours to rediscover a five-minute pack
statistic (METHOD 4: a flag that can do nothing must fail, not run). The plan also misses the gate: four extra dropped columns are a **declared extra mask**, and
the trio gate refuses a mask above the champion's unless `allow_extra_mask` is set (196, L510); it refuses three seeds of one
corpus anyway (`comparable.py` 167-182, `brick_gate` `require_distinct_corpora=True`, L438/L444).

**C. Same-rows quality is the wrong screen, and the plan cites the rule that forbids it.** L524: a trio read **better**
offline (0.6393 vs 0.6336) and lost **4 points** in play (46.0 %). L195/L416: the same mask is worth +1.6 in one recipe and
+29 in another. A quality screen cannot separate "no effect" from "a re-fit", and between identical models it reports a tie.
The cheap decisive readout for a representation ablation is **decision divergence on the states the search reads**
(afterstates, not corpus rows - L524), with a **positive control**: keep vs drop `cards:in_my_hand_`, which is known to move
play, so the screen is shown to see a real mask. 200-400 recorded states is ~1 h; if 0 decisions differ (the expected result
here), close in minutes. A judge is not a gain test where the oracle headroom is already zero (L49/L50).

**D. The attribution design cannot attribute, and `trio_keep` is not the control.** (i) Two trios from ONE pack are not the
deployed recipe: the gate requires **three distinct corpora** (L438/L444), and three seeds of `it3` is the retired 27/11
shape (L360). (ii) `trio_keep` is a retrain on `it3` only, while the champion is `planmix + it2 + nocode`, so a difference
to the champion would mix data selection with the mask. The mask-only arm would be the champion's three corpora, each member
trained twice with the four columns kept/dropped at the same seeds - six ~2-minute runs, and here all six are the same
function. (iii) Held fixed if it were real: corpora, seeds, epochs 4, batch 4096, target margin, scale max99, clip 40,
rows-per-game 0, val fraction 0.1, member slots, and the hand-mask prefix. (iv) 5 000 games resolves ~1.4 points; one
same-corpus seed move is 50.22 [48.84, 51.60] (L557) and six corpora spanned -2.2..+3.1 (L552), while the mirror is
saturated (L542) - so one 5 000-game mirror cannot attribute a channel whose expected size is zero. It is a guard after a
divergence screen, never the attribution.

**E. Missing, and what I would cut.** Missing: (1) the five-minute precondition - does the mask change **any** prediction?;
(2) a positive control for the screen; (3) the deployed recipe for any trio; (4) what a positive buys: `mask_features` keeps
the layout hash, so no other brick retrains, and a channel that is constant at play can only change a re-fit, never add an
input. Cut: items 1-4. Keep the two executable guards, which are the lasting lesson: `ml/action_coverage.py` refuses a pack
with nonzero plan columns (exit 2, L330) and `PlanCodeContainmentTest` pins the bits as the last four and zero at play
(4/4). The night belongs to a line from KNOWLEDGE §4 with its own pre-screen, chosen by the owner; this review does not sign
a substitute on its own authority.

**Top 3.** 1) Withdraw the item: replace the v6.4 text from "**The item: drop the plan-code channel...**" through
"**Stop rules...**" with one paragraph citing L611/L330 and the two guards - no trios, no pre-screen, no cell. 2) If any
observation ablation is funded, pre-screen it by **decision divergence + a positive control** on the states the search
reads, never by same-rows quality (L524); declare the divergence floor and L370's acceptance before training. 3) Any future
attribution: the champion's three corpora, the same seeds/recipe, the seed spread quoted, and the mirror as a guard only
(L552/L557/L542); name `trio_keep` a retrain, not the control.

**REFUSED** - the item is a no-op by construction. The four columns are constant zero in `it3` and in every pack the
deployed trio was trained on (L611, reproduced here by direct reads), so the two trios are the same player, the same-rows
screen cannot see a difference that is identically zero (L524), the 5 000-game swap is 50 by construction, and the champion
cell would additionally replace the champion's three corpora with three seeds of one. The plan is also written against a
KNOWLEDGE line already corrected on 09/12 (L611); that is a documentation defect in NOW, not an experiment.

## Review 25 - 09/12 (external critic: direction after the closures)

**One fact in the brief is wrong and it changes C.** L296 says `value_1..3` **and the phase critic** are blind to the hand;
only the mulligan critic sees it. So "keep the hand masked on the phase critic" is already the deployed state.

**A - closed.** L570: the policy loop moved +1.45 then +0.86, below its own +1.0 bar; L414: one CE iteration is 50.7; L573:
both architectures stop at epoch 1, so 4 -> 6 epochs is a no-op; L572: the corpus distance L1 is 0.041, the same
distribution. More compute on the same teacher is the closed axis; the teacher is the ceiling (L570), not the corpus.

**B - not closed, but as written it re-parameterises information the critic already has.** `ctx:opponent_activated_blue_cards`
and the 83 blue identity bits are in the observation (L505); the trio weights activation depth **-0.06** against **-1.36** on
the count, while the same count with a deeper engine is worth 7-9 pp (L505). The count's unique R2 over the bits is
**0.0007** (L511), so this is a fit problem, not a missing column. Mechanism: an explicit engine-strength column the count
cannot substitute for. Falsifier: derive the column from the pack, regress/ablate with and without the count, and require
the L511 result (-0.40 without the count) to reproduce **with** it; if the column adds nothing, close. If it passes, the
full test is Java + a new corpus + every brick retrained, and the cell must be an anchor against NETWORK - a new layout fed
to the champion's old models is the silent-shift class (L495). Second priority, not the night.

**C - not closed, and it is the record's own last open line (L583), but the brief's version is aimed at the wrong menus.**
The hand is the candidate on the card-selection menus - **BLUE_INPUT** and **BUILD_INPUT** (L296); the mulligan recipe sees
it and proves it is trainable. BUILD_CARD's built card is on the table, BUILD_PAYMENT/STANDARD_ACTION are not card choices,
and DRAFT is closed by L585. The general hand-visible value lost **~29 points** in the product config (L239), so the fix
must be per-type and must pass the owner's decay property: dV of an unbuilt hand card -> 0 by the last round (L211), or the
model hoards. The mechanism is measured: the critic's card value correlates **+0.093** with printed points and a 0-point
card is valued above a scoring one (L208); the card-choice gap is **0.24 vs 0.42** printed points per built card (L232).
The per-type slot exists (`valueModel.types=TYPE:DIR`, `OnePlySearch` 675-683) but has **no per-seat twin**, so a bundle
cell would treat both seats (L588/L590); add `valueModel.types2` + a liveness test that the model reaches the type and ONE
seat before the cell. And `applyOn` has no
BLUE_INPUT/BUILD_INPUT branch (2219-2295), so the L585 judge audit prints `na` there - fix that instrument (or declare the
judge unavailable) before reading a null.

**D - not closed, low prior.** The only 4th-member cell added the **worst** member on both packs (L452) and read 49.2; the
fair test is a quality-matched swap, not a count (L451), and the ensemble gains saturate (L430/L431). Mechanism: ensemble
variance + bias diversity. Falsifier: train a 4th member at the trio's mean quality from a 4th distinct corpus (the gate
allows 4, L454); if it is below the trio mean or correlates > 0.98 with the trio, do not cell. A 4th member from an existing
pack is another seed of the same distribution; the value data axis is closed (L203/L437/L560/L572).

**E - the ruler, not a lever.** The league is DESIGN 2's ruler; the mirror is saturated (+2.5 through zero, L574) and the
league corpus is closed as training (L203/L437/L560/L572). A fresh league of past selves will read ~53 and will not say
where the 25-vs-42 build gap is. Keep it as the guard on a candidate; the headroom is in the fixed opponents (NETWORK 65.8,
the clamped caller 65.06, L545/L546), which are already measured.

**Funded: C, corrected.** Hand-visible per-type critics for the card-selection menus (BLUE_INPUT first; BUILD_INPUT, DISCARD
and SELL only if the audit shows headroom), the mulligan recipe, the general trio and the phase critic unchanged (masked).
Why: it adds information the critic genuinely cannot see (L211/L296), it is the record's own open line (L583), it needs no
new corpus, and it improves the teacher the policy loop distils - the only paid levers are critic bricks and the policy
loop, and the loop is saturating on the current critic. The unlisted direction the record also names is the **build-heavy
teacher** (L579/L580, aimed at 25 vs 42 builds); it is second because its only live arm lost ~3 points (L95) and "a corpus
inherits the strength of its generator" (L48). Fix the teacher's card judgement first.

**Falsifier (<= 1 h, then one cell).** (1) Check `applyOn` for the type; if absent, add the branch and a test that the audit
prints a number, not `na` (L585's lesson). (2) Held-out judge audit, 200-400 BLUE_INPUT decisions, 8 worlds, 4/4 split
(`judgeAudit`, `judgeTypes`, `ml/judge_headroom_holdout.py`); a held-out gain of ~0 closes it before training. (3) Train one
hand-visible per-type critic on `it3`'s BLUE_INPUT rows and check the mechanism: dV of a hand card nonzero, correlation with
printed points above the blind trio's +0.093, and the by-round decay to ~0. If it hoards or cannot separate a scoring from
an income card, close. (4) Only then: `valueModel.types` (and `types2`), one A/B cell with L370's acceptance (two fresh
seeds, anchor 65.8, mirror > 50).

**First command.**
```
py -3 ml/train_value.py --packed C:/ares/pack/it3 --out C:/ares/tmp/handvis_blue \
  --types BLUE_INPUT --target margin --names C:/ares/tmp/obs_names.json
```
Then `py -3 ml/card_value_check.py --pack C:/ares/pack/it3 --model C:/ares/tmp/handvis_blue --source hand` (adapt its row
types to BLUE_INPUT). The judge audit is the second gate: `applyOn` is exactly where L585 found the silent `na`.

**Top 3.** 1) Fund C corrected: hand-visible per-type card critics, BLUE_INPUT first; judge audit + card-value/decay as the
pre-screen; `types2` before the cell. 2) Refuse A (saturation), D (dilution; quality-matched swap first), E (ruler), and
B/C as written (redundant feature; wrong menus/premise). 3) Hold the build-heavy teacher as the second investment, gated on
its own anchor and on C making its labels better.

**FUND C (corrected); REFUSE A, D, E, and B/C as written.**

## Review 26 - 09/12 (external critic: SIGNED plan v6.5)
**Verified.** `applyOn` (2219-2295) has no BLUE_INPUT/BUILD_INPUT branch, and adding one is unsafe: those menus are slot
sequences inside a pending action, so the candidate needs the card and the partial input map, which `applyOn` does not
carry. The correct path exists - `rankBlueSlot` (1749) / `scoreBuildWith` (1717) apply the choice to the partial input,
fill the rest, perform the action and read V - and the audit must reuse it, not add a branch that returns false or removes a
card without the action. `valueModel.types2` does not exist; `typeModels` is read at 1493/1589 without a seat, while
`netsFor` (868) / `SeatCritics` (878) pick one for the other critics; add `typeModels2` + `typeNetsFor(player,type)` and the
liveness test. `card_value_check.py` hardcodes PICK_PHASE/COLLECT_INCOME (75-85) and only knows printed points, so Step 3 is
not runnable on BLUE_INPUT and cannot measure "what the card does". BLUE_INPUT is a sequence of slots (heat, phase, tag,
target, discard, stop); the audit must log the slot kind, filter to the card slots, and split 4/4 worlds on the same slot.

**The bar.** The DRAFT audit at 174 decisions read +0.04 (median 0.0, positive 27 %); resolution at 200-400 states is
~2.5-3 margin points (plan v5.1 S2) against a 0.2-0.4-point target. "No headroom -> close" at 200-400 slots would close a
real 0.3-point effect: state the MDE, and do not close on a null below 2.5 (or enlarge to ~2,500 slots; or make the cell
the readout and the audit a sanity check).

**The decay.** Pack-only: flip each `cards:in_my_hand_X` bit on the BLUE_INPUT rows, read dV from the hand-visible model,
group by `round/40`; pre-declare the late-round mean (last 25 %) <= 10 % of the early mean with an interval that includes 0.
Extend `card_value_check` with `--types BLUE_INPUT` and `--by-round`; printed points is a floor (beat +0.093), and "what the
card does" needs a non-circular target or is struck.

**Order.** Offline first (train + decay/card check, minutes), audit second (hours, underpowered), then `types2`, then the
cell. Step 4's `valueModel.types=...` is global; the cell must use `valueModel.types2=BLUE_INPUT:<dir>` on the **strong
seat** with `types` empty, and the other seat must be unchanged - otherwise it is the sixth L588/L590 mirror.

**Two conditions.** 1) The audit is slot-level, carries the slot kind, and states its MDE: no `applyOn` branch; reuse
`rankBlueSlot`/`scoreBuildWith`, audit only card slots, split 4/4, and do not close on a null below 2.5 points. 2) Step 3
is executable and the cell is per-seat: extend `card_value_check` to BLUE_INPUT and `--by-round` with the decay bar and the
printed-points floor; use `types2` on the strong seat; move Step 2 after Step 3 passes.

**First command.**
```
py -3 ml/train_value.py --packed C:/ares/pack/it3 --out C:/ares/tmp/handvis_blue \
  --types BLUE_INPUT --target margin --names C:/ares/tmp/obs_names.json
```
Then the extended `card_value_check` (BLUE_INPUT, `--by-round`). The audit liveness run is second: today it prints `na`,
which is the instrument gap, not a null.
**SIGNED with the two conditions** - Step 1's `applyOn` branch and Step 4's global `types` are the two edits, and the
audit's stop rule carries its MDE.

## Review 27 - 09/12 (external critic: the frame for a deep direction)

**The frame must answer six questions, in this order; each answer changes the next.**
1. **Who is the opponent?** "Global" is undefined: 65.8 vs NETWORK, ~53 vs past selves, 65 vs a clamped caller, and the
   owner's actual losses are to a human who builds a phase-3 engine and lets us call it. Name the target distribution and
   which matchups may regress; the wife is the opponent with the measured asymmetry (L501), not in the league.
2. **Is 25 vs 42 builds supply, money, or choice?** Decompose per round and player: cards seen (draft, phase-3 reveal, card
   income), kept, sold to the 10-hand limit, affordable, built; MC in/out; points per built card (0.24 vs 0.42, L232). The
   hand limit is a hard constraint. If supply, the lever is draft/denial/phase mix; if money, the economy; if choice, the
   policy/value. The sale gate measured the choice, not the flow.
3. **Is the phase pick a simultaneous game or a state value?** One of five, simultaneous, no repeat, public dummy pool,
   picker's upgrade, every player in every picked phase. The phase critic scores a round; does it model the opponent's pick
   and the dummy? The wife exploit is a phase-pick interaction, not a corpus.
4. **Is the opponent's hand uniform?** The determinizer shuffles unseen cards uniformly; the wife telegraphs phase-3 cards by
   building blue. A belief-weighted determinization is neither a new column nor a deeper search - it changes the uncertainty
   model. If it moves no phase/blue decision, close; if it moves the call against an engine, it is the exploit's mechanism.
5. **What are the game's exchange rates, and is the phase mix optimal under them?** MC/heat/plants/steel/titanium/card/TR/VP;
   the marginal value of each pick by state; the score channels (printed 6.0 vs 17.5, resources 4.1 vs 16.8, TR 28.9 vs 35,
   L230/L232). The record's prices are plan-conditional; the reasoning must separate the game's rates from the model's.
6. **Is the card-quality gap acquisition or valuation?** The hand-visible critic is closed, yet 0.24 vs 0.42 points/card
   remains. Where do the high-value cards go: not seen, not kept, not affordable, or not chosen? 192 green / 101 blue / 55
   red; the phase-3 reveal keeps only blue/red and removes ~1.6 cards from the shared deck (GAME_RULES 93-94). If
   acquisition, the lever is draft/denial; if valuation, the critic axis is not as closed as it looks.

**The traps, as failure modes (not incidents).**
1. **Liveness** - the treatment never reaches the seat/menu/state, so a null is a no-op (both-seat flag, dead tree, seat
   gate with no treatment). Prove the exact seat, menu and state before measuring.
2. **Variance** - the premise has no variance in the data (a constant plan code). Measure the variable before designing
   around it.
3. **Channel** - the metric is one channel of the objective, or a feature collinear with an existing one (accounting label;
   printed points; the engine column hidden behind the count, L505/L511). Demand a decomposition and unique weight.
4. **Symmetry** - both sides get the treatment, so the comparison is a mirror by construction (two nulls). One seat, one
   menu, a swap.
5. **Resolution** - a null below the MDE is not closure (DRAFT +0.04 at 174 decisions against a 2.5-3 point resolution).
6. **Distribution** - the evaluation sample is not the state the search reads (same-rows quality vs afterstates; bits trio
   better offline, -4 in play, L524). Measure at the decision.
7. **Source** - the corpus/teacher inherits its generator's strength (build-heavy teacher -3, L95/L48), or the candidate's
   data selection moves with the lever. Match quality and generator.
8. **Selection** - the effect is chosen and reported on the same sample (+11.2 draft became +0.04 held-out, L585). Split
   before believing a max.

**What a credible direction must contain.** A mechanism from a game rule to a decision, with the exact state where it
bites, the predicted sign/size, and the quantity it changes; a falsifier at the decision level with a pre-declared MDE and
the sample that can resolve it; a <=1h pre-screen that shows liveness and a **positive control** (a known-live treatment
moves the same readout); a cost per bit of resolution (2,500-4,000 games per 1-1.5 points); and the ledger row that would
close it. When measurement is the hard part, the instrument is the experiment: one seat, one menu, the search's
afterstates, same-deck/seed pairing, a split sample, a swap for the seat, and the generator/opponent anchor. "Does it help?"
is not askable until "can the instrument see it?" has a positive answer.

**Game-mechanics questions the reasoning must answer from the rules.**
- **Phase economy**: the marginal value of each pick by round and state - extra build/-6, extra blue activation/draw-3-blue-
  red, extra income/double production, extra draft/keep - with simultaneity, the no-repeat rule and the public dummy pool;
  phase 4 is shared and declining it can be correct (GAME_RULES 65-79).
- **Currencies**: 3 MC per sold card; steel 2 MC on buildings, titanium 3 MC on space (no stock); 8 heat/8 plants to
  temperature/forest; 1 TR = 1 VP; ocean/forest placement bonuses; the MC-equivalent of a card, heat, plant, TR and VP by
  round.
- **Scoring**: TR + forests + card VP + milestones + awards + resources on cards; the player's 6.0/4.1/28.9 against
  NETWORK's 17.5/16.8/35; which channel is the deficit and which is addressable by a decision.
- **Hand limit**: >10 at the end of a round must be sold down; a hand of 10 is an asset (L608); the player holds 5.13 greens
  at the last round and builds 10.6 vs 16.2 (L58). Card throughput is a constraint; the draft/phase-3/income mix sets it.
- **"Strong play"**: NETWORK's 42 builds at 0.42 points/card vs ours 25 at 0.24; the product is the gap. Is the 25-build blue
  engine a valid counter to NETWORK or a leak to an engine-builder? 26% phase-3 vs 2% (L581) is a plan, not a degeneracy;
  the wife is the test.
- **The dummy/opponent**: the dummy pool is public and drawn without replacement; the opponent's table and picks are
  visible, its hand is not. The belief about its hand is a game input; the phase pick is a game, not a state average.

**The frame's first chapter is a census, not a lever.** Before any candidate: cards seen/kept/sold/built per round by class
and points, for both players, on 200 uncapped games of the current champion vs NETWORK and vs a phase-3 engine. That table
decides Q2, Q5 and Q6; without it, every build-count, phase-mix or card-quality proposal guesses which constraint binds.

## Review 28 - 09/12 (external critic: the direction document)

**Verdict: the questions are signed; the document is refused as written. Chapter 1 is signed only with the edits below; Chapters
2 and 3 are refused.** The frame is right; the evidence and two of the three instruments are not.

**1. The census is not yet evidence.** `builds_vs_margin.py` counts chosen non-STOP BUILD_CARD rows per seat-game and
correlates them with the realised margin; `builds_by_phase_vs_margin.py` does the same for early/late. Both are
selection-on-the-outcome: a winning position has the money and the cards to build, so +0.503/+0.446 is a marker, not a cause.
The timing split does not fix it - early builds are chosen in good positions, late builds in comebacks; the `23-r` law is a
rule, +0.377 is an association. **The proposed control, the score at round 8, is a post-treatment control** (the builds
caused that score), so it would attenuate the very effect. Use pre-treatment controls (corporation, starting hand, the
round-1 state) and the opportunity set (cards drawn in the first third, build slots), or instrument build timing with
**draw timing** (the deck shuffle is exogenous; a card drawn early is more likely built early). The bar: the early-build
coefficient survives those controls or the instrument with a 95 % interval clear of zero; otherwise the text says
"consistent with the `23-r` law", not "the law showing up". A within-game same-round comparison cannot compare the same card
early and late; the cheap version is the cross-game same-card design with card fixed effects.

**The 34.8/34.9 correction is half a correction.** The new instrument counts BUILD_CARD chosen non-STOP; the old 25/42 is a
scorecard count. The document says "we already out-build NETWORK (34.8 against 34.9)" - 34.8 is **below** 34.9, and the two
definitions are not reconciled. Print the same 120 games under both definitions (project builds, standard actions,
duplicates, per seat) before using the count to close the build axis. If the old 25/42 is right, the count is a gap; if the
new 34.8/34.9 is right, it is parity. "Build COUNT is not the binding constraint" depends on which is true.

**The 0.24/0.42 is printed points per built card, not final card VP.** The scorecard's resources-on-cards channel (4.1 vs
16.8) is the larger gap and is **not** in `CardYieldWriter` (points, price, six income deltas) or in `game_census.py`. A card
that stores 10 animals is a high-value card with low printed points; the census as specified would call it low. The
card-quality fork cannot be decided on printed points alone.

**2. Acquisition vs valuation is the right fork, but the specified census does not decide it.** It needs the **offered set**
(draft offers, the phase-3 reveal, card income, the starting hand/mulligan), not only decision rows: `game_census.py` counts
decisions per type; the reveal and income draws are not decisions and are not recorded. It needs **final card VP including
resources on card**, **affordability**, **sold to the limit**, and the **reason for stop** (no money, no build slot, a better
card). The fork is **three-way**: not seen (draft/denial), seen but unaffordable (economy), seen and affordable but not chosen
(valuation/search). The two-way fork collapses the money constraint into "acquisition". Each outcome buys a different
chapter: acquisition -> draft/phase-3/income/denial; unaffordable -> economy/TR/income; valuation -> the card head. The table
must also carry the card's structural yield (points + income x (23-r) + resources) and the opportunity cost (build slot, hand
slot, MC).

**3. The off-policy card head is not identified as written.** The behaviour policy is the **search**, not the policy: the
chosen BUILD_CARD is the search's argmax V(afterstate) (with determinisation), and the search is deterministic. The corpus
records one chosen action per decision, the candidates and the observation, but **not the search's V scores or the afterstate
observations**; the policy can score the observation, but that is not the behaviour propensity. Positivity fails: the chosen
action has propensity ~1, the others 0. "Propensities are computable without a single extra simulation" is false. The data
shape is thousands of games per card but one chosen action per decision, and the label is the game's margin, not the card's
effect. The MDE: a 0.2-0.4 card effect against an outcome sd of 25 needs ~100k builds per card for 80 % power; the per-card
head is not identifiable from the outcome. Fixes: an **exploration corpus** with a known propensity (`--explore=BUILD_CARD:rate`)
or a model of the search's choice; a **structural card yield** as the low-variance label (the accounting the document refuses,
used as a feature, not a critic); or a **cell** for the aggregate of many choices. The document's falsifier - the head's top
choice agrees with the held-out judge no more than the deployed ranking - is underpowered: the judge resolves 2.5-3 points
(L585), the card effect is 0.2-0.4. The cheapest falsifier is a positive-control ranking test on fixed states (does the head
change any choice?) plus a 5k cell for the aggregate; the per-card outcome head is refused.

**4. The phase game is a re-parameterisation as written.** The observation already has `opponentPreviousPhase`,
`dummyPoolMembership` and `dummyPoolSize` (the manifest's `roundContext`/`extras`); the phase critic sees them, and
`phasePlayout` already plays the round with the opponent's policy. A distribution over the opponent's **current** pick from
the round and the table is a function of existing features; the phase critic can learn it. To be more than a
re-parameterisation, change the **decision rule**: a mixed/equilibrium phase policy, or a belief conditioned on the opponent's
style, tested against a **best-response opponent** trained to exploit our phase distribution - not the existing clamped
caller. The wife is not measurable without her data (the owner's no-external-corpora rule); the proxy is a best-response
caller, and the document must say so. Falsifier: the best-response opponent's exploit falls and our anchor against it rises,
or the phase-pick entropy rises without losing the anchor; a cell against the existing caller is not the test.

**5. Missing, and what to cut.** Missing: the **card catalogue table** (the owner asked for cards; the document is economics)
- card class (production engine, point card, resource bank, converter, blue action, event), price, points, income, resources,
23-r value, deck share, hand pressure; the **phase marginal-value table** (the five upgrades by state, the TR compounding
`1 + (23-r)`); **confidence intervals clustered by game/seat** (the correlations are point estimates); the **ruler** for each
chapter; and the **cost** - Chapter 1 is not "hours" (the card-flow recorder is new), Chapter 2 needs an exploration corpus or
a search model, Chapter 3 needs a best-response opponent. Cut: the "three failed ways" restatement from the direction (keep
it as a one-paragraph premise, it is not the direction), and the off-policy head until the propensity/label problem is solved.

**What I sign.** Chapter 1 only, as a census, with the edits above: reconcile the build definition, add the offered set, final
VP, affordability and reason-for-stop, demote the correlations to associations, and use pre-treatment/opportunity controls or
draw timing. **Chapters 2 and 3 are refused as written**: the off-policy propensity is absent and the per-card MDE is
unaffordable; the phase game is a re-parameterisation until it changes the decision rule and is tested against a
best-response opponent. The direction's questions are right; the document's evidence is not yet.

**REFUSED as written; Chapter 1 signed with the edits.**

## Review 29 - 09/12 (external critic: the method, not the lever)

**Verdict: A is the only structurally new idea; B is a coordinate change that needs its sequential control; C is half a ruler.
I would sign one method-control experiment - A, one brick, with a static-mixture control and a held-out best response - and
refuse A as a corpus, B as more compute, C as a single past self.** The owner's point 1 is accepted: nothing here ties to
printed points; the object is the decision's marginal exchange rate on the league distribution.

**1. A is distinct only if the opponent mixture is a function of the learner.** The closed league corpus is a **static**
opponent set; a curriculum must (i) update the mixture by a rule (prioritised sampling by regret, fictitious play, PSRO) from
the learner's current losses, (ii) train on the induced state distribution, (iii) accept on a **held-out** opponent and the
**best-response gain**, not the mixture average, (iv) keep the current learner in the mixture so the target moves, and (v)
spend the **same total games** as a static mixture of the same opponents. Without (v) it is the league corpus with a new name;
the record's league cells were static and null (L203/L437/L560/L572; the diverse corpus 50.6, L484). The failure mode is a
non-transitive cycle: the mixture chases a style, the learner overfits it, a held-out opponent punishes it. Pre-screen: on an
existing pack, stratify the learner's losses by opponent; if there is no opponent-specific weakness, there is nothing to adapt
to and the item closes in minutes. Falsifier: curriculum vs static mixture, same games, held-out league; delta > 1.0 with the
interval clear, else close.

**2. B is real only with the sequential control.** The bricks are from different eras (value_1 planmix, value_2 it2, value_3
nocode, phase phaseworld4, policy policyit6); a joint refit is a **coherent** player, not a brick swap. The mechanism is
coupling/staleness: each one-brick loop fits a brick to the **previous** player's distribution, and the joint fit puts all
three on the **same** one. But "joint" can be more compute; the control is **one-brick sequential refits with the same total
games and training**, evaluated on the **same held-out league**. The cheap pre-screen is **brick disagreement** on fixed
states (phase critic's phase vs the policy/search's phase; value's top card vs the policy's top card): if the bricks already
agree, the joint refit has nothing to fix. The risk is collusion - value and policy fit each other's errors - so the held-out
opponent and the anchor are the guards. Falsifier: joint vs sequential, same data/compute, held-out league delta > 1.0 with
the interval clear; else B is more compute and closes. The "amplitude never tried" is not a mechanism; coherence is.

**3. C is half a ruler.** NETWORK is weak (65.8); the mirror is saturated (+2.5 through zero, L574); a single "strongest past
self" is a fixed strategy and its head-to-head is also near saturation. The right ruler is the **meta-game**: a held-out
league (past selves not used in training) plus a **best-response** opponent; the metrics are **exploitability** (the best
response's gain) and **coverage** (min/quantile win rate over the held-out set), with NETWORK as a coarse guard. "Strongest
past self" is a **training opponent**, not a ruler; a round-robin can reveal non-transitivity that one self hides. The row is
the **minimum** over the held-out set, not the average mirror.

**4. The method escape.** Local search at a fixed point returns nulls by construction; the paid loops were data loops, and they
saturated because the data was the clone's. The escapes are (i) a **moving target** (A: the opponent distribution is part of
the objective, so the gradient is not zero at the frontier) and (ii) a **coordinate change** (B: the joint space). They are
different and must be separated. The smallest experiment that shows the **method**, not the lever, is a **2x2 with a
phase-only league**: {clone, adaptive league} x {one-brick, joint}, a small league (caller, non-caller, one past self), a
held-out best-response opponent, and **exploitability** as the metric; the lever (the phase critic) is held fixed. If A alone
does not lower exploitability, the league is a corpus; if B alone does not beat sequential, the joint is more compute; if A+B
does, the method is the combination. The phase-only task is the cheapest honest test; the full player is the scale-up, not
the first experiment.

**5. What I sign.** One experiment: **A, one brick (the phase critic), with a static-mixture control and a held-out
best-response opponent.** Mechanism: the adaptive mixture shifts the state distribution toward the learner's
opponent-specific weaknesses; the learner's exploitability falls. Falsifier: curriculum's exploitability is not below the
static mixture's, or the held-out league delta is not > 1.0 with the interval clear. Pre-screen: opponent-stratified losses on
an existing pack (no weakness -> close); then a 2-iteration league (4 past selves, 2k games each), one brick, evaluated on the
held-out league plus the best response. Cost: ~a night (16k games + training + a 5k evaluation), not a week. The row: "curriculum vs static
mixture, held-out league + best response, 5k, delta [CI]; if the lower bound <= 0, close." Refuse A without the static
control/update rule (a corpus), B without the sequential/same-compute control (more compute), C as a single past self
(a saturated ruler), and any "all bricks at once" before the 2x2 method control.

**SIGNED: the 2x2 method experiment with A's arm as the first cell. REFUSED: A as a corpus, B without its control, C as a
single self, and the full joint refit before the method is shown.**


## Review 31 - 12/12 (external critic: the gate's refusal, C1, C2)

**Retraction, where it lived.** Review 30's P1 used the trio's AUC on `champ1282sp` as a novelty instrument. That is wrong:
AUC does not move with the distribution (the champion's `value_1` reads 0.9223 in distribution, L669, and 0.9267 on a foreign
pack, L666), so it cannot see a new world. The novelty instrument must be the state/decision mix.

**A. The gate.** Declaring 1282 cells gate-off by convention is refused - that is L674 written into the protocol. The port
rule is extended as a PROVENANCE CHAIN, and only because the artefacts are broken: `remap_model` drops `train_metrics.json`
and `train_value` omits `init_from`/`train_columns`/frozen-delta, so a 1282 port cannot prove its corpora and a 2 000-game
minimal fine-tune is indistinguishable from a from-scratch member. Required: the artefact carries those fields; the remap
copies the metrics and declares `ported_from`; effective volume = parent + games only for a declared minimal fine-tune with
zero frozen-delta; the port exemption is earned by a byte/hash check; the volume bar is PER SLOT (0.9x the slot it replaces;
the served trio's volumes are 39 999 / 20 000 / 19 999, so the flat 18 000 is wrong in both directions). Teeth that stay:
a member with no `data` and no verifiable port; a remap whose bytes differ beyond the padding; three members whose corpora
collapse to fewer than three paths; a full fine-tune claiming the parent's volume. Acceptance test: the SERVED bundle's
self-gate must exit 0 - it cannot today, which is the proof the guard is blind.

**B. C1 closes without a cell.** 8 000 games against a 19 999-game slot = 40 %; its in-distribution R2 0.5859 sits on the
volume curve; and its +0.0241 was measured on a pack its own generator wrote, so it is an upper bound, not a quality number.
It licenses the foreign-pack test, not the corpus.

**C. S2 signed (1.5 h, ~3 GiB).** Generate a 1 000-game 1282 pack of the SERVED player against NETWORK (cap 8, seed 1500),
register it in `COMMON_PACK_BY_WIDTH[1282]`, re-gate C1 with `--port-of`/`--champion` = the served bundle, and read the C1
member's same-slot dR2 on a pack its generator never saw. Rule: >= -0.010 licenses C2's 20 000 games; < -0.010 closes the
value-freshness line with a row and the next line is the observation's own debt (the 2-column used-count, L691).

## Review 32 - 13/12 (the ZERO seed: REFUSED as written, the axis signed)

Full dossier: `docs/reviews/critic_plan_zero.md` (33 kB, read the code, the live JVM's flags, the log and the corpus).

**Refused:** the seed that was generating was NOT the zero. It inherited `2026-11-27_five_it1`'s `search=oneply`, policy
and four critics (13 decision types by search), so the "random" seats were that player under four menu constraints - mean
final score 108.2 against the legacy random world's 74.7 (+45 %, while the plan's own guard was 15 %). It spoke 1256
columns while the served champion speaks 1282 (`-Dares.obs.layout` default `"2026-01"`). And the SP floor compared a
NORMALISED `mc` (`mc/393`) with a raw 51, so the paid standard projects were banned at every MC - the no-op class again.

**Also refused:** PS-1 (L1 >= 0.10 as the basin test: the mix is measured dead as an explanation, L552; L1 0.109 paid
nothing, L535; no L1 noise floor exists); the 12 000-game cycle (the gate's bar is 18 000, `comparable.py`); the
"trio (3 seeds)" (refused by `require_distinct_corpora`); "both seats >= 50" (a per-direction floor on a design that
exists to cancel the seat, L718); the un-numbered shape signature; a flow with no stop rule.

**Signed:** the zero-seed axis, the ladder as the mechanism, the seed as PROVENANCE, the pooled 52.5 / CI-low-50.5 bar,
the deploy gate; with S1 (the smoke), S2 (the seed at 2026-12a), S3 (cycles >= 18k cumulative, three distinct corpora,
`comparable.py` before every cell, `league_run --axis bundle`, one asymmetric cycle, the mulligan once, the derivative
stop rule) and S4 (the disk sequence).

**Outcome:** all three defects were fixed (the `--zero` launch path, the explicit layout, the raw-MC floor with a startup
failure) and S1 was measured on 200 games: no model, no search, obs 1282, seats' phase-3 picks 0.000 %, phase-3 menus
16.9-19.0 % of rounds, paid SPs 0.00 % below 50 MC and 85.5 % above 60, mean 60.2 / median 17 rounds / 81.9 % build stops
(the zero is broke), 126 rows/game. The floor's fallback returned the stop's ID instead of its index - a fourth defect,
found by the measurement. Plan v2 carries S1-S4; the seed was regenerated into a clean directory.
