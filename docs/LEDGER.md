# LEDGER (compacted 2026-12-18)

**Owner requested drastic shortening.** The full L1-L823 evidence (823 rows, hashes, scripts, raw tables) is archived at
`C:/ares/tmp/LEDGER_full_97199609.md` and `git show 97199609:docs/LEDGER.md`; all old row numbers cited in
`WHAT_IS_TRUE.md` refer to that archive. New evidence appends below from **L824** onward. One row per finding: exact
numbers, cause/interpretation, next attempt; never "closed" without a named continuation.

## Anchors (current state)

- **Served champion** `2026-12-12_ach1282`: **66.34 % [65.29, 67.36]** vs NETWORK 8k, replication **65.33 % [64.28, 66.37]**; parity with prior champion (L688/L693/L627). Difference is two correctness fixes, not strength.
- **Zero-lineage best** `zero_world`: **58.6 % [57.1, 60.1]** vs NETWORK 4k (L762); **43.24 % [42.16, 44.33]** vs champion bricks 4k/dir (L765); `search=off` 15.8 %, `sell=true` 0.8 % (L762). Search carries the player.
- **Blue STOP gate** `ares.agent.search.blueStopValueGate` default **false**, live harmful override rolled back; gate ON vs OFF 4k swap **HARM_CONFIRMED 41.1625 % [39.6397, 42.6853]** (L806). Blue policy head has zero STOP supervision; matched-milli fix and VALUE action ranking retained.
- **Strongest live lead:** old `zero_world` mulligan is weak on foreign pack `served_net1282` (**AUC .4491**, R2 -.1754) vs champion mulligan **.5699**; new own-play mulligan **.5652** (unmasked) and live-fires (30 % games with discard vs baseline 0 % in 40 games seed 52010). Candidate `zero_world_ow1_mullum` 4k swap (seed 52008) pending/no verdict yet.

## What was ruled out (with cause, not just null)

- **Own-play iteration on converged `zero_world`** (L820-L823): fresh 20k self-play corpus seed 51001 wrote 1,577,761 rows; new masked value member `v_ow1m` val R2 .6271/AUC .9147, foreign-pack R2 gain only +.0027 (trio +.0009). 4k swap single value **50.76 % CI [49.21,52.31]** (L820); value+phase+policy **49.56 % CI [48.01,51.11]** (L821); root cause of drop: new phase regressed foreign R2 **.6502 vs .6594**, AUC .9272 vs .9292; value+policy with old phase **50.90 % CI [49.35,52.45]** (L822); independent 8k confirm **50.06 % CI [48.96,51.15]**, 12k pooled **50.34 % CI [49.44,51.23]** (L823). Conclusion: own-play 20k is a near-fixed point; do not repeat same retrain.
- **Blue STOP comparator/repair** (L807-L814): round-39 adequately powered fresh M2 test n=3600 **REPAIR_FAIL 2/4**: repair pooled AUC **.5480 < .55**, gain **+.0266 < .05**; STOP AUC .5411 >= .50 and calibration improved (raw residual -1.363 -> -0.383 pts, MAE 5.500 -> 5.184). Count-aware linear comparator not validated.
- **Blue STOP outcome labels** (L819): K=32 fresh 120 STOP + 120 ACT, pooled delta **-1.185 pts CI [-1.601,-.770]** (STOP-stratum -.504, ACT -1.866), but world-half Pearson **-.081**, sign .479; cross-fit halfA>0 selected n=89 held-out halfB **-1.569 pts CI [-2.645,-.492]**, positive share .303, AUC .446. Terminal per-state positive-filter teacher at K=32 failed (selection on noisy half, not a learner test).
- **SELL_CARDS_LAST_ROUND** (L815-L818): live always takes top1 (`deployedWasTop=1.0`). top1 vs worst: **+3.928 pts CI [3.444,4.412]**, positive share .752, half Pearson .481 -> **TEACHER_GO** (L817); top1 vs second null **-0.031 pts** (round 38); top1 vs lower-median null **+0.209 pts CI [-.232,.650]**, half Pearson .122 -> **CONTRAST_NULL** (L818). Signal is tail-only; near/middle alternatives indistinguishable from live top1; not a lever because live already takes top1.
- **Earlier zero-lineage/phase/policy/search lines**: value cue/residual repairs null/REJECT (L799-L801); phase-Q/horizon/sequence/set/action-token offline probes NO-GO (L771-L782); history delta no gain; bluePairs null 49.79 % (L784); hand-mask/value donor no gain (L787-L790); policy lap cell null 49.81 % (L763); contested-economy corpus first link null 50.49 % (L764); donor decomposition value 47.89 %, policy 50.65 %, phase 51.68 % vs whole champion gap 6.76 pts — omitted mulligan was never swapped, now the active lead.
- **Instrument lessons (must keep executable):** matched-milli unit bug corrected (L802); sign inversion caught in world ladder (L761); `--drop-prefix` silently dropped 0 columns without `--names` (caught via `dropped_columns=0`, retrained); every flag that can no-op must fail loud; verify intermediate effect/liveness before spending a cell.

## Recent row index

- **L806** blue STOP gate rollback, 4k swap HARM_CONFIRMED.
- **L807-L814** blue STOP comparator rounds 32-39; final n=3600 REPAIR_FAIL.
- **L815-L818** sell-last-round rounds 40-43; extreme worst TEACHER_GO, median CONTRAST_NULL; tail-only.
- **L819** round-44 K=32 STOP outcome-label reliability/positive-filter LABEL_FAIL.
- **L820** first own-play candidate `zero_world_ow1` (value_1 `v_ow1m`): 4k NULL 50.76 %.
- **L821** combined `zero_world_ow1_full` (+phase+policy): 4k NULL 49.56 %; new phase foreign regression found.
- **L822** isolation `zero_world_ow1_vp` (new value+policy, old phase): 4k 50.90 % directional lead.
- **L823** independent 8k confirm NOT CONFIRMED 50.06 %; 12k pooled 50.34 %; own-play null; mulligan lead opened.
- **L824** mulligan candidate `zero_world_ow1_mullum` (unmasked own-play `mulligan_um`, full sha256 `b88643783a9c1ce9f8f36e93130513d22957829f569199399582b55da30e110a`; foreign AUC .5652 vs old .4491, live 30 % games discard vs baseline 0 %) 4k swap seed 52008: forward 1034W/944L/22D = 52.25 % CI [50.06,54.43]; reverse candidate 945W/1034L/21D = 47.775 %; pooled **1979W/1978L/43D = 50.0125 % CI [48.46,51.56]**, direction gap 4.5 pts, 0 failed -> **pre-registered NULL**. AGENT seat won 1034 in both directions; candidate effect ~+1 net win. Treatment live, so null is not a no-op: next inspect changed mulligan decisions and their counterfactual margins/outcomes; no promotion/live/served change. Artifacts: `C:/ares/tmp/zero_ownplay_r1/cell_mullum_4k.log` (4662 B sha `3f18f18f...`), pre-reg `cell_mullum_pre_registration.json` (1879 B sha `e32ce598...`; full hashes in artifact files).

## Active frontier (no row yet)

- Diagnose L824 mulligan null: compare candidate vs baseline mulligan decisions (16 discards / 40-game candidate pack vs 0 baseline), check whether discard choices predict/cause better margins in paired counterfactuals, and whether gate aggressiveness or training target is the issue. If no measurable counterfactual gain, pivot to game-trace economy/decision weaknesses instead of another mulligan cell.

- **L825** — Mulligan-null follow-up diagnostic (`zero_world_ow1_mullum`, 300-game self-play seed 52011, 600 seats): 85/600 seats discarded (26.7 % games, mean 1.49 cards per discarding seat, max 5); discarding seats mean margin **-2.365** pts / win **48.24 %** (n=85) vs stopping seats **+0.390** / **49.32 %** (n=515); diff margin **-2.755** bootstrap CI [-10.148,+4.876], win-rate diff **-1.09 pts CI [-12.45,+10.07]** (descriptive, selection confounded). No benefit signal from changed mulligan decisions; treatment is live but likely too rare/weak. Descriptive `zero_ownplay_r1` pack: builds vs margin corr **+.200** (<=3 builds -5.11 vs >4 +8.89), blue cards on our table corr **+.254** (mean 15.11 vs opp 9.87), extra-draw corr -.023, sales 0.0. Next: stop spending cells on mulligan; study economy/trace differences on fresh zero_world vs champion games (200-game diagnostic corpus) before next candidate. Artifacts: `C:/ares/tmp/zero_ownplay_r1/mullum_diag_pack`, logs `mullum_diag_gen.log`, `mullum_diag_report.log`.
