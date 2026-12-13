# Review 32 - 13/12: `docs/PLAN_ZERO.md`, the ZERO seed lineage

Adversarial critic (METHOD 27/28), independent of the plan's author. The plan was read first; the code, the four generator
flags, the running JVM, its log and the corpus on disk were then checked against it; the ledger rows it leans on were read
themselves. Nothing in `PLAN_ZERO.md`, the code or the ledger was edited.

**VERDICT: REFUSED as written.** Not for the idea - the zero-seed axis is the one L724/L726 name as the live one - but
because the seed that is generating is **not the zero** (finding 1), the corpus is not 1282 (2), one of the four rules does
the opposite of what the plan says (4), the basin test has already been measured as uninformative (9), and the flow's cycle
size and trio shape are refused **by the project's own gate** before any game is played (10, 11). Every refusal below names
the edit that would make it signable; the last section names the smallest experiment (~40 minutes) that earns the signature.

---

## A. Is the seed really the owner's zero?

### 1. **The seed is not the zero: the running JVM loads the `2026-11-27_five_it1` player and the one-ply search decides 13 decision types - every one except the build choice, which `buildAlways` intercepts. This is a REFUSAL of the plan's central claim, and of the owner's spec ("no AGENT anywhere in the seed").**

Evidence, all of it from the live process, not from the plan:

- `ml/gen_corpus.py:381` builds the flags from `args.bundle/RUN.json`, and the default bundle is
  `CHAMPION = "D:/ares/bundles/2026-11-27_five_it1"` (`ml/gen_corpus.py:17`). The seed was launched without `--bundle`, so it
  inherited that bundle's **whole** flag set.
- The running command line (PID 25860) carries `-Dares.agent.search=oneply`, `-Dares.agent.models=...five_it1/models/policy`,
  `-Dares.agent.valueModel=.../value_1,value_2,value_3`, `-Dares.agent.valueModel.phase=.../phase`,
  `-Dares.agent.valueModel.mulligan=.../mulligan`.
- `C:/ares/tmp/seed_zero_gen.log:25` - `[POLICY] models=14 from D:\ares\bundles\2026-11-27_five_it1\models/policy`.
  `:30` - `[SEARCH] one-ply on [PICK_PHASE, PICK_CORPORATION, MULLIGAN, DRAFT_CARDS, DISCARD_CARDS, SELL_CARDS,
  SELL_CARDS_LAST_ROUND, STANDARD_ACTION, BUILD_CARD, BUILD_PAYMENT, BUILD_INPUT, PERFORM_BLUE_ACTION, BLUE_INPUT], value
  model .../value_1,...,value_3 (phase pick: .../phase) ... samples=1, phase pick by a round playout`.
  `:35-52` - `searchShare=84%`, 8-21 ms per decision.
- The chain in `AgentDecisionService.choose` (`AgentDecisionService.java:1399-1525`) is search (1505-1507) → policy
  (1509-1512) → `agent.choose` (1513-1515). `OnePlySearch.choose` answers whenever models are loaded and the type is in the
  set (`OnePlySearch.java:1608-1611`); `netsFor` gives the ordinary trio to a non-strong seat (`:987-993`), i.e. to AGENT_R.
  `UniformRandomAgent` is reached **only** when both return -1 - which under this launch is almost never.
- The world agrees: `C:/ares/spl/seed_zero/scores.csv`, 823 games/1 646 seat-rows at 11:20, **mean final score 108.4** (TR 36.9,
  forests 12.8, milestones 4.7, awards 10.6, resources 27.4). The legacy random world measured **74.7** (L727). The seed's
  world is **+45 %** above the random world - and the plan's own PS-0 guard is "within 15 %" (L725 used 95.6 against 85.0).

So the corpus being written is the distribution of the 27/11 self **with its search on**, under four extra menu constraints.
A ladder trained on it learns that player's basin, not the zero's. The plan's sentence "`AGENT_R` ... is the same
absolute-zero behaviour" is false under the flags the tool actually emits, and L727's own summary of the four rules omits this
entirely.

**Correct statement the plan should carry:** "the seed generated on 13/12 11:14-… is `five_it1`-with-search in a
`phase-3-gated`, `buildAlways`, `SP-banned` world; the trainable zero has not yet been generated."

**Falsifier of my finding (it is cheap and I owe it):** a launch whose log shows no `[POLICY]` line, no `[SEARCH]` line, no
`-Dares.agent.valueModel*`, and a mean final score in the random world's band. If such a launch exists (an earlier directory,
another log), the finding is wrong for that run and right only for this one - the *plan* is still wrong, because it does not
specify it and `gen_corpus.py` cannot produce it today.

### 2. **The corpus is 1256-wide, not 1282. "RANDOM decisions in the 1282 architecture" is false.**

`ObservationLayout.VERSION` defaults to `"2026-01"` (`ObservationLayout.java:23`: 1256 columns, `:16-18`), and the seed's
command sets no `-Dares.obs.layout`. The log says it in one word: `[SEARCH] ... obs 1256, hash 99e231bd30b9cf8e`
(`seed_zero_gen.log:30`). The served champion is **1282** (`bb5a02d3…`, 2026-12a, L688/WHAT_IS_TRUE). A from-scratch lineage on
1256 must be remapped (or the champion remapped down) before any mirror - a shape difference `cell_design`/`comparable.py`
refuse unless declared (METHOD 32/33), and one more reason the "zero's flow" as written cannot be compared with the champion
without an undeclared shape change. The plan's line "1282 obs + candidates + the chosen" is simply not what is on disk.

**Falsifier:** a `recipe.json`/log of the seed with `layout=2026-12a` and `obs 1282`.

### 3. **`buildAlways` bites - but it does not randomise the build, it makes it deterministic, and it is the only type the search does not decide. Claim 2 as written is wrong.**

`AgentDecisionService.buildCard` (`:1133-1145`) returns the **first non-stop candidate** before `choose()` is ever called, so
with `-Dares.agent.buildAlways=true` the seed builds *whatever the menu lists first* every time it can afford anything - not a
uniform draw over the affordable builds. That is defensible as a generator ("never decline an affordable build"), but it has two
consequences the plan does not state: (a) the corpus's `BUILD_CARD` label is near-constant (index 0 of the menu), so a policy
trained on the seed learns "take the first offer", not a build decision; (b) the BUILD_CARD rows are the one type the five_it1
search does not decide, so the seed's "builds" are the only zero-like part of an otherwise trained world - an accident, not a
design.

**Falsifier:** a `BUILD_CARD` chosen-index histogram from the seed's first chunk showing a spread; or a `buildAlways` path that
randomises among the affordable candidates (`ScopedRandom`), which is the edit I would sign.

### 4. **`-Dares.random.spMinMc=51` is compared against a NORMALISED column: the paid standard projects are removed from every phase-3 menu at every MC. The owner's "only with money > 50" is not implemented - it is "never".** This is the L410/L412/L416 class exactly.

`UniformRandomAgent.java:50-57` reads `observation()[names().indexOf("mc")]` and compares it with
`RandomConstraints.SP_MIN_MC` (51, `RandomConstraints.java:22`). The observation is normalised
(`ObservationBuilder.java:491` → `AdvancedAiDataCollectionService.collectDataInto` → `normalize`, `:135-136`: `value / max`
when `max > 1`). The `mc` column is `PlayerIncomesFeature`'s ninth value (`:28`), base index `61 + 14 + 8 = 83`
(`CompleteTableEncoder.java:25-41`, `PhaseUpgradeFeature`: 14 names, `MilestonesAwardsFeature`: 58 names), kept at rank 83
(`src/main/resources/observation/v3_mask.json`, `83 in keep`, `keep.index(83) = 83`), and its scale is
`NORMALIZATION_VECTOR[83] = 393.0` (`AiConstants.java:57`; verified by extracting the array: indices 83/84/85 = 393.0/83.0/200.0).
So `observation[83] = mc / 393 ∈ [0,1]`, and `mc < 51` is true on **every** row of every game.

Consequences: the seed never buys an ocean, a forest, a temperature step or an infrastructure standard project, at any MC.
The five removed ids are `SP_OCEAN..SP_INFRASTRUCTURE_HEAT` (`StandardActionDecisions.java:39-43`, `UniformRandomAgent:65-71`);
the free conversions (`PLANT_FOREST`, `INCREASE_TEMPERATURE`, `INCREASE_INFRASTRUCTURE_*`) survive, so the plan's "the random
keeps the organic conversions" is true - but its parenthetical "The early game is <50 -> the projects are deferred" is false:
there is no late game in which they come back.

Two more quiet facts about this flag: it is **not** gated by `RandomConstraints.applies` (which is RANDOM-only, `:31-37`), so
setting it changes AGENT/AGENT_V2 too - a generator flag that reaches the deployed path if anyone copies the launch; and
`names().indexOf("mc")` returning -1 would silently disable the whole filter (the `mcIndex >= 0` guard sets
`Float.MAX_VALUE`), which is the same no-op class with the opposite sign. The correct comparison is
`observation[i] * ObservationBuilder.scales()[i]` (or `player.getMc()`), and a startup failure when `spMinMc > 0` and the
index is missing.

**Falsifier:** a STANDARD_ACTION row from the seed with `mc/393 > 51` - impossible; or a `mc` column whose scale is 1.0 -
false (`AiConstants` index 83 = 393.0, and `ObservationBuilder.scales()` is the same vector).

### 5. **`phase3MinActive=99` does bite (claim 1 is true), but the plan's expected phase-3 rate is wrong and its named instrument cannot see the dummy.**

The gate is in `PickPhaseDecisions.java:53/68-70` (`ares.agent.phase3MinActive`, the AGENT path, which AGENT_R takes via
`isAgent()` in `AiPickPhaseTurn.java:66-69`): phase 3 is removed from the menu when fewer than 99 blue actions are activatable,
i.e. always. So both seats never *pick* 3. ✔

The dummy then plays it - and by construction at **1 round in 5, exactly**: `MarsGame.updateDummyHand` (`:401-411`) refills a
pool of 1..5, shuffles, and pops **one per round**, and `StateTransitionService.java:205-206` adds exactly
`getCurrentDummyHand()` to the picked set. Over every five rounds the dummy calls each phase once. The seed's phase-3
**resolution** rate is therefore ≈ 20 % of rounds, not the plan's "~5-10 %". If PS-0 is pre-registered at 5-10 %, a correct
seed reads as a failure, and an incorrect one (a leak of the search's phase-3 habits) would look right.

And the plan's instrument for this does not exist: `ml/phase_mix.py:25-26,30-47` averages `extra:my_previous_phase_*` and
`extra:opponent_previous_phase_*` - the **seats' own picks**, which are 0 % for phase 3 by construction. It cannot report the
dummy's share at all. The measurable quantity is the resolved phase of the round (`ctx:current_phase_3` / the state census),
and the numbers a PS-0 should state are: seats' pick mix (3 = 0 %), resolved-phase mix (3 ≈ 20 %), and the phase-3 menu's
decision count per game.

**Falsifier:** a resolved-phase histogram from the first seed chunk whose phase-3 share is 5-10 % - it would mean the pool is
not cycling as read, and I would want to see the code path that does it.

### 6. **Claim 3 (`PERFORM_BLUE_ACTION` act-over-stop) is a real rule in the wrong layer, and inert under the current launch.**

`UniformRandomAgent.java:33-38` has treated `PERFORM_BLUE_ACTION` as act-over-stop since 27/11 (its own docblock, `:16-25`), so
"added to the act-over-stop list" is a description of pre-existing code, not new work. And because the one-ply search answers
`PERFORM_BLUE_ACTION` (`[SEARCH]` line 30), the `UniformRandomAgent` rule does not run at all in this seed. It would bite in a
correct zero launch - which is the launch the plan should have specified.

### 7. The seed's own pipeline carries a `METHOD 14.6` warning worth recording

`seed_zero_gen.log:31`: `[WARN] critics were trained on DIFFERENT observation layouts: {99e231bd…=[value, value, value, phase],
bc449b7086b0736d=[mulligan]} - a brick whose hash is not the majority one reads shifted columns`. In a zero launch this
disappears with the models; it is evidence for how easily a launch inherits things it did not choose.

---

## B. Is 20 000 games the right seed volume, and is the corpus usable?

### 8. **20 000 is defensible, but not for the reason the plan gives - and the plan should stop calling it a basin parameter.**

The measurable binding facts are rows and the gate, not the basin: at cap 16 a game holds ~173-190 rows (`seed_zero_gen.log`,
91 085 rows / 526 games), and the phase rows land at ~16/game → **~320 000 `PICK_PHASE` rows for 20 000 games**, against the
champion's phase brick's 214 131 (L639) - the seed is big enough to train the brick that matters on rows the champion's own
corpus no longer has. It also clears the gate's volume bar (18 000, finding 11) by 2 000. A smaller seed (5-10k) fails the gate
outright and starves the phase critic; a larger one (40k) buys R2 nothing (L668: 5k/10k/20k = 0.5543/0.5540/0.5619) and doubles
the disk. So: **20 000 is the right size for a different reason than the plan's** - and the answer to "would a smaller or larger
seed change the basin" is **neither: volume changes the estimator's noise, the flags set the basin**. The plan's PS-1 conflates
the two.

### 9. **PS-1's L1 does not test a basin. The record has already measured the phase mix as an explanation and found none - L552 is that row, and it is the plan's own instrument family.**

- L552 (`2026-12-07_buildworld`): "the **corpus's phase mix is dead as an explanation** - the two corpora with the nearest
  mixes (0.236/0.455 against 0.244/0.452) produced **+2.3 and -2.2**, a 4.5-point spread with nothing in the mix to predict
  it ... six draws spanning -2.2..+3.1 and **no identified covariate**".
- L535: the mix that paid **nothing** (49.0 %) sat at **L1 0.109** from the player's own play; the mix that paid **+2.3** sat
  at 0.259 - the ordering is not even monotone in L1 (`NOW.md`, 07/12 table).
- There is **no measured noise floor for L1 anywhere** in the record. "Above the trainer-seed noise floor" names a number the
  project has never taken.

So `L1 >= 0.10` would be passed by a *search-driven* seed trivially (finding 1) and by a correct seed for reasons that do not
predict a gain. Review 31's retraction is respected in *form* (a mix instrument, not AUC) and violated in *substance* (a mix
statistic used as a predictor the record has falsified).

**What the pre-screen should be** (all cheap, all from the corpus already on disk):

1. **zero-check**: mean final score / median rounds inside the legacy random world's band (74.7 ± 15 %), and phase-3 resolved
   ≈ 20 %, seats' phase-3 picks = 0 %;
2. **behaviour**: the decision mix (builds per round, standard-action take-rate split by MC band, blue activations, draft
   declines) - the "state/decision mix" Review 31 names as the novelty instrument;
3. **sanity (METHOD 15)**: the cycle-1 player 200 games vs RANDOM within 5 points of its own class, and a ladder anchor so the
   zero is known to be a zero;
4. only then the ladder. L1 may be *reported*; it may not be the bar.

**Falsifier:** an L1-vs-cell scatter over the six corpora of L552 with a monotone relation, or a measured L1 noise floor from
two seeds of one corpus, would restore PS-1 as written.

---

## C. Is the from-scratch flow (3 cycles, 12k each) plausible?

### 10. **No: 12 000 games per cycle is under the only volume curve the record has measured ON PLAY, and under the gate's own bar. L415 and L672 say the recipe is not the lever, and the plan reads them as if they supported a 3-cycle ladder.**

- L676 (the controlled pair): same recipe, same width, same seed, **2 000 games → 24.7-25.5 % in the mirror, 20 000 (any
  world) → 36.29 %, 40 000 (the champion itself) → 50 %**; "volume, not the generator's strength, is what the number follows,
  and the volume axis must be reopened **on play**, not on R2". A 12 000-game cycle sits between the 2k and 20k points.
- L415: the from-scratch policy recipe **loses** (47.0 vs 49.9). The plan cites it as "a risk" and answers with "the ladder is
  the mechanism" - but the ladder's own prior is L617: `+1.45, +0.86, -0.17/-0.03`, i.e. **two laps then flat**, measured on a
  12 000-game corpus written by a 65.8 % player. From a zero the first links have to climb ~40 points of NETWORK level, and
  nothing in the record has ever climbed more than a few points per link.
- L672 is a statement about the **training recipe** (seed spread 0.0098, every knob inside it) - not about the corpus size.
  The plan uses it to fix the recipe (right) and then reads "the data is the only variable" as if more cycles were free.

**Smallest change that makes it plausible:** cycles at **≥18 000 games** (see 11), **cumulative** (cycle k trains on the seed +
cycles 2..k, so the volume grows 20k → 38k → 56k and cycle 3 lands at L676's `40 000 → 50 %` point), the trio from **three
distinct corpora** (12), and a **pre-registered derivative with a stop rule**: cycle k must beat cycle k-1 by more than the seed
spread (L560: 2.76 over four seeds; L173: 7-9 between trios) or the line hands over. The plan has an endpoint bar and no stop
rule; RULE ZERO requires the hand-over to be named in advance, not at the end of night 2.

**Cost, priced:** 18-20k games at the zero's rate (the search is 84 % of the decision time today; a model-free launch should run
several times faster - measure it, do not assume), ~30-40 GB of raw per cycle, one pack per cycle (~0.8× raw, L521's
`data/plancond2` 19.3 GiB for 12 000), 6 trainings per cycle, one 8 000-game mirror (~1.5-2 h). Three cycles is **~1.5-2 nights
of wall clock** - the plan's estimate is right; what it does not price is the **disk** (E) and the retrainings it can skip (F).

### 11. **The plan's cycle size and trio shape are refused by `ml/comparable.py` before any game is played. This is executable, not an opinion.**

- Volume: `VOLUME_SHARE = 0.9` against `CHAMPION_BRICKS["value"]["games"] = 20000` (`comparable.py:34,52`), bar = **18 000**
  (`:323-324`); "a full warm start counts only its own games". A from-scratch trio at 12 000 games fails every slot row.
- Trio shape: `require_distinct_corpora` **refuses** exactly what the plan specifies - "three seeds of one corpus satisfy the
  count ... a member that shares its corpus with another adds a seed, not a sample (L438/L444)" (`:277-302`). The shapes the
  gate allows are (a) one model **copied** three times (the served deploy shape, L682/L684/L669) or (b) three **distinct
  corpora**. "The trio (3 seeds)" per cycle is refused.
- Quality: `bar = 0.6557 - 0.05 = 0.6057` R2 on the candidate's own rows (`:33-40,312`). Nothing in the plan says the
  from-scratch trio will read that on a random world; L672's champion-recipe members read ~0.55 on a 1282 pack. If the cycle-1
  trio lands below 0.606, the gate refuses the bundle and the ladder has no player to evaluate. **Run `ml/comparable.py` on the
  cycle-1 trio before the cell** - it is minutes and it is the plan's missing pre-screen.

**Falsifier:** `ml/comparable.py` on the cycle-1 trio exiting 0 with 12 000-game provenance and three seeds of one corpus - it
cannot today, by the code above.

---

## D. Is the evaluation honest?

### 12. **The runner must be named, because `bundle_accept.py` gives ONE value trio to BOTH seats: the plan's "the A/B swap, 4 000/direction, both seats" would silently measure the policy only.**

`bundle_accept.py:96-104` passes `-Dares.agent.valueModel={value}` (one trio, shared) and `--mode compare --a AGENT --b
AGENT_V2`; its own note (`:138-142`) says "ONE value/model set for both seats here; a cell that needs each side's own critics
must use `ml/league_run.py --axis bundle`". The candidate here differs from the champion in value trio + phase + mulligan +
policy, so the instrument is `league_run`/`league_eval` (METHOD 32: a shape difference declared or refused). A plan that does
not name the runner can be executed with the wrong one and read as a null (the L481/L478 pattern).

### 13. **The bar is arithmetically coherent and statistically weak; and "both seats >= 50" is the wrong clause.**

- Arithmetic: 4 000/direction = 8 000 pooled, SE ≈ 0.53 (L703), 95 % CI ≈ ±1.04. `52.5 with CI low > 50.5` is internally
  consistent (52.5 − 1.04 = 51.46 > 50.5) - the bar is not broken.
- Power: against a **true +2.5** (the effect the plan hopes for) the acceptance probability is ≈ 50 %; against a true +1.5 it is
  ~15 %. A bar set at the hoped-for effect is a coin flip on the success it is meant to detect. Say so in the plan.
- Composition: the comparison's noise is not only the cell's. Four **seeds of one corpus** span **2.76** (L560) and four
  **trios of identical nets** span **42.2-50.9** (L173/L204, METHOD 19: "report a critic's number as a distribution over at
  least two or three trios"). A single trio draw cannot support a claim about the **flow** ("the from-scratch reaches parity"),
  only about the bundle that ships. If the scientific claim is wanted, the plan must quote the spread over ≥3 draws (k=3-seed
  mean, L557/L560) - and note that this pulls against finding 11's distinct-corpus rule.
- "Both seats >= 50": in an A/B swap the two readings are **directions**, not seats, and L718 measured a forward of **+2.3**
  that was pure **seat** effect, cancelled only by the swap (METHOD 29.2). A per-direction floor reintroduces the seat bias as a
  bar and fails a true +1 player about half the time (per-direction SE ≈ 0.79). The correct phrasing is: **pooled swap ≥ 52.5
  with CI low > 50.5** as the verdict, the two directions and the mirror's seat bias as **diagnostics**, and per-seat rates only
  if the readout actually records them.

### 14. **The "shape signature" is a wish-list, not a pre-registered signature.**

"The phase mix, the builds, the channel" carries no numbers, no direction, no threshold, and no rule for a mix that moves the
"wrong" way. The project's own signed plans pre-register the arm, the bar and the kill (PLAN_PHASE_Q: `N=100`, `T`, the
clustered bars; the end-game plan: `R=0.5`, the winsorised margin). What must be written before the cell, from instruments
that exist (`ml/phase_mix.py` for the seats, the resolved-phase census for the dummy, `scores.csv` for the channel mix, the
pack's chosen-index histogram for builds): e.g. *phase-3 pick rate ≤ 5 % ours; resolved phase 3 ≈ 20 %; standard-action paid-SP
take-rate > 0 above 60 MC; builds/round ≥ the seed's; the TR/forests/awards share of the score within ±5 of the seed's* - and
the stated consequence if the win rate is flat while the mix moves (the plan has that half: report, do not ship).

### 15. The deploy gate is right; keep it exactly as it is

Two independent 16 000-game arms vs NETWORK (700/701), unpaired, ≥ 67.0, the league clean - this matches L574/L703 and the
served level of 65.83 (L693) with the 1-point resolution at 16 000. No change requested. One note: `docs/WHAT_IS_TRUE.md` says
the bar is 66.6 (L627) while the recent plans use 67.0; say which, once, in the plan.

---

## E. The disk

### 16. **The plan has a sentence where it needs a sequence. With 101 GiB free and the peak being `seed pack + cycle raw + cycle pack`, the flow does not fit unless the order is written down and enforced.**

Facts: `C:` has 101.0 GiB free now (measured 11:19). The seed is budgeted at 2.2 MB/game (its own `recipe.json`) = **44 GiB**
for 20 000, and the plan's own estimate is ~64 GB; a pack is ~0.8× the raw (L521: `data/plancond2` 19.3 GiB raw for 12 000).
Rule 7 (AGENTS) makes the seed raw **PROVENANCE** the moment cycle 1's bricks are trained on it - it must stay until the pack
exists and the pack must stay **forever**; the raw may die at pack time. But `pack_dataset` needs the raw **and** writes the
pack while the raw is still there: peak = raw + pack ≈ 44 + 35 = **79 GiB** before the deletion, and then the next cycle's raw
(40 GiB) plus two packs (70 GiB) = **110 GiB** - it does not fit with a 25 GiB floor.

What the plan must say, in one line per object: the seed pack = **PROVENANCE** (never deleted); the seed raw = **deleted at pack
time**; each cycle's raw = deleted at pack time; the cycle packs = PROVENANCE while the lineage lives; any mix =
deleted when its member exists (L521); and `py -3 ml/disk_audit.py` printed **before** cycle 2 starts, not after a refusal.
`disk_audit.py` also needs to learn the new pack's class, or it will propose deleting the lineage's own provenance.

**Falsifier:** a `disk_audit.py --apply` dry run at the plan's stated schedule that never drops below the 25 GiB floor.

---

## F. What the plan does not say that will bite

### 17. The phase critic of cycle 1 has never seen phase 3 as a candidate - the lineage's own axis is untrained in the first brick

`PickPhaseDecisions.build` removes phase 3 from the **menu**, so every `PICK_PHASE` row in the seed has four candidates and
the phase-3 label does not exist. Cycle 1's phase critic is then trained on a decision space in which the choice the lineage
exists to test (L726: defer or call the expensive phase) is absent. Cycle 2 puts it back ("the seed's rules off"), and the only
input pricing it is the phase critic's/playout's untrained score. That is not fatal - a ladder is allowed to start narrow - but
it must be **stated**, and the cycle-2 corpus must be checked for phase-3 picks before the cycle-2 phase critic is judged: if
the player never picks 3, cycle 2 is the same world with a different name and the ladder stalls on the axis it was built for.

### 18. **Every corpus in the flow is symmetric, and L676 names CONTRAST as the one untested variable**

The seed is `AGENT_R:AGENT_R`; the plan's later cycles are "player1" and "player2" - read as `player_k:player_k`. L676:
"every corpus on disk has ONE policy on both seats, and the champion's working trio was trained on a **mixture** of worlds
(`planmix` = a world + own-play), so the untested variable is **CONTRAST**". The plan reproduces the symmetric shape three times
and then asks the trio to close a 14-point mirror gap (L673) that the record attributes partly to exactly that. **Smallest fix:
one of the three cycles generates with the previous cycle's player on the other seat** (`gen_corpus.py --opponent-bundle`, still
self-play, already supported and refused for AGENT_V2 seats only by a flag check) - one parameter in a corpus the plan is
already paying for.

### 19. The mulligan is trained three times on a brick whose target is noise

L496: the mulligan's AUC ceiling is **0.554-0.558** across three packs (0.5543 `it3`, 0.5516 `planmix`, 0.5580 `fresh20k`), and
the deployed decision works only through the `junkGate` rule comparing two adjacent states. The plan's "the mulligan" per cycle
is three trainings on a target the record measured as a coin flip. Train it once, from the cycle-1 pack, and carry it; spend
the third training on the corpora instead. (Not a refusal - a cost the plan should own.)

### 20. The pick-phase decisions, the corporation, and the cap

`PICK_CORPORATION` is one of the 13 searched types and a recorded decision; the plan never says whether the corporation choice
is retrained (it is a policy head, and the champion's policy covers it) or left inherited - which matters, because "from
scratch" that inherits nothing must also re-learn the corporation, and an untrained corporation head loses games before the
ladder starts. Say it. Likewise `DRAFT_CARDS` and `DISCARD_CARDS` are in the search's type list and in the corpus; they are
neither named in the plan's retrain list nor excluded.

### 21. The cap-16 mix: `PICK_PHASE` is the only type the cap binds much

A game makes ~23 phase picks and ~176-190 rows total; at cap 16 the `PICK_PHASE` type loses ~30 % of its rows and every other
type sits well below the cap, so the corpus's composition is not "one row per decision" but "16 phase rows + every other
type". That is exactly the shape L639 measured as worth +2.3 of coverage - good - but the plan quotes the row count as if it
were a decision count, and the value/policy will see a phase-heavy corpus. Report the per-type counts in PS-0 (one command,
`pack_dataset`'s manifest), not the total.

---

## The one number

**The seed's mean final score is 108.4 over 823 games (`C:/ares/spl/seed_zero/scores.csv`, 11:20) against the legacy random
world's 74.7 (L727) - +45 %, where the plan's own sanity guard is 15 % (L725).** That single number says the announcement's
premise - "absolute zero" - is not what is being generated, and it costs one `csv` sum to check. The second number, if the
first is fixed: **12 000 < 18 000**, the gate's per-slot volume bar (`comparable.py:52,323`), which refuses the flow's cycle
size before any game is played.

---

## What I refuse

1. **The plan as written**, on A: the seed is not the zero (1), is 1256 not 1282 (2), and rule 4 does the opposite of its
   sentence (4). A ladder from this corpus is a statement about `five_it1`-under-search, and every row it produces - including
   PS-0, PS-1 and "the zero's strength" - would have to be retracted as a statement about the wrong world.
2. **PS-1 as the premise test** (9): the phase mix is measured dead (L552), L1 0.109 paid nothing (L535), and no L1 noise floor
   exists. The premise needs a zero-check, a decision-mix table and a METHOD-15 sanity, not a distance.
3. **"The trio (3 seeds)" per cycle** (11): refused by `require_distinct_corpora`, and the volume bar refuses 12k.
4. **"Both seats >= 50"** as a bar (13): it is a per-direction floor on a design whose whole point is to cancel the seat.
5. **The un-numbered "shape signature"** (14): a post-hoc story until it is pre-registered with numbers and a consequence.
6. **A flow with no stop rule** (10): METHOD 3 gates the derivative; RULE ZERO requires the hand-over to be named before the
   spend, not after night 2.

## What I sign - the exact conditions

**S1 (the precondition, ~40 minutes, the smallest experiment that earns this signature).** A `gen_corpus` path that emits the
**zero**: no `-Dares.agent.search*`, no `-Dares.agent.models/valueModel/valueModel.phase/valueModel.mulligan`, and
`-Dares.obs.layout=2026-12a` **explicit**; keep `buildAlways=true`, `phase3MinActive=99`, and `spMinMc` **only if** the
comparison is fixed to raw MC by `ObservationBuilder.scales()`, with a startup failure when `spMinMc > 0` and the `mc` index
is missing. Run **200 games** and read, in this order:

- the log: **no** `[SEARCH]` line, no `[POLICY] models=` line (a generator run with no models must say so), `layout=2026-12a`,
  `obs 1282`;
- `scores.csv`: mean final score in **63-86** (74.7 ± 15 %), median rounds printed;
- `ml/phase_mix.py`: seats' phase-3 pick rate **0.0 %**; the resolved-phase census: phase 3 ≈ **20 %** of rounds;
- the STANDARD_ACTION take-rate by MC band: **paid SPs offered and taken above 60 MC** (proves rule 4 now exists), and zero
  above the floor below 50 MC;
- `BUILD_CARD` chosen-index histogram: read it and declare it - `buildAlways` should make it a single index, and then the
  policy head trained on the seed learns "the first offer", which the plan must say out loud or replace with a random draw
  among the affordable candidates;
- rows/game and the per-type counts (the cap-16 mix of 21).

If any of those fails, the seed is not a seed and the plan is not signable. This smoke is 200 games of a search-free JVM -
minutes, and cheaper than the 18 missing games of the current run.

**S2 (the seed, re-run).** 20 000 games at 2026-12a, recipe archived, the `[CONFIG]` block next to the ledger row; the four
rules as S1; PS-0 as **the six numbers of S1** (not "coherent with a random world"). The old seed directory is **deleted**, not
packed - its finding is the row, and the ledger's `foreign_output` guard (L727) already exists for exactly this.

**S3 (the flow).** Cycles at **≥18 000 games, cumulative** (seed + cycles 2..k), **three distinct corpora** or the copy shape for
the trio, `ml/comparable.py` on every cycle's trio **before** its cell (the missing pre-screen), the runner named
(`league_run --axis bundle`, not `bundle_accept`), **one asymmetric cycle** (18), the mulligan trained once (19), and a
**pre-registered derivative with a stop rule**: cycle k must beat cycle k-1 by more than the seed spread (quote it; L560's 2.76
is the last measured one) or the line hands the search to the next attempt, which must be named in the plan. The final bar:
pooled swap **≥ 52.5 with CI low > 50.5** at 8 000, directions as diagnostics, the signature pre-registered, the deploy gate
unchanged (two 16 000 arms, ≥ 67.0).

**S4 (the disk).** The retention sequence of E in one table, `disk_audit.py` run and printed at each pack step, the seed pack
classified PROVENANCE, nothing new on D:, the 25 GiB floor respected by `gen_corpus`'s preflight.

**SIGNED: the zero-seed axis (L724/L726), the ladder as the mechanism, the seed as the lineage's PROVENANCE, the 52.5/50.5 bar,
the deploy gate. REFUSED: this seed (wrong player, wrong width, one rule inverted), PS-1 as the premise test, the 12k cycle, the
3-seed trio, the per-direction bar, and a signature without numbers. RULE ZERO: the refusal is about the instrument, not the
idea - the zero's own lineage remains the live line, and the next attempt after a failed ladder is the one the plan must name
before the spend: the asymmetric corpus, or the phase-3 menu that the seed's own gate deletes.**
