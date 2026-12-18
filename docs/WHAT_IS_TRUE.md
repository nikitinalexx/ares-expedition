# WHAT IS TRUE NOW (compact state, aligned 2026-12-18)

Live research docs are exactly three files: `AGENTS.md` (operating rules), this file (current state), `docs/LEDGER.md`
(compact ledger; new rows from **L824**; full pre-compaction L1-L823 at `C:/ares/tmp/LEDGER_full_97199609.md`; recover
with `git show 97199609:docs/LEDGER.md`). `README.md` remains only build/DB setup. Removed historical docs are in
`C:/ares/tmp/docs_removed_5a69381c.zip` (git `5a69381c`; entries are original `docs/<path>`); recover only if an exact
historical path is needed, never browse them.

## 1. Current player, architecture, ruler

| fact | value | evidence |
|---|---|---|
| served champion | bundle `2026-12-12_ach1282` (pointer `D:/ares/CURRENT_CHAMPION.txt`; its bricks ship in repo `models/`, Heroku serves through `Procfile`). The engine difficulty table below is separate from this serving bundle. | L692/L696 |
| champion level | **66.34 % [65.29, 67.36]** vs NETWORK 8k (seed 700); replication **65.33 % [64.28, 66.37]** (seed 701); parity with prior 66.58 +- 1.03; gain is two correctness fixes, not strength; deployment bar is **66.6**, not 65.8 | L688/L693/L627 |
| correctness fixes | search projection sees milestone points and Austellar +3 TR; observation includes who achieved each milestone (22 columns, layout `2026-12a`) | L623-L625/L685 |
| zero-lineage best | `C:/ares/bundles/zero_world` (cycle 9): **58.6 % [57.1, 60.1]** vs NETWORK 4k; **43.24 % [42.16, 44.33]** vs champion bricks `champion_nosell_l5` 4k/dir (8k total); gap **6.76 pts** | L762/L765 |
| zero-lineage origin | from absolute zero `AGENT_R` seed (`C:/ares/pack/seed_zero`); own-play ladder cycles 1-8 rose then flattened (cycle 8 only +1.4), cycle 9 `zero_world` from world+own-play merge, cycle 10 regression; own-play lever exhausted | old L727-L758 |
| player architecture | one-ply search over 13 decision types; value trio `{v_c7, v_c8, v_world}`, phase critic, CE policy chain (9 laps), mulligan critic; observation 1282 cols, layout `2026-12a`, hash `bb5a02d3f816b7bb`; card/value/phase critics are hand-masked (268 `cards:in_my_hand_` cols); **mulligan critic is intentionally unmasked** because champion mulligan drops 0 cols (mask parity for brick gate) | `zero_world/RUN.json`; old L665-L695 |
| zero_world flags | `search=oneply`, `symmetric=true`, `pairs=true`, `phasePlayout=true`, `playout=MULLIGAN`, `junkGate=MULLIGAN`, `junkMargin=117`, `determinize=true`, `determinizeSamples=1`, 13 types, `sell=false`, `obs.layout=2026-12a`. `junkGate` governs junk-removal menus; `junkMargin` is a milli-score threshold; `pairs` scores top-2 build pairs; `phasePlayout` playouts phase pick; `determinize` averages determinized worlds; `sell=false` disables voluntary sale during play | `C:/ares/bundles/zero_world/RUN.json`; `AgentDecisionService`/`OnePlySearch` |
| anchor levels | as-is 58.6 % vs NETWORK (above); `search=off` **15.8 % win rate**, `sell=true` **0.8 % win rate** vs NETWORK 4k; current anchors are NETWORK + champion bricks (SMART is only legacy); old 48.8 % vs NETWORK is pre-agent historical context | L762; old L201 |
| ruler | standard bundle cell is a **4k pooled A/B swap = 2k games/direction, both directions** (`league_run.py --games 2000 --swap`; `--games` is per direction). 1k cells very noisy, 4k SE ~0.79, fresh independent 8k confirm resolves ~1.0 pt. Accept a lead only via pre-registered swapped cell + fresh confirm; paired seeded counterfactuals use `ml/paired_level.py` / `ml/austellar_paired.py`; self-play-only training data | AGENTS; L762/L765; L820-L824 |
| disk | snapshot 2026-12-18: C: free ~178 GiB; always run `py -3 ml/disk_audit.py` for current state. **C: only for new work**, no D: writes; never delete models/bundles; retain PROVENANCE/PINNED packs (including `zero_ownplay_r1` while mulligan lead is active); delete raw after pack | AGENTS rule 7 |

Key artifact roots: bundles `C:/ares/bundles/` (`zero_world`, `2026-12-12_ach1282`, `champion_nosell_l5`, `zero_world_ow1*`, `zero_world_ow1_mullum`), packs `C:/ares/pack/` (`cycle8`, `world_ps0`, `seed_zero`, `zero_ownplay_r1`, `served_net1282`, `champ1282sp`), runs `C:/ares/runs/zero_world` and `C:/ares/runs/zero_world_ow1`, temp evidence `C:/ares/tmp/coplan31..45` and `C:/ares/tmp/zero_ownplay_r1`. `zero_world` = cycle-9 best; `champion_nosell_l5` = served champion bricks with zero-lineage no-sell config aligned for head-to-head; `served_net1282` = 1k-game foreign evaluation pack; `champ1282sp` = 2k champion-game pack that also sits inside `value_1` fine-tune, so use `served_net1282` for foreign quality comparisons.

## 1b. What has actually paid, game/economy facts, and structural closures

Effect sizes below are point estimates from their original cells; exact seeds/opponents/uncertainties are in the archived
ledger rows cited. In the champion lineage, paid levers were:

| mechanism / fact | measured value | evidence |
|---|---|---|
| value member on the player's own recent play (champion lineage) | it1 +2.8, qmatch +3.6, it2 +2.4 | old L460 |
| phase critic refitted on a league/plan world | +3.1 self-play, +2.8 vs NETWORK | old L507 |
| conditional plan world + player's own 20k | +1.2 over 10k | old L489 |
| row cap `--max-rows-per-game-type 16` | +2.3 coverage at zero sim cost (still behind champion) | old L639 |
| **zero-lineage own-play on converged `zero_world`** | **NULL on strength** (4k +0.76; value+policy 50.90; fresh 8k confirm 50.06, pooled 12k 50.34) | L820-L823 |
| which channel carries the margin | resources on cards **33.4 %** of variance, TR 12 %, printed card points 3 % | old L622 |
| income timing | only when phase 4 resolves: 24.9 % of rounds = 5.9 collections/game from seats, 8-9 with dummy | old L620 |
| collecting gives / hand limit | MC = mcIncome + TR + 4 (7 with upgrade, 1 + double produce); hand limit 10, sold down at round end | old L620 |
| hand block | card/value/phase critics are masked (268 cols) and still encode hand summary; honestly worth +1.6 pts, ~29 pts vs NETWORK in product config. Mulligan is unmasked because deciding what to discard needs card identity and gate requires champion mask parity (0 dropped) | old L195/L239; current gate |
| why critic margin is a limited objective | card identity correlates only +0.09..+0.14 with printed points; margin target does not reward every card identity; card-value aggregate `-price` for 35.9 % builds / 40 of 290 cards | old L613/L614/L661-L663 |
| futures/PEEK | closed for learned agent: observation invariant to deck/corporation/opponent-hand order; determinizer permutes and keeps only multiset | old L705 |
| risk/P(win) second moment | closed: within-decision action spread ~1.06 (p90 1.18); 27 % argmax disagreement is near-tie noise; P(win) is monotone map of margin | old L711 |
| deep PICK_PHASE / tree / blue pair scoring | closed by measurement/cost: PICK_PHASE depth 36x cost and worse when diverging; bluePairs 49.79 %; phase-Q/horizon null | old L702/L712-L717; L784 |
| worlds/league/phase/value donors | world paid once (+3.65), later worlds null; contested-economy corpus first link 50.49 / clean retest 49.64 %; phase donor +1.68 below bar; value donor 47.89 %; policy donor null; **mulligan omitted from that donor decomposition** | old L747-L758; L764/L766-L768 |
| instrument bugs already paid for | matched-milli unit bug; sign inversion in world ladder; `--drop-prefix` silently drops 0 cols without `--names`; every treatment must be proven live/intermediate before a cell | L761/L802 + this cycle |

Historical archive note: full pre-compaction details are in `C:/ares/tmp/LEDGER_full_97199609.md`; removed design/plan
docs are `C:/ares/tmp/docs_removed_5a69381c.zip` (entries `docs/<name>`; git `5a69381c`, `git show 5a69381c:docs/<path>`).
Do not reopen archived lines without a fresh measurement; do not read archived docs unless an exact fact is needed.

## 2. What has been measured/refuted — with cause

- **Own-play iteration on converged `zero_world` is NULL (L820-L823).** Fresh 20k self-play corpus seed 51001 (1,577,761 rows) packed to `C:/ares/pack/zero_ownplay_r1`; new masked value member `v_ow1m` val R2 .6271/AUC .9147, foreign-pack R2 gain only +.0027 (trio +.0009). 4k swaps: single value **50.76 % CI [49.21,52.31]** (L820); value+phase+policy **49.56 % [48.01,51.11]** (L821), root cause new phase regressed foreign pack (R2 .6502 vs old .6594, AUC .9272 vs .9292); value+policy with old phase **50.90 % [49.35,52.45]** (L822); fresh 8k confirm **50.06 % [48.96,51.15]**, 12k pooled **50.34 % [49.44,51.23]** (L823). Cause: converged own-play is a near-fixed point; do not repeat same-corpus retrain.
- **Blue STOP gate rolled back (L806).** Unvalidated live value-STOP override gated behind fail-loud `ares.agent.search.blueStopValueGate` default **false**; one-seat 4k swap gate ON vs OFF **HARM_CONFIRMED 41.1625 % [39.6397, 42.6853]** (1622W/2329L/49D, direction gap 3.475). Matched-milli correction and VALUE action ranking kept. Live player never chooses STOP: `policyStopMenus=0`, deployed is always best ACT; blue policy head has zero STOP supervision.
- **Blue STOP comparator/calibration line failed (L807-L814).** Round-39 adequately powered fresh M2 test n=3600: **REPAIR_FAIL 2/4** — repair pooled AUC **.5480 < .55**, gain **+.0266 < +.05**; STOP AUC .5411 >= .50 and calibration improved (raw residual -1.363 -> -0.383 pts, MAE 5.500 -> 5.184).
- **Blue STOP outcome-label positive filter failed (L819).** Fresh 120 STOP + 120 ACT x K=32, seed 4985000: pooled delta **-1.185 pts CI [-1.601,-.770]** (STOP -.504, ACT -1.866), but world-half Pearson **-.081**, sign .479; cross-fit `halfA>0` rows (n=89) held-out halfB **-1.569 pts CI [-2.645,-.492]**, positive share .303, AUC .446. Outcome labels dominated by world noise; selection on noisy half regresses to mean.
- **SELL_CARDS_LAST_ROUND is tail-only, not a lever (L813/L815-L818).** Live already takes top1 (`deployedWasTop=1.0`); top1 vs worst +3.928 pts CI [3.444,4.412], positive .752, half Pearson .481 (**TEACHER_GO** L817); top1 vs second null **-.031 pts** (L813); top1 vs median +.209 pts CI [-.232,.650], half Pearson .122 (**CONTRAST_NULL** L818). Near/middle alternatives indistinguishable from live top1; no training/corpus.
- **Mulligan brick tested (L824).** Old `zero_world` mulligan foreign `served_net1282` AUC **.4491** (R2 -.1754); champion mulligan **.5699**; new unmasked own-play mulligan **.5652** (trained on `zero_ownplay_r1`; masked .5643 fails gate mask parity). Live 40-game seed 52010: candidate discards in 30 % games, mean 0.20/seat, max 2; baseline 0 %. Candidate `zero_world_ow1_mullum` 4k swap seed 52008: forward 1034W/944L/22D = 52.25 %, reverse candidate 945W/1034L/21D = 47.775 %, **pooled 1979W/1978L/43D = 50.0125 % CI [48.46,51.56]**, direction gap **4.5 pts**, 0 failed -> **NULL**. The AGENT seat won exactly 1034 in both directions; candidate effect ≈ +1 net win. Treatment is live (not a no-op), so next diagnose changed mulligan decisions/counterfactual margins before any conclusion.
- **Other closed lines (with reasons, full detail in archive):** value cue/residual repairs null/REJECT (L799-L801); history-delta, sequence-GRU, set-encoder, candidate-token, per-type critics all NO-GO offline (L771-L782); phase-Q and 2-round horizon null (L712-L717); bluePairs 49.79 % (L784); hand mask/value donors no gain (L787-L790); policy lap swap 49.81 % (L763); contested-economy corpus first link 50.49 % and clean retest 49.64 % (L764/L766); donor decomposition value 47.89 %, policy 50.65 %, phase 51.68 % vs whole champion gap 6.76 pts, mulligan omitted (L767/L768).

## 3. Current open lead and next work

- **Mulligan (L824-L825):** NULL on strength; 300-game diagnostic discarding seats win 48.24 %/margin -2.37 (n=85) vs stop 49.32 %/+0.39 (n=515), diff -1.09 pts CI [-12.45,+10.07] -> stop spending cells on mulligan unless counterfactual gain.
- **Trace diagnosis (L826, 200 games zero_world vs champion_nosell_l5 seed 52012):** zero_world 40.0 %, score 78.60 vs 86.875, margin -8.275. Channel deficits: **resourceCards -6.62**, **cards -2.54**, awards -1.11; TR +1.17/forests +0.45/milestones +0.37. Resource-card builds 544 vs 762 (+40 %), same roundBuilt/points per card; champion draws ~+3 kept cards/game (income 2310 vs 2077, reveal3 kept 1292 vs 924). Top missing resource engines: Livestock, Herbivores, PhysicsComplex, ThinkTank, Zoos, InterplanetaryRelations, WaterImportFromEuropa, IoMiningIndustries. **Prefer-cards pilot (L827, 200 games seed 52014):** live and mildly positive on self-play economy — seat score **82.53 vs 81.13 (+1.40)**, resourcePoints **36.56 vs 34.78**, resourceCards 18.28 vs 17.39, income draws 4856 vs 4713, kept 6889 vs 6744; target builds up (Livestock 129→140, Herbivores 145→162, Zoos 11→16, WaterImport 1→7, IoMining 12→20). Not a strength verdict. **Refuted before cell (L828):** 4000-game card-rich world packed 315,668 rows (forced 72,455 policy menus); `v_prefer1` on merged 1,893,429 rows val R2 .6306 but foreign R2 **.6516 < .6636** (worse than replaced member), world-only .6163, phase_prefer .5506<.5861; candidate behavior 40-game resourcePoints **34.77 vs41.58** (wrong direction) -> forced-card exploration is off-policy; no cell. **Correct seat mapping (seat3=champion, 0/1=zero):** zero phase mix 11.8/20.6/22.5/20.9/24.2 vs champion 11.3/32.2/27.0/7.7/21.9 -> zero over-picks phase4 income and under-picks phase2 build; BLUE_INPUT Zoos 1 vs28, AntiGravity 4 vs15, RestructuredResources 6 vs16. **Active pilot:** 200-game phase-profile world targeting 1:.11,2:.32,3:.27,4:.08,5:.22 (seed 52016), pack+phase mix check before training/cell.
- **Next directions portfolio:** (A) targeted game-mechanic weaknesses from real trajectories (economy/resource cards = 33.4 % variance; sell/income/phase-3 decisions; starting-hand/mulligan value); (B) genuinely new state distributions, mechanisms, or representations instead of retraining the same converged own-play or micro-brick swaps.
- **Active automation:** gated continuous auto-continuation `aut_289089fa4001RQvln51ZLp16Vg` every 5 min via `C:/ares/tmp/auto_continue.ps1` (skips prompt if any java/python/py research command is running or lock active; otherwise continues research), watchdog `aut_285e18713001hrl9NDCW0g1eDy` every 30 min (verify `nextDueAt` in future via automation list), daily self-audit `aut_288f3e9a8001Ji8jee6PIDe2IX`.

## 4. Pipeline quick reference

- Rules/self-audit: `AGENTS.md`. Gate definitions: **brick gate/comparable** = candidate bricks own, masked 268 (mulligan must match champion's 0), policy chain depth matches, value/phase/mulligan at bar; `league_run.py --axis bundle --games 2000 --swap` runs **2k games per direction = 4k pooled**; `NOT CONFIRMED` = fresh confirm CI low <= 50 %; `HARM_CONFIRMED` = treatment clearly below control; `REPAIR_FAIL`/`LABEL_FAIL`/`CONTRAST_NULL` = pre-registered bars not met.
- Commands:
  - corpus: `py -3 ml/gen_corpus.py --bundle BUNDLE --out DIR --games N --threads 14 --seed S --matchups AGENT:AGENT:1`
  - pack: `py -3 ml/pack_and_prune.py --data DIR --out PACK --candidates` (wraps `pack_dataset.py`; deletes raw on success)
  - value/phase/mulligan: `py -3 ml/train_value.py --packed PACK --out DIR --target margin --names C:/ares/tmp/names_2026-12a.json --drop-prefix cards:in_my_hand_ --epochs 4 --batch 4096 --lr 0.001 --weight-decay 0.001 --hidden 512,256 --seed 1`; add `--types PICK_PHASE --epochs 6` for phase; **omit `--drop-prefix` and `--names` for unmasked mulligan** (`--types MULLIGAN --epochs 4`)
  - policy: `py -3 ml/train_policy_ce.py --packed PACK --out DIR --prev PREV --epochs 3 --rows-per-game 8 --max-chunks-per-type 10`
  - bundle: `py -3 ml/make_bundle.py --out DIR --policy ... --value v1,v2,v3 --phase ... --mulligan ... --flags-from C:/ares/bundles/zero_world/RUN.json`
  - gate: `py -3 ml/comparable.py --policy ... --value ... --phase ... --mulligan ... --lineage-cycle N --common-pack C:/ares/pack/served_net1282` (canonical pre-check; `league_run.py` also gates every cell)
  - cell: `py -3 ml/league_run.py --axis bundle --out DIR --games 2000 --swap --pairs NAME:zero --members zero=C:/ares/bundles/zero_world/models,NAME=C:/ares/bundles/NAME/models --seed S --concurrency 14`
  - mulligan live count: `py -3 ml/mulligan_report.py --pack PACK`
  - disk: `py -3 ml/disk_audit.py`
- Full ledger archive: `C:/ares/tmp/LEDGER_full_97199609.md` (`git show 97199609:docs/LEDGER.md`); removed docs archive: `C:/ares/tmp/docs_removed_5a69381c.zip`.
