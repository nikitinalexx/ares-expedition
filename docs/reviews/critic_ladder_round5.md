# Review 36 - 14/12, round 5: the zero lineage, the RESULT

Adversarial critic (METHOD 27/28), round 5. Read: `docs/LEDGER.md` rows 727-751, `docs/PLAN_ZERO.md` v4 (and its v4
amendments), `docs/CHAMPION_RECIPE.md`, `docs/CHAMPION_RECIPE_Coplan.md`, `docs/reviews/critic_recipe_round4.md`,
`docs/WHAT_IS_TRUE.md`, and the artefacts: the bundles `zero_cycle{1..8}`, `zero_c8_clip`, `zero_world`, `zero_c10` (RUN.json,
`built_from`, `train_metrics`, the members' hashes), the packs `cycle{2..10}`, `world_ps0`, the cells under
`C:/ares/tmp/league_*`, the two anchors' corpora (`C:/ares/spl/vs_network100`, `world_profile`, `c10_profile`,
`cycle8_profile`) and the four cycle-10 generation logs.

**The measurements I added (all reproducible from the artefacts):**

1. **The cells' arithmetic**: every ladder cell is `games 2000` per direction (4 000 pooled, not 8 000); the anchors are
   100 and 200 games. The pooled derivatives recomputed from the raw JSONs (c7/c6 53.5 %, c8/c7 51.4 %, clip 50.6 %,
   world 53.65 %, c10/world 39.0 %).
2. **The champion cell's real interval**: 91/200 = 45.5 %, binomial 95 % **[38.6, 52.4]**; the row's [40.6, 50.4] is the
   n=400 interval (verified: 182/400 gives exactly the row's numbers).
3. **The NETWORK cell's win count** from `scores.csv`: 61 wins / 38 losses / 1 draw over 100 games = **61.5 %**.
4. **The per-seat phase mix of the packs** (`extra:my_previous_phase_*`, `names_2026-12a`): cycle8's pack 12.5/25.4/25.5/
   15.2/21.4 (both seats), cycle10's pack **12.9/24.8/22.0/15.7/24.5 (seat 0 only - the seat-pinned recording)**, and
   `world_ps0` 26.9/30.5/8.5/10.0/24.1 (both seats, the profile firing).
5. **The world player's own plan vs RANDOM** (`ml/phase_mix.py` on `C:/ares/spl/world_profile`): **16.1/29.4/19.4/10.7/24.4**
   - the trained player does *not* play the profiled plan.
6. **The four value members on one common pack, both directions** (my own read, `common_pack_score`'s forward pass): on
   cycle8's pack v_c7/v_c8/v_world/v_c10 read R2 0.641/0.684/0.680/**0.549** and AUC 0.924/0.937/0.936/**0.892**; on
   cycle10's pack they read 0.616/0.635/0.610/**0.845** and 0.914/0.914/0.914/**0.983**. The ensembles:
   c9's trio 0.688 on c8's pack / 0.641 on c10's, c10's trio 0.680 / 0.750.
7. **The c10 pack's provenance**: 30 000 games (2 354 909 rows, `train_metrics.games 30 000`) but its `recipe.json` says
   `games: 17500` - the corpus was resumed across several launches (`cycle10_gen{,2,3,4}.log`; the first launch ran with
   `--games 30000`, the last completed 17 500), and the recipe is the *last* launch's.

**VERDICT, three parts.**

1. **The search is sound in its PROCESS and marginal in its MEASUREMENTS.** The stop rule fired, the two hand-overs were
   pre-registered and run in order, and the gate/profile instruments executed at every cycle. But the derivative cells are
   4 000 games where the plan's bar was derived for 8 000, the rows quote "8 000 pooled, SE 0.53" for 4 000-game cells, and
   at the size actually run the last three "climbs" are ~2 SD readings at the edge of the composition noise. The *real*
   climb is c2-c5 (+9.7 to +22); everything after is at the bar or inside it.
2. **The cycle-10 mechanism named in L751 is NOT supported by the artefacts.** The world player never played the profiled
   plan (16.1 % phase 1 against the profile's 27 %; 19.4 % phase 3 against 8.5 %), so nothing was "given back"; the c10
   bundle shares 2 of 3 value members with the world bundle; the one changed member is the best member in its own world and
   the worst in the other's; and the c10 player is worse *alone* against RANDOM (111.7 vs 123.7, resources 28.0 vs 35.1),
   i.e. the regression is real and it is an economy regression, not a mirror artefact. The carriers are the three changed
   bricks, and only a one-brick rotation names which.
3. **The next spend should buy attribution before it buys another corpus.** The launched cycle-11 world is *consistent*
   with the evidence (the contrast is still large), but its cell will again change a member, the phase and the policy at
   once - and the record has just paid 19 points to learn that it cannot attribute such a cycle. Diagnose cycle 10 first
   (3 cells), then run cycle 11 in cycle 9's exact shape, then buy the honest anchors.

---

## A. Is the trajectory sound? Three solid things, three fragile ones, and the attractor claim

### A1. Solid

1. **The stop rule and the hand-over sequence.** Cycle 8 fell to +1.4 points, the own-play lever was closed by the rule that
   was written before the spend, and the two named hand-overs ran in the declared order - the value-target clip (+0.6,
   L748) and the world (+3.65, L749). This is the part of the record that is a *search*: a pre-registered stop, a named
   successor, no drift. It is also the part the round-4 dossier asked for and got.
2. **The economy config and the seat pin are generator-side fixes that were measured in the world and then in play.** The
   `sell=false` lever moved the world by +13.2 (L736) and then the anchor from 49.4 % to 98.9 % (L737 → L740); the
   `noSwap` pin (`SelfPlayRunner:177-178`) removed the two-policy average that round 4 named (E2), and cycle 10's pack
   records **one seat only** (240 000 rows, seat 0) - the fix is in the artefact, not in a sentence.
3. **The gate and the profiles executed at every cycle.** Every bundle carries `lineage {cycle N}`, the gate read
   `laps == N`/masks/volume/`val_r2 > 0` as COMPARABLE, and every cycle has a 200-game profile with the channel split. The
   one offline series that moves monotonically with the ladder is the foreign-pack trio reading (0.21 → 0.25 → 0.29 →
   0.3712 → 0.4395 → 0.4731, L732-L747) - a *direction* (the lineage's critics move toward the champion's world), not a
   level (round 4 showed the champion reads -1.05 on the seed's pack).

### A2. Fragile

1. **The derivative's sample size.** Every ladder cell is **2 000 games per direction = 4 000 pooled**, and three rows say
   "2 000 games each direction, **8 000 pooled, SE 0.53**" (L747, L749, L751). The plan's bar was derived at
   **4 000/direction** ("two ladder cells at 4 000/direction have SD 0.75 ... the cycle bar is 1.5 and 3.0", PLAN_ZERO v4
   §the derivative). At the size actually run the cell's SE is **0.79**, and with the composition term (0.9 per side, L560's
   sd 1.2 minus the cell noise) the 95 % bar for a difference is **3.3**, not 3.0. The last three readings - c6 **+3.5**,
   c7 **+3.35**, world **+3.65** - are **2.07, 1.98 and 2.16 SD**: at the bar, not well above it, and nine links were
   tested. The world's interval is [52.1, 55.2]: it clears **50** (a real gain over its parent), not **53.0**. The honest
   sentence is "the hand-over is a direction with an interval that clears parity, not a size". The c8 stop (+1.4, 0.83 SD)
   was the first reading clearly below; the plateau had begun at c6.
2. **The attribution.** Every cycle changes **three bricks and the corpus at once** (the rolling trio replaces one member,
   the phase is retrained, the policy gains a lap, the corpus is new). No cycle in the lineage has a one-brick control -
   except the clip arm (which changed only the value *target* and read +0.6). Cycle 10 is the proof of the cost: the trio
   reads offline-neutral (below), the phase AUC is up, the policy fits better, and the player loses 19 points. A design
   that cannot say which brick moved cannot turn a regression into a lesson.
3. **The absolute ruler.** The RANDOM anchor saturates at ~99 % for any strong player (L740's own note; L1's 98.6 is a
   14/11 reading of a *different* player - see E5), so it cannot order the lineage against the champion. The two instruments
   that can - the champion cell and NETWORK - were run at **100-200 games**: ±7 and ±9.5. The deploy gate (2 × 16 000 at
   ≥ 67.0) is the only instrument that resolves 1 point, and it is a *ship* instrument: at 61.5 the lineage is ~15 SE below
   the bar at that resolution. So the ladder has no cheap instrument that answers "how strong is it".

### A3. "One attractor for the plan, a different style for the economy" - supported as a description, with two caveats

- **What supports it:** at cycle 8 the profile (vs RANDOM) reads 12.6/25.3/25.3/15.3/21.6 and the corpus (vs cycle 6) reads
  12.5/25.4/25.5/15.2/21.4 - two different opponents, the same mix within 0.2 points; the champion's self-play mix is
  11/25/26/15/23. So the plan is a genuine attractor *of this player* and it is the champion's.
- **Caveat 1 (the picker, not the game):** the plan is decided by the deployed phase picker (`phasePlayout`, the round
  playout), which every bundle shares. L374 measured the divergence directly: the *policy alone* picks phase 1 at 0.5 % and
  phase 3 at 46.4 %, while the search picks 13.5/22.3. So "the plan converged" is a statement about **picker + value**, not
  about the game's balance, and the *policy's* plan may not have converged at all - the picker masks it. If the picker is
  ever changed (or the search turned off), the plan will jump. That is the honest form of the attractor finding.
- **Caveat 2 (two different opponents on the two sides):** the champion's 11/25/26/15/23 is measured in its own self-play
  corpus; the lineage's is measured against RANDOM. The c8 example says the opponent barely matters *for this player*, but
  the champion's mix vs RANDOM is not in the record. A 200-game `check_player` on the champion vs RANDOM (10 minutes)
  closes the last hole in the "one attractor for the plan" sentence.
- **The economy half is a description, not an advantage.** Cards+resources 45.6-49.0 against the champion's 30.9 is a fact
  about the player's style; whether it is *better* is exactly what the 45.5 % champion cell (unresolved at 200 games) and
  the c10 regression (a *resources* loss, -7.1) are about. The style is established; its price is not.

---

## B. The cycle-10 regression: the named mechanism is contradicted by the artefacts

### B1. The world player never played the profiled plan

The claim (L751): *"the world's strength was not in its member but in the corpus it was trained on (the profiled games), and
one own-play cycle without the profile gives it back."* Measured:

| what | phase mix (1/2/3/4/5) |
|---|---|
| the profiled world corpus (`world_ps0`, both seats) | 26.9 / 30.5 / **8.5** / 10.0 / 24.1 |
| **the world player's own play vs RANDOM** (`world_profile`, 200 games) | **16.1 / 29.4 / 19.4 / 10.7 / 24.4** |
| the c10 corpus (the world player's play vs cycle 8, seat 0 only) | 12.9 / 24.8 / 22.0 / 15.7 / 24.5 |
| the cycle-8 player vs RANDOM (`cycle8_profile`) | 12.6 / 25.3 / 25.3 / 15.3 / 21.6 |

The trained player's plan is **16.1/29.4/19.4/10.7/24.4** - a *partial* shift toward the profile (phase 1 +3.5, phase 3
-5.9 against c8) and nowhere near the profiled 27/8.5. So the profile is a **generator** that shapes the corpus; the player
adopts a fraction of it. The c10 corpus (the same player's natural play) reads 12.9/24.8/22/15.7/24.5 - i.e. the *same*
natural plan, not a "given-back" one. **Nothing was held and nothing was given back: the world's plan was never in the
player.**

### B2. Two of the three bricks did not change; the one that did is the member

`zero_world`'s trio: `value_1..3` = `cycle7` (0fe15677), `cycle8` (18b3bf4b), `world_c8` (7fe7c243). `zero_c10`'s:
`cycle8` (18b3bf4b), `world_c8` (7fe7c243), `cycle10` (224e7068). **Two of three members are the same weights.** So the
bundle that lost 19 points *kept* the world's member. If the strength lived in the member, keeping it would keep the
strength; if it lived in the profiled corpus, the c10 corpus's plan would show it (B1: it does not). The remaining
differences are exactly three: the third value member (v_c7 → v_c10), the phase brick, the policy lap.

### B3. The offline reads cannot order the two trios, and they do not predict 19 points

On cycle8's pack (the fairest common ground: c7 and c8 trained on it, the world's merge contains c8):

| member | R2 | AUC | meanPred | sdPred | r with v_c8 |
|---|---|---|---|---|---|
| v_c7 | 0.641 | 0.924 | 0.129 | 1.268 | 0.964 |
| v_c8 | 0.684 | 0.937 | -0.096 | 1.288 | - |
| v_world | 0.680 | 0.936 | 0.146 | 1.282 | 0.973 |
| **v_c10** | **0.549** | **0.892** | 0.162 | 1.341 | **0.894** |

The ensembles: c9's trio 0.688/0.938, c10's trio 0.680/0.934 (Δ -0.008 R2, -0.004 AUC). On cycle10's pack the ordering
reverses: v_c10 **0.845/0.983**, the others 0.61-0.64/0.914, c10's ensemble **0.750** against c9's 0.641. Each trio is best
in its own world - the same symmetric in/out-of-distribution pattern round 4 measured for the champion vs the seed. **So the
offline instruments say "no difference" and cannot be used to explain the 19 points.**

And the record's own precedent says a value member can move play far more than its R2: **L673's pure value-trio swap cost
14 points** with the member reading within 0.011 R2 of the one it replaced. Cycle 10 is one member, not three, but the
mechanism (an ensemble's mean-of-logits is only as good as its worst-placed member - the owner's own cycle-3 diagnosis,
L740) is the same.

### B4. The regression is real and it is an economy regression

The c10 player measured *alone* against RANDOM: mean **111.7** against the world's **123.7**, channel **40.2** against
**49.0**, and the split says where: TR 38.9 (world 41.5), forests 13.0 (13.6), cards 12.2 (13.9), **resources 28.0 (35.1)**,
milestones 6.0 (6.3), awards 13.5 (13.3). So the loss is mostly resources and TR, with cards nearly intact - a *build/income*
regression, not a plan regression. That points at the bricks that decide builds and payments (the value member's ordering of
the build menu, and the policy's card choice), not at the phase.

### B5. The experiment that separates them

**A one-brick rotation on the `zero_c10` bundle, every cell against `zero_world`, 2 000/direction (4 000 pooled), the
record's standard cell:**

1. **`c10_member`** = `zero_c10` with `value_3` = v_c7 (the world's trio exactly) - does the 19 points come back? This is
   the cheapest and the one L673 makes the prior for.
2. **`c10_phase`** = `zero_c10` with the world's phase critic (the c10 trio, the c10 policy) - does the plan/phase brick
   carry it?
3. **`c10_policy`** = `zero_c10` with the world's policy (the c10 trio, the c10 phase) - the least suspicious: the c10
   policy's val loss is **0.0198** against the world's 0.0635, i.e. it fits its corpus *better*.

Read: if (1) recovers to ~61 %, the member is the cause and the "world's corpus" story is unnecessary; if (1) does not and
(2) does, the phase brick is the carrier (the one trained on the *merge* in cycle 9 and on the *natural corpus* in cycle
10); if only (3) does, the policy lap is. Cost: 3 cells × ~1.5 h ≈ 4-5 h, plus 3 bundle builds (minutes). **This is the
first spend, before cycle 11's cell** - otherwise cycle 11 repeats the design that cannot attribute.

A cheaper pre-screen that is worth doing *inside* (1): the c10 ensemble's *cross-state* calibration. The members' mean
predictions differ (v_c8 sits 0.15 below its peers on the common pack); a constant offset cancels inside a state but **not
across states**, and the phase picker and playout compare V across states (METHOD 10's own caveat, and the reason L119's
"+24.2 in positions whose true mean is -6.74" mattered). If the c10 trio's mean prediction on the *build-menu afterstates*
is off by more than the members' spread, that is a candidate mechanism for an economy regression specifically.

---

## C. The two anchors: how much is real, and the cheapest honest cell

### C1. What the numbers actually say

- **NETWORK: 61/100 wins, 38 losses, 1 draw = 61.5 %**, binomial 95 % **[52.0, 71.0]** (the row quotes 61.0 [51.4, 70.6],
  i.e. the no-draw convention). Against the champion's **66.34 [65.29, 67.36]** (L688) and the deploy bar **67.0 with the
  CI low > 66.6**, the reading is *unresolved*: the gap to the champion is 4.8 points and the measurement's SE is 4.9. The
  gap to the *bar* is 5.5 points; at 16 000 games (SE 0.37) that is ~15 SE, so the gate can be called now: **the lineage is
  not a deploy candidate at 61.5**, whatever the 100-game interval says. What the 61.5 % does establish: the lineage is
  not far from the champion's *level* (the two intervals overlap), which is a real change from the 25 %-vs-the-champion
  player of cycle 4 - but the NETWORK cell has no earlier lineage reading to make that a *change*.
- **The champion cell: 91/200 = 45.5 %, 95 % [38.6, 52.4].** The row's [40.6, 50.4] is the interval for **400** games
  (182/400 reproduces it exactly): the cell is 100 games per direction = 200 games, and the honest interval **includes
  parity**. The two directions (48.0 and 43.0) differ by 5 points - the seat effect the swap averages ✔.
- **What is real** is the *change*: 25.9 % [23.98, 27.81] at cycle 4 (2 000/direction) → 45.5 % [38.6, 52.4] now. The
  difference is +19.6 points with a 95 % interval of roughly **[12.4, 26.8]** - far outside noise. "The ladder halved the
  gap to the best past self" is a finding; "the lineage is at parity" is not yet.
- **One caveat the row already states and must keep**: the champion cell's opponent is `champion_nosell` - the champion's
  *bricks* on the lineage's economy config - not the served player (sell=true). It is the right control for the bricks and
  the wrong number for "versus the served champion".

### C2. The cheapest cells that make the claim honest

1. **NETWORK at 4 000 games** (one arm, SE 0.79 → ±1.6, ~1.5-2 h): turns "61.5 ± 9.5" into a level with ±1.6. At that
   resolution the statement "5 points below the champion / 5.5 below the bar" becomes a measurement instead of an interval.
2. **The champion cell at 4 000/direction** (8 000 pooled, SE 0.56 → ±1.1, ~3 h): resolves parity (45.5 → [44.4, 46.6] or
   whatever it is). This is the cell that matters for the owner's late-stage question, and it is the *only* one whose
   resolution is close to the champion's own ±1.0.
3. **The deploy gate** (2 × 16 000 vs NETWORK at ≥ 67.0, ~5-6 h): run it only if (1) reads ≥ 65-66. At 61.5 it would burn
   six hours to re-measure the 15-SE gap. The gate is a *ship* instrument, not a *progress* instrument.

Cost of (1)+(2): ~5 h, and it should precede any new corpus if the owner wants a defensible statement to the user.

---

## D. The next move, ranked with costs

**The launched cycle 11** (`C:/ares/spl/world2`: `zero_world` vs itself, `AGENT:AGENT`, the same profile
`1:0.33,2:0.38,5:0.25,4:0.03,3:0.01` at rate 0.7, `sell=false`, 18 000 games, seed 11201) is **consistent with the
evidence** - the contrast is still large (the world player's own plan 16.1/29.4/19.4/10.7/24.4 against the profile's
27/30.5/8.5/10/24.1), so this is not own-play in disguise, and the world is the only hand-over that has paid. But it is the
*second* application of a lever measured once, and built as a cycle it will again change a member, the phase and the policy
at once. Ranked:

| # | the spend | why it is here | cost |
|---|---|---|---|
| **1** | **The c10 one-brick rotation** (B5: member / phase / policy) | the record cannot turn a 19-point regression into a lesson without it, and cycle 11's design should depend on the answer (if the member is the cause, keep v_world and do not let a new member in; if the phase is, train the phase on the merge) | 3 cells × 4 000 pooled ≈ **4-5 h** + 3 bundle builds |
| **2** | **Cycle 11 as launched, in cycle 9's exact shape** | the world is the one paid lever; the generation is already running; keep the shape (phase and policy on the world+own-play merge, the trio with the two best members and the new world member), and read its own 200-game profile *before* the cell | generation ~1.5 h (running) + merge + 3 trainings + gate + cell ≈ **5 h** |
| **3** | **The honest anchors** (C2: NETWORK 4 000, champion 4 000/dir) | the owner's headline is being reported at ±7-9.5; two cells make it ±1-2 and cost less than a corpus | **~5 h** |
| **4** | **A world with a DIFFERENT profile** (the build-heavy / phase-4-refusing shape the owner hoped for: `1:0.45,2:0.40,4:0.01,3:0.10,5:0.04`) | the *only* way to test whether the world lever is "more contrast" or "this profile"; the current profile's contrast is being learned (the player moved 3.5 points toward it) | 18 000 + merge + 3 trainings + cell ≈ **5-6 h** |
| **5** | **A one-brick POLICY cell on the world bundle** (the world's policy vs the c8 policy) | the policy is the only brick the ladder has never swapped under control; the record's two largest unexplained behaviour gaps are policy-side (the build-decline 8.0 % vs the champion's 38.1 %, the search-policy disagreement 56 % vs 38.8 %) | **~2 h** |
| **6** | **The `[JUNK]` / mulligan calibration** | cheap but bounded: the gate governs the *mulligan* menu only, and the mulligan's measured order is keep ≥ normal ≥ value (L738/L739); if the mulligan is reopened, `mulligan=false` is the measured direction and the margin becomes moot | **~1 h** |
| **7** | **The phase search** | closed by L712-L718 (Q, horizon, opponent model) and by the plan being the picker's fixed point (A3); do not reopen without a new *label* | - |
| **8** | **The deploy gate** | after (3) reads ≥65; at 61.5 it is 15 SE below the bar and resolves nothing about progress | **5-6 h** |

**What I would change about the launched cycle 11**: nothing in its corpus (it is the right contrast); one thing in its
*design* - do not let the new world member *replace* v_world in the trio (the world's member is the only paid brick family
in the lineage, and cycle 10 shows what a member swap can cost). Build it as {v_c8, v_world, v_world2} or {v_c8, v_world2,
v_c7}: keep two known-good members and introduce exactly one new one, so the cell's number is attributable to the world
lever. That is the difference between cycle 11 being a measurement and being another coin flip.

---

## E. What rows 740-751 over-claim or mis-state

1. **"8 000 pooled, SE 0.53" on 4 000-game cells** (L747, L749, L751). The JSONs say `games 2000` per direction; the pooled
   sample is 4 000 and the SE is 0.79. The rows' quoted precision is 1.5× too good and the sample 2× too large - the exact
   error `bundle_accept.pooled`'s counts check exists to catch. The plan's own bar (3.0 at 4 000/direction) was then
   applied to cells at half that size, where the composition-aware 95 % bar is 3.3.
2. **L750's champion-cell interval [40.6, 50.4] is the n=400 interval.** At 200 games the honest interval is **[38.6, 52.4]**,
   which *includes parity*. The row's own prose says "the champion reading with 41 to 50" - the true reading is 39 to 52,
   and the difference is the difference between "probably behind" and "unresolved".
3. **L751's mechanism.** "The world's strength was in the corpus it was trained on... one own-play cycle without the
   profile gives it back" is contradicted by (a) the world player's own plan (16.1 % phase 1, 19.4 % phase 3 - not the
   profile's 27/8.5), (b) the c10 corpus carrying the same natural plan, (c) the c10 bundle keeping the world's member, and
   (d) the loss being an *economy* loss (resources -7.1, TR -2.6) rather than a plan loss. The candidates are the three
   changed bricks, and the member is the most likely (L673's 14-point precedent).
4. **L751's "30 000 games" is right about the pack and wrong about the recipe**: the pack has 30 000 games (2 354 909 rows)
   and `train_metrics.games 30 000`, but `cycle10/recipe.json` records `games: 17500` - the corpus was resumed across several
   launches (the first with `--games 30000`, the last completing 17 500) and the recipe is the *last* launch's. Two fixes:
   the row should say "resumed", and `gen_corpus` should not overwrite a resumed corpus's recipe with the last launch's args.
5. **L740's "the champion's own level against the same anchor (L1: 98.6 %)"**: L1 is a 14/11 reading of the *then* player
   (the one-ply ranker), not the served champion; the served champion has no RANDOM anchor in this series. The conclusion
   (the anchor saturates) is plausible - 98.9 % vs 99.4 % would be - but the citation does not support it. A 200-game
   champion-vs-RANDOM profile would produce the number for free, and it is also the missing half of the A3 comparison.
6. **L745's "the rotation is DEAD as a lever"**: what was measured is that the *census* finds no broad-and-thin defect in
   cycle 6's corpus and that a 12-game probe did not build the three arm cards. The *mechanism* (a style corpus) was
   measured long ago at dead even (L379) and ~+7 corrected (L383); what died is the *targeting instrument*, not the family
   (METHOD 12). The correct sentence: "the rotation as census-targeted is dead for this corpus; the style corpus as a kind
   is untested here".
7. **L746's "a STABLE slow regime (+3.35 per link)"**: two links, and the next was +1.4; at the cell size run those two
   were 2 SD readings. "Stable" was a two-point trend, and the row that followed refuted it in one link.
8. **L749's "ABOVE the 3.0 bar"**: the point (3.65) clears 3.0; its interval [52.1, 55.2] clears 50 but not 53.0, and at the
   size run the composition-aware bar is 3.3. The world hand-over is the first hand-over whose interval clears *parity*
   (the clip's does not) - that is a real and sufficient claim; "above the bar" is a point statement dressed as a finding.
9. **L747/L749's per-direction quoting convention**: the first number is often `1 - aScore` while the CI quoted beside it is
   `aScore`'s (L747: "52.4 % [0.4539, 0.4977]" - the interval excludes the score). A reader who checks sees a CI that
   contradicts its own estimate. Quote the pooled swap with its own interval, and the directions as `aScore` with
   `aScore`'s CI, labelled.
10. **L742's "the gate's provenance rows keep their meaning (they read a string, not the directory)"** is true and is also
    the limit: the volume is now an unverifiable claim about a deleted corpus. That is acceptable for the old lineage's
    frozen bundles, but it should be written as a declared limit, not as a property.
11. **The "converged within 1.6 points" comparison** (L746/L747) is measured against two different opponents (the lineage
    vs RANDOM; the champion vs itself). The c8 evidence says the opponent matters little for this player, so the claim
    survives - but the champion's mix vs RANDOM is one 200-game profile away and its absence is the last hole.

---

## The one number

**45.5 % [38.6, 52.4] against the champion's bricks on the same economy config, 200 games** (the row's [40.6, 50.4] is the
n=400 interval). It is the whole result in one interval: **the ladder moved 20 points against its best past self (25.9 % at
cycle 4 → 45.5 %) and has not yet shown whether it is at parity** - and at 61.5 % against NETWORK (61/100, ±9.5) it is in
the champion's league but 5.5 points from the deploy bar.

The correction beside it: the derivative cells are **4 000 games, not 8 000**, so the bar at the size run is **3.3**, and
the last three links (+3.5, +3.35, +3.65) are 2 SD readings - directions at the edge, not sizes.

---

## What I sign, and what I refuse

**SIGNED:**

- **the ladder's process**: the pre-registered stop (c8 +1.4), the two hand-overs in the declared order, the clip's null, the
  world's +3.65 (its interval clears parity), and the named next attempts;
- **the economy config and the seat pin as generator-side fixes** (measured in the world and then in play; `noSwap` in the
  artefact; the one-seat packs);
- **the conclusions that are descriptions**: the plan is one attractor *for the deployed picker* (with L374's
  prior/search divergence as the caveat), and the economy is the lineage's own style (45.6-49.0 against 30.9) - established
  as facts about the player, not as advantages;
- **`zero_world` as the current best** and the c10 regression as measured (both currencies: 39.0 % pooled in the mirror,
  111.7 vs 123.7 alone against RANDOM);
- **the cycle-11 world as launched** (the right contrast), with the one design change in D;
- **the instruments that already exist** (the lineage gate, the profiles with the channel split, the per-cycle cells).

**REFUSED (before the next cell):**

1. **L751's mechanism as the explanation** - the world player never played the profiled plan, the c10 corpus's plan is the
   natural one, and the c10 bundle kept the world's member; the carrier is one of three changed bricks and only the rotation
   names it.
2. **The cycle-11 cell as a second three-brick change** - build it with two known-good members and one new one, or its
   number will be unattributable exactly like cycle 10's.
3. **The anchors at 100-200 games as the level claim** - the champion cell's honest interval includes parity; the NETWORK
   cell is ±9.5. Two 4 000-game cells (~5 h) make the owner's headline honest.
4. **"8 000 pooled, SE 0.53"** on the ladder cells - 4 000 and 0.79, and the bar at that size is 3.3; restate the last three
   links as 2 SD readings.
5. **The rotation's "DEAD as a lever"** - the census-targeting is dead; the style corpus as a kind stays open (METHOD 12),
   and the pre-flight (codes non-zero, `policyForced > 0`, treated build rate above control) is the way back.
6. **Any deploy-gate spend now** - at 61.5 the gate is 15 SE below its bar; run it only after the 4 000-game NETWORK cell
   reads ≥ 65.

**RULE ZERO.** The ladder is not out of levers: it has an *unattributed* 19-point regression (the cheapest lesson on the
table), a world lever that has paid once and is being repeated, and a policy brick never swapped under control. If cycle 11
and the diagnosis both come back flat, the next constraint change is not another corpus - it is the **ruler**: the champion
cell at 4 000/direction and the NETWORK cell at 4 000 are the two instruments that can see 1 point, and a lineage that
cannot see its own level will keep spending corpora on coin flips.
