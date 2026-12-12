# Today's autonomous agenda (30/11, owner's request: do not wait to be pushed)

Protocol on EVERY wake-up (a background timer resumes the session):
1. **Re-arm the next timer first** (Start-Sleep 1500 s in the background; a 3600 s backup as well).
2. Do the next unfinished item below, commit, append the ledger row.
3. If an item is blocked on a measurement, check it, else move to the next item that is not blocked.

## Queue (in order)

1. **Decision-gap arm at scale** (running: 600 games, half the seats carry the plan bit, `-Dares.agent.preferCards` = the
   56 rarely-built cards). Read with `ml/gap_arm.py --pack C:/ares/pack/gaparm300 --bit 1`.
   - Acceptance: treated conversion >= 0.30 (currently ~0.57 in a 6-game probe against 0.33 control); margin difference
     >= -2; record both. If the conversion rises but the margin falls below -2 -> the cards are bad, `gap_allowlist`.
2. **Temperature exploration** (own play, no external opponents - the owner rejected AGENT:NETWORK/SMART corpora):
   - generate 2 x 2 000 games, `-Dares.agent.temperature=0` (control) and `=1.0` (treatment), same flags otherwise;
   - compare card/phase coverage (`ml/card_offered.py`, `ml/action_coverage.py --allow-plan-codes` if needed);
   - train a value on the T=1.0 corpus (3 seeds) and play it against the same-corpus control trio: the league decides.
3. **Plan-code styles** (already in the code): `planRandom=true`, `planNudges=true`, `planNudgeRate=0.5` - one coherent
   style per game; measure whether the corpus gains styles the greedy generator never produces (coverage + phase mix),
   then the same league cell.
4. **The build-card forcing at 100 %** (the arm still leaks ~40 % of the decisions to the search): find the remaining path
   with the `[PREF-REAL]` / `[PREF]` counters, and make the forcing total (a targeted change, tested).
5. Only after 1-4: the bundle update (a fresh trio that beats the old trio by the mirror-corrected rule) and the nightly
   integration (`ml/league_accept.py` in the night's acceptance step).

## Hard rules while working

- Acceptance is the league's mirror-corrected lower bound > 50 %, never AUC/R2 (six disagreements so far).
- No external-opponent corpora (owner, 30/11).
- A mechanism counts as wired only when a counter or a per-card census says so (two silent no-ops already: L375, L376).
- Tests green: `PhaseForkCaptureTest`, `PlanCodeContainmentTest`, `TableResourceCoverageTest`, `RelabelQArmSelectionTest`,
  `PreferCardNudgeTest`. Owner's uncommitted files untouched.

## Correction to the instruments (L381)

- The "gap quadrant" is the BOTTOM QUARTILE by construction - it can never measure breadth. Use **distinct cards built**
  and **median builds per card** for coverage; the quadrant only says WHICH cards are in the tail.
- Measured: 266/300 cards are built at least once, no offered card is never built, so the loop's problem is DEPTH, not
  discovery. The rotation redistributes depth; the union-vs-control cell decides whether it costs strength.

## Results so far today, and what they change

- **Style arms are free**: forcing rarely-built cards costs nothing in margin (L378, -0.03) and a style-shifted corpus
  trains a value that plays as well as the control at equal volume (L379, 49.9 %).
- **Temperature is free too** and widens practice (L380, 52.2 % against the control).
- **Coverage is not a breadth problem**: 266/300 cards are built at least once and no offered card is never built; the
  problem is DEPTH, and my "gap quadrant" (a quartile) could not measure breadth (L381).
- **Two styles in one corpus beat the same volume of plain games** (L382/L383): 56.5 % [52.1, 60.8] raw, the pair's own
  mirror is ~-1 point, corrected ~57.3 % [52.9, 61.6] - the first ACCEPTED gain of the style line, on a 1 500-game
  confirmation now.
- **The seat bias must be measured per pair**: the +3.5 I had been subtracting everywhere was one mirror whose CI included
  50; this pair's mirrors give -0.8 / -1.3.

## Next after the confirmation

1. If 1 500 games confirm: scale the rotation (4-6 disjoint style arms x 1 000 games), the same league cell; the gain
   should grow with the number of styles if the mechanism is real.
2. Then the real prize: a value trio on the rotated corpus against the DEPLOYED trio (`value_1..3`) - the acceptance that
   would make it a new champion value, with the bundle kept on five_it1's policy/phase/mulligan.
3. Keep `ml/league_accept.py` as the acceptance instrument and always run the pair's own mirror.

## Queue after the 16:00 findings (L388-L392)

Closed today: the frozen-scale experiment (a CLEAR LOSS: 17.4 % against value_1 while its money resolution looked better,
L391); the "23 sigma" and "5 heat" anomalies (both my unit errors - heat is /100 and the corpus holds 53 heat, plants 63,
and the value resolves them linearly, L392); "events ~1 per game" (a capped-corpus artifact: 10.46 events per game on 200
uncapped games, L387).

Live question: the corpus's rich TAIL is thin (heat >= 30 is 0.0 % of states, p99 is 10). The value extrapolates linearly
there, so the tail is a guess rather than a blank - worth a corpus that puts more games in it.

Running (item 1): the **income-style corpus** - 2 000 games with `planRandom=true, planNudges=true, planNudgeRate=0.5`,
whose income bit makes half the games build income cards (the existing plan-code nudge, no new code). Then:
  - census: does the tail get richer (share of states with heat/plants >= 30, mc >= 200)?
  - a trio on it vs the plain 2 000-game control (`fresh2k` trio), 1 500 games, the pair's own mirror.
  Acceptance: the mirror-corrected league lower bound > 50 %; the census is a gate, not the acceptance.

Then (item 2): the style rotation at 3 000+ games, because its effect (~+2.5 points, L389) is below the resolution of a
1 500-game cell and the day's lesson is that a 500-game cell overstated it by half.

Then (item 3): the bundle - a value trio that beats the deployed one by the rule, with the policy kept on five_it1.

## The scale experiment (started 17:45)

The style line's honest status (L395): a ~+2-3 point signal, comparable to the pair's own seat bias, so 1 500-game cells
cannot decide it. The decision is therefore made at SCALE:

- **`ml/rot_gen.py`**: ten disjoint sets of the least-practised project cards (258 cards split into 10 groups of ~26 by depth),
  2 000 games each with `planRandom` and the arm's bit -> a **20 000-game style-rotated corpus**, the same volume as the
  deployed value's corpus. Running with 6 threads (~6 h).
- Then: pack the ten arms as one corpus, train a trio, and play the **deployed trio** (value_1..3) - 5 000 games, with the
  pair's own mirrors. That is the only cell whose answer can matter: a value trained on a rotated 20k corpus against the
  value trained on a plain 20k corpus.

If it wins by the rule, the champion value becomes the rotated trio (policy/phase/mulligan stay five_it1's) and the loop
"generate with styles -> train -> accept by the league" is closed. If it does not, the style mechanism is real but too small
to move the deployed player, and the honest conclusion is that the corpus style is not where the remaining strength is.

Also running: the composition cell (`kinds` = income + gap-card styles against `uni` = two gap-card styles, 3 000 games) -
whether DIFFERENT KINDS of style compose.

## Night 30/11-01/12 — the closure test and the policy axis

**Running:** the 20 000-game style rotation (ten disjoint arms x 2 000 games; eight arms packed by 00:05, the last two in
flight). When all ten exist:
1. train a trio on the ten packs (`--packed rot0,...,rot9`), the champion's recipe;
2. the closure cell: the rotated trio against the DEPLOYED trio (value_1..3), 3 000 games, with the pair's own mirrors;
3. pre-declared (L401): mirror-corrected lower bound <= 50 % => the style line is CLOSED as a lever, and no fifth arm.

**Done tonight, do not redo:** the phase fork (forced phase 4 is the BEST, +8.47; no pair reaches 2 sigma - the association
was selection, L405); the policy smoke (a 75-second policy on 12.6k games loses 98.5 % - the axis is live but the policy
needs the champion's volume before a comparison means anything, L407); the frozen-scale loss (pipeline exact, training-time
effect, L401); the draft correction (43.1 % of kept cards are built, L400); the recalibration tool (written, DEFERRED by the
owner: "we will fix the absolute scale some day", L406).

**Next after the closure:**
1. a REAL policy training run (>= 20 000 games, more epochs) and `ml/bundle_accept.py` - the only untested axis left;
2. the nightly acceptance step: call `bundle_accept`/`league_accept` at the end of the night so it ends in a verdict, not a
   metric;
3. the value's absolute scale when the owner wants it (the tool exists: `ml/recalibrate_value.py`).

### Update 05:30 — the policy axis was being measured with the wrong instrument

The style line is closed (L408: 48.0 % [46.2, 49.8] at 20 000 games, the CI excludes 50). Then two silent defects
(L410) invalidated both policy cells: `train_all.py --prev` warm-started NOTHING from an exported bundle (no
`model.pt`), and `train_all.py` is a BCE-on-outcome Q trainer while the deployed policy is `train_policy_ce`
(candidate-CE imitation). Fixed: the guard fails loudly (exit 2), `ml/tests/test_train_all_prev.py` (4 tests) fails CI
if the guard is removed.

**Running now (the corrected, pre-declared policy test):**
1. `rot20k_cand` = the ten rotation arms packed WITH candidates (one pass, 41 s);
2. `train_policy_ce --packed rot20k_cand --prev <champion>/policy --epochs 2 --rows-per-game 8` -> `ft20k_ce`
   (one more distillation iteration on the incumbent, the champion's own recipe);
3. `ml/bundle_accept.py`: mirror (500 games) + duel (2 000 games) against the deployed policy with the same value
   (fresh50k trio); accept iff the mirror-corrected lower bound > 50 %.

**Rule for reading it:** ~50 % closes the policy axis for this corpus and recipe (one more loop iteration adds nothing);
a positive corrected bound is the first candidate bundle in two days that moves the player through something other than
the value. Do not read a from-scratch policy result again - the trainer that matters is the one that made the champion.

### Correction 05:40 — what "the style line is closed" actually covered

The 20 000-game rotation ran `planRandom=true` (codes in the observation) with **`planNudges` off**, so the arms differed
only in WHICH CARDS were forced. L408 therefore closes *card identity* as a corpus lever; it says nothing about the PLAN
distribution, which is the axis NETWORK's mix (1/2/5, no phase 3) points at (L411).

**Next corpus arm, pre-declared (after the policy verdict):** a PLAN rotation - `planRandom=true` + `planNudges=true`,
arms that differ in the plan profile the games are GENERATED with (16 codes, 2 000 games each, the champion's trio
recipe), then the same closure cell. Rule unchanged: mirror-corrected lower bound <= 50 % closes the plan lever at that
volume. Cost: ~7 h of generation on 6 threads + ~1 h trio/cell. NOT the test: forcing 1/2/5 on the current player (that
measures an untrained plan, METHOD 1, and is the copying the owner forbade).

### Correction 06:35 — the acceptance rule is now the A/B swap (METHOD 29)

The first CE fine-tune read "52.8 % [50.6, 55.0] ACCEPT" by subtracting a 500-game mirror's point estimate; the mirror's
own standard error is 2.2 points, and propagating it gives [47.9, 57.7] - no evidence (L412). From now on:

* the candidate plays BOTH seats (forward and backward) and the two readings are averaged, so the seat effect cancels
  instead of being estimated; the interval is half as wide for the same games;
* a measured mirror is a diagnostic only, and if one is subtracted its error is propagated (METHOD 29);
* `bundle_accept.swapped` is the single implementation, imported by `night_loop.py` (a test asserts the identity).

**Running:** the swap cell `ft20k_ce` vs the deployed policy, same value (fresh50k trio), 2 500 games per direction
(se ~0.7). ACCEPT iff the swapped lower bound > 50 %; ~50 % closes the policy axis for this corpus and recipe.
**Next:** the plan rotation corpus (4 x 5 000 games, `planNudges` 0.5, 8 threads, ~5 h), then `plan_strength.py`,
then trio + policy, then `plan_accept.py` (per-seat codes via `planCode2`).

### Verdict 07:05 — the policy axis at one iteration is CLOSED (L414)

`ft20k_ce` vs the deployed policy, same value, A/B swap over 5 000 games: as A 50.84 %, as B 50.62 % -> **50.7 %
[49.3, 52.1] -> REJECT**. The interval excludes any gain above +2.1 points, so one more distillation iteration on 20 000
games of the champion's own play does not make the player better. It is NOT "the policy cannot improve": the fine-tune
changes 20 % of the phase picks and 59 % of the draft picks (L413), and it is one iteration against a champion that had
five. The next policy question is a SEQUENCE (3-5 iterations, regenerating the corpus each time) - a night, and the
night loop now ends in exactly this verdict. Side finding: the swap's two directions imply a seat bias of +0.2 points for
this pair, so the 500-game mirror's -3.1 was noise, as the propagation in L412 said.

**Running:** the plan rotation corpus (4 x 5 000 games, `planNudges` 0.35, 8 threads, ~5 h), then:
1. `ml/plan_strength.py` on the corpus: which plan code wins when both seats are the same model (screen, +-2 points);
2. a trio + policy trained on the corpus (the champion's recipe);
3. `ml/plan_accept.py`: the best code played per seat (`planCode2`) against the champion, swap-corrected.

**Pre-declared:** if no code's screen interval excludes 50 %, the plan axis is closed at this volume; if a code wins the
screen but the trained bundle does not, the reading is "the plan is real but a nudged corpus is a weaker teacher"
(L168) - then the next step is a clean corpus with that code fixed, not a fifth arm.

### Pre-declared 07:50 — the 1/2/5 profile corpus (the plan question NETWORK's play raises)

NETWORK wins with a different plan profile (phases 1/2/5, no phase 3) and that is a reason to TEST the plan, not evidence
that the plan is the cause (L411). The test, METHOD-1 compliant because it changes the TRAINING DATA and not the current
player's behaviour:

1. corpus: 20 000 games (4 arms x 5 000), the generator leans to phases **1,2,5** at rate **0.35**
   (`ml/plan_gen.py --prefer-phase 1,2,5 --prefer-phase-rate 0.35`); nothing about the profile is in the observation, so
   the player must LEARN it;
2. a guard before any cell: `check_player.py` must show the trained player actually picks 1/2/5 - if the search overrides
   the learned prior, the experiment would measure nothing and says so;
3. trio (3 seeds, the champion's recipe) + policy (`train_policy_ce --prev <champion>`, the fine-tuning chain, L415);
4. the cell: the candidate BUNDLE against the champion bundle, A/B swap, 2 500 games per direction (METHOD 29).

**Prior, so the reading is informed (rows 84, 105, 158):** the RULE version of this idea was already tested twice and did not
transfer - 
oEmptyPhase3 was neutral on the champion against NETWORK (41.0 vs 40.51 baseline, 1 000 games) and the
owner's two phase rules turned +4.5/+8.0 in self-play into +0.8/+1.7 against NETWORK, all intervals overlapping. And the
parity that row 158 seemed to show (50.9 %) is SUPERSEDED: the frozen 25/11 bundle measures 47.05 % [44.9, 49.2] at 2 000
games (row 189, still peeking at oceans) and the later five_it1 48.8 % [47.3, 50.4] at 4 000 (row 201) - the best honest
player is ~48-49 %, a coin flip, and NOBODY has reached parity. Our honest mix is 13.5/27.0/22.3/11.9/25.4 (row 373)
against NETWORK's 1/2/5: a different plan, and we are the weaker player, so a different plan is neither proven better nor
worse - the corpus version is the remaining form of the question, and it matters more than it looked when the ledger said
50.9.

**Pre-declared rule:** swapped lower bound > 50 % -> the phase profile is a real lever and becomes a candidate; <= 50 % ->
this profile is not better for our player at 20 000 games, and the plan axis is closed at the profile level too (the plan
rotation's code screen is the other half of that question and runs first).

### Verdict 10:05 — the plan axis is CLOSED, and the build-phase plan is its worst family (L417)

The rotation's first three arms (15 000 games) read per plan code, both seats one model with independently drawn codes:

| codes | what they nudge | win rate |
|---|---|---|
| **0** | nothing (the champion's own plan) | **59.7 % [57.4, 61.8]** |
| 1-7 | prefer income / non-green / press blue | 51.0-57.8 % |
| 8-15 | all carry "prefer the build phases" | **40.5-50.5 %** |

The games-weighted mean is 50.1 %, as it must be. The build-phase codes shift the mix to ~29/23/27/9/12 (phase 1 up,
phase 5 down) and lose 10-19 points. So: **no plan profile in our space beats the one the champion already plays**, and
the family closest to NETWORK's 1/2/5 is the worst one - consistent with the phase fork (phase 2 worst, 4 best) and with
rows 84/105 (the rule version was neutral against NETWORK).

Consequences taken now: the plan trio/policy training is SKIPPED (its corpus is a mixture the screen says is weaker); the
1/2/5 corpus is cut to 10 000 games (the direction is predicted, it confirms the sign in the learning form); the freed
hours go to the multi-iteration policy chain that L414 left open (the champion is a five-link chain, we tested one link).

### The critic's review (11:30) - docs/CRITIC_3011.md

An independent critic agent reviewed the day with METHOD 27/28. Verdicts: **L408 OPEN (implementation)** - the style closure
is confounded not only by masking but by the four plan-code columns in the rotation packs (all 16 codes in the observation,
the deployed player runs code 0), and one-directional; **L412 STANDS on the arithmetic, OPEN on the instrument** (stale
outputs, unchecked exit codes, no family-wise accounting); **L414 REPEAT** - a +/-2-point design cannot see a 1-1.5-point
per-link gain, so "closed" was too strong; **L410/L415/L416 OPEN** - `train_policy_ce` warm-started in silence, the phase
critic was never given the L416 treatment, and the tests asserted flags rather than effects; **L417 withdrawal STANDS** (and
extends to `plan_strength.py`, a screen only); **world pipeline OPEN** with six holes.

Acted on immediately: (1) `train_policy_ce` counts its warm starts and exits if none loaded (1 test); (2) every cell runner
deletes its stale output and fails on a non-zero exit; (3) the world's phase critic is trained as the DEPLOYED one (margin
target + masked hand) instead of BCE-on-win unmasked; (4) `world_run` refuses to judge a plan with the champion's phase
critic; (5) league cells can be forced after a retrain and `style_recheck` does; (6) the plan is now a DISTRIBUTION
(`-Dares.agent.phaseProfile=5:0.4,1:0.25,2:0.2,4:0.15`, 3 tests), because `preferPhase=5,1,2` is a priority list that cycles
5-1-2 and starves the economy (the critic's section 3.1).

Still open from the critic's list: the 20k world corpus is NOT launched - the feasibility probe (E2, 2 000 games at
`phase-profile` rate 1.0) runs first; E1 (paired single-member swap on the style closure with the plan-code columns zeroed)
and E3 (phase critic, two recipes) are queued behind it.
