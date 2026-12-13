# Review 35 - 13/12, round 4: the champion's recipe, decomposed and applied

Adversarial critic (METHOD 27/28), round 4. Read: `docs/CHAMPION_RECIPE.md`, `docs/CHAMPION_RECIPE_Coplan.md`, the champion's
brick metrics (`D:/ares/bundles/2026-12-07_phaseworld4/models/*/train_metrics.json`), the ten `C:/ares/pack/nocode/rot0..9`
manifests, `ml/rot_gen.py`, `C:/ares/tmp/rot_sets.json`, `ml/gen_corpus.py`, `ml/train_value.py`, `ml/train_policy_ce.py`,
`ml/comparable.py`, `ml/pack_merge.py`, `C:/ares/runs/zero_cycle{1,2,3}/*/train_metrics.json`,
`C:/ares/pack/cycle{2,3}/manifest.json` and `scores.csv`, the logs `C:/ares/tmp/cycle{2,3,4}_gen.log` and
`champ1282_gen.log`, the live cycle-4 JVM, and rows 732-738. **One measurement of my own is added** and it decides (B): a
12-game generation with `--prefer-cards` on the current code, plus a read of the plan-code column in the champion's own
rotation corpus.

**VERDICT, three parts.**

1. **The plan's shape is right and cycle 4 can run** - the co-planner's ten corrections hold where I could check them, the
   three-game-disjoint trio is the correct fix, and the order (corpus -> pack -> bricks -> gate -> profile -> cell) is the
   record's. I sign the doc's decomposition with the co-planner's corrections; I refuse three of the plan's own items (the
   rotation's premise, the junkMargin's derivation, the nesting row's feasibility) and attach three conditions to the cell
   (the absolute readout, the seat filter, the mulligan).
2. **Cycle 5's entire premise is false in the artefact: the champion's slot 3 was never a card-practice rotation.** The ten
   `nocode/rotN` corpora carry **plan code 0 in every row** (measured below), have **no recipe**, and were packed **without
   candidates** - so the champion's `value_3` is a member trained on ten ordinary 2 000-game self-play corpora. The rotation
   *mechanism* works today (12-game probe: 14 distinct plan codes, `policyForced 25`), so the idea is not dead - it is
   **unproven, never run**, and it needs a 12-game pre-screen before 20 000 games.
3. **The cycle-4 verdict instrument is non-transitive and its corpus's policy cannot be filtered.** 72.2 % in the mirror
   against 49.4 % against the anchor (row 737), and `SelfPlayRunner:173` swaps the two players' seats randomly every game, so
   an asymmetric corpus's rows cannot be separated by `--seat` (verified on cycle 3's own `scores.csv`): the policy is the
   average of the two players, as `train_policy_ce`'s own help warns. Cycle 4 must add an absolute readout (the served
   champion) or its bar will be met for a reason that is not strength.

---

## A. The trio: is {c2, c3+top-up, c4} the right shape, and is the top-up honest?

### A1. The shape is right, and the gate it bypasses is the one both documents name - verified

`{c2, c3t, c4}` are three game-disjoint cycles: c2 = 18 000 games from `zero_cycle1` (`cycle2/manifest.json`
`recipe.generator = C:\ares\bundles\zero_cycle1`, `opponent_bundle = ""`), c3 = 17 941 from `zero_cycle2` vs `zero_cycle1`
(seed 3201), c4 = 18 000 from `zero_cycle3` vs `zero_cycle2` (seed 4201, live). No game appears twice. The co-planner's
correction #3 is right and the gate is the defect: `comparable.py:294-338` compares the members' `data` **path strings**, so
`seed_zero`, `seed_c2` (38 000) and `seed_c2_c3` (55 941) passed as "three distinct corpora" while each member is fully
contained in the next (20 000 ⊂ 38 000 ⊂ 55 941: the smallest is 53 % of the middle and 36 % of the largest, and the middle
is 68 % of the largest). **Signed.**

### A2. The 500-game top-up is honest if declared - and the 59-game waiver is equally honest, at zero cost

Facts: c3 stopped at **17 941** of 18 000 with `stoppedReason: DISK_LOW` (`cycle3_gen.log`, 36 chunks) - an instrument
event, not a plan. The bar is 18 000 because no port is declared (`comparable.py:358-359`, `0.9 x 20 000`), so c3 misses by
**59 games = 0.33 %**.

The top-up as proposed (same generator `zero_cycle2`, same opponent `zero_cycle1`, `--set ares.agent.sell=false`, seed 3801)
is the *same world*: same recipe fields as `cycle3/manifest.json` except the seed, so it is **not volume laundering** - it is a
redraw of the same distribution, which is what the bar's purpose ("not a subset sold as a sample", L438/L444) asks for. It
adds 2.8 % of evidence and changes nothing measurable (L668). Two conditions: (i) the top-up's `recipe.set` must carry
`sell=false` (c3's does: `set: ['ares.agent.sell=false']` in its manifest - match it exactly), and (ii) the merge
`cycle3t = cycle3 + cycle3_topup` creates a fourth path, which is fine for the distinctness row but is exactly the kind of
path that hides the nesting the plan is trying to end (D).

The cheaper alternative is a **declared waiver of 59 games** in the gate's volume row, with the `DISK_LOW` log as the
evidence. Either is honest; the top-up costs ~90 s of generation, 1.1 GiB of raw and a 10.8 GiB merge; the waiver costs one
line. I do not care which; I care that the plan says *why* the number is 18 000 rather than treating it as a physical
constant.

**Falsifier for the top-up:** train one member on `cycle3` and one on `cycle3t` with the same seed and recipe; if their
`val_r2`/`val_loss` differ by more than the training-seed null, the 500 games were a treatment, not a top-up. (A one-line
check on the two `train_metrics.json`.)

### A3. **v_c2 as slot 1 is the champion's *pattern* without its *compatibility*: it is a pre-economy member, and it will pull the card channel down.**

The co-planner reuses `C:/ares/runs/zero_cycle2/v_c2` (data `cycle2`, 18 000, R2 0.6388) because "reusing an older member is
the champion's own pattern" (L656: `it2` carried through five bundles). The citation is right and the condition is not met:
the champion's carried member sat inside a **mixture of same-era worlds** (planmix = the conditional world + it3, all of the
same playing style), whereas `v_c2` was trained on the **sold-hand world**: cycle 2's channels were cards **3.2**,
resources **2.5** against cycle 3's **5.9** and **8.5** (row 737). A value member trained where the player sells its hand has
learned that cards are cheap; putting it in a trio whose job is to grow the card channel means one third of the ensemble's
mean logit is priced by the world the lineage is trying to leave. The champion never carried a member from a world with a
*contradicting behaviour rule*.

**What I sign instead:** the only three-game-disjoint shape available at cycle 4 is `{c2, c3t, c4}`, so the question is not
whether to use `v_c2` but how to price its era. Keep it **and declare it as a contrast member**, with two checks before the
cell: (i) the pairwise prediction correlation and the per-member **mean prediction on card-rich states** (BUILD_CARD rows
with a card in hand) - if v_c2's mean is an outlier by more than the other two members' spread, one third of the ensemble
is pricing from the world the lineage is leaving; (ii) signature clause 4 (the card+resource channel from the 200-game
profile) as the outcome check. If the bias shows, the alternative is a **two-era trio plus a third corpus from a different
kind** (the rotation or a world - cycle 5's ingredients), not dropping c2 for a second seed of c4, which the distinctness
rule refuses.

**Falsifier:** v_c2's mean prediction on card-rich BUILD_CARD rows is within the spread of the other two members'
predictions - then the era difference does not show as a price difference and the member is safe.

---

## B. The rotation: the champion's slot-3 recipe never ran

### B1. The artefact says the champion's rotation is ten ordinary corpora - plan code 0 in every row

The claim under review (both documents): the champion's `value_3` is a **card-practice rotation** - 10 arms × 2 000 games,
each `--prefer-cards` on a disjoint set of the least-practised cards. What the ten packs contain:

| check | artefact | result |
|---|---|---|
| the recipe | `C:/ares/pack/nocode/rot{0..9}/manifest.json` | **no recipe at all** (`recipe` absent: no games, matchups, `prefer_cards`, generator) |
| the chosen action | the packs were built **without `--candidates`** | the BUILD_CARD rows carry `obs, outcome, margin, game, keep, seat, context, round, step` - **no `chosen`, no `ids`** - so no behavioural question can be asked of them |
| the plan code | `plan:my_code_bit_*` (columns 1252-1255 of the 1256 layout, `ObservationBuilder:675` writes `PlanCodes.code(player)`) | **0 in 100 % of rows** - measured on rot0, rot3, rot7, 16 000 BUILD_CARD rows each: one code, `0`, on both seats |
| the arm sets | `C:/ares/tmp/rot_sets.json` | 10 disjoint sets, 25-26 ids each, 258 distinct ids - the *design* is real |

`CardPreference.active(code)` requires `BIT > 0` **and** `(code & BIT) != 0` (`CardPreference.java:38-40`), so with code 0
the nudge cannot fire in any of the ten corpora. The code is assigned by `GameService:42` only when
`ares.agent.planRandom=true`; `gen_corpus` sets that for `--prefer-cards` (`gen_corpus.py:80-82`), so the flag did not reach
those JVMs (they predate the recipe, so we cannot say why). **The champion's slot 3 is ten 2 000-game `AGENT:AGENT` corpora of
the then-current player's play (the generator's default bundle, cap 8, 1256-wide) - a legitimate "wider own-play" member,
but not the rotation, and the "never-done ingredient" both documents build cycle 5 on was never done by the champion
either.**

### B2. The mechanism is real today - I ran it

```
py -3 ml/gen_corpus.py --out <temp>/prefprobe --games 12 --bundle C:/ares/bundles/zero_cycle3 --threads 6 \
    --max-rows-per-game-type 8 --prefer-cards 48,66,7 --seed 9001
```
Output: 14 distinct plan codes in the BUILD_CARD rows (7, 10, 15, 2, ...), `[PREF] policy forced card 7 (plan 7)` repeated,
`[PREF-SUMMARY] policyMenus 4576, policyForced 25, searchScore 2678, searchPair 770, searchForced 0`. So the forcing lives in
the **policy path** (`AgentDecisionService.buildCard:1175-1187`, before `choose()`) and it fires; the search path's counter
(`OnePlySearch:2531`) counts scored arm cards, not forced ones. The treated/control split is per **seat** (`PlanCodes` is
assigned per seat at game creation), so a 2 000-game arm is ~1 000 treated seat-games and ~1 000 control - the style is
diluted 50/50 in the training data by design (L374's between-game control), which the plan should state.

### B3. So cycle 5's rotation is a NEW experiment, and it needs the 12-game pre-screen, not the coverage census

The plan's pre-screen (`action_coverage.py` / `card_offered.py` on c4's pack, against the champion's 266/300, 15 %, 42) is the
right test of **whether the target cards are the least-practised** - it is not a test of **whether the nudge fires**. The
mechanism has a history of not firing (L375: "the nudge does not reach the card menu", treated conversion 0.286 against
control 0.286) and the champion's own corpus is the proof that it can silently not fire. **Required before any 20 000-game
rotation:** the 12-game probe above, read as (i) the plan codes non-zero and at least two distinct, (ii) `policyForced > 0`,
(iii) the treated seat-games' build rate on the arm's cards > the control's. Then the census decides the target, then the
corpus.

### B4. What would make the rotation a null

1. the probe above (treated == control) - the L375 failure;
2. the census says our corpora are already deep (the plan's own pre-screen);
3. a value member trained on the rotation does not raise the card channel in the 200-game profile (cards+resources is
   signature clause 4, now measured by `seed_report.py`);
4. the 50/50 dilution: if the style only appears in half the seat-games and the member is trained on all rows, the effect is
   halved; test it by training on the treated half only - which the rows cannot do today (E2's missing field) - or accept
   the dilution and say so.

**Falsifier:** a rotation corpus whose treated seat-games build the arm's cards at the same rate as the control - the nudge
is inert and the corpus is ten ordinary corpora (as the champion's turned out to be).

---

## C. The junkMargin: the net claim is right, the replacement instrument is on the wrong net again

### C1. What the co-planner got right

`junkGate=MULLIGAN` governs one menu, and that menu's V is the **mulligan critic**: `OnePlySearch.choose:1621-1625` sets
`netsForThis = mulliganModels` for `MULLIGAN`, and the gate at `:2226-2233` compares `scores[]` computed with
`currentNets`. The doc's 0.513/0.912 (trio sd on BUILD_CARD rows) is therefore the wrong net, as corrected. ✔

### C2. What the co-planner got wrong: `[SEARCH] ... mean V(best build) - V(stop)` is not the gate's gap

The log line is `gainSum / 1000 / n` at `OnePlySearch:3517-3523`, and `gainSum` is accumulated at **:2272-2280** for **every
scored menu that has a non-stop candidate** - not for the gated menu, and not per type. It is a cross-type mean of
`V(best non-stop) - V(stop)` over BUILD_CARD, STANDARD_ACTION, PERFORM_BLUE_ACTION, SELL_CARDS, ..., i.e. **the trio's
build-menu gap**, which is the same family as the doc's number. The gate's own gap is `[JUNK] ... gap min / mean / max milli`
(accumulated in the gate's debug block, `:2234-2254`, printed at `:3503-3515`), per type by `[JUNK-TYPE]`.

So 199.7 / 68.1 / 33.2 (verified in the logs: champ1282 +199.699, cycle3 +68.124, cycle2 +33.168 - and the print labels
milli-logits as "logit", a 1000x label bug) are **not** in the mulligan net's units. The ratio 0.34 is a trio-scale ratio;
applying it to the mulligan critic's threshold is the doc's error one layer up. **Refused: `~40` as a conclusion**, for the
co-planner's own reason.

### C3. The flag is real; the smallest version is the co-planner's measurements 2 and 3, not 1

`-Dares.agent.search.debugJunk=true` exists (`:281`) and prints exactly the needed numbers:
`[JUNK] N gated decisions, free X (Y %), gap min / mean / max milli` and the per-type table. So:

- **run A (30 games, `zero_cycle3`)** and **run B (30 games, `2026-12-12_ach1282`)**, same world, `debugJunk=true`; read the
  **mulligan gap distribution** (mean and sd) and the free-removal rate. `margin_new = 117 x sd_ours / sd_champion` (the same
  z), then check the rate: the champion's free rate at its own 117 should be ~0.8/game (L496 measured 2.8 gated/game and
  39.3 % free at `junkMargin=50`; at 117 it is lower - print it, do not assume it).
- **falsifiers as written** (free = 0/game → inert; > 8/game → the gate is the decider; no fire in [20, 200] → the mulligan
  V cannot order the menu → `mulligan=false` and declare it).
- one more: the *current* mulligan net is a near-constant (cycle 1's `mulligan_nomask`, AUC 0.5056, best epoch 1, R2 0.0898).
  Thresholding a constant net's gaps is thresholding noise. **Order: fresh mulligan on c4 first, then the `[JUNK]` gap on the
  fresh net, then the margin** - otherwise the derivation is calibrated on a net that is about to be replaced.

The one-seat treatment (keying the margin to `treatedSeat`) is priced honestly by the co-planner (~30 min + a test) and is
the only way a *causal* claim about the margin is possible; without it the margin is a declared config of the next cycle.
**Signed as a config, refused as a free-standing conclusion.**

---

## D. The nesting row: not implementable as described, and the proof it needs is already gone

### D1. The co-planner's provenance chain does not exist

- `pack_merge.py:77-92` writes `{"obsSize", "observationHash", "observationLayout", "types", "rows", "merged": true}` plus
  the **recipes** - there is **no `sources` field**. The `sources` in that file is a local variable (the input list).
- `train_metrics.json` carries `data` (a single path) and `games`; there is no source closure and no `dataset` field
  (verified on `v_mix` = `C:/ares/pack/seed_c2`, 38 000, and `v_mix3` = `C:/ares/pack/seed_c2_c3`, 55 941).
- Both merge packs are **deleted** (only `C:/ares/pack/cycle3` survives), so today the nesting is provable only from
  `zero_cycle3/RUN.json.built_from` + the volumes.

So the row as specified ("member i's corpus inside member j's merge source-closure") has no closure to walk. **Refused as
written.**

### D2. What it should read - and it would have caught our trio

The **volume arithmetic**, which survives every deletion: the cycle-3 members read `games` **20 000 / 38 000 / 55 941**, and
the differences are **18 000** and **17 941** - exactly the cycle-2 and cycle-3 corpus sizes. A rule with teeth:

> for any two members i, j of one trio: if `games_j - games_i` equals the game count of a corpus this lineage generated **and**
> the two members' `data` paths are distinct, the pair is NESTED unless declared (`--nested-by-design`).

That catches `{seed, seed+c2, seed+c2+c3}` on the numbers alone, with no new provenance. For the general case (a merge whose
inputs are not a cumulative chain), the fix is three small code changes: `pack_merge` writes `sources` (2 lines),
`train_value` copies `manifest["sources"]` into `train_metrics["dataset"]` (1 line), the gate reads it (10 lines). Until then
the row is a wish, and the plan's line "the provenance must survive the pack's deletion" describes a field that does not
exist.

### D3. The pairwise-correlation instrument is right and needs one more read

`common_pack_score`'s dR2 cannot see redundancy; the pairwise prediction correlation and the per-menu argmax disagreement
are the correct complement, and the plan's falsifier (< 10 % disagreement → the ensemble is a 1-member player) is good. Add
the **mean-prediction difference per member on card-rich states** - that is what catches A3's bias, which correlation
cannot (a correlated pair can both be biased).

---

## E. The plan's biggest risk: the ladder's verdict is non-transitive, and its corpus's policy cannot be filtered

### E1. 72.2 % in the mirror, 49.4 % against the anchor - and the cycle-4 cell is the same instrument

The cycle-3 cell `zero_cycle3 vs zero_cycle2_nosell`: forward `aScore 0.72275 [0.7027, 0.7419]` (2 000 games), reverse
0.27775 for the same pair - consistent, cycle 3 beats cycle 2 by 72 %. The anchor: **49.4 %** against the legacy RANDOM over
4 000 paired games (row 737), and cycle 2's anchor 49.3 % over 300. So the ladder's internal number has moved 11 points and
then 22, while the absolute number has not moved at all. Row 737 names the reason: the match is **non-transitive** - the
lineage's players are strong against each other and level with the heuristic seat.

Cycle 4's corpus is generated by **cycle 3** (seat A) - which is one side of the cycle-4 cell - and the cell is cycle4 vs
cycle3. So the cell is the training distribution again, and its 52.5 bar will very likely be met whether or not the player
improved. **The plan's "one number" (pooled >= 52.5) is therefore not a strength number.** What cycle 4 should add, and it
is cheap:

1. **an absolute readout: cycle4 vs the served champion** (`2026-12-12_ach1282`), 4 000/direction, both 1282 - a fixed
   opponent the lineage has never trained against. It will read low (20-35 %); that is the point: a monotone curve
   (c2/c3/c4 vs the champion) is the ladder's only absolute instrument, and it costs one cell. Practical note: the
   champion's bundle cannot pass its own gate (L697), so this cell must use the `bundle_accept`/`_treat` path the end-game
   cell used (L718), not a plain `league_run` pair - verify before spending.
2. **keep the mirror as a gate**: `>= 52.5` AND `the anchor not below 49.4 - 2.2`. The anchor at 4 000 resolves ~2.2
   points; a drop of 2.2 is a real regression.
3. **if the recipe work is hygiene, say so in the bar**: the recipe's own bar is *non-inferiority on the absolute readout*,
   not "beat 3.0 on the mirror" - a superiority bar on a mirror the ladder is trained to win is a coin that lands heads.
4. **the reason to run cycle 4 is the new corpus**, not the recipe: c4 is the first corpus written by the economy player
   (`sell=false`) as the *generator* for a full cycle. That is the ladder's engine; the recipe is what keeps it honest.

### E2. **The asymmetric corpus's two policies cannot be separated by any existing tool - so the policy is their average**

`SelfPlayRunner.java:173`: `boolean swap = ScopedRandom.nextBoolean();` - the two players' seats are swapped **randomly every
game**, with no flag. The decision rows carry `seat` but not the difficulty (the fields are `obs, outcome, margin, game,
keep, seat, context, round, step`, plus the candidate block when packed with `--candidates`; none of them is the difficulty).
Verified on cycle 3's own `C:/ares/pack/cycle3/scores.csv`: **8 970 games with seat 0 = AGENT** (our player) and **8 971 with
seat 0 = AGENT_V2** (the opponent). So:

- `--seat 0` keeps our rows from half the games **and the opponent's rows from the other half** - a 50/50 mixture of two
  policies;
- `--drop-seat` is the same mixture;
- `train_policy_ce`'s own help (`:310-313`) says exactly what that does: *"a corpus of two DIFFERENT policies must be
  filtered, or the policy learns their average"*, measured 19/11 at val loss 1.11 → 1.97 (31 % against SMART).

So **cycle 3's policy - and cycle 4's, if the plan repeats the command - is the average of the two players in the corpus**.
The plan's Step 2 policy command has no seat filter, and with this generator none can work. The ladder's policy chain is
therefore diluted by construction, and part of the 72 % may be the *value trio* (trained on the pair's margins) rather than
the policy.

**The smallest fix (one of, in order of preference):** (a) a `--no-seat-swap` generator flag (one line in
`SelfPlayRunner`, pinned by a test that seat 0's difficulty is constant across games) - then `--seat 0` works; (b) record
the difficulty in the row (a Java + format change, the clean fix, and it makes every past corpus analysable); (c) declare
the average and stop calling the policy lap a distillation of one player. Price (a) at ~30 min + a test - the same class as
the co-planner's own `treatedSeat` change. **Refused: a cycle-4 policy trained on the mixed corpus without declaring it.**

**Falsifier:** the cycle-4 policy's `ce_metrics` plus a 200-game profile showing that its build/draft choices match one of
the two players' (the cycle-3 player's) distribution rather than their average - if it does match one, the average worry is
not material and I withdraw it.

### E3. The mulligan: the owner's own mirror says keeping is better, and both documents keep a brick

Row 738 (100 games of the served champion against itself, one seat keeping the whole hand): keeping wins **59 %**, the
mulligan 40 % (CI [0.304, 0.496]), the discarding seat scores higher (86.0 vs 77.8) but wins fewer. The doc says "no action";
the co-planner says "retrain it on c4 and re-derive the margin". Both keep a brick the owner's mirror says costs. The
honest cycle-4 decision is **`mulligan=false` (declared: the zero lineage does not mulligan)** unless a **500-game** mirror
at the same seed confirms the direction - 100 games' upper bound is 0.496, i.e. one draw from 0.5; 500 games cost ~15 min
and would settle it. If the keeper direction holds, `mulligan=false` also removes the junkGate's V in one move (C3) and the
cycle-4 mulligan training.

---

## F. What the two documents agree on that is still wrong

1. **The value-R2 comparison across corpora.** The doc's §3 and the co-planner's tables read "our R2 0.6694/0.6388/0.6559
   against the champion's 0.5483/0.6155/0.5853" as reassurance that the bricks are fine. L668 says the fitter brick does not
   play better. And the champion's fit is **epoch 1 of 4 for `value_1`/`value_2`/`value_3`/`mulligan` and epoch 4 of 4 for
   the phase** - so "4 epochs" is a **cap the champion's value bricks never used**, its phase also peaked at its last epoch,
   and our value members peak at 1/3/2/1 of 4 while our *phase* peaks at 6/5/4 of 6. The epoch debate is therefore entirely
   about the **phase** brick (the doc's "phase 4 epochs" is a subtraction, the co-planner's #5 is right), and the R2 ordering
   is a corpus statement in both documents.
2. **The champion's phase "mix" is a world + own-play; ours can only be own-play + older own-play.** `phaseworld4mix` (31 999)
   was phaseworld4's 12 000-game world plus `it3` 20 000 (L533/L543's table), and its pack is deleted (`C:/ares/pack/phaseworld4mix`
   is missing), so the composition is known only from prose. The co-planner's P1 (train on the mix that maximises the
   build-phase share) is the right *proxy* and the only transferable part; but calling it "the champion's shape" hides that
   the champion's mix contained a corpus **kind** we do not have yet. State it as a proxy, not as the shape.
3. **The rotation** (B1): both documents agree it is the champion's slot-3 recipe and the plan's real miss; the artefact says
   the champion's rotation never fired (plan code 0, no recipe, no candidates).
4. **The junkMargin's "wrong net" correction** (C2) is itself derived from a line that is not the gate's gap.
5. **The recipe records the wrong matchup.** `gen_corpus` writes `recipe.json` **before** `build_command` rewrites `AGENT:AGENT:1`
   to `AGENT:AGENT_V2:1` for `--opponent-bundle` (`gen_corpus.py:146-158` vs the recipe dict at `:402-410`), so
   `cycle3/manifest.json` and `cycle4/recipe.json` say `matchups: "AGENT:AGENT:1"` while the runs were **`AGENT:AGENT_V2`**
   (verified: the live cycle-4 JVM's command line, and cycle 3's summary `"matchups":{"AGENT-AGENT_V2":17941}`). A reader
   would conclude the corpora are symmetric; they are not. One-line fix: build the recipe after `build_command`, or record
   both strings.
6. **Row 737's citation**: the "72.2 %" is quoted with the **reverse** cell's `aScore 0.2778`, so a reader can invert the
   ladder's direction; the forward cell is `0.72275 [0.7027, 0.7419]`. Both documents cite the number without the direction.
7. **"The world" as the next ingredient is overstated in both documents.** The doc calls it "the champion's never-done
   ingredient"; the co-planner calls it "the miss". The record *has* done it: the conditional plan world paid **+1.2** when
   merged with own-play (L488, and it is `planmix`, i.e. in the champion), and then two replications put the axis at
   **0 ± 1** (L552's six corpora spanning -2.2..+2.3; L560's four seeds 52.01/50.22/49.42/49.25; L647's `curr6` AUC 0.902 vs
   0.914). So "the world" is a **known-small** lever with a measured ~0, not an unexplored one - and the plan should price it
   as such: an expected +1.2 with a 2.8-point seed spread, i.e. **below the 3.0 cycle bar**, which is the same verdict the
   co-planner gives the rotation.
8. **A gate hole the plan's own Step 3 relies on.** With `--common-pack` the own-rows R2 failure is *suppressed*
   (`comparable.py:365`), and in lineage mode the distribution rows become diagnostics (`:548-562`). Together they mean the
   lineage gate has **no check that the value learned anything**: provenance volume + mask + distinctness only. Add one
   sanity row in lineage mode - `val_r2 > 0` (better than a constant predictor on its own rows) - so a crashed training
   cannot pass a gate whose quality rows are all diagnostics.

---

## The one number

**0** - the plan code in every row of the champion's `nocode/rot0..9` corpora (16 000 BUILD_CARD rows per arm, all four
`plan:my_code_bit_*` columns zero, three arms measured). The rotation both documents call the champion's slot-3 recipe never
ran; the mechanism fires today (the 12-game probe: 14 codes, `policyForced 25`). Cycle 5's premise changes from "apply the
champion's ingredient" to "run an unproven experiment with a 12-game proof first".

The structural number beside it: **72.2 % vs 49.4 %** - the mirror and the anchor of the same player. The cycle-4 bar is the
first and the ladder's meaning is the second.

---

## What I sign, and what I refuse

**SIGNED:**

- the doc's decomposition and the co-planner's corrections where I verified them: **#1** (the cited trio metrics are
  phaseworld4's, and the 1282 `value_1` is a 2 000-game fine-tune, R2 0.5993/epochs 2), **#2** (ten rotation arms),
  **#3** (game-sharing, not "same world"), **#4** (the policy is `policyit5_s2`'s, 2 epochs), **#5** (the 4-epoch phase is a
  subtraction; our phase peaks at 6/5/4 of 6), **#6** (cross-corpus AUC is not a comparison), **#7's net claim** (the gate's V
  is the mulligan critic), **#8** (two different "RANDOM"s - the generator's uniform seat and the legacy heuristic anchor),
  **#9** (c3's 59 games are a `DISK_LOW` event), **#10** (the carried member);
- **the trio's shape `{c2, c3t, c4}`** - three game-disjoint cycles, the merge as slot 1 refused (it contains c2);
- **the 500-game top-up**, with the same `set` and a declared reason, or the 59-game waiver - either, declared;
- **no fourth member** (L657 neutral), **the phase on the build-share mix with 6 epochs**, **the policy chained 3 epochs**;
- **the B1-free shape** for cycle 4 (three distinct corpora, no exemption needed);
- the **`debugJunk` measurement** as the right instrument for the margin, and the one-seat keying as its own priced change.

**REFUSED (before cycle 4's bricks):**

1. **The rotation as "the champion's ingredient"** (B1): it never ran; cycle 5 needs the 12-game probe first, and until then
   the rotation is a hypothesis with two old, mixed measurements (L379 dead even, L383 ~57 % corrected).
2. **`junkMargin ≈ 40`** (C2): the `[SEARCH]` line is the trio's cross-type build gap, not the gate's; derive the margin from
   `[JUNK]` on a fresh mulligan net, or leave 117 and declare it.
3. **The nesting row as described** (D1): no `sources` exist to walk; read the volume arithmetic now (it catches our trio:
   20 000/38 000/55 941 with differences 18 000/17 941), and record the closure at merge/training time for the future.
4. **A cycle-4 policy trained on the two-policy corpus without a decision** (E2): the average is the trainer's own warned
   defect; pin the seats (`--no-seat-swap`) or declare the average.
5. **The 52.5 mirror bar as the cycle-4 *verdict*** (E1): it is the training distribution; add the champion cell (absolute)
   and keep the mirror as the gate, with the anchor as a regression guard.
6. **The mulligan "retrain/carry" without the owner's mirror priced** (E3): the 100-game direction says keeping wins; the
   500-game confirmation or `mulligan=false`, declared.

**The smallest experiments that earn the next signature (all before the 4 000-game cell):**

1. the **12-game `--prefer-cards` probe** (done in this review; re-run as the plan's own instrument) - codes, `policyForced`,
   treated/control build rates;
2. the **30-game `debugJunk` pair** (cycle 3 and the champion) - the mulligan gap's mean and sd, the free rate;
3. the **volume/nesting check** (three `games` numbers) and the **pairwise prediction correlation + mean difference** on a
   common pack (`common_pack_score`, minutes);
4. the **500-game mulligan mirror** (keeping vs the mulligan, the same seed as row 738);
5. optionally, the **`--no-seat-swap`** flag (30 min) - without it, say in the cell that the policy is the pair's average.

**RULE ZERO:** the recipe work is real but small; the ladder's next *absolute* step is the champion cell, the next *new-data*
step is a corpus written by the economy player, and the champion's own recipe has two ingredients that were **never applied**
(the rotation, proven here) and one that was applied and is **inside the champion** (the world, +1.2 with a ~0 seed spread).
If cycle 4's mirror clears 52.5 and the champion cell does not move, the finding is not "the recipe does not pay" - it is
"the mirror has stopped being an instrument", and the next constraint change is the ruler, which L703 already priced.
