# WHAT IS TRUE NOW (compact state, 2026-12-18)

Live docs are exactly three files: `AGENTS.md` (operating rules), this file (current state), `docs/LEDGER.md` (compact
ledger; new rows from **L824**). The full pre-compaction L1-L823 ledger is archived at
`C:/ares/tmp/LEDGER_full_97199609.md` and git `97199609:docs/LEDGER.md`. Removed historical docs are in
`C:/ares/tmp/docs_removed_5a69381c.zip` (and git `5a69381c`); retrieve only if an exact historical path is needed.

## 1. Current player, architecture, ruler

| fact | value | evidence |
|---|---|---|
| served champion | `2026-12-12_ach1282` (pointer `D:/ares/CURRENT_CHAMPION.txt`; same bricks ship in repo `models/`, Heroku serves via `Procfile`) | L692/L696 |
| champion level | **66.34 % [65.29, 67.36]** vs NETWORK 8k (seed 700); replication **65.33 % [64.28, 66.37]** (seed 701); parity with prior 66.58 +- 1.03; gain is two correctness fixes, not strength | L688/L693/L627 |
| correctness fixes | search projection sees milestone points and Austellar +3 TR; observation includes who achieved each milestone (22 columns, layout `2026-12a`) | L623-L625/L685 |
| zero-lineage best | `C:/ares/bundles/zero_world` (cycle 9): **58.6 % [57.1, 60.1]** vs NETWORK 4k; **43.24 % [42.16, 44.33]** vs champion bricks `champion_nosell_l5` 4k/dir; gap **6.76 pts**; `search=off` 15.8 %, `sell=true` 0.8 % | L762/L765 |
| zero-lineage origin | from absolute zero: `AGENT_R` seed (`C:/ares/pack/seed_zero`), own-play ladder cycles 1-8 (+11.6, +22, +15.5, +9.7, +3.35, +1.4), cycle 9 `zero_world` from world+own-play merge; cycle 10 regression; own-play lever exhausted | old L727-L758 |
| player architecture | one-ply search over 13 decision types; value trio `{v_c7, v_c8, v_world}`, phase critic, policy (CE 9-lap chain), mulligan critic; observation 1282 columns, layout `2026-12a`, hash `bb5a02d3f816b7bb`; masked card critics drop 268 `cards:in_my_hand_` columns; flags saved in every bundle `RUN.json` | `zero_world/RUN.json`; old L665-L695 |
| zero_world flags | `search=oneply`, `symmetric=true`, `pairs=true`, `phasePlayout=true`, `playout=MULLIGAN`, `junkGate=MULLIGAN`, `junkMargin=117`, `determinize=true`, `determinizeSamples=1`, 13 types, `sell=false`, `obs.layout=2026-12a` | `C:/ares/bundles/zero_world/RUN.json` |
| ruler | 4k pooled A/B swap (2k games/direction, both seats); 1k cells noisy ~+-3, 4k SE ~0.79; fresh independent confirm before accepting a lead; anchors NETWORK and champion bricks; self-play-only training data, no external corpora | AGENTS; L762/L765 |
| disk | `C:/ares` free ~178 GiB (2026-12-18); **C: only for new work**, no D: writes, no deletion of models/bundles, `py -3 ml/disk_audit.py` before any disk-driven shrink | AGENTS |

Key artifact roots: bundles `C:/ares/bundles/` (`zero_world`, `2026-12-12_ach1282`, `champion_nosell_l5`, new `zero_world_ow1*`), packs `C:/ares/pack/` (`cycle8`, `world_ps0`, `seed_zero`, `zero_ownplay_r1`, `served_net1282`, `champ1282sp`), runs `C:/ares/runs/zero_world` and `C:/ares/runs/zero_world_ow1`, temp evidence `C:/ares/tmp/coplan31..45` and `C:/ares/tmp/zero_ownplay_r1`.

## 1b. What has actually paid, game/economy facts, and structural closures

| mechanism / fact | measured value | evidence |
|---|---|---|
| value member on the player's own recent play (champion lineage) | it1 +2.8, qmatch +3.6, it2 +2.4 | old L460 |
| phase critic refitted on a league/plan world | +3.1 self-play, +2.8 vs NETWORK | old L507 |
| conditional plan world + player's own 20k | +1.2 over 10k | old L489 |
| row cap `--max-rows-per-game-type 16` | +2.3 coverage at zero sim cost (still behind champion) | old L639 |
| **zero-lineage own-play on converged `zero_world`** | **null on strength** (+0.90 lead erased by 8k confirm; pooled 12k 50.34 %) | L820-L823 |
| which channel carries the margin | resources on cards **33.4 %** of variance, TR 12 %, printed card points 3 % | old L622 |
| income timing | only when phase 4 resolves: 24.9 % of rounds = 5.9 collections/game from seats, 8-9 with dummy | old L620 |
| collecting gives / hand limit | MC = mcIncome + TR + 4 (7 with upgrade, 1 + double produce); hand limit 10, sold down at round end | old L620 |
| hand block | masked in every critic (268 cols); honestly worth +1.6, ~29 pts vs NETWORK in product config | old L195/L239 |
| why critic margin is a limited objective | card identity correlates only +0.09..+0.14 with printed points; margin target does not reward every card identity; card-value aggregate `-price` for 35.9 % builds / 40 of 290 cards | old L613/L614/L661-L663 |
| futures/PEEK | closed for learned agent: observation invariant to deck/corporation/opponent-hand order; determinizer permutes and keeps only multiset | old L705 |
| risk/P(win) second moment | closed: within-decision action spread ~1.06 (p90 1.18); 27 % argmax disagreement is near-tie noise; P(win) is monotone map of margin | old L711 |
| deep PICK_PHASE / tree / blue pair scoring | closed by measurement/cost: PICK_PHASE depth 36x cost and worse when diverging; bluePairs 49.79 %; phase-Q/horizon null | old L702/L712-L717; L784 |
| worlds/league/phase donors/value donors | world paid once (+3.65), later worlds null; contested-economy corpus first link 50.49/49.64 %; phase donor +1.68 below bar; value donor 47.89 %; policy donor null | old L747-L758; L764/L766-L768 |
| instrument bugs already paid for | matched-milli unit bug; sign inversion in world ladder; `--drop-prefix` silently 0 cols without `--names`; every treatment must be proven live/intermediate before a cell | L761/L802 + this cycle |
| ruler details | 4k swapped A/B is the standard gate (2k/direction, SE ~0.79); 8k level resolves ~1.0 pt; 1.5k is a screen; A/B swap cancels seat effect; RANDOM sanity and fresh confirm; paired seeded counterfactuals use `ml/paired_level.py` / `ml/austellar_paired.py` | AGENTS; old L628-L637/L703 |

Historical archive note: full pre-compaction details of these older rows are in
`C:/ares/tmp/LEDGER_full_97199609.md`; removed design/plan docs are in `C:/ares/tmp/docs_removed_5a69381c.zip` (git
`5a69381c`). Do not reopen archived lines without a fresh measurement; do not read archived docs unless an exact fact
is needed.

## 2. What has been measured/refuted — with cause

- **Own-play iteration on converged `zero_world` is NULL (L820-L823).** Fresh 20k self-play corpus seed 51001 (1,577,761 rows) packed to `C:/ares/pack/zero_ownplay_r1`; new masked value member `v_ow1m` val R2 .6271/AUC .9147, but foreign-pack R2 only +.0027 (trio +.0009). 4k swaps: single value **50.76 % CI [49.21,52.31]** (L820); value+phase+policy **49.56 % [48.01,51.11]** (L821), root cause new phase regressed foreign pack (R2 .6502 vs old .6594, AUC .9272 vs .9292); value+policy with old phase **50.90 % [49.35,52.45]** (L822); fresh 8k confirm **50.06 % [48.96,51.15]**, 12k pooled **50.34 % [49.44,51.23]** (L823). Cause: converged own-play is a near-fixed point; do not repeat same-corpus retrain.
- **Blue STOP gate rolled back (L806).** Unvalidated live value-STOP override gated behind fail-loud `ares.agent.search.blueStopValueGate` default **false**; one-seat 4k swap gate ON vs OFF **HARM_CONFIRMED 41.1625 % [39.6397, 42.6853]** (1622W/2329L/49D, direction gap 3.475). Matched-milli correction and VALUE action ranking kept. Live player never chooses STOP: `policyStopMenus=0`, deployed is always best ACT; blue policy head has zero STOP supervision.
- **Blue STOP comparator/calibration line failed (L807-L814).** Round-39 adequately powered fresh M2 test n=3600: **REPAIR_FAIL 2/4** — repair pooled AUC **.5480 < .55**, gain **+.0266 < +.05**; STOP AUC .5411 >= .50 and calibration improved (raw residual -1.363 -> -0.383 pts, MAE 5.500 -> 5.184).
- **Blue STOP outcome-label positive filter failed (L819).** Fresh 120 STOP + 120 ACT x K=32, seed 4985000: pooled delta **-1.185 pts CI [-1.601,-.770]** (STOP -.504, ACT -1.866), but world-half Pearson **-.081**, sign .479; cross-fit `halfA>0` rows (n=89) held-out halfB **-1.569 pts CI [-2.645,-.492]**, positive share .303, AUC .446. Outcome labels dominated by world noise; selection on noisy half regresses to mean.
- **SELL_CARDS_LAST_ROUND is tail-only, not a lever (L813/L815-L818).** Live already takes top1 (`deployedWasTop=1.0`); top1 vs worst +3.928 pts CI [3.444,4.412], positive .752, half Pearson .481 (**TEACHER_GO** L817); top1 vs second null **-.031 pts** (L813); top1 vs median +.209 pts CI [-.232,.650], half Pearson .122 (**CONTRAST_NULL** L818). Near/middle alternatives indistinguishable from live top1; no training/corpus.
- **Other closed lines (with reasons, full detail in archive):** value cue/residual repairs null/REJECT (L799-L801); history-delta, sequence-GRU, set-encoder, candidate-token, per-type critics all NO-GO offline (L771-L782); phase-Q and 2-round horizon null (L712-L717); bluePairs 49.79 % (L784); hand mask/value donors no gain (L787-L790); policy lap swap 49.81 % (L763); contested-economy corpus first link 50.49 % and clean retest 49.64 % (L764/L766); donor decomposition value 47.89 %, policy 50.65 %, phase 51.68 % vs whole champion gap 6.76 pts, mulligan was omitted (L767/L768).
- **Instrument lessons:** matched-milli unit bug (L802), sign inversion in world ladder (L761), and `--drop-prefix` silently dropping 0 columns unless `--names` is passed (caught by `dropped_columns=0`). Every flag that can no-op must fail; verify liveness/intermediate effect before a full cell; diagnosis of a failed experiment precedes any conclusion.

## 3. Current open lead and next work

- **Mulligan is a real, previously untested brick.** `zero_world` still uses old `zero_cycle1/mulligan_nomask`. Foreign pack `served_net1282` (7,001 MULLIGAN rows): old zero mulligan **AUC .4491** (R2 -.1754), champion mulligan **.5699**, new own-play mulligan **.5643 masked / .5652 unmasked** (trained on `zero_ownplay_r1`, MULLIGAN rows, target margin, 4 epochs). Live 40-game seed 52010: candidate discards in **30 % games** (mean .20/seat, max 2), baseline `zero_world` **0 %**. Masked mulligan fails brick gate (268 dropped vs champion 0), so candidate uses **unmasked** mulligan.
- Candidate `C:/ares/bundles/zero_world_ow1_mullum` (only mulligan changed; gate passed chain 9) tested in 4k swap vs `zero_world` seed 52008: forward 1034W/944L/22D = 52.25 %, reverse candidate 945W/1034L/21D = 47.775 %, **pooled 1979W/1978L/43D = 50.0125 % CI [48.46,51.56]**, direction gap 4.5 pts, 0 failed -> **NULL (L824)**. The AGENT seat won exactly 1034 in both directions; candidate true effect ≈ +1 net win. Treatment is live (30 % games discard vs 0 %), so next diagnose changed mulligan decisions and counterfactual margins/outcomes before any conclusion; no promotion/live change.
- Next directions portfolio: (A) mulligan decision quality and starting-hand/economy traces; concrete game-mechanic weaknesses from real trajectories (sell/card engine, phase choices, resource allocation); (B) genuinely new state distributions/mechanisms/representations instead of retraining the same fixed point.

## 4. Pipeline quick reference

- Rules/self-audit: `AGENTS.md`; periodic self-audit automation daily (`aut_288f3e9a8001Ji8jee6PIDe2IX`), watchdog `aut_285e18713001hrl9NDCW0g1eDy` (30 min, must remain active with future `nextDueAt`).
- Commands: generate corpus `py -3 ml/gen_corpus.py --bundle BUNDLE --out DIR --games N --threads 14 --seed S --matchups AGENT:AGENT:1`; pack `py -3 ml/pack_and_prune.py --data DIR --out PACK --candidates`; train value/phase `py -3 ml/train_value.py --packed PACK --out DIR [--types PICK_PHASE] --target margin --names D:/ares/tmp/names_2026-12a.json --drop-prefix cards:in_my_hand_`; train policy `py -3 ml/train_policy_ce.py --packed PACK --out DIR --prev PREV --epochs 3 --rows-per-game 8 --max-chunks-per-type 10`; build bundle `py -3 ml/make_bundle.py --out DIR --policy ... --value ... --phase ... --mulligan ... --flags-from C:/ares/bundles/zero_world/RUN.json`; gate/cell `py -3 ml/league_run.py --axis bundle --out DIR --games 2000 --swap --pairs NAME:zero --members zero=C:/ares/bundles/zero_world/models,NAME=.../models --seed S --concurrency 14`; mulligan report `py -3 ml/mulligan_report.py --pack PACK`; disk `py -3 ml/disk_audit.py`.
- Full ledger archive: `C:/ares/tmp/LEDGER_full_97199609.md`; removed docs archive: `C:/ares/tmp/docs_removed_5a69381c.zip`.
