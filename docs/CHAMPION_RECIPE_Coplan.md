# CO-PLAN: the champion's recipe, re-measured - and what to apply at cycle 4

The co-planner's answer to `docs/CHAMPION_RECIPE.md`. Every number below is read from an artefact on disk, named in the
line. Where I disagree with the decomposition I say so with the artefact that disagrees, and I refuse three things at the
end. The plan is built for **cycle 4**, whose corpus (`C:/ares/spl/cycle4`, 18 000 games, `zero_cycle3` vs `zero_cycle2`,
`sell=false`, seed 4201) was at 3 408/18 000 at 14:58 and is done in ~1 h.

---

## 0. The artefacts re-read (so the reader can check every sentence)

| what | file |
|---|---|
| the champion's bricks | `D:/ares/bundles/2026-12-07_phaseworld4/models/{value_1,value_2,value_3,phase,mulligan}/train_metrics.json` |
| the 1282 port | `C:/ares/bundles/2026-12-12_ach1282/{RUN.json,models/value_1/train_metrics.json}` |
| the champion's policy link | `D:/ares/bundles/2026-12-07_policyit5_s2/models/policy/ce_metrics.json` |
| the lineage's bricks | `C:/ares/runs/zero_cycle{1,2,3}/{v_s1,v_s2,v_s3,v_c2,v_mix,v_mix3,phase,mulligan*,policy}` |
| the pairs' world | `C:/ares/pack/{planmix,it3,nocode/rot0..9}/manifest.json` |
| the lineage's search behaviour | `C:/ares/tmp/cycle{2,3}_gen.log`, `C:/ares/tmp/champ1282_gen.log`, `C:/ares/tmp/served_net1282.log` |
| the axis | `docs/LEDGER.md` L488, L496, L533, L543, L560, L656, L657, L668, L684; rows 734/735/736/737 (`C:/ares/tmp/row73*.md`) |
| the code that decides | `OnePlySearch.java:1623-1627` (the menu's nets), `:2226-2255` (the gate), `comparable.py:339-375` (volume), `:294-338` (distinctness), `:548-562` (lineage mode) |

---

## 1. Corrections to the decomposition (Q6) - ten, each with the artefact

| # | the doc says | the artefact says | why it matters |
|---|---|---|---|
| 1 | §2 table: the trio's metrics are `2026-12-12_ach1282/models/value_*` | ach1282's `value_2/value_3` carry **no `train_metrics.json`**; its `value_1` is the **2 000-game achievement fine-tune**: R2 **0.5993**, AUC 0.9279, `epochs 2`, `lr 3e-4`, `dropped 268`, data `champ1282sp`. The 0.5483/0.6155/0.5853 are **phaseworld4's** (and `planmix`'s) | the cited numbers are right, the citation is one hop off; the *deployed* value_1's own recipe is a fine-tune, not the trio's |
| 2 | value_3 = `nocode/rot8+rot9` | `phaseworld4/models/value_3/train_metrics.json` data = `rot0,...,rot9`, **ten** arms, 19 999 games | the third member is a **rotation set**, not "two rotations" - and that is the recipe we have never used (§4) |
| 3 | "the trio is three DIFFERENT worlds ... a decorrelated ensemble" | the champion's three corpora share **no games**: `planmix = plancond + it3` (manifest `source`), `it2`, `rot0..9` are three disjoint sets. They are *time*-nested, not sample-nested (`planmix` contains `it3`, written by the `it2` player whose play is `value_2`'s corpus) | the right defect name for us is **game sharing**, not "same world": seed ⊂ seed+c2 ⊂ seed+c2+c3 shares 32-100 % of the games between members. This is the sentence the plan must carry (L438/L444's rule is exactly this) |
| 4 | §1: the bricks that play are `phaseworld4`'s | value/phase/mulligan are; the **policy** is `policyit5_s2`'s (`it3`, 19 999 games, **2 epochs**, prev = phaseworld4's) | "the five-link chain" is right, "the bricks that play are phaseworld4's" is right for four of five |
| 5 | §5.3: "Policy: 3 epochs (the champion's ce_metrics)" | `policyit5_s2` and `policyit6_s2` used **2 epochs**; 3 is `train_policy_ce`'s **default**, i.e. **ours** | the change is a subtraction, not an application of the champion's recipe - and our own curves still improve at epoch 3 (cycle 3 BUILD_CARD val 0.685→0.647→0.627) |
| 6 | §4.2: phase `AUC 0.9102` vs `0.8474`, so "more rows help" | 0.9102 is on `phaseworld4mix` rows, 0.8474 on `cycle3` rows - **cross-corpus AUC is not a comparison** (L645). Our phase already trains on **204 217** rows at **17 941** games against the champion's **214 131** at 31 999 | "more rows" is not what the numbers say; what separated the champion's four phase mixes was the **build-phase share** (L533/L543), not the row count |
| 7 | §4.3: "our V's sd 0.513 vs 0.912, so `junkMargin ≈ 66`" and §5.4 "expected ~43" | the measured 0.513/0.912 is the **value trio on BUILD_CARD rows**; the gate governs **MULLIGAN only** (`junkGate=MULLIGAN`) and `OnePlySearch:1623-1627` loads **`mulliganModels`** for that menu. A second, self-consistent scale exists in every generation log: `mean V(best build) − V(stop)` = **+199.7** milli (champion, `champ1282_gen.log`) vs **+68.1** (cycle 3) vs **+33.2** (cycle 2) | **the threshold is in the mulligan critic's units**, and the doc's own two answers (43, 66) disagree. Correct derivation in §5 |
| 8 | §6: "49.4 % against the RANDOM anchor" | correct (row 737: 1 976/4 000 paired, mean 67.8 vs 68.0) - but the **corpus's** RANDOM seat is a different opponent: `cycle3_anchor4k/scores.csv` reads our player **97.5 %** (3 893/4 000, 84.7 vs 51.1 points) | two "RANDOM"s: the generator's uniform seat and the **legacy heuristic anchor**. Conflating them is how "we beat RANDOM 97 %" and "we are level with RANDOM" both get written down |
| 9 | §4.1: "c3 alone (17 941) misses the bar by 59 games - a fact to declare" | `cycle3_gen.log`: `stoppedReason: DISK_LOW`, 17 941 of 18 000 - the run was **cut by the 25 GiB floor**, not planned. And the bar is 18 000 only because **no port is declared** (`comparable.py:358-359`); the champion's own slots were 0.9×{39 999, 20 000, 19 999} = {35 999, 18 000, 17 999} | the shortfall is an **instrument event**, and the fix is 15 minutes of generation (§3), not a waiver |
| 10 | §3: "cycle 2: R2 0.6694/0.6388/0.6559" | 0.6694 is cycle 1's `v_s1` (the seed) **carried** into cycle 2; only `v_c2` (0.6388) and `v_mix` (0.6559) were trained at cycle 2 | small, but it hides the champion's own pattern: **one member is old and carried** (L656) - which the cycle-4 trio can use (§3) |

One more, not an error but a fact the doc does not carry: the merged packs that prove the nesting (`seed_c2`, `seed_c2_c3`)
are **deleted** (L521), so today the shape is provable only from `zero_cycle3/RUN.json.built_from`, not from a gate.

---

## 2. The six optimisations, ranked (Q1)

Ranked by **expected effect per cost**, with the honest size of the effect. The scale for "effect" is the record's own: the
ensemble's 3-vs-1 shape was worth **6.6 points** (L684); a world added to own-play **+1.2** (L488); a phase corpus **+2.3/+2.0**
then **not distinguishable from 50** across four seeds (L560, spread 2.76); the cycle bar is **3.0** (PLAN_ZERO v4).

| # | optimisation | evidence | expected | cost | verdict |
|---|---|---|---|---|---|
| 1 | **Trio on three game-disjoint cycles** {c2, c3+top-up, c4} | the champion's three corpora are disjoint (§1.3); our overlap is 32-100 %; the gate compares **paths**, not games, so it passes the defect today | 0 to +2, **below the cycle bar** - taken as hygiene, not as strength | 15 min generation + 2 trainings (~20 min); the c2 member already exists | **DO** (§3) |
| 2 | **The mulligan is not a null brick at deploy time** - retrain it on c4 and re-derive `junkMargin` on the **mulligan net** | `junkGate=MULLIGAN` + `playout=MULLIGAN` both read the mulligan net (`OnePlySearch:1623`); our deployed mulligan is **cycle 1's** `mulligan_nomask` (AUC 0.5056, best epoch 1) and the cycle-2/3 policy's MULLIGAN head has **collapsed** (`top1 1.0`, val loss 4e-5) | unknown sign; the brick has been frozen for two cycles and it is the V of two live flags | 1 training (min) + 2×30 games | **DO, measured** (§5) |
| 3 | **Phase on a mix chosen by build-share**, 6 epochs | L533/L543: the paying mixes are the build-heavy ones (+2.3, +2.0 vs 0.0); L560 discounts the axis to ~0 ± 1 | 0 to +2 | 1 training + one merge if the mix is needed (21 GiB, deleted after) | **DO, conditionally** (pre-screen P1) |
| 4 | **Policy: keep 3 epochs**, chain on c4 | the champion used **2**; our curves still improve at 3 | ~0 | 3 min | **DO as-is** (reject the doc's change) |
| 5 | **Phase 4 epochs "the champion's"** | our `best_epoch` is **6/6** (c1), **5/6** (c2), **4/6** (c3) - the bricks use the last epochs they are given | **0, with a risk of undertraining cycle 4** | - | **REJECT** |
| 6 | **Mulligan "carried, nothing to optimise"** (and "a null brick") | it is the gate's and the playout's V (§2 above) | - | - | **REJECT the claim**; the brick moves (item 2) |
| 7 | **Search config unchanged** | the cell refuses mismatched non-model flags (`league_run:334`), so a config change needs its own instrument | 0 | - | **ACCEPT**, with §5's one exception |

**What I would call cosmetic**: the epochs change (#5, a no-op through best-epoch selection) and "carry the mulligan" (#6,
which is not a decision but a choice to leave a live flag on a dead net). **What is real**: the trio's disjointness, the
mulligan/gate path, and - the doc's miss - the two champion ingredients in §4. The *parameters* are indeed already ours
(verified: `train_value.py` defaults 4/4096/1e-3/512,256/max99/1e-3/margin); the **data shape** is not, and the largest
single difference is not the nesting but **what the corpora are** (§4).

---

## 3. The trio (Q2)

**Is {c2, merge, c4} decorrelated? No.** The merge is `seed+c2+c3` (55 941 games, `v_mix3`'s data): **32 % of it is c2** and
it *contains* c3. A member trained on it shares games with the c2 member by construction. The gate passes it because
`comparable.py:294-338` compares the `data` **path strings**, and the merge's path differs - the exact class of "a gate that
cannot see the defect it was built for". It is also the wrong *direction*: slot 1 of the champion is the **widest** world
(40k), and a 56k merge in slot 1 makes the oldest games the majority of the newest member.

**{c2, c3, c4} is the right shape, and the 59 games are cheap to close.** c3 stopped at 17 941 with `DISK_LOW`
(`cycle3_gen.log`) - an instrument event, not a plan. Close it honestly:

```powershell
# 500 games in the SAME world as cycle 3 (the cycle-2 player vs the cycle-1 player), a seed that is not 3201
py -3 ml/gen_corpus.py --out C:/ares/spl/cycle3_topup --games 500 --games-per-chunk 500 `
    --bundle C:/ares/bundles/zero_cycle2 --opponent-bundle C:/ares/bundles/zero_cycle1 `
    --threads 14 --seed 3801 --max-rows-per-game-type 16 --set ares.agent.sell=false
py -3 ml/pack_and_prune.py --data C:/ares/spl/cycle3_topup --out C:/ares/pack/cycle3_topup --candidates
py -3 ml/pack_merge.py --packs C:/ares/pack/cycle3,C:/ares/pack/cycle3_topup --out C:/ares/pack/cycle3t
```
18 441 games ≥ 18 000. The volume bar's purpose is "not a subset sold as a sample" (L438/L444); a 500-game redraw of the
same world meets it and changes nothing measurable (volume is dead, L668) - and it **does not** launder the world: the same
generator, the same opponent, a different draw. Cost: ~90 s of generation at 5.5 games/s, 1.1 GiB of raw (deleted by
`pack_and_prune`), ~0.3 GiB of pack, a **10.8 GiB** merge, ~15 min of I/O in total. Then:

- slot 1 = **`v_c2`** - *already trained* (`C:/ares/runs/zero_cycle2/v_c2`, data `cycle2`, 18 000, R2 0.6388, 268 dropped).
  Reusing an older member is **the champion's own pattern** (L656: `it2` carried unchanged through five bundles).
- slot 2 = a new member on `cycle3t` (18 441).
- slot 3 = a new member on `cycle4` (18 000).

**A fourth member? No.** `members=3` is the deployed shape and L657 measured the fourth member at **50.00 % [48.45, 51.55]**
- neutral, for a third of the inference cost. The champion's curve needed exactly three.

**The pre-screen that decides whether any of this can matter** (minutes, no games - build it, 15 lines):
add to `ml/common_pack_score.py` the **pairwise Pearson r of the members' per-row predictions** and the **per-menu argmax
disagreement** on one common pack. `dR2` alone cannot see redundancy. Falsifier: if the three members disagree on **< 10 %**
of decisions, the ensemble is a 1-member player, the disjointness change cannot be resolved, and the finding is recorded and
the slot count revisited - before the cell, not after.

---

## 4. What the champion did that we have never done (Q3) - the doc's real miss

The decomposition treats the champion's trio as "three worlds". Read from the packs, it is three **different kinds of
corpus**, and we have only ever produced one kind (plain self-play):

| champion slot | what it actually is | why it exists | do we do it? |
|---|---|---|---|
| `planmix` (40k) | a **world** (the conditional phase plan, 20k) **merged with** own-play (20k) | L488: a world the player does not create; +1.2 over 10 000 | **never** - no cycle has generated a world |
| `it2` (20k) | the **previous generation's** own play | the on-policy lever (L485: two laps, not a loop) | yes (our cycles) |
| `nocode/rot0..9` (20k) | a **card-practice rotation**: 10 arms × 2 000 games, each `--prefer-cards` on a **disjoint set of the least-practised cards**, `AGENT:AGENT` (`ml/rot_gen.py`) | L374: the corpus is broad and thin (266/300 cards built, top-10 = 15 % of builds, median 42 builds per covered card); depth rotation **buys strength more of the same games does not** (L383) | **never** - we have no rotation at all |

**This is the miss.** Our measured deficit is precisely the card channel: cycle 3's world reads **cards 5.9, resources 8.5**
(row 737) against the champion's **10.4 / 20.5** (L725/L730). Our corpora are broad and thin in the same way the champion's
were, **and we have never applied the champion's remedy for it**. The rotation is the one ingredient of the recipe that is
(a) aimed at our worst measured channel, (b) purely generator-side (allowed: `--prefer-cards` is a generator flag, the
deployed player is untouched), (c) 20 000 games = ~1.2 h, and (d) cheap to pre-screen: count the card coverage of c4's
candidate pack first (`ml/action_coverage.py`, `ml/card_offered.py`); if our coverage is already at the champion's 266/300 and
the top-10 share is already ~15 %, the rotation has nothing to deepen and the next lever is the world (row 1). **This is
cycle 5's corpus, not cycle 4's** - cycle 4's corpus exists and the ladder must run.

The second never-done ingredient is the **world** (row 1). The record's value-side world paid +1.2 and the phase-side worlds
+2.0/+2.3 before L560 discounted the axis; it needs an `AGENT_V2` seat (`gen_corpus` refuses otherwise) and 20k games. It is
the plan's next-corpus candidate after the rotation, and it is where a *conditional* behaviour (a phase profile that depends
on the opponent's engine) can enter the lineage for the first time.

Two declared non-differences: our corpora are capped at **16 rows/game/type** against the champion's **8**
(`planmix`: 319 992 rows / 40 000 games), which reweights the type mix in every brick; and our player's search disagrees with
its policy on **56.0 %** of decisions against the champion's **38.8 %** (`cycle3_gen.log` vs `champ1282_gen.log`), with the
policy declining **8.0 %** of build offers against the champion's **38.1 %**. Neither is a lever this cycle; both are facts a
later plan must price (the second one says our distillation is not absorbing the search).

---

## 5. The junkGate / mulligan path (Q4) - and the exact derivation

**Three facts first, because they change the question.**

1. The gate governs **one menu** (`junkGate=MULLIGAN`) and that menu's V is the **mulligan critic**
   (`OnePlySearch:1623-1627`), not the trio. The doc measured the trio. **The number in §4.3 is in the wrong unit and on the
   wrong net.**
2. Our deployed mulligan is **cycle 1's** brick, trained on the zero's random world: AUC **0.5056**, R2 0.0898, `0` dropped,
   best epoch 1 - a near-constant net. It is the V of `junkGate` **and** of `playout=MULLIGAN`.
3. The policy's MULLIGAN head has been a **constant since cycle 2** (`ce_metrics.json`: `top1 1.0`, val loss 4e-5 at cycle 2
   and 3). So the mulligan decision is made by a constant, and the gate that should override it is calibrated in the units of
   a different net. **This is the silent-no-op class the project banned three times (L410/L412/L416).**

**The derivation, in three measurements (no cells):**

1. **The scale, from an instrument that already prints.** Every generation prints
   `mean V(best build) − V(stop)` in milli: champion **+199.7**, cycle 3 **+68.1**, cycle 2 **+33.2**. That is the same
   quantity the gate compares, measured on the same code path, for both bundles. Ratio 68.1/199.7 = **0.34** →
   `junkMargin ≈ 117 × 0.34 = 40`.
2. **The menu itself.** Run each bundle for **30 games** with `-Dares.agent.search.debugJunk=true` and read the line the code
   prints (`OnePlySearch`, `[JUNK]`):
   `… gated decisions, free N (x %), gap min / mean / max milli`. Do it for `zero_cycle3` and for `2026-12-12_ach1282` **in
   the same world** (both are 1282/`2026-12a`, so this is one flag apart). Set
   `junkMargin_new = 117 × sd(gap_ours) / sd(gap_champion)`, i.e. the **same z** in the new net's units.
3. **The operating point, as a check.** Compare the two **free-removal rates** at their own margins (the champion's is 39.3 %
   of gated decisions, L496 = 2.8 gated/game). If the z-derivation and the rate-matching disagree, **the menu's shape has
   moved** and the rate wins (it is the decision, the z is a proxy).

**Falsifiers (any one stops the number):**
- **Inert**: free removals **0 per game** at the new margin → the gate does nothing; either the margin is still wrong by a
  factor of the scale, or the mulligan net cannot order the menu at all. In that case the correct move is **not** a smaller
  margin, it is `-Dares.agent.mulligan=false` declared as a behaviour (Review 34 C.iii's recommendation) or the fresh brick
  of item 2 - chosen by the discard rate, not by taste.
- **The gate becomes the decider**: **> 8** gated decisions/game fire → the margin is too loose and the "free removal" rule is
  acting as a rule, not as a tie-break.
- **No fire at any margin in [20, 200]** → the mulligan V's gap distribution is degenerate; declare the brick dead and the
  decision to the policy.

**And the causal claim, if the owner wants one**: `junkMargin` is a **global** property and `treatedSeat()` does not gate it
(CRITIQUES:199-221 already asked for this), so a one-seat treatment cell is **impossible today**. Price it honestly: ~30 min
of Java (key the margin to `treatedSeat` like the other treatments) + a test that the two seats see different margins, then
`ml/treatment_cell.py` at 4 000/direction. Without that code, the margin can only enter as a **declared config of the next
cycle**, priced by the cycle cell - which is a statement about the player, not about the margin.

---

## 6. Cycle 4: the order, the commands, the pre-screens (Q5)

**Order matters for three reasons**: the corpus is generating (no cell and no second corpus until it ends, `NOW.md`'s
one-cell rule); `pack_and_prune` is the only legal pack step (row 735); and a mix dies with its member (L521).

### Step 0 - while the corpus runs (all cheap, no JVM-heavy work)
- **P1 the phase mix**: `py -3 ml/phase_mix.py --data C:/ares/spl/cycle4 --names D:/ares/tmp/names_2026-12a.json` (run it on
  the **raw**, before packing - `phase_mix.mix_from_pack` has no CLI). **Decision rule**: if c4's build-phase share (1+2) is
  **>= 0.42** (the champion's paying mixes: 0.421, 0.455), the phase trains on **c4 alone**; if it is lower, merge c4 with c3
  and train on the pair (35.9k games) - the mix that maximises the build share, not the cumulative one.
- **P2 disk**: `py -3 ml/disk_audit.py` before any new pack. C: was **70.1 GiB** at 14:50; cycle 4's raw is ~14-40 GiB.
The coverage census (P2 of the old ordering) needs the **pack**, not the raw: it is Step 1b below.

### Step 1 - the pack (after `SELFPLAY done`)
```powershell
py -3 ml/pack_and_prune.py --data C:/ares/spl/cycle4 --out C:/ares/pack/cycle4 --candidates --space-ratio 0.4
```
(The raw must not be deleted by any other step; `pack_and_prune` is the check that row 735 bought.)

### Step 1b - the coverage census (feeds cycle 5's rotation)
`ml/action_coverage.py` (and `ml/card_offered.py`) on the candidate pack: how many of the playable cards are offered and
built, the top-10 share, the median builds per covered card. The champion's reference (L374): **266/300, 15 %, 42**.
Falsifier for the rotation: if c4's coverage is already at ~266/300 with a ~15 % top-10 share, the broad-and-thin defect is
not ours and the rotation's target must be the **low-yield** cards instead of the unbuilt ones.

### Step 2 - the bricks (the champion's recipe, with this plan's three corrections)
```powershell
# the trio: c2 (carried - the champion's own pattern, L656), c3 topped up, c4
py -3 ml/train_value.py --packed C:/ares/pack/cycle3t --out C:/ares/runs/zero_cycle4/v_c3 `
    --target margin --names D:/ares/tmp/names_2026-12a.json --drop-prefix cards:in_my_hand_ --epochs 4 --seed 1
py -3 ml/train_value.py --packed C:/ares/pack/cycle4 --out C:/ares/runs/zero_cycle4/v_c4 `
    --target margin --names D:/ares/tmp/names_2026-12a.json --drop-prefix cards:in_my_hand_ --epochs 4 --seed 1
# the phase: 6 epochs (not 4 - see §2 #5), mix per P1
py -3 ml/train_value.py --packed <C:/ares/pack/cycle4 | C:/ares/pack/cycle34mix> --out C:/ares/runs/zero_cycle4/phase `
    --types PICK_PHASE --target margin --names D:/ares/tmp/names_2026-12a.json --drop-prefix cards:in_my_hand_ --epochs 6 --seed 1
# the mulligan: fresh, and with 0 dropped columns (the champion's shape) - no --names/--drop-prefix
py -3 ml/train_value.py --packed C:/ares/pack/cycle4 --out C:/ares/runs/zero_cycle4/mulligan `
    --types MULLIGAN --target margin --epochs 4 --seed 1
# the policy: the chain, 3 epochs (ours; the champion's 2 is a subtraction)
py -3 ml/train_policy_ce.py --packed C:/ares/pack/cycle4 --out C:/ares/runs/zero_cycle4/policy `
    --prev C:/ares/runs/zero_cycle3/policy --epochs 3
```
Then the bundle, with cycle 3's flags **verbatim** (so `sell=false` and the 13 types arrive):
```powershell
py -3 ml/make_bundle.py --out C:/ares/bundles/zero_cycle4 --flags-from C:/ares/bundles/zero_cycle3/RUN.json `
    --policy C:/ares/runs/zero_cycle4/policy `
    --value C:/ares/runs/zero_cycle2/v_c2,C:/ares/runs/zero_cycle4/v_c3,C:/ares/runs/zero_cycle4/v_c4 `
    --phase C:/ares/runs/zero_cycle4/phase --mulligan C:/ares/runs/zero_cycle4/mulligan
```
`junkMargin` **stays 117 in the bundle** at this step: changing it would break the cell's flag alignment with cycle 3
(`league_run:334`) and confound the brick cell with a config. The margin is §5's own line, entered later by its own
instrument.

### Step 3 - the gate (before any cell)
```powershell
py -3 ml/comparable.py --policy C:/ares/bundles/zero_cycle4/models/policy `
    --value C:/ares/runs/zero_cycle2/v_c2,C:/ares/runs/zero_cycle4/v_c3,C:/ares/runs/zero_cycle4/v_c4 `
    --phase C:/ares/runs/zero_cycle4/phase --mulligan C:/ares/runs/zero_cycle4/mulligan `
    --laps 4 --lineage-cycle 4 --common-pack C:/ares/pack/served_net1282
```
Why that pack: in lineage mode the same-rows rows are **diagnostics** (`comparable.py:548-562`) and the absolute bars are only
skipped **when a common pack is passed** (`:365`, `:465`). `served_net1282` is the lineage's declared ruler (rows 733/734).
The pack is foreign to us and *not* foreign to the champion - so the row is a diagnostic in the champion's favour, and the
gate's teeth are the shape rows: 3 distinct corpora (**with §7.1's new nesting row**), the 268 masks, 18 000 per slot,
4 laps, 14 heads, the 0-dropped mulligan.

### Step 4 - the pre-screen (200 games, minutes)
```powershell
py -3 ml/check_player.py --model C:/ares/bundles/zero_cycle4/models --games 200 `
    --set ares.agent.sell=false --set ares.obs.layout=2026-12a --keep C:/ares/spl/cycle4_profile
```
plus the `[JUNK]` run of §5 (30 games, `-Dares.agent.search.debugJunk=true`) on `zero_cycle4` and `zero_cycle3`.

Read-outs and their bars (PLAN_ZERO's signature + this plan):
- phase-3 pick rate **>= 12 %** (clause 1; below it, the cycle ships only if it clears strength, and the miss names the next
  attempt);
- BUILD_CARD stop **<= 70 %** (clause 3 - cycle 3's policy declined 8.0 %, so this should be far inside);
- the card+resource channel **>= 9.3 points** (30 % of the champion's 30.9; cycle 3 reads 5.9 + 8.5 = 14.4 at the world
  level - the same read must come from the profile, which is the player, not the world);
- **`[JUNK]` free-removal rate > 0 per game** - the falsifier of §5.

### Step 5 - the ladder cell (the verdict)
```powershell
py -3 ml/league_run.py --axis bundle --pairs zero_cycle4:zero_cycle3 --swap --games 4000
```
4 000/direction (8 000 pooled, SE 0.53), both bundles gated, `sell=false` on both sides. **Verdict bar**: pooled **>= 52.5 %**
with CI low **> 50.5** (PLAN_ZERO v4). The two directions are diagnostics (L718).

### Step 6 - the anchor (every second cycle, not every cycle)
The legacy RANDOM anchor at 4 000 paired games resolves ~2.2 points; cycle 3 read **49.4 %** (row 737). Read it now to keep
the series, and **do not** make it the verdict - the ladder is internal by design and the anchor's non-transitivity is already
measured (row 737).

---

## 7. What I would refuse

1. **`junkMargin=66` (and `43`) as a conclusion.** It is a number on the wrong net (§1.7) and the doc carries two answers.
   What I sign: the three measurements of §5, the margin that comes out of them, and a fire count that is not zero. A gate
   that has been inert for two cycles must be *shown* to fire before it is re-tuned.
2. **The {c2, merge, c4} trio.** It satisfies the gate's string check while keeping the defect it claims to fix (32 % of the
   merge is the c2 member). A gate that passes it is worse than no gate, because the shape then looks audited.
3. **"Phase 4 epochs" and the 3-epoch policy.** Both move *toward* the champion's number and *away* from our own measured
   selection (best epoch 6/5/4 of 6; val still falling at epoch 3). They are the two changes that look like compliance and are
   not improvements.

Two more, smaller: **a fourth member** (L657: exactly neutral) and **the anchor as a per-cycle gate** (2.2-point resolution
against a 1-point question, and L560's 2.76 spread says the phase-style rulers are coin flips).

---

## 8. The one number, and the next attempt

**The one number cycle 4 produces**: the **pooled swap of cycle 4 against cycle 3** (8 000 games, 4 000/direction), against
the bar **52.5 % with the CI low above 50.5**. Everything else in this plan is a pre-screen for it or a brick it carries.

**The expected value, stated honestly**: the recipe work of §2 is **hygiene** - it removes a sample-sharing defect the gate
cannot see and a two-cycle-old frozen brick from the V of two live flags. Neither is expected to clear the 3.0 cycle bar. The
ladder's own gains (61.6 %, 72.2 %) came from *new corpora written by a better player*; the recipe is what keeps that engine
honest, not what replaces it.

**So the next attempt is named now** (RULE ZERO): **cycle 5's corpus is the card-practice rotation** - 10 × 2 000 games,
`AGENT:AGENT` on the cycle-4 player, each arm `--prefer-cards` on a disjoint set of **our** least-practised cards
(`ml/rot_gen.py`'s shape with our own `rot_sets.json`, computed from c4's coverage census), packed per arm and trained as the
**first member** of the trio, with the coverage census as its pre-screen. It is the champion's slot-3 recipe applied to the
one channel where we are measurably poor (cards 5.9 vs 10.4, resources 8.5 vs 20.5). If the rotation is a null at the gate
or at the cell, the next attempt after it is the **world in slot 1**: the champion's `planmix` shape (a
`--phase-profile-when opponentBlueAtLeast:2` world merged with own-play), which our lineage has never generated.

**And the two instruments this plan adds** (each is an executable check, METHOD 4):
1. `comparable.py`: a **nesting row** - member *i*'s corpus inside member *j*'s *merge source-closure* is a failure unless
   declared. The provenance must survive the pack's deletion: `pack_merge` writes `sources` into the manifest and
   `train_value.py` copies it into `train_metrics.json`. Today the three merges that would prove our nesting are gone.
2. `common_pack_score.py`: the members' **pairwise prediction correlation and argmax disagreement** on one pack - the
   decorrelation read that `dR2` cannot give, minutes and no games, before any trio cell.
