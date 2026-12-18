# WHAT IS TRUE NOW - the ledger on one page

**The ledger (`docs/LEDGER.md`) is the evidence: 625 rows, one per question, ~0.8 MB, and it must stay append-only - a claim is
retracted where it lived (METHOD 24/30). This file is the DIGEST: the state of the project, every line with the row it comes from.
It is what a reader (or a wake) should read first; the ledger is what a dispute is settled with.**

Update rule: when a row changes the state, change ONE line here in the same commit. Never delete a line without the row that
replaced it.

## The player

| fact | value | row |
|---|---|---|
| served champion | `2026-12-12_ach1282` (pointer in `D:/ares/CURRENT_CHAMPION.txt`; the SAME bricks ship in the repo's `models/` and Heroku serves them through the `Procfile`) | L692/L696 |
| its level | **66.34 % [65.29, 67.36]** vs NETWORK, 8 000 (seed 700), replication 65.33 % [64.28, 66.37] (seed 701) - parity with `2026-12-09_j117`'s 66.58 +- 1.03 (L627); the difference is the two correctness fixes, not strength | L688/L693 |
| what the current code adds | the search's projection sees milestone points and Austellar's +3 TR; the observation says WHO achieved each milestone (22 columns, layout 2026-12a) | L623-L625, L685 |
| the bar a candidate must clear | 66.6, not 65.8 | L627 |
| NETWORK is a weak ruler | the honest player is ~a coin flip against it (48.8 % [47.3, 50.4], 4 000) - our past selves are the ruler | L201 |
| **the new lineage's base** | `2026-12-10_j117_remap` = the champion's six models remapped to 1260 (identity on the 1 256 shared names, 0/0/1 on the four new ones). Its 67.1 % [65.6, 68.6] against NETWORK is the SAME 4 000 games as L627's sample 1 - an exact identity, not an independent sample, and it must never be averaged with 66.58 | L647 |
| **the new lineage's fresh bundles** | `2026-12-11_L1260` (10 000 games) 22.05 % and `_L1260b` (20 000 games) 30.84 % against the remapped champion: **the transition is free, the BRICKS are not** - and which brick costs the 69 points is being attributed (fresh trio + champion's phase vs champion's trio + fresh phase) | L645/L646/L647 |
| **zero lineage, rounds 26-28** | best unchanged `zero_world` 58.6 % [57.1, 60.1] vs NETWORK 4k and 43.24 % [42.16, 44.33] vs champion bricks 4k/dir; round-26 clip-aware score-twin fine-tune of `value_3` repaired own/opponent VP derivative but failed member A2 collateral; round-27 A2-preserving repair passed all 19 held-out screen bars (own/op derivative 0.817/0.765, op -0.825/-0.769, max A2 delta 0.082/0.084, no A2 fires, fit slightly improved), brick gate COMPARABLE and RANDOM sanity, but the locked 4k swap cell was NULL 49.85 % (CI [48.30,51.40], 0 failed; NULL <51.5 %) -> no confirm/anchors; round-28 from-scratch residual-target trio with exact score-difference addition (`value_mlp_residual`) passed exact +1/-1 derivative and residual-fit (+0.021 pooled dR2) but FILTER_REJECT on 7/17 screen bars: absolute fit dR2 -0.020/-0.013, pooled -0.016 (CI low -0.022), member dR2 -0.010/-0.022/-0.020, and A2 trio max delta 1.610/1.541 (milestone_SPACE_BARON_me) -> no bundle/gate/cell; round-29 local/unpushed hotfix c6884482 corrected the matched-STOP milli-scale unit bug (invalidating old L796/L797/L798 evidence) and changed live phase-3 blue STOP behavior to an unvalidated search value-STOP gate; C.1 scoped prevalence (31 720 count>=2 blue menus, parent STOP 0, deployed STOP 7 594/23.94%) and corrected blue labels (11 882 rows, 2 782 STOP) passed probe GO, but the locked 240x16 paired-world outcome gate was FILTER_REJECT (mean stop delta +0.4286 < +0.5 and stop-subset bootstrap CI low -1.426 < 0; diff +2.176 CI[+0.102,+4.322] and AUC .5516 passed) -> no retrain/bundle/cell; corrected standard replay drifted/VOID; hotfix remains local/unpushed unvalidated behavior change, no strength claim; no push/deploy/served edit without verdict and owner sign; round-30 STOP-stratified paired-world test (1200 STOP + 400 ACT x K=16, fresh box, locked bars, pre-registered weighted AUC) completed and was FILTER_REJECT (exit 3, 4/5 bars fail): mean_delta_stop -1.0961, stop-subset bootstrap CI [-1.3852,-0.8112], diff +0.3934 CI[-0.1844,+0.9805], weighted AUC 0.5756 PASS; committed blue V-STOP hotfix c6884482 remains local/unpushed unvalidated behavior and is not supported/harmful on STOP-labeled decisions at this gate; no retrain/bundle/cell/serving edit; next signed plan must gate/rollback or justify larger replayable test, plus named value-STOP ablation/alternative STOP supervision/SELL_CARDS_LAST_ROUND/new mechanism/priced constraint; never endpoint; round-31 fail-loud gated the unvalidated live blue value-STOP override behind `ares.agent.search.blueStopValueGate` default OFF (policy-decides/pre-hotfix blue decision behavior; matched-milli correction and VALUE action ranking retained), preflight PASS, and the locked one-seat 4k swap cell (gate ON vs OFF, 2000 games/direction seed 49350) read HARM_CONFIRMED 41.1625 % [39.6397,42.6853] (pooled 4000 games 1622W/2329L/49D, direction gap 3.475 pts), consistent with L805; no retrain/bundle/serving change; local/unpushed only; blue policy head still zero STOP supervision; next are fresh-state VALUE comparator diagnostic/repair, gated policy-decides/alternative valid STOP supervision, SELL_CARDS_LAST_ROUND, new self-play mechanism/consumer, priced owner constraint proposal; never endpoint; round-32 fresh balanced replication pilot (120 STOP + 120 ACT x K=8, fresh seed0 4940000) reproduced the comparator direction (STOP delta -1.117, AUC 0.458 STOP; pooled AUC 0.547) and the pro-STOP residual on both strata (STOP -1.689 pts, ACT -0.966 pts) while pre-registered test-half calibration replication was FALSE (CI crosses 0) and partial count proxy NULL; refresh alignment and per-candidate top2/spread are NOT measured by the existing schema; no live/default/flag change; next is a fresh-state comparator instrument with refresh-aligned STOP and per-candidate distribution, plus the named STOP supervision/SELL_CARDS_LAST_ROUND/new mechanism/priced constraint continuations; never endpoint; round-33 read-only comparator diagnostic (fresh balanced 120 STOP + 120 ACT x K=8, seed0 4941000; new bluestopcomparator mode) measured refresh-aligned STOP and per-candidate scores: all pre-registered repair-license components FALSE (refresh STOP delta -0.217 pts CI excludes 0 but below 20-milli bar and flips 11/120 STOP labels; calibration test-half current -1.241/aligned -1.196 pts CI crosses 0 with no >=0.25 pt improvement; aligned AUC 0.495 vs current 0.502; count wedge 12.21 mean below 20-milli bar despite strong count relation Spearman 0.808, high-low wedge +23.73 milli and residual -2.397 pts CI excludes 0 => named for fresh count-stratified diagnostic); current AUC 0.502 pooled/0.398 STOP still replicates direction mismatch; no live/default/flag change; no refresh-parity repair licensed; next are count-stratified fresh diagnostic, STOP supervision/SELL_CARDS_LAST_ROUND/new mechanism/priced constraint; never endpoint; round-34 fresh larger count-stratified diagnostic (240 STOP + 240 ACT x K=8, seed0 4942000) shows STOP delta -1.192 pts (CI [-2.050,-0.334]), test-half calibration residual significant for current (-1.724 pts) and aligned (-1.592 pts) paths, count/max-selection wedge-count relation TRUE (Spearman 0.842; high-low +25.79 milli CI [20.99,30.60]) while refresh-alignment material and high-count residual-excess bars are FALSE; pre-registered count-aware OLS M2 fit on train improves held-out test residual/MAE/AUC (AUC 0.526 vs 0.460) => M2 diagnostic signal only, licensing a separate signed fresh outcome-sample repair test (no tuned/deployed change); next also SELL_CARDS_LAST_ROUND, gated/alternative STOP supervision, new mechanism, priced constraint; never endpoint; round-35 fresh prespecified-M2 count-aware repair test (no refit; 240 STOP + 240 ACT x K=8, seed0 4943000) gave REPAIR_FAIL 3/4 bars: repair pooled AUC 0.5701/STOP 0.5545 >= bars and calibration residual mean improved -0.923 -> -0.081 pts (MAE 5.225 -> 5.024), while pooled AUC gain +0.0287 < +0.05; STOP delta -0.849 pts CI [-1.654,-0.044]; no live/default/flag change; next is a larger fresh evaluation of the same prespecified M2 (no refit), plus SELL_CARDS_LAST_ROUND, gated/alternative STOP supervision, new mechanism, priced constraint; never endpoint; round-36 larger fresh prespecified-M2 repair evaluation (no refit; 360 STOP + 360 ACT x K=8, seed0 4944000) gave REPAIR_FAIL 3/4 bars: repair pooled AUC 0.5830/STOP 0.5464 >= bars and calibration residual improved -1.283 -> -0.279 pts (MAE 5.628 -> 5.231), while pooled AUC gain +0.04691 < +0.05 (short by 0.00309); STOP delta -0.396 pts CI [-1.052,+0.259], ACT -1.991 pts CI [-2.800,-1.182], diff +1.589 pts CI [+0.545,+2.615]; no live/default/flag change; next are a fresh/licensed resolution of the AUC-gain question, SELL_CARDS_LAST_ROUND, gated/alternative STOP supervision, new mechanism, priced constraint; never endpoint; round-37 precision/CI analysis across round35+36 fresh rows (n=1200, no refit) found the prespecified M2 calibration improvement precise (raw residual mean -1.139 -> -0.200 pts; paired MAE gain +0.319 pts CI [+0.206,+0.435]) while pooled AUC gain +0.0396 has paired bootstrap CI [-0.0088,+0.0858] covering 0 (STOP +0.0543 CI [-0.0223,+0.1282]; ACT +0.0348 CI [-0.0394,+0.1086]); round35/36 remain REPAIR_FAIL, no bar retune/live change; next is a fresh adequately powered pre-registered AUC-gain evaluation (~3,600+ positions) or SELL_CARDS_LAST_ROUND, gated/alternative STOP supervision, new mechanism, priced constraint; never endpoint; round-38 read-only selllast teacher-validity pilot (240 positions x K=8, seed0 4950000) gave FILTER_REJECT all five bars (mean delta -0.031 pts CI [-0.462,+0.400], positive share 0.133, world-half Pearson 0.033, even -0.314/odd +0.252): live top1-vs-alt2 mandatory-sale signal not validated as a pairwise teacher, no training/corpus/live change; next are a different sale teacher/label via fresh signed plan, M2 adequately powered fresh AUC evaluation, gated/alternative STOP supervision, new mechanism, priced constraint; never endpoint; round-39 adequately powered fresh prespecified-M2 evaluation (no refit; 1800 STOP + 1800 ACT x K=8, seed0 4945000, n=3600) gave REPAIR_FAIL 2/4 bars: repair STOP AUC 0.5411>=0.50 and calibration residual improved -1.363 -> -0.383 pts (MAE 5.500 -> 5.184, |mean| gain 0.980) pass, while repair pooled AUC 0.5480<0.55 and pooled AUC gain +0.0266<+0.05 fail; STOP delta -0.657 pts CI [-0.958,-0.357], ACT -1.930 pts CI [-2.283,-1.577], diff +1.271 pts CI [+0.813,+1.739]; no live/default/flag change; M2 count-aware comparator not validated; next are a genuinely different STOP mechanism/teacher or gated/alternative supervision, sale teacher/label, new mechanism, priced constraint; never endpoint; round-40 extreme-contrast selllast pilot (deployed top1 vs search worst; fresh 240 positions x K=8, seed0 4960000) gave FILTER_REJECT 4/5 bars: mean paired delta +3.227 pts CI [+2.224,+4.231], positive share 0.6625, both state halves positive (+2.820/+3.634), but world-half raw Pearson reliability 0.199<0.30 (sign 0.567, Spearman-Brown 0.332) fails; no training/corpus/live change (first attempt reused seed0=4950000 and was archived before analysis); next are a fresh reliability-focused extreme-sale evaluation or gated/alternative STOP supervision, new mechanism, priced constraint; never endpoint; round-41 reliability-focused extreme selllast pilot (deployed top1 vs worst, fresh 480 x K=16, seed0 4965000) gave FILTER_REJECT 4/5 bars: mean paired delta +3.973 pts CI [+3.415,+4.531], bootstrap CI [+3.432,+4.527], positive share 0.7479, state halves +4.248/+3.698, but world-half raw Pearson 0.2135<0.30 (sign 0.6229, Spearman-Brown 0.3519) fails; no training/corpus/live change; next are a lower-variance non-terminal sale label or larger-world pre-registered reliability protocol, gated/alternative STOP supervision, new mechanism, priced constraint; never endpoint; round-42 pre-registered K=32 reliability test of the extreme-contrast selllast signal (deployed top1 vs search worst; fresh 480 states x 32 worlds, seed0 4970000) gave TEACHER_GO all 5 bars: mean paired delta +3.928 pts CI [+3.444,+4.413], bootstrap CI [+3.450,+4.422], positive share 0.7521, world-half raw Pearson 0.4814>=0.30 and sign agreement 0.7333>=0.55 (Spearman-Brown 0.6499), state halves even +3.973/odd +3.884; no training/corpus/live change; licenses only a separate signed sale-card teacher/consumer plan; next are a contrast-profile diagnostic (random/median/rank-stratified alternatives), a signed sale-card teacher/consumer plan, gated/alternative STOP supervision, new mechanism, priced constraint; never endpoint; round-43 contrast-profile pilot of the sale top1-vs-lower-median pairwise signal (fresh 240 states x K=32, seed0 4980000, read-only selllast --altChoice median) gave CONTRAST_NULL 0/5 bars: mean +0.209 pts CI [-0.232,+0.650], bootstrap CI [-0.237,+0.658], positive share 0.4833, world-half Pearson 0.1217<0.30 (sign 0.533), state halves even -0.069/odd +0.488; with top1-vs-worst TEACHER_GO (+3.928, Pearson 0.481) and top1-vs-second null (-0.031), the detected sale signal is tail-only and near/middle alternatives are indistinguishable from live top1; no training/corpus/live change; next are gated/alternative valid STOP supervision, a new self-play mechanism/consumer with cheap pre-screen, a concrete tail-avoidance sale teacher/consumer plan, priced constraint; never endpoint; round-44 pre-registered K=32 blue STOP outcome-label reliability/cross-fit pilot (fresh 120 STOP + 120 ACT x 32 worlds, seed0 4985000, read-only bluestopcomparator, gate off) gave LABEL_FAIL 0/3 bars: pooled mean delta STOP-vs-ACT -1.185 pts CI [-1.601,-0.770] (STOP -0.504, ACT -1.866) but world-half pooled Pearson -0.081 (sign 0.479), and selecting halfA>0 rows (n=89) gives held-out halfB mean -1.569 CI [-2.645,-0.492], positive share 0.303, AUC 0.446; cross-fitted terminal outcome positive-filter at K=32 is not a valid STOP teacher; no training/corpus/live change; next are a lower-variance non-terminal/immediate-state STOP label or explicit critic/model label, new self-play mechanism/consumer with cheap pre-screen, concrete sale-tail consumer, priced constraint; never endpoint; after owner critique stopped read-only round-45 and ran a real own-play candidate on zero_world: fresh 20k self-play corpus (seed 51001, 1,577,761 rows) -> packed -> masked value member v_ow1m (val R2 .6271, AUC .9147) -> bundle zero_world_ow1 (value_1 replaced) -> 4k swap cell vs zero_world: pooled 50.76 % (2006W/1945L/49D), CI [49.21,52.31], direction gap 0.3, 0 failed -> NULL (pre-reg CI low>50 failed; point +0.76); common-pack member R2 gain +.0027/trio +.0009; next is combined value+phase+policy own-play iteration and decision-change audit, not closure; no live/served change ; combined own-play candidate zero_world_ow1_full (value_1 v_ow1m + new phase + new policy from zero_ownplay_r1) read pooled 49.56 % (1961W/1996L/43D), CI [48.01,51.11], direction gap 0.3, 0 failed -> NULL; root cause: new phase worse on foreign pack R2 .6502 vs .6594/AUC .9272 vs .9292; next isolation zero_world_ow1_vp (new value_1 + new policy, OLD phase) built and smoke-gated, full 4k swap pre-registered before data; no promotion/live/served change; never endpoint ; isolation candidate zero_world_ow1_vp (new value_1 + new policy, OLD phase) read pooled 50.90 % (2014W/1942L/44D), CI [49.35,52.45], direction gap 0.6, 0 failed -> pre-registered NULL but +0.90 pts (above +0.76 single-value, vs 49.56 combined): removing the regressed phase recovered +1.34, confirming phase was the drag; next is a pre-registered independent 8k confirm cell (seed 52006, 4000/dir); no promotion/live/served change; never endpoint ; independent 8k confirm of zero_world_ow1_vp read pooled 50.06 % (3958W/3949L/93D), CI [48.96,51.15], direction gap 0.8, 0 failed -> NOT CONFIRMED; prior 4k + fresh 8k pooled 12k = 50.34 % CI [49.44,51.23]: the +0.90 was noise and the 20k own-play iteration is a NULL on strength; root-cause: own-play fixed point/foreign R2 gain only +.0027; next are the omitted mulligan brick audit/retrain and a genuinely new distribution/mechanism, no live/served change; never endpoint | L762/L765/L796/L797/L798/L799/L800/L801/L802/L803/L804/L805/L806/L807/L808/L809/L810/L811/L812/L813/L814/L815/L816/L817/L818/L819/L820/L821/L822/L823 |

## What actually paid (the owner's question, 13/12)

| mechanism | number | row |
|---|---|---|
| a value member on the player's OWN recent play | it1 +2.8, qmatch +3.6, it2 +2.4 | L460 |
| the PHASE critic refitted on a league/plan world | +3.1 self-play, +2.8 vs NETWORK | L507 |
| a conditional PLAN world + the player's own 20 000 | +1.2 over 10 000 | L489 |
| the row cap 16 (phase rows at zero simulation cost) | +2.3 coverage | L639 |
| a correctness fix in the search's projection | +0.78 | L627 |

Nothing else measured pays. The BUILDER era was a RULER failure, not a brick failure: 66.34/65.33 vs 66.58 is parity, the
knowledge is free (50.10/50.04), and the "-14" is 6.6 of ensemble shape plus ~7.4 of the member (L682/L684). The corpus
story ends at L699 (own play no longer yields a better member). Search-as-teacher (METHOD 17), exploration (L168/METHOD 22)
and leagues (L638/L639) are each closed by measurement, and the world axis closes with two numbers (L708).

## The rulers (how a claim is accepted)

1. **A/B swap** for a mirror; **one-way with the CHAMPION in the same cell** for a past self or a clamped opponent (the opponent's
   weakness cancels instead of being estimated) - L628/L637/L638.
2. **8 000 games** for a level (+-1.0); 4 000 (+-1.5) is a gross-break detector; a 1 500-game cell is a screen, not a verdict.
3. **A candidate must lose nowhere** and beat the champion somewhere; coverage = the minimum over the held-out set - L628/L637.
4. The **mirror is saturated** (L247) and proves nothing on its own; RANDOM sanity is measured in the same run (METHOD 15).
5. A **paired arm on the same seeded deals** (joined by the mulligan hand, because the game id is a creation-order counter) answers
   causal questions about a decision - `ml/austellar_paired.py`, `ml/paired_level.py` - L634.

## What the game's economy says (measured)

| fact | value | row |
|---|---|---|
| which channel carries the margin | resources on cards **33.4 %** of the variance, TR 12 %, printed card points 3 % | L622 |
| income pays when | only when phase 4 resolves: **24.9 % of rounds = 5.9 collections a game** from the seats, 8-9 with the dummy | L620 |
| collecting gives | MC = mcIncome + TR + 4 (7 with the upgrade, 1 + a double produce) | L620 |
| the hand limit | 10, sold down at round end | L620 |
| the milestone channel | all eleven types made visible was worth **+0.78 +- 0.95** - inside the noise | L627 |

## What the agent can and cannot see

| fact | value | row |
|---|---|---|
| BUILDER (the 11th milestone) | **invisible**: the pool has 11 types, the observation 10; **27.1 %** of games have it in play | L636 |
| milestone scales | one column per type, normalised by that type's own target (Gardener 0/1/3/2/3/1, Energizer 1/10) - not mixed | L636 |
| resource stocks | `mc`, `plants`, `heat` ARE encoded; `steel`/`titanium` have **no stock** - they are discounts (2 MC/point on building, 3 on space) | L640 |
| the hand block | masked in every critic; worth +1.6 honestly, and ~29 points against NETWORK in the product config | L195/L239 |
| the RISK object (the second moment) | **closed by measurement**: the action's spread within a decision is 1.059 (p90 1.18) and the 27 % argmax disagreement is near-tie noise (margin gap ~0.4 points, sigma ratio 0.98); the P(win) head is a monotone map of the margin (Brier 0.1440 vs isotonic 0.1426) | L711 |
| the strength axis inside the constraints | **CLOSED with a row per mechanism**: search teacher (METHOD 17), exploration (L168), league (L638/L639), 4th member (L690), own-play freshness (L699), observation (L701), depth (L702), worlds (L708), privileged teaching (-29, L239). The next gain needs a CONSTRAINT change (a new data source or a ruler below 1 point) - the owner's call | L709/L710 |
| the PEEK (future cards) | **closed for the learned agent**: the observation is invariant to the order of the projects deck, the corporations deck and the opponent's hand (bit for bit, both seats); the determinizer permutes them and keeps only the multiset; every ranking path determinizes, and the single real-order call only detects a draw and is discarded | L705 |
| what the critics CANNOT price | a card's identity: correlation with printed points +0.09..+0.14; the objective (margin) does not reward cards | L613/L614 |

## What is closed (do not reopen without a new measurement)

| lever | verdict | row |
|---|---|---|
| the policy loop (self-distillation) | **saturated**: three points +1.45, +0.86, -0.17/-0.03 | L617 |
| the plan world v6.3 (sale gate, L2 line, plan codes) | **closed by measurement**: sale gate -3.4, deliberate sale 0.18/seat, L2 >400x, the plan-code channel inert | L606-L611 |
| the league curriculum, iteration 1 | not a gain: a swapped cell with no baseline; by today's protocol the league brick is behind the champion | L628/L637/L638 |
| the league curriculum, iteration 2 (with the caller) | **behind on all three cells**, including the caller one (-3.96) | L637 |
| the caller in the mixture | the caller is EXONERATED - a four-selves brick loses the same -6.37; the CORPUS is the cost | L638 |
| the row cap (`--max-rows-per-game-type 8`) | **the cheapest lever we have**: cap 16 doubles the phase rows at zero simulation cost, +2.3 points of coverage, still behind the champion | L639/L642 |
| cap 24 | not a bigger step: the same 160k phase rows need only ~7 000 games, and more games buy more outcome diversity | NOW |
| the Austellar question | **closed, causally**: forcing the corporation on every offer costs -11.71 points on the offers [-20.50, -2.91]; the 31.6 % take rate is right | L634 |
| the counterfactual twins for the Austellar cue | **rejected before its cells**: it pushes toward the action the paired arm measures as harmful (an action's entailment carries its opportunity cost) | L634 |
| the "missing bankroll" layout argument | **false**: the bankroll is visible for the three currencies that have one | L640 |
| the phase brick's rebuilds | **closed**: four honest rebuilds sit 2-4 points behind the champion's brick, spread ~2 inside the cells' noise | L642/L643 |
| the RULER | a 16 000-game level resolves ~1.0 point (SE 0.37; 8 000 = 0.53, needs ~1.5); **no cheaper instrument orders players** - the static score ranks three known candidates exactly backwards (rho = -1: the -14 player reads best), the mirror is transductive | L703 |
| the PICK_PHASE depth line | **closed by its pre-screen**: 36x the cost (352.7 vs 9.7 s/game) and picks worse than the ranking on the 40.4 % of states where it diverges (+0.35 margin points, positive 16.4 %, oracle +2.51) | L702 |
| the engine-size bump (`2026-12b`, 2 columns) | **refused by algebra**: the count is `sum of the 46 active class bits` over a 268-card deck, i.e. a linear functional of encoded columns - 0 bits of information | L701 |
| does the net use what is encoded (the opponent's engine) | **yes, at or above the margin's own coefficient**: V t +23.2 (PICK_PHASE) and +27.4 (BUILD_CARD) against the margin's +18.7 / +20.7; nothing for a retrain to learn | L701 |
| the value trio's FRESHNESS (a from-scratch member on the served player's own play) | **closed**: on a foreign 1282 pack it reads -0.0309 by the slot it would replace (0.4904 against 0.5213), so the +0.0241 measured on the player's own pack was the pack; C2's 20 000 games refused | L699 |
| the 1282 gate | the FOREIGN pack `served_net1282` (1 000 games vs NETWORK) is the ruler; `champ1282sp` only licenses, it is inside `value_1`'s fine-tune | L697/L699 |
| the plan world as a rescue for the new lineage | **rejected twice**: the unconditional plan mix was measured at -1.5 points (L492) and `curr6`'s version (the wrong profile, no own-play half) put the trio at AUC 0.902 against curr5's 0.914 | L492/L647 |

## What is open

0. **The new lineage's bricks** (the live line). The block that ended at L655 rested on a SHAPE artefact, corrected by the
   review (L656/L657): every "failed" candidate was a TWO-member mean of the base's strongest member and a fresh one, against a
   THREE-member base - a mean of a strong and a weaker critic scores below both, so the "8 points behind", the "ceiling", and the
   "history" story all inherited that defect. The cell that settles it, the DEPLOYMENT shape, was run: with the truncation fixed it
   reads **48.55 % [47.00, 50.10] in the mirror and 62.65 % [61.58, 63.70] over 8 000 on the level** (L660) - the fresh member is
   ~neutral head-to-head and costs ~4 points of level, so the deploy stays NO. (L657's "parity" was the base against ITSELF: a helper
   truncated every ensemble to three members, L659.) **The brick's static quality is NOT the problem and never was**: with the width
   (L666), the volume (L668), the mixture (L671) and the recipe (L672, seed spread 0.0098) all measured and closed, the champion-
   recipe member reads within 0.011 R2 of the champion - and a PURE value-trio swap still costs **14 points of play** symmetric in
   both seats (L673: 36.29 % [34.80, 37.78]). The controlled pair then closed the world question: 2 000 games of the champion's own
   world and of the weak world play the same (24.68 against 24.89 %, L676), while the same recipe at 20 000 plays 36.29 % and the
   champion (40 000) plays 50 % - **volume, not the generator's strength, is what the number follows**, and `val_r2` is a sanity
   print only. **The live line is the CORRECTNESS FIX, and it is FREE:** the branch's failures were an ENSEMBLE SHAPE, not the bricks - the champion deploys
   THREE DIFFERENT value nets and every candidate of 11/12 carried one net in all three slots, so the mirror measured the missing
   diversity (three copies of alue_1, NO knowledge: 43.38 %; the same bytes under new paths: 50.00 %; L682/L684). With the trio
   intact, the BUILDER-aware member reads **50.10 % [48.55, 51.65]** (L686) and the achievement-aware member **50.04 %
   [48.49, 51.59]** (L687) - both parity, both with every other weight bit-identical (--train-columns + a byte check). The
   observation now says WHO ACHIEVED each of the eleven milestones (22 public columns, layout 2026-12a, 1282 wide, hash
   b5a02d3f816b7bb, champion REMAPPED with zero padding), so CityCouncil, CommunityAfforestation,
   AwardWinningReflectorMaterial, the Austellar cube and the denial finally have inputs. The LEVEL cell (8 000, seed 700) is the
   remaining gate. The earlier warm-start route (L675/L677): fine-tuning the padded champion (the 1260 remap, BUILDER at exactly
   0.0000) on 2 000 games gives **42.05 % [40.52, 43.58]** in the mirror - 6 points better than a from-scratch member with ten times
   the data - and the four BUILDER columns move to 0.006-0.007 (2 000 games) and 0.040-0.057 (20 000), so the correctness fix is
   real without paying the play. The remaining ~8 points are volume and CONTRAST (no corpus on disk has a different policy on the
   other seat; the champion's own trio was trained on a mixture of worlds). A 8 000-game champion corpus WITH a recipe is
   generating; the 20 000-game fine-tune was REFUSED by `treatment_check` because `curr8sp` has no `recipe.generator`, which is the
   guard working. **The deploy gate
   FAILED**: `2026-12-11_abl_T12` reads **62.65 % [61.58, 63.70] over 8 000** against NETWORK, four points behind the champion's
   66.58 - so parity in a mirror is transductive and a level is not (L658). The served champion stays; the new layout is a BRANCH
   with its frozen bundles (`abl_T1` 41.47, `abl_T7` 42.12, `abl_T12` 48.55 in the mirror, 62.65 on the level), the validated
   encoder and the measured map of every recipe that does not work. **The next block is the card objective** - the one unmeasured
   lever of its kind - and the 1260 encoder is the right place for it, because a card-objective brick can now be tested against a
   base that is provably the champion's own function.
1. **The layout batch (BUILDER) is EXECUTING** - `docs/PLAN_LAYOUT_BATCH.md` rev 4, signed, ~17-21 h, a new brick lineage, a
   correctness fix under the owner's rule (L625). The controls all pass (L644): OFF is byte-identical (1256 names, 16 schemas at
   their historical hashes, `--mode layouthash` reproduces `99e231bd30b9cf8e` exactly), ON is **1260** with a new hash
   `3a7c235af05cbbf9`, the raw names are 906 with BUILDER at 43-46, the mask is derived by name (692 of 906), the golden reads
   `shared=1256 inserted=4`, and the **remapped champion's anchor is 67.1 % [65.6, 68.6] at 4 000** - the lineage is valid. The
   first corpus (`curr4`, four remapped selves, 10 000 games at cap 16) is running; the old league is NOT comparable.
2. **The phase brick's teacher is closed** (L643): four rebuilds read -4.07, -3.33 and -2.20 against `it3` (champion 0), a spread
   of ~2 points inside the cells' +-2.7 - the champion's own corpus is gone and no rebuild reproduces it. The new lineage trains
   the phase brick once, on its own corpus.
3. **The value trio on the new corpus** (three seeds): the same volume question on the more important brick.
4. **The card-value line is CLOSED BY RULE** (L663): **only the value net sees value** - `V(state with the card) - V(state without)`; a
   per-card aggregate (yield, printed points, resources) integrates the state out and is identically `-price` for **35.9 %** of builds
   and **40 of 290** cards, so it is a catalogue price, not a value (L661/L662/L663). The yield instrument survives only as a
   build/draw **census**; its correctness parts are kept (game key = the decision log's id, the resource channel reproducing the
   score breakdown on 4 132 seats, the real-game-only hook). The card factors the owner named are all ALREADY encoded: round,
   both sides' tags, hand tags, effective price and affordability (`DiscountService`: 2 MC per BUILDING from steel, 3 per SPACE from
   titanium). The open state question that replaced it - the opponent's engine - was pre-screened the same day: its LEVEL form is
   the blue-card count again (t = -1.45, +0.006 % out of sample), the per-round form carries a real but small signal (t = -9.30,
   +0.35 %), the ROUND INTERACTION is the strongest (up to t = +22.4, +2.0 % on BUILD_CARD) - and every input of it is already an
   observation column, so the next question is whether a retrained member USES what is encoded (a cell), not a layout change (L664).

## The instruments (what to run)

| need | command |
|---|---|
| generate a corpus | `ml/gen_corpus.py --out DIR --games N [--max-rows-per-game-type 16] [--prefer-corporation ID]` |
| pack / merge | `ml/pack_dataset.py --data DIR --out PACK [--candidates]`, `ml/pack_merge.py` |
| train a critic | `ml/train_value.py --packed P --out DIR --target margin --names ... --drop-prefix cards:in_my_hand_` |
| is a candidate comparable? | `ml/comparable.py --common-pack C:/ares/pack/fresh20k` |
| one acceptance | `ml/curriculum_accept.py --candidate BUNDLE` (all cells, champion in each) |
| a bundle cell | `ml/league_eval.py --candidate BUNDLE --reuse` |
| a decision's causal value | `ml/austellar_paired.py --natural A --forced B --expect-all`, `ml/paired_level.py` |
| does a critic use a cue? | `ml/critic_probe.py --models ... --pack ...` (per member AND the deployed aggregate) |
| the player's profile | `ml/check_player.py --model DIR --games 60 --search --value-model ...` |
| the disk | `py -3 ml/disk_audit.py` (PROVENANCE / PINNED / EXPERIMENT / RAW) |
| is a card's yield a signal? | `ml/card_yield_split.py --yields DIR [--advantage DIR --value-model DIR]` (game-disjoint halves; refuses a file with no game key or an impossible collection count) |
| where a brick came from | `ml/brick_lineage.py` (content hashes, not names) |
| are two cells secretly the same? | `ml/cell_fingerprints.py --root DIR` (identical results with different members = a self-mirror) |
| a new plan | the critic signs it first; the dossier lives in `docs/CRITIQUES.md` |
