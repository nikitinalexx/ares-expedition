# Review 37 - 15/12, round 6: why the player cannot move

Adversarial critic (METHOD 27/28), round 6. Read: `docs/LEDGER.md` rows 740-760 (752's retractions, 753's brick rotation,
754-758's world ladder, 755's NETWORK anchor, 756's disk pass, 759-760's `[JUNK]` pair and its null), my rounds 4 and 5,
`docs/CHAMPION_RECIPE.md`, the bundles `zero_world2`, `zero_world`, `zero_cycle8`, `2026-12-12_ach1282` (RUN.json,
`built_from`, hashes, `train_metrics`, `ce_metrics`), the packs `seed_zero`, `cycle8`, `world_ps0`, `world2`, `world3`,
`world4`, `world4_c8`; the profiles; the live `vol60` run; and the raw cell JSONs and logs under `C:/ares/tmp/league_*`
and `C:/ares/tmp/*.json`. I started **no** cell: `vol60` was generating at 2.9 games/s throughout (the one-cell rule).

**The measurements I added (all reproducible):**

1. **The two ensembles on one pack** (`common_pack_score`'s forward pass, my own script): the champion's trio
   {value_1, value_2, value_3} and the lineage's {v_c8, v_world, v_world2}, on `cycle8`'s rows (120 000) and on
   `served_net1282`'s rows (23 991).
2. **The `vol60` corpus's own result** (53 637 finished games, `scores.csv`): zero_world2 vs zero_cycle8 = **48.4 %**
   (25 659 / 27 387 / 591 ties, mean margin -1.8), channel split per seat.
3. **The cell JSONs re-read against the bundle named first** (`league_world_world2`, `league_world2_world3`,
   `league_world2_world4`, `league_rot_*`, `league_c3c4`, `league_c4c5`, `league_c5c6`, `league_c6c7`), plus the
   `[COMPARE] RESULT` log lines that carry `aAvgWinPoints`.
4. **The two policies' head histories** (`ce_metrics.json`) and both bundles' flags, head counts and widths.
5. **The score/round/turn figures of the champion-vs-NETWORK cell** (`C:/ares/tmp/bundle_vs_network_2026-12-12_ach1282.json`).

---

**VERDICT, three parts.**

1. **The proximate cause is a sign error, not a ceiling.** `league_world_world2`'s two directions are, from the logs:
   `zero_world-vs-zero_world2` aWins 1053 / bWins 921, aScore **0.533**, aAvg **82.1** vs 78.7; and
   `zero_world2-vs-zero_world` aWins 891 / bWins 1089, aScore **0.4505**, aAvg **78.1** vs 82.7. So **zero_world wins both
   directions (54.1 % to 45.9 %) and outscores zero_world2 by ~4 points** - and **L754 records the opposite** ("world2 beats
   world by 54.1 %"). L757 is inverted the same way (world3 is **+1.4**, not -2.8). The "current best" is **zero_world**
   (cycle 9), the last three bundles are all behind it, and the 60 000-game corpus is generating from the one that is 8.2
   points worse. The ladder did not stall at 51 %; the *selection* put a worse player in the seat and then measured the
   ladder on it.
2. **The structural bottleneck, measured after the correction, is the economy's conversion under contest.** Against RANDOM
   the lineage's card+resource channel is 46-49; against an equal opponent (the 53 637 `vol60` games) it is **24.5**
   (cards 8.6, resources 15.9) - **below the champion's own-games 30.9**; and against NETWORK the lineage's *own* score is
   **95.9** against the champion's **108.2** (the opponent's 91.1 vs 89.0: the gap is our scoring, not his). The economy is
   a win-more engine: it halves when the opponent competes for the same resources.
3. **What is NOT the bottleneck** (all measured below): the value ensemble (equal to the champion's on the champion's own
   pack), the calibration across states (the champion's members are *more* dispersed and it is the stronger player), the
   plan (converged), the observation and the search flags (identical), the chain length (longer), and the bricks' own-rows
   fit (the highest R2, 0.7402, belonged to the *regression* player).

---

## A. The bottleneck, mechanism by mechanism

### A0. First, the one that is not on the list: the selection signal

`vol60`'s corpus is the independent confirmation. It is `zero_world2` (seat 0, `noSwap`) against `zero_cycle8`, and after
53 637 games the current best is **48.4 %** against the cycle-8 player - while `zero_world` measured **53.65 %** against the
same c8 (L749, corrected in round 5). If the ladder were transitive, world2 (world +4.1) would be ~57 % against c8. The
corpus says it is *below* 50. Both instruments now agree with the corrected cells: **world2 is behind world.**

So the answer to "why cannot the player move" begins with: *for the last four links it was not trying to.* The ladder's
chain of pairwise mirrors is exactly the instrument the record has repeatedly shown to be transductive (L574, L658) and
here it produced an 8-point sign error that survived four rows because nobody re-read the `aScore` against the bundle
named first. The `vol60` run - 80.2 GiB, 53 637 games - is a corpus of the *second-best* player, generated to feed a
"volume" hypothesis that was itself inherited from another line (A/B, below).

### A1. The ensemble's collinearity - **disproved as the bottleneck**

On `cycle8`'s 120 000 rows:

| member | R2 | AUC | meanPred | sdPred |
|---|---|---|---|---|
| lineage v_c8 | 0.6835 | 0.9365 | -0.096 | 1.288 |
| lineage v_world | 0.6802 | 0.9362 | +0.146 | 1.282 |
| lineage v_world2 | 0.5912 | 0.9030 | +0.022 | 1.332 |
| **lineage ensemble** | **0.6846** | 0.9353 | | |
| champion value_1 | 0.6209 | 0.9170 | -0.066 | 1.336 |
| champion value_2 | 0.6167 | 0.9137 | -0.104 | 1.317 |
| champion value_3 | 0.6154 | 0.9113 | +0.051 | 1.290 |
| **champion ensemble** | **0.6442** | 0.9223 | | |

Pairwise r: lineage 0.973/0.917/0.920; champion 0.947/0.941/0.952. On the champion's own pack (`served_net1282`) the two
trios read **0.588 (lineage) against 0.594 (champion)**, and both ensembles add the *same* **+0.027** over their mean
member. The lineage's members are more collinear *on their own world*, less collinear *on the champion's*, and its members
are individually *better* on their own world - and the player is 15 points behind. **The ensemble is not the bottleneck; it
is the one thing that is measurably at the champion's level.** (The owner's hypothesis that "the ensemble is one player"
is half-true - r 0.97 on its own world - but the champion's r is 0.95, and the ensemble gain is identical.)

### A2. Calibration across states - **disproved**

On the champion's pack the champion's own members read meanPred **0.683 / 0.865 / 1.016** (a spread of 0.33) against the
lineage's **0.678 / 0.721 / 0.657** (0.06). The champion - the stronger player - has the *more* dispersed calibration and
wins anyway. A level offset is not what separates them. (The methodology, METHOD 10, still says a cross-state bias matters
for the phase picker; it is simply not the discriminator here.)

### A3. The policy as the ceiling - **open, evidence mixed, never controlled**

- The BUILD_CARD head: the lineage's val 0.5424 -> 0.5143 -> **0.4871**, top1 **0.808**; the champion's 0.6448 -> **0.6071**,
  top1 0.749. The lineage's card head **fits its corpus better**.
- DRAFT_CARDS: lineage 0.667, champion 0.716. PICK_PHASE: lineage 0.495, champion **0.578**. BUILD_INPUT: 0.723 vs 0.717.
- The search-policy disagreement: the lineage **45-56 %**, the champion **38.8 %**; the policy declines **6.5-7.7 %** of
  offered builds, the champion **38.1 %**.
- Both policies: 14 heads, hidden `[256,128]`, 1282. The lineage's is the 10th-11th lap (3 epochs each), the champion's the
  5th (2 epochs each) - the chain length is *not* a deficit; the lineage's is twice as long.

The policy decides the *card* on the hand menus (`OnePlySearch:2262-2265` keeps the policy's candidate) and the *act/stop*
is the search's. So the lineage's "build 93 % of offers" versus the champion's "decline 38 %" is a *search* difference, and
the card identity is the policy's. The lineage's search overrides its policy more often - a weaker prior *in play* even
where its fit is better - but this is a hypothesis, not a measured defect, and it has never been swapped under control.

### A4. The search's landscape - **never ablated on this lineage**

The search takes **85 %** of the decision time (`searchShare 0.85` in every generation log) and is the *same* code and the
same flags as the champion's. The V it reads is equal to the champion's offline (A1). So the search cannot be the
*difference* - but whether it is *helping at all* (versus the policy alone) has never been measured here, and it is the
cheapest unmeasured question in the frame: if the policy-alone player reads the same against NETWORK, 85 % of the compute
is churn and the 45-56 % disagreement is noise; if the policy alone is much worse, the policy is the weak link and the
corpus's card choices are the search's.

### A5. The training target - **not the difference**

Both use `--target margin`, `--scale max99`, `--clip 40`, `--drop-prefix cards:in_my_hand_` (268); the champion's five
bricks and the lineage's use the same recipe. The clip-1.5 arm was +0.6 (L748), and the label scale is comparable (the
lineage's `cycle8` pack label sd 1.58 in target units against the champion's pack 1.78). The target cannot be *the*
difference between two players trained with the same target.

### A6. The observation - **not it**

Both 1282 (`bb5a02d3f816b7bb`), both masked 268, both 14 policy heads. Nothing to fix.

### A7. The corpus's world - **the strongest candidate, and now measured**

The one number that was missing from the owner's list is the channel split against an *equal* opponent, and `vol60`
supplies it because both seats are lineage players (world2 vs cycle8, 53 637 games):

| seat | total | TR | forests | cards | resources | miles | awards |
|---|---|---|---|---|---|---|---|
| world2 | **79.9** | 29.9 | 10.7 | 8.6 | **15.9** | 4.2 | 10.6 |
| c8 | 81.7 | 30.1 | 10.7 | 8.8 | 17.0 | 4.5 | 10.6 |
| *the champion vs itself (L725)* | *85.0* | *28.7* | *10.5* | *10.4* | *20.5* | *4.2* | *10.6* |
| *the lineage vs RANDOM (`world_profile`)* | *123.7* | *41.5* | *13.6* | *13.9* | *35.1* | *6.3* | *13.3* |

Against RANDOM the lineage's channel is **46-49**; against an equal self it is **24.5** - a 47 % collapse - and against the
champion's 30.9 in its own games it is **6.4 points short**. The champion's own economy is *stable* across opponents; the
lineage's is not. That is a statement about the *style of the corpus*: every corpus the lineage has ever trained on is its
own play one link apart (`cycle_k vs cycle_{k-1}`) plus a **phase-profiled** world. A phase profile changes the *plan*; it
never changes the *economy*, and the economy is the channel that carries the margin (L622: resources on cards 33.4 % of the
variance). The lineage has never had a corpus in which its card/resource engine is *contested* by an opponent whose economy
is better.

And the champion's *only* config difference from the lineage is the one that manufactures the style: the champion has **no
`ares.agent.sell` key** (default **true**: it sells voluntarily); the lineage sets `sell=false`. `sell=false` was the
lineage's single largest world gain (+13.2, L736) - and it is the flag the 66 % champion does not use. A win-more economy
built by a flag the stronger player rejects is exactly what A7's numbers describe.

---

## B. The smallest experiment, the next move, and the volume run

### B0. First: the sign audit (free, half an hour) - nothing else is trustworthy before it

Re-read every cell JSON against the bundle named *first* in its file name (`aScore` = that bundle's score; the two logs above
prove it), correct L754 and L757, and re-state the ladder. Until that is done, "the current best", "the world lever is
exhausted" and "the player cannot move" are all statements about a player that is 8 points below the real one. The audit is
also the missing guard: a 20-line check in `league_run` that prints `candidate score = aScore or 1-aScore` per file, and
refuses a row where the two directions' candidate scores differ by more than 5 points (they should sum to ~1).

### B1. The smallest experiment that tells which mechanism: a three-point NETWORK table on the *real* best

`zero_world` (not world2), three readings against the same fixed opponent, 4 000 games each (SE 0.79 each; a difference of
two has SE 1.12):

| arm | the question | mechanism |
|---|---|---|
| as-is | the honest level of the best at 4 000 (never measured: the 61 % was 100 games on this bundle, the 51 % was 4 000 on world2) | the ruler |
| `ares.agent.search=off` | is the 85 %-of-time search helping at all? | A4 |
| `ares.agent.sell=true` | is the champion's config better against the ruler? (declared caveat: the SELL_CARDS head is inherited, and the search's sell is priced by a V trained on a no-sell world) | A7 |

Cost: 3 × 4 000 games ≈ **4-5 h**, no new corpus, one copy of the bundle per arm. This single table answers "how strong is
the best", "is the search worth its 85 %" and "was `sell=false` a win-more illusion" - the three questions the record has
never asked at the ruler.

### B2. The never-controlled brick: one policy cell (1.5 h, after B1)

`zero_world` with the world's policy replaced by the c8 policy (the c10 rotation's design, one brick, 4 000 pooled). The
policy is the only brick the ladder has never swapped; the two behaviour gaps (disagreement 56 vs 38.8 %, build-decline 7
vs 38.1 %) are policy-side and unexplained.

### B3. The volume run: let it finish, do not train the next *best* member on it as own-play

- **The generator is wrong**: `vol60` is world2 (8.2 points below `zero_world`). Its member would learn the weaker player's
  economy.
- **The prior is from another line**: L676's curve (2k 24.7 % → 20k 36.3 % → 40k 50 %) was measured on a **from-scratch
  member in the champion's body**, not on the ladder's corpus volume - and the ladder has already run 18k and 36k corpora:
  the 36k links paid +3.5, +3.35, +1.4 (L744-L747), i.e. no volume jump. The volume lever's evidence is a from-scratch
  member's play level vs games, which is a statement about how *starved* a fresh member is, not about a mature player's
  next link.
- **The disk**: 80.2 GiB of raw now (1.53 MB/game measured against the recipe's 1.4), C: 66 GiB free at 07:46, and the
  pack (~18 GiB) must be written while the raw exists. It fits, but only because L756's cleanup ran; the *next* 60k corpus
  cannot coexist with this one, and the retention rule should say so with the raw's budget in it.
- **What to do**: let it finish (~25 min), pack it, and use it - if at all - as a **league world** (two comparable players,
  60k games: a legitimate contrast corpus) rather than as "the current best's own play". And only after B0.

### B4. The next move that could actually move the number: a corpus whose economy is contested (≈6 h)

The measured deficit is the **economy under contest** (A7), and the lineage has never trained on a corpus written against a
*different economy*. The one legal, strong, differently-styled opponent we have is the **served champion** (`--opponent-bundle
2026-12-12_ach1282`, a past self in the owner's sense: `gen_corpus`'s league corpora are explicitly "still self-play"). Its
own economy yields 30.9 against the lineage's 24.5, and its per-opponent stability is the thing the lineage lacks.

- **The corpus**: 18-20k games, `zero_world` (seat A, `noSwap`, seat-pinned policy) vs the champion (seat B, its own models,
  `sell=true`), `sell=false` on our seat only; pack; merge with own-play (the champion's `planmix` shape); one new member,
  the phase and policy on the merge; the one-brick trio design.
- **Why it is not another "world"**: the record's worlds are *phase profiles* (a plan). This one is an *economy* - the
  opponent competes for cards, blue actions and the draft. It is the only corpus kind on the axis where the measured deficit
  lives.
- **Cost**: generation ~1.5-2 h (a legal corpus size), pack ~0.3 h, merge ~0.3 h, 3 trainings ~0.5 h, gate, one 4 000-pooled
  cell ~1.5 h ≈ **6 h**, and it would be the first corpus in the lineage whose opponent's card+resource channel is *higher*
  than ours.
- **The prior, stated honestly**: league corpora were behind on two cells (L638/L639: -6.37, -2.20/-3.97); the value-world
  mixes were +1.2, +3.65, +1.2. So the prior is *mixed*, and the falsifier must be pre-registered: if the corpus's
  card+resource channel (both seats) is not higher than our own-play corpora's, the world did not contest anything and the
  corpus is another own-play link.

### B5. The ranking, with costs

| # | the spend | answers | cost |
|---|---|---|---|
| 1 | **the sign audit** (B0) | which player is the best at all | 0.5 h |
| 2 | **the three-point NETWORK table on zero_world** (B1) | the honest level, the search's worth, the sell flag | 4-5 h |
| 3 | **the one-brick policy cell** (B2) | the last never-controlled brick | 1.5 h |
| 4 | **the contested-economy corpus** (B4) | the measured bottleneck | ~6 h |
| 5 | the champion anchor at 4 000/direction | parity with the served bricks (deploy prerequisite) | ~3 h |
| - | **not**: another own-play link, the same-profile world again, the `[JUNK]` margin (L760 is a clean null), the phase search (closed by L712-L718), the card rotation (dead by census). | | |

---

## C. What the champion has that this lineage does not: the three largest structural differences

Both bundles were read side by side (flags, heads, widths, metrics, `built_from`). The bricks are **not** a difference
(A1: equal on the champion's pack); the plan is **not** (converged within 1.6 points); the observation and the search flags
are **identical**; the chain is **longer** in the lineage.

1. **The corpus's opponent distribution.** The champion's trio is three *kinds*: `planmix` = a **conditional plan world**
   (plancond + it3), `it2` = an **own-play era**, `rot0..9` = a **ten-arm style rotation**. Two of the three were written
   with a *different policy or plan on the other seat*. The lineage's trio is {own-play cycle, world+own-play merge,
   world+own-play merge}: one kind (own-play) plus a **phase profile**, which is a plan, not an economy. The lineage's
   corpora have never contested its economy; the champion's did.
2. **The `sell` flag, i.e. the economy's style.** The champion's RUN.json has no `ares.agent.sell` key - **default true** -
   and the lineage's sets it **false**. This is the only config difference in the two bundles, it is the lineage's largest
   single world gain (+13.2, L736), and it is the flag the 66 % player rejects. The measured consequence: the lineage's
   equal-opponent channel 24.5 against the champion's 30.9, and its own score vs NETWORK 95.9 against the champion's 108.2.
   A style that wins against RANDOM by 40 points and loses against an equal opponent by 6 channel points is the profile of
   a *win-more* economy, and the flag is its source.
3. **The policy's prior.** The champion's search-policy disagreement is **38.8 %**, the lineage's **45-56 %**; the
   champion's DRAFT head reads 0.716 against 0.667 and its PICK_PHASE head 0.578 against **0.495** (the lineage's phase
   head is a coin flip and is overridden by the playout). The BUILD_CARD head is the one place the lineage is *better*
   (0.808 vs 0.749) - so this is a real asymmetry, not a clean deficit, and it is the reason B2 (the policy cell) is
   ranked above another corpus.

---

## D. What rows 752-760 over-claim or get wrong

1. **L754 is sign-inverted** - the largest error in the lineage's record. `zero_world` wins both directions (53.3 % with
   aWins 1053 and 54.95 % with bWins 1089; aAvg 82.1/82.7 against 78.7/78.1), so the cell reads **world 54.1 %, world2
   45.9 %**, and the "current best `zero_world2`" is a player **8.2 points behind**. The row's own parenthetical proves it:
   `53.3 % [0.5111, 0.5548]` is `zero_world`'s aScore and `45.05 % -> 54.95 %` is `zero_world`'s bScore - both numbers are
   the *world's*, averaged as if they were world2's.
2. **L757 is inverted the same way.** `zero_world2-vs-zero_world3` aScore 0.4758 and `zero_world3-vs-zero_world2` 0.5042
   give world3 **51.4 % ( +1.4)**, not 47.6 % (-2.8). So "a different profile does not pay" is unsupported: the build-heavy
   profile *did* pay a little over world2 (while remaining ~7 below world), and the row's own confound (world3's own-play
   ingredient was cycle8, world2's was c10) was noted and then ignored in the conclusion.
3. **L755 retracts the wrong thing.** The 61.0 % [51.4, 70.6] was measured on **zero_world** (100 games); the 51.0 %
   [49.5, 52.6] on **zero_world2** (4 000 games). They are two different players, and the difference is the L754 inversion,
   not noise. What should be retracted is "the current best is world2"; the *level* of the best (61 % on 100 games) is
   still unresolved, not refuted.
4. **L755's counts contradict its score**: 2 041 wins / 1 903 losses / 56 ties over 4 000 games is **51.7 %**, not 51.0 (and
   the quoted CI [49.5, 52.6] is centred on 51.05). One of the three numbers is mis-transcribed - a small thing that would
   have caught the big thing if the counts had been checked against the score, as `bundle_accept.pooled` does for pools.
5. **L758's "the world lever is EXHAUSTED by its own rule"** is a statement about a ladder that was going backwards. The
   corrected series is world +3.65 (c8→world), **-8.2** (world→world2), world2→world3 +1.4, world2→world4 +1.2 - i.e. the
   world lever *stopped* at `zero_world`, and world3/world4 are local moves around a worse player. The right sentence:
   "the world ladder's second link was a regression; the lever has one paid application, not three".
6. **L760's "every measured lever inside the current frame is spent or null"** is true only of the knobs that were tried.
   Four levers inside the frame have *never* been measured: the search's own contribution (A4), the policy swap (A3), the
   `sell` flag against the ruler (A7), and a corpus whose opponent contests the economy (B4). "Spent" is a fact; "closed"
   is not, and the row's own RULE ZERO read then proposes the *volume* - whose prior is from another line - instead of the
   three unmeasured ones.
7. **L759's `[JUNK]` derivation is not reproducible**: the `[JUNK-TYPE] MULLIGAN` lines for the two 30-game runs are not in
   any surviving log (the `junk_ours`/`junk_champ` directories hold corpora; the `[JUNK]` lines that survive - 16 176 gated
   at 85 % free, 25 834 at 83 % - are from *other* menus). The *treatment* (L760, 50.0 %) is reproducible; the *derivation*
   of 25 milli is a memory. Keep the log next to the row.
8. **L756's disk pass was right and is already spent**: C: was 168.1 GiB after the 125 GiB deletion; it is **66 GiB** now
   with `vol60`'s raw at **80.2 GiB** (1.53 MB/game measured, against the recipe's 1.4). The retention rule is right; the
   raw's budget and the burn rate (~100 GiB/day) belong in it, or the next 60k corpus will start with a disk refusal.
9. **L753's "the 19-point loss is now a measured decomposition"** is honest about the ~8-11 unattributed points, but the
   three recoveries (7.2 + 4.1 - 0.4) are not additive: the three bricks were retrained *together* on the drifted corpus, so
   each swap measures "one brick restored inside a bundle that still carries the other two" - the interaction term the row
   names is real, and the correct statement is "the member is the largest single carrier", not "the decomposition".

---

## The one number

**zero_world 54.1 % to zero_world2 45.9 %** - the cell that L754 records the other way round. It is the answer to the
owner's question in its first form: the player could not move for four links because the ladder's selection read the winner
of the world2 link backwards, put a player 8.2 points behind its own best in the "current best" seat, and then generated a
60 000-game corpus from it.

Beside it, the structural number: **the lineage's card+resource channel is 46-49 against RANDOM and 24.5 against an equal
opponent, where the champion's is 30.9** - the economy that wins by 40 against RANDOM is the one that loses the resource
race against a real opponent.

---

## What I sign, and what I refuse

**SIGNED:**

- **the world hand-over as the one paid corpus lever** (c8 → world, +3.65, verified; its interval clears parity);
- **the one-brick rotation** (L753) as a correct instrument and its decomposition (the member carries most of it; the policy
  carries nothing);
- **the two instrument corrections** of L752 (the 4 000-game cells, the champion-cell interval) - they were taken;
- **the `[JUNK]` null** (L760) and the `sell=false` economy gain in the *world* (L736) as measured facts about the world;
- **the champion's own level** as the target and the only ruler that resolves 1 point.

**REFUSED (before the next spend):**

1. **L754 and L757 as written** - the winners are inverted; the current best is **zero_world**, and the ladder must be
   re-stated from the raw cells before any further link. (The 20-line `league_run` guard is part of the fix.)
2. **`vol60` as "the current best's own play"** - its generator is the player 8.2 points behind; let it finish and use it, if
   at all, as a league world, not as the own-play corpus of the best.
3. **The volume lever as the next attempt** - its prior is a from-scratch member's curve in the champion's body, and the
   ladder's own 18k/36k corpora show no volume jump. The unmeasured levers (B1's search/sell table, B2's policy cell) come
   first, and they are cheaper.
4. **Any claim that "the frame is exhausted"** - four levers in the frame have never been measured, and the measured
   bottleneck (the economy under contest, A7) is exactly the axis those four address.
5. **The `[JUNK]` derivation** as a reproducible measurement - the logs are gone; the null stands, the derivation does not.
6. **A new corpus before B0/B1** - with the selection signal inverted, another corpus is a coin flip on the wrong player.

**RULE ZERO.** The next attempt is not another knob and not another 60k corpus of the same kind. The smallest experiment
that can move the number is the **three-point NETWORK table on the real best** (as-is / search-off / sell=true, 4-5 h):
it prices the search, the champion's config and the honest level in one table, and it is the first time the lineage would
be measured at the ruler where the gap lives. Then the **contested-economy corpus** (the best vs the served champion, ~6 h),
because the one channel that carries the margin is the one no corpus in this lineage has ever contested. If both come back
flat, the constraint to change is the **ruler** (the champion cell at 4 000/direction is the only instrument that can see
1 point), not the corpus.
