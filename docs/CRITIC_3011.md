# CRITIC_3011 — independent, adversarial review of the 01/12 results and the world pipeline

Role: independent critic, METHOD 27/28. I did not design this day, I did not run its cells, and I was instructed to find the
holes rather than to approve. Nothing below is a modification of the plan's numbers: the numbers are quoted as recorded and
checked for internal arithmetic only.

Read in this order: `docs/METHOD.md` (1, 14, 27, 28, 29), `docs/LEDGER.md` 400-418 (and rows 19, 158, 195, 201, 373 for the
facts the rows lean on), `docs/WORLD_PIPELINE.md`, `docs/AGENDA_3011.md` (tail), `ml/bundle_accept.py`, `ml/world_run.py`,
`ml/plan_run.py`, `ml/plan_accept.py`, `ml/style_recheck.py`, `ml/plan_strength.py`, `ml/night_loop.py`
(`policy_training_args`, `league_verdict`, the generation call), `ml/tests/test_bundle_swap.py`, `ml/tests/test_world_guard.py`,
`ml/tests/test_train_all_prev.py`, `ml/tests/test_night_policy_prev.py`, `ml/train_policy_ce.py`, `ml/train_phase_value.py`,
`ml/train_value.py`, `ml/gen_corpus.py`, `ml/plan_gen.py`, `ml/check_player.py`, `ml/league_run.py`, and the engine paths they
lean on (`AgentDecisionService.pickPhase/buildCard/heuristicPhase`, `PlanCodes`, `OnePlySearch` net loading, `SeatCritics`,
`SimulationCompareController`).

**Limits of this review (its own uncertainty).** I ran only read-only commands and a few seconds of numpy on an existing pack.
I did not re-run a cell, retrain a model or read the champion's raw corpus (`D:/ares/pack/1123_champ20k` is not on disk), so
every statement about what a corpus contains is either read from a `train_metrics.json`, from the generator's code, or
derived. Where I give a number it is labelled recomputed/derived; where I give a mechanism it is traced to a file:line. I have
not verified the *magnitude* of the trio-draw variance on the rotation corpus — that is experiment E1 below.

---

## 1. Verdicts (a)

| # | claim | verdict | one-line reason |
|---|---|---|---|
| 1 | L408 "the style line is CLOSED", provisional after L416; `style_recheck.py` settles it | **OPEN (implementation)** | the cell was one-directional, the corpus carries a varying plan-code input that is zero at deployment, and the recheck replaces one confound with the trio-draw confound; none of the three is controlled by the current design |
| 2 | L412 the mirror correction was withdrawn, the A/B swap replaced it | **STANDS (the arithmetic) / OPEN (implementation)** for the instrument | I reproduced 52.8 ± 4.9 and the swap's [49.3, 52.1] to the last digit; what remains is silent-failure plumbing (no exit-code check, stale result files) and a ±3-point trio draw outside the interval |
| 3 | L414 "the policy axis at ONE distillation iteration is closed", MDE +2.1 | **REPEAT (different design)** | the MDE (~2.0) is larger than the per-link gain a five-link chain implies, the corpus was generated under the champion's value and the cell evaluates under fresh50k, and it is one training seed; this is a null at ±2, not a closure |
| 4 | L410/L415/L416 fixes (guards + tests) are adequate | **OPEN (implementation)** | the guard was installed in `train_all.py`, not in `train_policy_ce.py` — the trainer that actually produced L412/L414; `train_policy_ce` still trains from scratch in silence and still writes `prev` into its metrics |
| 5 | L417 withdrawn in L418 (behaviour-only treatment) | **STANDS (the withdrawal is right)** | and it must extend to `plan_strength.py`, which measures the same treatment; the phase-collapse mechanism and the "cannot be bolted on" negative are salvageable, the plan comparison is not |
| 6 | `WORLD_PIPELINE.md` is the coherent replacement | **OPEN (implementation)** | the plan it names is not expressible by the flag it plans to use, the guard compares three different protocols, the phase critic is trained with a different recipe from the deployed one, and r1=0.5 makes the first world a blend that the decay then freezes |

---

## 2. Claim by claim: (a) verdict, (b) the strongest alternative the agent has not excluded, (c) whether the design can exclude it

### 2.1 L408 — the style closure

**(a) OPEN (implementation).** The *provisional* label is right, but it is right for a smaller reason than the real one. The
row treats the closure as "a 2-point gap, part of which is masking". Two other differences are at least as large and neither
is in the row:

1. **The cell had no slot control at all.** `SimulationCompareController` alternates the *board* seat (`aFirst = i % 2 == 0`,
   line 132) but the model slot is fixed: the candidate is always `AGENT`, the incumbent always `AGENT_V2`. So the 3 000-game
   reading is the candidate's score averaged over board seats but *only in the AGENT slot*. The ledger's own mirror cells show
   pair-specific slot differences of −3.1 (L412), +3.6 (L391), +2.7 (L395, income), −1.3 (L383, control) and +0.2 (L414) —
   i.e. the quantity is a random variable with a spread of several points, and L408 never measured it for its own pair. A
   +2.0 slot difference turns 48.0 into 50.0: the CI's exclusion of 50 is *inside* the observed range of slot differences for
   other pairs. (The L412/L414 mirrors are consistent with that spread being mostly noise: −3.1, +3.6, +2.7, +0.2 are draws
   around 0 with se 2.2-3.0 at 500 games. Which means the whole "mirror correction" era was fitting noise — L412 caught it, but
   the consequence is wider than one row: **no one-directional cell of the last two days can be read as a 2-point effect**,
   including this one.)
2. **The two corpora are not from the same generator, and one carries an input the deployed player never sees.**
   `value_1/train_metrics.json` says `data: D:/ares/pack/1123_champ20k` (23/11, `dropped_columns: 268`, `label_mean` 0.1875);
   the rotation packs are 01/12 (`dropped_columns: 0`, `label_mean` 0.196, `val_r2` 0.567-0.575 against the deployed 0.656).
   What I can verify: the observation hash is the same (`99e231bd30b9cf8e`), so the encoder did not move; `PlanCodes.code`
   returns 0 when no code is set (line 103-106) and the deployed player never sets one; and on `C:/ares/pack/rot0` the last
   four observation columns — the plan code, `ObservationBuilder:637-641` — take **all 16 values uniformly** (500-row sample).
   So the rotation corpus contains a varying input that is constant at deployment and was almost certainly constant in the
   23/11 corpus. A trio trained on it can read those four columns as a shortcut; at play it gets zeros. The 23/11-vs-01/12
   *flags* I cannot verify (the old pack is not on disk), so I do not claim that part — the plan-code column alone is enough to
   falsify "the corpus is the only difference", and `style_recheck.py` reuses exactly those packs (`ROT_PACKS`, line 26) so
   the shortcut survives the recheck.

**(b) Strongest alternative.** *The teacher could not play the cards it was forced to build.* The rotation's ten arms force the
**least-practised** cards (L408, ~26 per arm) at 100 % (`CardPreference` forces the build in `buildCard`, AgentDecisionService
line 849-861). Those games are, by construction, the champion spending half its builds on cards its value dislikes. So the 20k
corpus is not "ten styles" — it is "one style plus 20k games of forced junk", and a value trained on it learns mostly what the
champion already believed (L386's dV signs agree). The style line may be dead **because the forced cards are bad**, not
because behavioural variation in a corpus does not help. `L408`'s own pre-declared test cannot separate these.

**(c) Can the current design exclude it?** No, on three counts, and `style_recheck.py` fixes only one:
* it fixes masking (good) and the direction (good);
* it **adds** the trio-draw confound: it trains one fresh trio of seeds {1,2,3} on the rotation corpus and plays the deployed
  trio. METHOD 19 measured four trios of the *same command on the same corpus* at 51.6 / 46.75 / 43.3 / 43.3, and prescribes
  the paired single-member swap as the only design that removes it. `style_recheck` ignores that rule; its cell's se therefore
  understates the uncertainty by the trio-draw term (order ±2-3 points), which is the size of the effect being decided;
* it keeps the plan-code shortcut and the generator-date difference (whose flag-level content I could not verify — but the
  row cannot claim "the corpus is the only difference" without it).

**What would change my verdict:** the single-member paired swap (E1), both ways, mask held fixed, with the mask *and* the
plan-code columns zeroed in a second arm. A lower bound > 50 with the ensemble composition held fixed reopens the line; ≤ 50
with all three held fixed closes it, and the row may then say "styles" without quotes.

### 2.2 L412 — the mirror correction and the swap

**(a) The arithmetic STANDS; I recomputed it and it is exact.** With `se = (hi-lo)/3.92`:
* estimate se = (51.9−47.5)/3.92 = **1.122**;
* mirror se = (51.3−42.6)/3.92 = **2.219**;
* combined = sqrt(1.122² + 2.219²) = **2.487** → ±4.87 → **[47.9, 57.7]**, matching the row;
* the swap: as_a 50.84 %, as_b 50.62 %, se per cell 0.995, combined `hypot/2` = **0.704**, CI ±1.379 →
  **[49.35, 52.11]**, matching [49.3, 52.1]. The `swapped()` code (`bundle_accept.py:47-58`) is the shared implementation
  (`night_loop.py:598`, a test asserts identity). The row's withdrawal is correct, and the swap is the right *estimand*: the
  candidate's win rate averaged over the two model slots, which is what deployment sees (our seat is assigned at random).

**(b) Strongest alternative / remaining holes.** Four, in order of severity:
1. **Silent plumbing.** `bundle_accept.cell` (line 71) and `plan_accept.cell` (line 59) call `subprocess.run` and never read
   `returncode`; `SelfPlayMain.compare` returns 4 when >5 % of games failed, and the file is still written. Even worse, if the
   JVM dies before writing, the `out` file from the **previous run** is still on disk and is happily loaded (line 75 only asks
   "does the file exist"). `league_run.run_cell` goes further: it *skips* any pair whose json exists (line 90). A re-run after a
   code change can therefore return the old number, and a 4 %-failure cell is read as if it were complete. The interval is
   computed over survivors only; failures are not random (OOM/timeouts favour long games).
2. **The interval is conditional on the two trained artefacts.** Neither the policy seed nor the trio draw is in the se. For a
   policy cell that may be small; for the value axis it is ±3 points (METHOD 19). Every "swapped" number in the ledger is a
   statement about one draw, and the rows do not say so in the same sentence as the number (METHOD 19's rule).
3. **No policy×slot interaction is testable.** A 2×2 with one observation per cell cannot separate the two main effects from the
   interaction. The swap's average is a valid estimand only under "the slot advantage is additive across the two models". That
   is a standard assumption and I would accept it — but it should be written down, because it is the whole justification for
   `as_b = 1 − aScore_backward`.
4. **Multiple comparisons.** The accept rule is "lower bound > 50", i.e. a one-sided 97.5 % test, applied per cell. 6-10 cells a
   day at α = 2.5 % one-sided gives a 14-22 % chance of at least one false ACCEPT under the null, and the *pipeline* makes 3-5
   acceptance chances per plan. The ledger has no family accounting: rows do not say "this is cell k of n for this mechanism".
   For the plan loop this matters more than for a single duel: three iterations, each with an acceptance chance, is an inflated
   decision rule unless one endpoint is pre-declared (see §3.7).

**(c) Can the design exclude them?** (1) yes, trivially: check the return code, delete the output before the run, and record
`failedGames`. (2)-(3) no, not by more games — only by a second draw or by a paired design. (4) yes, by pre-declaring one
endpoint per mechanism and reporting the count.

*Draws and the two "seats".* Two things are clean and worth saying so, because they are usually the first suspects:
`CompareResult.aScore` counts a draw as half a win and the Wilson interval is computed on that score, so `as_b = 1 − aScore`
maps a draw to a draw (no bias); and the **board** seat alternates inside every cell (`aFirst = i % 2`, line 132), so the
first-player advantage does not need to cancel across directions at all. The only asymmetry the swap has to remove is the
**model slot** (AGENT vs AGENT_V2, i.e. `models` vs `models2`, plus the `AGENT_V2`-only heuristics such as `heuristicPhase`
when `noEmptyPhase3`/`phase5Rate` are set), and that is exactly what the two directions do. The residual is the interaction
term in the sentence above.

### 2.3 L414 — "the policy axis at ONE distillation iteration is closed"

**(a) REPEAT (different design).** The measurement is real and the arithmetic is right (se 0.704, 80 %-power MDE 2.8×0.704 =
**1.97**; 90 %-power 2.28). Three things are wrong with the *word*:

1. **The bar is larger than the object.** The row's own premise is that the champion is a five-link chain, each link trained
   on data its predecessor produced. If the chain as a whole is what buys the champion's policy, the *per-link* contribution is
   not known to be ≥ 2 points, and a design that resolves 2 points cannot see a 1-1.5-point link. "One more iteration does not
   make the player better" is, at this sample, "one more iteration is worth less than 2 points" — a null, not a closure. The
   correct test of a *sequence* is a single endpoint after N links against the champion, not N independent ±2 cells (which is
   also the multiple-comparison fix).
2. **The candidate is evaluated off its training distribution.** The corpus was generated by `gen_corpus.py --bundle CHAMPION`,
   i.e. under `value_1..3`; the cell plays both seats under the **fresh50k** trio (L412 says so). The policy is a prior over
   candidates the *search* ranks with a different price list. A prior distilled under value A and used under value B can only
   lose; the bias is therefore against the candidate, and a true gain of ~1-2 points could be hidden by exactly this.
3. **One seed.** `train_policy_ce` has `--seed 1` by default and the row records no seed; a single fine-tune is one draw. L19's
   rule applies by analogy even if its magnitude was measured for critics.

**(b) Strongest alternative.** *The result is a fixed point of the loop, not a property of distillation.* The corpus's labels are
the champion's own search choices. At deployment the search overrides the policy on all 13 types (row 373; `search.types`
includes `PICK_PHASE`), so a policy distilled from the search's own argmax is being asked to reproduce the thing that already
decides. Under that reading ~50 % is what the design *must* return for any number of iterations, and the row's conclusion
("one more iteration adds nothing") is true but vacuous — the loop is a copy of the teacher, and a copy cannot beat it. What
made the champion's *own* chain work was presumably that each link's corpus came from a *different* player (its predecessor,
and earlier from search+exploration), i.e. the teacher and the student were not the same object. L414 tests self-distillation,
not the ladder.

**(c) Can the current design exclude it?** Partly. (2) is fixable for free: evaluate with the value trio that generated the
corpus, or retrain the trio on that corpus and use it — one extra cell. (1) is fixed by the 5-link endpoint. But the
self-distillation tautology needs a *different* teacher: exploration in the corpus (which exists: `ares.agent.explore`), a
different value, or the plan world. Otherwise every future iteration will read ~50 and be read as "the policy is done".

### 2.4 L410/L415/L416 — the instrument defects and their fixes

**(a) OPEN (implementation).** The three diagnoses are correct and the guards are the right *shape*. They are installed in the
wrong trainer and only test the command line:

* **`train_policy_ce.py` — the trainer that produced L412/L414 — has no guard.** `warm_start()` returns `False` on a missing
  type dir, a hidden-shape mismatch, or a candidate-feature mismatch (lines 160-171), and the caller is
  `if args.prev and warm_start(...)` (line 434): on failure the head is trained **from scratch** and the run continues; the
  metrics still record `"prev": args.prev` (line 743) and `MODEL_INFO.json` still says `prev` (line 753). A bundle with a
  different candidate width (e.g. a pack repacked with different candidate features) silently converts "one more distillation
  iteration" into "a from-scratch model with the champion's other heads copied". L412's evidence that "the warm start worked
  this time" is the candidate's top-1 on *today's* corpus (71.8 %/57.4 %) against the champion's top-1 on *its own* corpus
  (56.8/46.2) — two different distributions, which is not evidence. Nothing in the row shows a loss comparison or a
  `warm_started` count.
* **`test_night_policy_prev.py` and `test_train_all_prev.py` test the flag, not the effect.** The night test asserts `--prev`
  is in the argv (lines 26-33); it would pass with a `--prev` pointing at a directory that does not exist. The night loop
  passes the variable `policy` (line 975) whose existence at that moment is unverified.
* **`train_all`'s shared-trunk path still degrades silently**: `loaded_any` (line 334-376) becomes true if *one* type loads,
  the rest are freshly initialised, and the message says "warm start of shared trunk / heads".
* **The phase critic was never given the L416 treatment.** The deployed `phase/train_metrics.json` says
  `dropped_columns: 268`, `target: margin`, `data: C:/ares/pack/1118-0058_13` (18/11). `train_phase_value.py` — the only
  trainer `plan_run.py:95` calls — trains **BCE on the win label** (`y = (outcome > 0.5)`, line 101) with per-corpus z-scaling
  (line 112-116) and **has no `--drop-prefix` argument at all**. So the world pipeline's "plan critic" is a different
  instrument from the deployed one in two dimensions, on top of being 18/11 vs 01/12 data. This is L416's confound, unfixed,
  in the component the plan is supposed to live in.
* **`train_phase_value` copies `observationHash` from a hardcoded reference** (`--reference` default
  `v_pop4k_s1/model.json`, lines 157-160). The JVM checks `obsSize` but not the layout hash against the current encoder, so a
  reordered encoder of the same width would load and misread every feature. Low severity today (the hash is stable), but it is
  exactly the "a correction that can silently do nothing" class.

**(b) Strongest alternative.** *The guards are sufficient because the defect was one trainer's layout.* No: the defect class is
"a flag is present, its effect is not asserted", and the three instances found so far were found *by their results*, not by the
tests. The tests written in response still assert presence, not effect. The class is alive in at least the five places listed
in §5.

**(c) Can the current design exclude it?** Yes, and cheaply: a `warm_started` counter in `train_policy_ce` that must equal
`len(models)` (exit non-zero otherwise), and the same assert for `train_all` per type; a test that runs the trainer on a tiny
pack with a `--prev` whose shapes do not match and requires exit ≠ 0. That is an hour, and it converts the fix from "the flag is
on the command line" to "the warm start happened".

### 2.5 L417 — the plan screen and its withdrawal

**(a) STANDS: the withdrawal is correct.** L418's reading is exactly METHOD 1: the weights (card evaluation, draft, builds,
income management) belong to the phase-3 plan, so the screen measured the current player's incompetence at the plan. The
mechanism it reports (phase 5 16.5 % → 12 %, therefore fewer cards, therefore nothing to build) is a *diagnosis of the current
player* and is worth keeping as such.

**One extension the row does not make:** the *screen instrument itself* (`plan_strength.py`) is the same treatment. It reads
per-code outcomes from a corpus where **both seats are one model** and only the drawn code differs (its own docstring, lines
4-6). That is a behavioural intervention on a player never trained for the code. So "code 0 is the strongest at 59.7 %" is not
a fact about plans either; it is a fact about which nudge this player tolerates. The docstring's caveats (seat-games treated
as independent; "a screen, not a verdict") are honest but do not name the METHOD-1 problem, and L417 used the screen *as* the
closure. If the same corpus is re-read after the world loop, that is fine — the reading must then be labelled "the plan player
vs the champion", not "code strength".

**(b) Strongest alternative.** *The negative is real: a plan that is not the champion's is worse for this game, independent
of competence.* Excluded by the fork: forced phase 4 was the **best** (+8.5, L405), the opposite of its association, and no
pair reached 2σ. So there is no evidence that any non-champion phase is intrinsically worse; the screen's ordering is not the
plan's ordering.

**(c) Can the current design exclude it?** Yes — that is what the world pipeline is for, provided it fixes §3.

**Salvageable from L417:** (i) the necessary negative "the plan cannot be bolted on" (a nudge at 0.35 destroys 10-19 points —
a *feasibility* datum about dose, and a warning for r=0.5 in the world pipeline: a 0.35 nudge on an untrained player already
collapses the draft); (ii) the failure mode (phase-5 share down → cards down), which is the mechanism check the guard needs;
(iii) the observation that the build-phase family is where the code space is concentrated, i.e. the rotation was not a fair
sample of "plans". **Not salvageable:** any ranking of plans, and the "NETWORK's 1/2/5 is the worst family" inference (L417
already withdrew it, L418 restates why).

### 2.6 The world pipeline (`WORLD_PIPELINE.md`)

**(a) OPEN (implementation).** The shape is right (data before behaviour, a guard, a swap, iteration). The execution has six
holes, three of which are the same class as the ones the file was written to fix. Details in §3. The shortest statement: **the
plan the file names cannot be generated by the flag the file intends to use, the guard is measured in a different configuration
from both mixes it compares, and the critic that carries the plan is trained with a different recipe from the deployed one.**

**(b) Strongest alternative.** *The plan is simply not better than the champion's, and the pipeline will spend two nights to
measure that.* Not excluded, and L417/L418 do not exclude it either (they only removed the invalid evidence). The fork (L405)
and rows 84/105 are weak evidence in that direction (the rule version was neutral against NETWORK). The pipeline's honest
prior should be "the plan is a hypothesis, and the champion's own plan is the incumbent to beat", which the doc says — but the
*pre-declared bar* must then be against the champion bundle, not against "the plan space".

**(c) Can the current design exclude it?** Only after §3 is fixed. As written, a guard failure will be read as "not learned at
this volume/recipe" (doc line 54) when the likely cause is the instrument (a 2-type generation config, a BCE phase critic, a
single trio). That is METHOD 14's default hypothesis ("the pipeline first") and the doc does not apply it to itself.

---

## 3. Holes in the world pipeline (c)

### 3.1 The plan is not expressible by the instrument — the largest hole

The doc's plan is a **sequence with conditions**: *draft in 5 → build in 1 → 2 for blues → 4 income*. The instrument it
proposes (`plan_gen.py --prefer-phase 5,1,2 --prefer-phase-rate r`) is a **static priority list applied to the first legal
phase**: `AgentDecisionService.forcedPhase` (line 402-414) walks `PHASE_PREFERENCE` and returns the first candidate that is
legal, and legality only forbids repeating the previous phase. So at r=1 the player cycles 5 → 1 → 2 → 5 …, unconditionally,
with no dependence on hand, income or what the previous round bought. "2 for blues" is not in it (that is the *code*-based
`buildPhaseWithWork`, which needs `planRandom` + `planNudges` + bit 8, and the `--prefer-phase` path sets neither —
`gen_corpus.py:43-48`), and phase 4 is never preferred at all. The doc's own warning ("an unconditional call phase 1 starves
the economy", `plan_gen.py:8-11`) applies to the instrument it proposes.

So the "world" the pipeline would generate is not the plan it describes: it is a deterministic rotation blended with the
champion's plan at rate r. The learned player would be trained on that blend, and every later statement would be about the
blend. **This is a METHOD-27 failure of the kind the rule was written for** ("a flag that does not exist"): the instrument for
"the owner's plan" does not exist. Options: (i) accept a *simpler* plan that the flag can express and name it (e.g. "prefer 5
at r, otherwise the search"), which is testable but is not the owner's plan; (ii) implement a conditional profile (previous
phase, hand composition) in the engine, with a test; (iii) generate the world by **relabelling** an existing corpus at the
phase decision (METHOD 26's `--forcePhase`/relabel machinery) — but that changes the data rather than the player, and is a
different experiment.

### 3.2 The guard is not a test of "learned the plan"

`world_run.py`'s guard compares three *different protocols*:

| mix | produced by | opponent | search config |
|---|---|---|---|
| world mix (`corpus_mix`, line 31) | the corpus | self-play, **with** the flag | 13 types (`gen_corpus` champion flags) |
| player mix (`guard`, line 55) | `check_player` | **SMART**, **no** flag | 3 types + `fullTypes=PICK_PHASE` (`check_player.py:30-39`) |
| champion mix (`CHAMPION_PHASES`, line 27) | row 373 (200 games, deployed flags) | its own protocol, not `check_player`'s | deployed flags |

Three consequences:
1. **A different state distribution, not a different plan.** The phase mix depends on the opponent, the game length and the
   hand; a mix measured vs SMART under a 3-type search is not comparable to a self-play mix under a 13-type search. The
   distance "to the world" and "to the champion" are both dominated by protocol differences, of unknown sign.
2. **No null, no power.** The pass rule is `d( player, world ) < d( player, champion )` — a strict inequality with no
   sampling noise term. The world↔champion L1 *is* the design's signal, and the guard's own sampling error at `--guard-games
   100` (default) is unmeasured. If the two centres are 0.2 apart and the noise is 0.2, the guard is a coin flip; if they are
   0.6 apart, a player that converted 60 % of the way passes. Either way "closer to A than to B" does not mean "learned A".
3. **The default measures the champion's phase critic, not the candidate's.** `guard()` is called with
   `args.phase or <champion>/phase` (line 85). The documented invocation in the module docstring has no `--phase`, so the
   *documented* guard plays the candidate's policy+value with the **champion's** phase critic. In the deployment config the
   phase is chosen by the search + phase critic (row 373), i.e. the guard would then not be testing the plan at all. This is
   the exact incoherence `valueModel.phase2` was added to fix, reproduced in the guard by a default.

**A guard that can pass and mean something** needs: (i) the corpus generated by the same generator config as the guard uses
(or better: the champion put through the same guard twice to *measure* the null); (ii) the world's own mix measured *from the
same protocol as the guard* (play the plan-world itself with the flag, vs SMART, in the same config, and use that as the
target); (iii) a *magnitude* requirement on the plan's key phase(s) rather than a difference of L1s, plus (iv) the mechanism
check the L417 failure named: cards kept and built per game must not collapse (the phase-5 share down → draft down → build down
chain). The builds/game that `world_run` already prints is the right canary; it is not used as a criterion.

### 3.3 The phase critic's label is the right label for *reproducing* a plan, not for *judging* one

`train_phase_value.py` trains `obs → P(win)` (BCE on the outcome) on the corpus's `PICK_PHASE` rows. The engine then uses the
critic to score the **afterstate of each candidate phase** (`OnePlySearch.choose`, phase nets at lines 1124-1127, and the
phase playout path). One row per state, always the **chosen** phase. So:

* the critic learns `V` of the entry state of the phases the plan actually picked — inside the plan's support it can reproduce
  the plan; for a phase never picked in similar states it extrapolates, and it has **no counterfactual** to learn from;
* it is therefore a *reproducer* of the corpus's phase policy, not a price list over phases. The guard then tests whether the
  reproducer reproduces — which is a necessary check, but it cannot distinguish "the player learned to want the plan" from
  "the corpus's flag was distilled into the critic's weights". Both pass;
* the deployed phase critic is a **margin regression with the 268 hand columns masked** (`dropped_columns: 268`,
  `target: margin`), while the pipeline's is a **win-probability BCE with no mask**. Different target, different scale,
  different inputs. If the plan is carried by the phase critic (row 373), this is the single most important recipe to hold
  fixed, and it is not.

If the goal is "which phase is *better* in this state", the label has to come from a paired fork (same state, forced phases, K
worlds, METHOD 26) — expensive but causal, and the machinery exists (`--forcePhase`, L402/L405). If the goal is "carry the
plan", the BCE reproducer is acceptable *provided* it is trained with the deployable recipe and the guard demonstrates
behaviour, not just a mix.

### 3.4 The rate schedule biases the first corpus in a way later iterations cannot undo

* `r_1 = 0.5` contradicts the doc's own justification ("the corpus must BE the world"). A 50 % override gives a **blend of two
  plans**, not the world; the value, the phase critic and the policy are all trained on the blend.
* Iteration 2's corpus is written by the iteration-1 player — a player whose opinions are the blend's. Iteration 3's by that
  one. The decay (0.5 → 0.3 → 0.1) *reduces the flag at the same time as the player is supposed to internalise it*, so the
  fixed point of the recursion is the blend, not the plan. Nothing in the schedule ever produces a full-plan world, and the
  doc's floor `max(0.1, r−0.2)` never reaches 0 (the brief and the doc also disagree: **0.5→0.3→0.1→0** vs
  `max(0.1, r_i − 0.2)`), so iteration 3+ are the same treatment.
* L417 is the measurement of exactly this at 0.35 on an untrained player: −10 to −19 points and a collapsed draft. At 0.5 with
  *no* trained support the first corpus is likely worse than L417's. The doc acknowledges "the first corpus is a bad world" but
  still trains on it and lets it set the initial value of the recursion.

**Fix:** iteration 0 at r ≈ 1.0 (the behaviour must be forced to exist in the data at all), and hold it until the guard
passes *without* the flag; only then decay. Even then the rest of the player is untrained for the world, so the corpus is still
incompetent — which is why the *first* iteration can only answer "is the world playable at all", not "is the plan good".

### 3.5 One critic per world is the right unit of *value*, the wrong number of *draws*

The value is plan-conditional (METHOD §5; row 19 measured it by swapping only the critics), so **each world does need its own
trio** — the pipeline is right about that. But the trio is also a **random variable**: METHOD 19 measured four trios of the same
command on the same corpus at 51.6 / 46.75 / 43.3 / 43.3 (8.3 points best-to-worst, about five standard errors) with identical
held-out metrics, and swapping **one member of a fixed pair** moved the player **7.4 points**. METHOD 10 gives the same message
from the other side: critics retrained on the champion's own corpus played 31.85 % where the old critics played 41.7 %, because
their ranking was worse with the same architecture. So one trio per world puts a draw of order ±3-4 points into a cell whose
decision is about ±2. Cheap fix: train **two or three trios per world** (≈2 min each on 1.5 M rows — `value_1` took 103.6 s)
and either play the median or report the spread, or use the paired single-member swap between worlds. The phase critic — a
single net, and, per row 373, the component that actually decides the phase — has **no** variance measurement at all; that is
worse, because it is the plan.

### 3.6 Which configuration generates the world? (unspecified, and it matters)

Step 1 says "play(current_bundle, profile=P, rate=r)" and does not name the search. The two candidates differ by a factor of
the plan's existence:

* `gen_corpus.py` uses the champion's `RUN.json` (13 types, `phasePlayout`, junk gate) — the deployment config;
* `night_loop.play()` uses `args.types`, whose **default is `BUILD_CARD,DRAFT_CARDS`** (`night_loop.py:691`), i.e. *no phase
  search at all*: the phase is the policy's argmax plus the flag. Row 373 measured that player: the policy alone picks phase 1
  in **0.49 %** of rounds and phase 3 in **46.4 %**. A world corpus generated by the night loop would therefore be 46 %
  phase-3 blended with the flag — the "habit cemented by the distillation corpus" that METHOD 16 describes — and it would be
  judged with the champion's phase critic anyway (`league_verdict` strips and replaces the phase flag, lines 572-576).
  The night's evaluation config and `bundle_accept`'s also differ by default (2 types vs 13): a night verdict and a ledger
  cell are not the same measurement unless `--types` is set.

**Consequence for claim 3's "the next test is 3-5 iterations in the night loop":** as the loop is configured today, the
sequence would be generated by the phase-3 policy player and judged with the champion's phase critic. That is not the test the
row describes, and it would produce a ~50 % reading that says nothing about a plan.

### 3.7 Minimum iterations and a pre-declared bar

* The recursion needs **one full-plan iteration (r ≈ 1)** to create the world, then **two more** generated by the plan player
  itself before the derivative is meaningful (METHOD 3: a curve, not a level). That is **3 corpora, ~4 with the iteration 0
  probe**, at ~7-9 h each (20k games ≈ 5-6 h on 6-8 threads + pack ≈ 10 min + 3 trios ≈ 6 min + policy ≈ 15 min + guard +
  2×2 500-game cells ≈ 1.5 h). So the plan's first legitimate statement is ~**two to three nights** away, not one. A one-night
  answer can only be "the world is playable" or "the guard passes/fails" — both are instrument statements, not plan statements.
* **Pre-declared bar (single endpoint, decided before iteration 0):**
  1. *Guard (gating, not accepting):* run the champion through the same guard protocol twice → the null L1. Then require
     `d(player, world) ≤ null` on the key phase(s) **and** builds/game and the kept-cards→built conversion within a declared
     band of the world's own values. A mix alone is not a pass.
  2. *Cell (the verdict):* at iteration 3 only, candidate (its own trio, its own phase critic) vs the champion bundle, A/B
     swap, 2 500 per direction, **with two trios per side** (or two policy seeds), interval = the swap's interval *and* the
     across-draw spread reported separately. ACCEPT requires the lower bound > 50 for **both** draws (a conjunction, not a
     best-of, so the false-accept rate does not multiply).
  3. *Derivative:* the iteration-2 → iteration-3 change must be ≥ 0 and the iteration-3 level must beat the champion;
     a flat curve below the champion at iteration 3 is the negative, and it is the only negative that closes the plan.
  4. *Contradiction:* state in advance which measurement would make the agent drop the plan (METHOD 4.5) — e.g. "if the
     mechanism check shows the draft still collapses at iteration 1, the world is not the plan and we stop".

---

## 4. The three cheapest experiments that would most change the plan (d)

Ranked by (decision power) / (cost). Costs assume the machine is generating; all three are read-mostly.

**E1 — the paired single-member swap on the style closure (≈2-3 h, no new games).**
Train **one** rotation member with the deployed recipe (masked; ≈100 s), swap it into the deployed trio in place of `value_1`
(keep `value_2`, `value_3`), and play the pair **both ways**, 2 500 per direction. Repeat with the **unmasked** member (≈100 s
+ 2 cells), and with a copy of the pack whose four plan-code columns are zeroed (the obs files are f16, so it is an in-place
edit of a copied pack, ≈5 min). Three cells, ~3 h.
*Decision it settles:* whether the rotated corpus is stronger at all with the ensemble composition held fixed (METHOD 19's
prescribed design), and separately whether masking and the plan-code shortcut were the 2 points. A lower bound > 50 reopens
L408; ≤ 50 closes it with the recipe *and* the draw held fixed. This is the only version of `style_recheck` that can carry a
closure.
*Why it beats `style_recheck.py`:* the whole-trio swap has a ±3-4-point composition term that the cell's interval does not
contain; swapping one member removes most of it for ~1/3 of the cost.

**E2 — the world-feasibility probe at r = 1.0 (≈4-5 h, 2 000 games).**
`plan_gen.py --prefer-phase 5,1,2 --prefer-phase-rate 1.0 --games 2000 --arms 1` in the **deployment** config (13 types, phase
critic on), then read: (i) the phase mix the world actually produces (is it 5/1/2 cycling? does phase 4 vanish?); (ii) the
kept-cards→built conversion and builds/game (the L417 mechanism check); (iii) the world's own win rate vs SMART (is a
full-plan player playable at all?); (iv) L1(world, champion) — the signal the guard would have to resolve. A 2 000-game corpus
is ~35-45 min with all rows, not 6 h.
*Decision it settles:* whether the plan the doc names is generated by the flag at all (I predict it is not — see §3.1), whether
the world is playable (METHOD 24: measure the component with its learned part off), and the guard's signal-to-noise, which fixes
the guard-games budget. It is METHOD 21's "smallest corpus that exercises the new thing" and it costs 1/10 of a loop
iteration. If the probe shows the world's mix is a 5/1/2 cycle with no phase 4 and a collapsed draft, the pipeline must be
re-specified before any 20k corpus is spent.

**E3 — the phase-critic recipe test, zero new games (≈1 h).**
On an existing 20k pack with `PICK_PHASE` rows, train the phase critic **two ways**: (a) as `train_phase_value.py` does today
(BCE on win, no mask), and (b) as the deployed one was made (`train_value.py --types PICK_PHASE --target margin --names
D:/ares/tmp/names_now.json --drop-prefix cards:in_my_hand_`). Compare held-out AUC/R² and, more importantly, the phase mix of
the **same policy** under each critic via `check_player --phase-search --phase-value-model` (100 games each, ~10 min).
*Decision it settles:* whether the world pipeline's phase critic is the same instrument as the deployed one at all. If (a) and
(b) give materially different phase mixes, then every guard and every plan cell built on (a) is measuring a different critic —
the L416 defect, unfixed, in the one component the plan lives in. It also tells us whether the 18/11 deployed phase critic can
be reproduced at all, which is a precondition for replacing it.

*(Free, and it should be done before any of the above: the exit-code/stale-file guard from §5 items 1-3, and an assert that
`train_policy_ce` actually warm-started. Both are minutes and they remove the class that cost three nights.)*

---

## 5. Where a flag or a correction can silently do nothing (e)

The class: *the command says X, the run does Y, and the log/metrics still say X.* Ordered by the damage it can do to the
current plan.

| # | place | what silently happens | consequence |
|---|---|---|---|
| 1 | `ml/train_policy_ce.py:434` (`if args.prev and warm_start(...)`) with `warm_start` returning `False` at :166/:170 | the head trains **from scratch**; `metrics["prev"]` (:743) and `MODEL_INFO.prev` (:753) still record the parent | a "fine-tune" can be a new model; L410's defect, in the trainer that produced L412/L414, unguarded |
| 2 | `ml/bundle_accept.py:71-77`, `ml/plan_accept.py:59-65`, `ml/night_loop.py:584-590` | `subprocess.run` result is never checked; a missing output **reuses the previous run's json**; a 4 %-failure run counts as complete | a crashed re-run reports the old number; the CI excludes failed games non-randomly |
| 3 | `ml/league_run.py:90-92` | `skip (done)` when `<a>-vs-<b>.json` exists | after retraining a trio, `style_recheck` silently re-uses the old cells (its own `run_cell` call) |
| 4 | `ml/world_run.py:85` | `--phase` default empty ⇒ the guard plays with the **champion's** phase critic | the guard can pass/fail on a plan nobody trained; the docstring's example omits `--phase` |
| 5 | `ml/plan_run.py:95` + `ml/train_phase_value.py` (no `--drop-prefix`) | the world's phase critic is BCE-on-win, unmasked, corpus-fitted z-scales | differs from the deployed phase critic (`margin`, 268 masked columns) in target and inputs — L416's confound, unfixed |
| 6 | `ml/train_phase_value.py:157-160` | `observationHash` copied from a hardcoded reference | a re-ordered same-width encoder would load and misread every feature; the JVM checks size, not hash, against the encoder |
| 7 | `ml/train_all.py:334-376` | `loaded_any` true if **one** type loads; the rest are random; the message still says "warm start" | partial warm starts are indistinguishable from complete ones |
| 8 | `ml/night_loop.py:691` (`--types` default 2 types) vs `bundle_accept`/`plan_accept` (13 types) | generation and measurement default to a non-deployment config | a night verdict is not comparable with a ledger cell (METHOD 16) |
| 9 | `ml/night_loop.py:572-576` | `league_verdict` strips the phase flag and appends the **champion's** phase critic for both seats | any candidate phase critic is invisible in the night's verdict; a plan can never be accepted there |
| 10 | `ml/night_loop.py:975` | `--prev <policy>` is passed without checking the directory exists | `train_policy_ce` then silently starts from scratch (item 1); the test only asserts the flag |
| 11 | `ml/train_value.py:983-988`, :1188 | `--drop-prefix` that matches nothing yields `dropped_columns: 0`; only the metric reveals it | the L416 mask can be absent in a run that claims it (recorded, nothing fails) |
| 12 | `src/.../AgentDecisionService.java:352-359` | `pickPhase` records the choice inside `choose()` (:1218) and *then* applies `heuristicPhase`, returning a different phase | with `noEmptyPhase3`/`phase5Rate` on, the corpus records an action the game did not take — a label/action mismatch in PICK_PHASE |
| 13 | `src/.../PlanCodes.java:14-17`, :108-110 | the plan code is an **observation input** (`planNudges`) and is 0 at deployment | a corpus generated with random codes teaches a shortcut the deployed player cannot use; `world_run`'s guard cannot see it |
| 14 | `ml/plan_gen.py:63` vs `:65` | `--prefer-phase` sets no `planRandom`/`planNudges` while `--plan-nudges` does | the plan is *not* in the observation for the first path and *is* for the second — two incompatible notions of "the world" in one generator |
| 15 | `src/.../OnePlySearch.java:451-575` | the dead-config guard exists (good) but only for tree/pairs/junk/horizon; `phasePlayout` with an empty phase critic is accepted | "phase playout" with the card critics is a different mechanism under the same flag |
| 16 | `ml/night_loop.py:314` | `played_total = chunks_on_disk(out) * chunk`; a partial last chunk is counted as a full one | a restarted generation can report more games than exist; the corpus is silently smaller than the row says |

I want to be fair to the codebase: several of these are already guarded (the `train_all` exit-2 guard, the invariance gate in
`train_value` for masked columns, the `dead`-configuration refusal in `OnePlySearch`, the `swapped` identity test). The pattern
is that the guard is added to the *instance* that failed, in the *place* it failed, and the same instance one file away is left
open. The remedy is mechanical, not clever: every trainer that takes `--prev` returns the number of heads it warm-started and
exits non-zero if it is not all of them; every cell runner deletes the output path before the run and fails on a non-zero exit;
every instrument that claims to use a model asserts the model's identity in the artefact (a path + `weightsSha256` in the
report).

---

## 6. Arithmetic appendix (verified)

| quantity | row's value | recomputation |
|---|---|---|
| L412 estimate se | (from [47.5, 51.9]) | (51.9−47.5)/3.92 = **1.122** |
| L412 mirror se | "2.2" | (51.3−42.6)/3.92 = **2.219** |
| L412 corrected interval | ±4.9 → [47.9, 57.7] | √(1.122²+2.219²) = **2.487** → ±4.87 ✓ |
| L414 per-cell se | "se ~0.7" | (52.8−48.9)/3.92 = **0.995** |
| L414 swap se | — | √(0.995²+0.995²)/2 = **0.704** |
| L414 swap interval | 50.73 [49.3, 52.1] | 0.5073 ± 1.96×0.00704 = **[49.35, 52.11]** ✓ |
| L414 MDE (80 % power) | "excludes any gain above +2.1" | 2.802×0.704 = **1.97**; 90 % = **2.28**. The +2.1 is the *upper confidence bound*, not the MDE — they coincide to 0.1 |
| L414 implied slot bias | "+0.2" | (50.84−50.62)/2 = **+0.11** |
| L408 se | — | (49.8−46.2)/3.92 = **0.918**; a **2.0-point** slot/recipe difference reaches exactly 50.0 |
| L195 masking gain (the L416 correction's own error) | "+1.6 honestly" | 48.925−47.3 = +1.63, but the two intervals [46.7, 51.1] vs [45.1, 49.5] overlap and the difference's se ≈ 1.5 → **the correction is not itself established**; METHOD 29 applies to it too |

---

## 7. Falsifiers (what would make me change a verdict)

* **1 / L408:** E1's paired single-member swap both ways with the mask fixed and a second arm with the plan-code columns
  zeroed. Lower bound > 50 with the composition held fixed ⇒ the closure was wrong, and the row's "masking" explanation was an
  artefact.
* **2 / L412:** a cell run with the stale-file and exit-code guards and a second artefact draw. If the two draws disagree by more
  than the cell's interval, the interval was understated and every swap number needs re-stating.
* **3 / L414:** the 5-link endpoint at 2 500/direction under the generating value, with ≥ 2 seeds. A lower bound > 50 at the end of
  the chain ⇒ the policy axis is a sequence lever after all, and L414 was a null, not a closure.
* **4:** the four classes in §5 fixed, with an end-to-end test that a no-op warm start exits non-zero. If those pass and a
  "fine-tune" still equals its parent's losses to 16 digits, the class is somewhere I did not find.
* **5:** a plan player (trained in the world) that beats the champion; that would show the screen's negative was competence, as
  L418 says — but only after §3.1-3.6 are fixed, otherwise it would show a blend beating/not beating the champion.
* **6 / the pipeline:** E2. If the r=1.0 probe produces the 5/1/2 cycle, no phase 4 and a collapsed draft, the pipeline as
  written cannot test the plan it names, and the instrument must be fixed first (METHOD 27).
