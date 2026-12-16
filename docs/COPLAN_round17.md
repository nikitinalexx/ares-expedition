# COPLAN round 17 - the zero lineage: close the cheap true-mask variants (`M_truehand` full hand-parity value_2, then `v_world_hm` value_3) and hand over to a new axis (17/12)

Co-planner proposal for the adversarial critic. Read in full: `docs/LEDGER.md` L761-788 (L762/L765 rulers, L769 owner
decision, L771/L776 NO-GOs, L779-785 closed levers, L786-787 round 15, L788 round 16), `docs/COPLAN_round16.md`,
`docs/reviews/critic_coplan_round16.md`, `docs/COPLAN_round15.md`, `docs/reviews/critic_coplan_round15.md`,
`docs/METHOD.md`, `docs/PLAN_ZERO.md`, `docs/NOW.md`; code/instruments `ml/train_value.py` (drop-hand-identity/all,
packed path, export checks), `ml/hand_mask_probe.py`, `ml/pack_merge.py`, `ml/brick_gate.py`, `ml/comparable.py`,
`ml/league_run.py`, `ml/make_bundle.py`, `ml/distill.py`, `ml/treatment_cell.py`, `OnePlySearch.java`
(`choose`/`rankThis` policy stop-gate role, `symmetricScore`), `DecisionLogs.java` (`RANKING` sidecar format).

Read-only verification done by this co-planner (no code, ledger, cell, generation or training was written or started;
this file is the only write): `D:/ares/tmp/names_2026-12a.json`; `C:/ares/pack/{world_ps0,cycle8,seed_zero,served_net1282}`
manifests/recipes/labels; `C:/ares/bundles/zero_world/{RUN.json,models}`; `C:/ares/runs/zero_cycle{7,8}/`, `zero_world/`,
`zero_world_handmask/v_c8_hm`, `zero_world_phasemask/phase_w8_hm`; `C:/ares/tmp/coplan15/{hand_mask_probe.json,
brick_gate_handmask.log,handmask_cell.log}`; `C:/ares/tmp/coplan16/{world_c8.manifest.json,merge_world_c8.log,
brick_gate_phase_mask.log,phase_mask_cell.log,gate_quality_check.txt}`; `C:/ares/tmp/league_champ_anchor4k_v2`;
`ml/tests/test_hand_mask.py`, `ml/tests/test_pack_merge.py`; `C:/ares/spl/junk_treat/RANKING.000001.jsonl` (format check).
`C:` free **187.56 GiB** at planning; 23 GiB RAM; RTX 3070 Ti 8 GiB; no `java` process running; target paths absent
(checked below). Re-confirm everything with `ml/disk_audit.py` in Stage 0.

## 1. State read, what the two nulls say, and what they do not say

1. **Real best and fixed rulers.** `zero_world` (zero lineage, cycle 9): **58.6 % [57.1, 60.1]** vs NETWORK at 4 000
   (mean 100.8 vs 89.4, L762); **43.24 % [42.16, 44.33]** vs `champion_nosell_l5` at 4 000/direction (gap 6.76, L765);
   served champion 65.3-66.6. Search carries the player: as-is 58.6 %, search=off 15.8 %, sell=true 0.8 % (L762).
   Owner constraint (L769), unchanged: self-play only; develop as if no stronger teacher exists; champion/NETWORK only
   fixed external rulers/diagnostic partners; no champion games/models/data as teacher or corpus; no external-opponent
   corpora; no hand-written rules deployed (generator-only flags allowed); old-vs-new parked; no push to `main`; no
   served-player edit; never delete models/bundles; keep a pack only while a brick of the current best trio/seed was
   trained on it; no D: writes.
2. **Verified hand-mask defect (round 15) and the two one-brick nulls (rounds 15-16).** Names 1282 carries the SAME
   268 card-presence bits twice in different card orders: V2 `hand:<Card>_hand` at **421..688** and appended
   `cards:in_my_hand_<Card>` at **729..996**; the 20 `hand:` summary columns are **1236..1255**. Old
   `--drop-prefix cards:in_my_hand_` dropped only the appended 268; every deployed value/phase brick had
   **137 216/137 216** nonzero `w1` entries on the V2 identity block. Round 15 added `--drop-hand-identity` (536 =
   both identity copies) and `--drop-hand-all` (556 = +20 summary), plus declared `--extra-mask` gate/cell hooks.
   - **Value_2 identity-only (`v_c8_hm`, 536 dropped, cycle8 36k seed1):** R2 0.6308/AUC 0.9218 (deployed `v_c8`:
     0.6341/0.9225), best_epoch 1, masked_gain 0.0; cell `zero_world_handmask` vs `zero_world` (seed 31101, 4k pooled):
     **48.33 %** (47.78 % forward, 48.88 % reverse, gap 1.1, 0 failed) -> **NULL** (L787).
   - **Phase identity-only (`phase_w8_hm`, 536 dropped, reconstructed `world_c8` 54k 6 epochs seed1):** R2 0.512/AUC
     0.908, best_epoch 4 (deployed `phase`: 0.5309/0.9105, best_epoch 6); gate COMPARABLE with `--extra-mask`,
     phase(rows) AUC 0.8919 >= 0.8818; cell `zero_world_phasemask` vs `zero_world` (seed 32101, 4k pooled):
     **49.34 %** (48.33 % forward, 50.35 % reverse, gap 2.0, 0 failed) -> **NULL** (L788).
   - **Offline probe on `cycle8` (round 15; 2 619 207 kept rows, train 2 356 780 / val 262 427, 3 600 val games,
     seeds 35001/35002, final-epoch, 849.1 s, peak RSS 14 868 MB):** `M_visible` (1014 cols) R2 0.67355/0.67243,
     AUC 0.91009/0.90789; `M_trueid` (746) R2 0.67376/0.67583, AUC 0.91139/0.91059 (gains R2 **+0.00022/+0.00340**,
     AUC **+0.00130/+0.00270**); `M_trueid_cap` (651 460 params) R2 0.66858/0.66870, AUC 0.90984/0.90778;
     **`M_truehand` (726 cols, 556 dropped identity+summary, 503 809 params) R2 0.64681/0.66636, AUC 0.90532/0.90781**
     (gains vs visible R2 **-0.02673/-0.00608** [-0.03189,-0.02289] / [-0.00960,-0.00210]; AUC **-0.00477/-0.00009**
     [-0.00700,-0.00263] / [-0.00220,+0.00226]) - lower fit, **not collapsed**; `M_idperm` noisy; deployed-brick
     diagnostic: zeroing the V2 identity block shifts logits 0.31-0.41 mean-abs and drops R2 value_1 0.6985->0.6503,
     value_2 0.7010->0.6148, value_3 0.6988->0.6695, phase 0.6549->0.5923.
3. **What the two nulls close and do not close (no overclaim).**
   - They close exactly the two one-brick identity-only variants tested: `value_2` (v_c8_hm) and the phase critic
     (phase_w8_hm), on `zero_world`. Both pooled scores are below the 51.5 NULL line (48.33 %, 49.34 %); forward
     directions 47.78 % / 48.33 %, reverse 48.88 % / 50.35 %. Both are slightly negative, not positive.
   - They do **not** test the **full** hand/public-view parity (identity+summary: `M_truehand`, 556 dropped), which is
     the exact field set on which `ObservationBuilder.buildPublic` zeroes the opponent while the critic sees its own
     view. Every deployed brick still carries the 20 summary columns on our side and zero on the opponent side.
   - They do **not** test the remaining deployable value member `value_3` (`v_world`, trained on the 54k `world_c8`
     merge, which is exactly reconstructible from live `world_ps0`+`cycle8`), nor all-members masked.
   - **Dilution caveat:** the value trio averages three nets; a single masked member is one vote among two
     hand-visible members, so a one-member null can hide a coherent-ensemble effect. However the phase critic is a
     single, undiluted net and its true-mask version was also null/slightly negative (-0.66 points), so dilution is
     not the whole story; there is no positive offline or play signal for identity masking, only neutral fit and
     slightly negative cells. A mixed visible/masked ensemble may also be worse than either coherent configuration.
   - **Coherent all-member mask is not cleanly testable in 2-4 h:** `value_1` is `v_c7` trained on the deleted
     `C:/ares/pack/cycle7` (36k games, seed 7201); exact true-mask `value_1` needs regenerating cycle7 (~3-4 h at
     2-3 games/s, ~40-50 GB raw) or a fresh signed corpus. Inference-only weight zeroing is rejected (not a true mask,
     damages R2 by 0.03-0.09, falsifies provenance). Two-of-three/multi-brick bundles confound attribution and still
     leave `value_1` visible, so they are not primary.

## 2. Recommendation

**Primary (Stage 1-3, first go/no-go, ~45-60 min): `M_truehand` full hand-parity value_2 member on existing
`cycle8` (`train_value.py --drop-hand-all`, 556 dropped), `value_2` swap bundle `zero_world_handall`, gate with the
declared `--extra-mask`, one fresh-seed 4 000-game pooled (2 000/direction) one-brick swap cell vs `zero_world`
(seed 33101). Zero generation, zero merge, zero Java change, same machinery as rounds 15-16.**

Why this and not another variant first: it is the only remaining cheap test of the **complete** hand/public-view
mismatch (the 20 summary columns as well as both identity copies), it uses the live `cycle8` pack with no temp merge,
it is a clean same-slot comparison to the round-15 `v_c8_hm` null (same slot value_2, same corpus/recipe/seed, only the
556-column full mask instead of 536 identity-only), and offline fit has repeatedly failed to order play (L524/L668).
Honest prior: **low-moderate / slightly negative**, because the probe's M_truehand fit is lower than visible and the
two identity-only cells were negative. The cell is the verdict; this closes the full-parity variant cleanly.

**Optional Stage 4 in the same sitting (only if Stage 3's final verdict is NULL and elapsed time is <= 2:00 within the
2-4 h box): `v_world_hm` identity-mask value_3 member on reconstructed `world_c8` (536 dropped, 4-epoch `v_world`
recipe seed 1), `value_3` swap bundle `zero_world_worldmask`, gate with declared `--extra-mask`, one 4k pooled one-brick
cell vs `zero_world` (seed 33103).** This is the last cheap exact-corpus true-mask value brick that does not need a
regenerated corpus; it costs one 20.35 GiB temp pack merge (`world_ps0`+`cycle8`, ~22 s, deleted after training) and
~40-60 min. It is pre-registered separately and judged on its own bars (no combined test). If not reached within the
box, it is the first named next attempt.

If either cell PASSES: stop further stage, run fresh-seed confirm and the two fixed-ruler anchors (Stage 6). If both
NULL/band fail: the hand-mask line's cheap deployable single-brick variants are exhausted; hand over per §7 (first
named next attempt: policy listwise search-ranking distillation pilot, with the instrument prerequisites recorded in
§7; coherent all-member mask only with a fresh signed corpus decision). Never "closed, therefore done" (RULE ZERO).

## 3. Ranked alternatives (honest priors, costs, verdict rule)

| # | spend | mechanism / evidence / prior | cost | verdict / rule |
|---|---|---|---|---|
| **1** | **`M_truehand` (556 = 268 V2 + 268 appended + 20 summary) value_2 swap on `cycle8`; one-brick cell vs `zero_world` (this primary)** | Only cheap test of FULL own-vs-public hand parity (probe R2 0.6468/0.6664, AUC 0.9053/0.9078 vs visible 0.6735/0.6724, 0.9101/0.9079; lower fit, not collapsed). Identity-only already null in value_2 and phase; summary parity is the untested distinct mechanism. No merge, no corpus. Prior low/slightly negative; cell is verdict. | ~45-60 min: train ~90 s, bundle ~1 min, gate ~3-5 min, cell ~25 min; logs <5 MB, bundle copy ~50 MB. | **PRIMARY.** PASS pooled >=52.0 % & 95 % CI low >50.0; NULL <51.5 closes one-brick full-hand-parity (`M_truehand`/`v_c8_hall`, cycle8 36k seed1, 556 dropped) value_2 variant on `zero_world`; band 51.5-52.0 repeat fresh seed 33102 combined 8k >=52.0 & CI low >50.0. |
| **2** | **`v_world_hm` (536 identity) value_3 on reconstructed `world_c8` (54k, 4 epochs seed1); one-brick cell** | Exact-corpus clean identity-mask on the remaining deployable value member (value_3, `v_world` R2 0.588/AUC 0.9274); same mechanism as nulled v_c8_hm/phase but different member/corpus. No offline probe on world_c8; prior low (phase true-mask on same corpus read -0.66). Requires 20.35 GiB temp mix from live inputs, deleted after training. | ~40-60 min: merge ~22 s (20.35 GiB temp, peak C: ~165.7 GiB, restored ~187.5), train ~2.5-3 min, bundle ~1 min, gate ~5 min, cell ~25 min. | **STAGE 4 conditional** (only if #1 NULL/band fail & <=2 h elapsed); same PASS/NULL/band bars with fresh seed 33103/33104. If not reached, first named next attempt. Do not bundle with other bricks. |
| **3** | **Policy listwise search-ranking distillation pilot (`ml/distill.py`)** | Dense soft ranking over the full search score vector per menu (`RANKING.*.jsonl`), warm-started from parent policy; distinct from CE on chosen action and from nulled policy lap/donor (L763/L767). But policy is mainly the act/stop gate + inner completion under `oneply` (`rankThis`); search carries the player (search off 15.8 %) and policy brick swaps have been null. Prior low-moderate. Instrument prerequisites found read-only (see §7): `distill.py.read_rankings` crashes on the breakdown header line in real `RANKING.*.jsonl` (no `step`/`ids`/`scores`); `distill.py` silently `shutil.rmtree(args.out)` on existing output; copied `MODEL_INFO.json` gives false `trainer=train_policy_ce` provenance and chain-depth/lap ambiguity (parent `prev` copy gives depth 9; setting prev=parent gives depth 10 vs lineage cycle 9). Needs fix + tests + declared head set + fresh self-play corpus (~4k search-on games, seed 27001, ~30-40 min, ~5-9 GB raw; no pack until GO) + offline game-disjoint screen before any cell. | ~2-3 h pilot (generation + instrument fixes/tests + offline screen); separate fresh signed one-brick policy swap bundle/gate/cell only if GO (~1 h more). Zero Java change. | **Named first next attempt after #1/#2 close (or if critic prefers no further mask cell).** No corpus before its own signed pilot; no strength claim without separate signed cell. Offline screen must beat parent and a CE control on held-out game-disjoint top-1/score-regret/STOP calibration before licensing a cell. |
| **4** | **Coherent all-member true-mask (3 value members + phase) or partial 2-of-3/masked-majority bundles** | Only clean test of ensemble consistency; but `value_1` needs deleted `cycle7` regenerated (36k games, seed 7201, ~3-4 h, ~40-50 GB raw+pack) or a fresh signed corpus; partial 2-of-3 or value+phase bundles change >1 brick at once (attribution confound) and still leave `value_1` hand-visible; inference zeroing rejected (known damage + provenance). | >4-5 h + explicit new-corpus/disk decision; partial bundle ~1 extra cell but confounded. | **Deferred to a fresh signed corpus decision only after #1-#3.** Rejected as this plan's primary. |
| **5** | **Stage 4b stateful online recurrence on new uncapped self-play corpus** | Direct negative priors L771 (40-col delta null) and L776 (K=16 snapshot GRU on `seq4k`: R2 -0.00125, AUC +0.00145); needs ~4k uncapped games (~50 GB raw deleted at pack), 3-6 h offline pilot + multi-day Java for forked hidden state only if GO. | ~40 min gen + pack + 3-6 h pilot + multi-day Java if GO; large disk. | **Deferred; not this 2-4 h.** Only with fresh signed corpus/pilot; bars from COPLAN14 §8. |
| **6** | **Search parity/consistency fixes (Java: inner rankBuild/rankBlue/chooseCorporation plain logit vs symmetric V; policy/policy inner completions)** | No measured deficit; `projectBuilds`/playout parity previously null; speculative, needs Java design + preflight + cell. | Java + tests + cell ~2-3 h. | **Not chosen;** requires its own signed Java design. |
| **7** | **Owner constraint change (teacher/data source/new label/ruler)** | L769 declines champion/NETWORK as teacher/corpus; ruler built (`sequential.py`, L779) and not a strength lever; old-vs-new parked. Only with explicit owner sign and cost. | Proposal with cost. | **Never "closed, therefore done";** name next attempt (§7); do not proceed without owner sign. |

Other quick checks: closed/null levers (L761-788) are not recycled; `ml/distill.py` and `DecisionLogs.java` were read
read-only to price #3; no new Java/layout/format change is proposed.

## 4. Stage 0 - read-only preflight (0:00-0:15)

- `py -3 ml/disk_audit.py`: record free GiB (**expected ~187.6 GiB**; live packs `cycle8` 13.47 GiB, `world_ps0` 6.88
  GiB, `seed_zero` 8.63 GiB + small rulers `champ1282sp`/`champ12sp`/`served_net1282`); no deletion planned at start;
  no D: writes.
- Run existing tests, must pass: `py -3 ml/tests/test_hand_mask.py` (column layout 536/556, suffix-mapped duplicate
  check, mask_features per-column invariance, `--extra-mask` acceptance/refusal), `py -3 ml/tests/test_pack_merge.py`
  (output refusal, layout/hash equality, row equality). (No new instrument code is required for this plan.)
- Confirm output paths absent (each must not exist; create `C:/ares/tmp/coplan17` only after confirming):
  `C:/ares/tmp/coplan17`, `C:/ares/runs/zero_world_handall`, `C:/ares/bundles/zero_world_handall`,
  `C:/ares/runs/zero_world_worldmask`, `C:/ares/bundles/zero_world_worldmask`, `C:/ares/pack/world_c8`,
  `C:/ares/tmp/coplan17/handall_cell`, `.../worldmask_cell`. Confirm the round-15/16 artifacts exist untouched:
  `C:/ares/runs/zero_world_handmask/v_c8_hm`, `C:/ares/bundles/zero_world_handmask`,
  `C:/ares/runs/zero_world_phasemask/phase_w8_hm`, `C:/ares/bundles/zero_world_phasemask`.
- Confirm `D:/ares/tmp/names_2026-12a.json` is 1282 names; assert counts/indices: V2 `hand:*_hand` 268 contiguous
  421..688, appended `cards:in_my_hand_*` 268 contiguous 729..996, summary 20 contiguous 1236..1255; suffix sets equal
  (268 unique, not raw-index aligned: raw equality ~0.93 on sampled rows; mapped equality exact). `hand_mask_columns`
  must return 536/556.
- Confirm `C:/ares/bundles/zero_world/RUN.json`: lineage cycle 9; flags search=oneply, symmetric=true, pairs=true,
  phasePlayout=true, playout=MULLIGAN, junkGate=MULLIGAN, junkMargin=117, determinize=true, samples=1, 13 types,
  layout 2026-12a, sell=false; value flags point at bundle's own `models/value_1,models/value_2,models/value_3`;
  built_from value `[zero_cycle7/v_c7, zero_cycle8/v_c8, zero_world/v_world]`, policy `zero_world/policy`, phase
  `zero_world/phase`, mulligan `zero_cycle1/mulligan_nomask`; `flags_from` zero_cycle8 RUN.json. Record byte-hash tree
  of `models/{policy,value_1,value_2,value_3,phase,mulligan}` for Stage 2/4 equality assertions.
- Confirm live packs read-only: `cycle8` manifest rows 2 825 738, 14 types, obsSize 1282, observationHash
  `bb5a02d3f816b7bb`, 36 000 games, recipe max_rows 8 / seed 8201 / matchups AGENT:AGENT_V2:1; `world_ps0` rows
  1 422 675, 14 types, obsSize 1282, same hash, 18 000 games, recipe max_rows 8 / seed 9201 / matchups AGENT:AGENT:1;
  total bytes 14 464 805 919 + 7 389 886 256 = 21 854 692 175 B (20.35 GiB); PICK_PHASE kept etc. unchanged.
- Confirm deployed baselines: `v_c8` train_metrics data `C:/ares/pack/cycle8`, games 36 000, rows 2 356 780/262 427,
  dropped 268, best_epoch 1, R2 0.6341/AUC 0.9225, weights sha `18b3bf4bbf7e...`; `v_world` data
  `C:/ares/pack/world_c8`, games 54 000, rows 3 548 053/394 870, dropped 268, best_epoch 1, R2 0.588/AUC 0.9274,
  weights sha `7fe7c2439734...`; `phase` data `world_c8`, 54 000 games, 357 280/39 762, dropped 268, best_epoch 6,
  R2 0.5309/AUC 0.9105, sha `06e9bd82addb...`; probe JSON `verdict GO` and M_truehand numbers as §1. Confirm no
  `java` process/cell/generation running and no writer lock/tmp in target dirs; `C:/ares/pack/cycle7` remains absent.
- Record baselines: `zero_world` 58.6 % [57.1, 60.1] vs NETWORK 4 000 (seed 18101, L762); 43.24 % [42.16, 44.33] vs
  `champion_nosell_l5` 4 000/direction (L765); cell SE ~0.79 at 4 000 pooled.

## 5. Stage 1-3 - primary `M_truehand` value_2 member, bundle, gate, cell (0:15-1:10)

### 5.1 Train `v_c8_hall` (Stage 1, ~2 min; no new corpus)

Locked command (deployed recipe exactly; `--drop-hand-all` requires `--packed` + `--names`, selects 556 columns and
runs the suffix-mapped duplicate assertion on raw packed rows before zeroing):
```
py -3 ml/train_value.py --packed C:/ares/pack/cycle8 --out C:/ares/runs/zero_world_handall/v_c8_hall `
  --names D:/ares/tmp/names_2026-12a.json --drop-hand-all `
  --target margin --target-clip 3 --margin-scale 20 --hidden 512,256 --scale max99 --clip 40 `
  --epochs 4 --batch 4096 --lr 1e-3 --weight-decay 1e-3 --val-fraction 0.1 --rows-per-game 0 --seed 1
```
Redirect stdout/stderr to `C:/ares/tmp/coplan17/train_handall.log`. Before launching assert the out dir is absent
(`train_value` uses `os.makedirs(exist_ok=True)` and would overwrite silently). Require exit 0 and in
`train_metrics.json`: `data="C:/ares/pack/cycle8"`, `games=36000`, `rows_train=2356780`, `rows_val=262427`,
`dropped_columns=556`, `masked_gain <= 1e-6` (expected 0.0), `drop_hand_identity=true`, `drop_hand_all=true`,
`target="margin"`, config epochs 4 / batch 4096 / lr 1e-3 / wd 1e-3 / seed 1 / rows_per_game 0 / scale max99 / clip 40;
`best_epoch`, `val_r2`, `auc` finite (record them; the trainer selects best validation epoch, unlike the probe's
final-epoch); exported `model.json` kind `value_mlp`, obsSize 1282, hidden [512,256], weightsCount **791 045**;
`weights.bin` first-layer `w1` exactly zero on all 556 columns (421..688, 729..996, 1236..1255), `std=1.0`, `mean=0`;
per-column export invariance verified (`masked_gain <= 1e-6`); weights hash distinct from `v_c8`, `v_c8_hm`, all
other trio members. Note the probe's M_truehand was a 726-column sliced MLP (503 809 params, final epoch); the
deployed trainer keeps width 1282, zeroes the 556 columns in the pool, and exports 1282-wide/791 045 with masked
weights (functionally equivalent; state both numbers correctly in the record).
If non-finite / crash / wrong counts / wrong mask / export overlap -> **VOID (implementation)**; fix and rerun the
identical locked config (never record as NULL; never overwrite an existing run dir; use a fresh declared suffix). If the
run genuinely learns nothing (`val_r2 <= 0`) -> scientific STOP/NO-GO without cell, record metrics; never edit weights
or metrics. (No probe STOP rule applies to M_truehand; its slightly lower offline R2 is already known and is not a
play verdict, L524/L668.)

### 5.2 Build `zero_world_handall` (Stage 2, ~1 min)

Make a fresh copy of `C:/ares/bundles/zero_world` to `C:/ares/bundles/zero_world_handall` (refuse if exists; never
`--force`). Replace ONLY the six files of `models/value_2` (`model.json`, `weights.bin`, `model.pt`,
`train_metrics.json`, `history.json`, `reference.json`) with those from `C:/ares/runs/zero_world_handall/v_c8_hall`;
assert the directory contains exactly those six files and no stale files. Update `RUN.json`:
- update ALL model-path flags to the new bundle's own models: `ares.agent.models` ->
  `C:/ares/bundles/zero_world_handall/models/policy`, `ares.agent.valueModel` -> the three own `models/value_1..3`,
  `ares.agent.valueModel.phase` -> own `models/phase`, `ares.agent.valueModel.mulligan` -> own `models/mulligan`;
- `built_from.value[1]` -> `C:/ares/runs/zero_world_handall/v_c8_hall`; preserve `built_from.policy`,
  `built_from.value[0]` (`zero_cycle7/v_c7`), `built_from.value[2]` (`zero_world/v_world`), `built_from.phase`,
  `built_from.mulligan`, `flags_from`, `commit`;
- set `lineage` `{name:"zero", cycle:9, note:"COPLAN round 17 / Review 48: one-brick full hand-parity mask
  (556 dropped: 268 V2 hand:*_hand 421..688 + 268 appended cards:in_my_hand_* 729..996 + 20 summary 1236..1255)
  value_2 <- v_c8_hall (cycle8 36k, 4 epochs seed1, best_epoch/val_r2/auc recorded); value_1=v_c7, value_3=v_world,
  phase/policy/mulligan unchanged"}` (fill recorded metrics).
Loud assertions: every non-model flag JSON-equal to `zero_world`; byte hashes (tree walk) of `policy`, `value_1`,
`value_3`, `phase`, `mulligan` equal to `zero_world`; `value_2` hash equals the new run and differs from all other
trio members; trio data strings remain cycle7/cycle8/world_c8 distinct, games 36k/36k/54k; policy chain 9.

### 5.3 Gate (Stage 2, ~3-5 min; no `--gate-off`)

```
py -3 ml/brick_gate.py C:/ares/bundles/zero_world_handall --common-pack C:/ares/pack/served_net1282 `
  --lineage-cycle 9 --champion C:/ares/bundles/2026-12-12_ach1282/models --extra-mask
```
Save output to `C:/ares/tmp/coplan17/brick_gate_handall.log`. Require exit 0, printed
`[GATE] DECLARED extra mask ablation: dropped > 268 accepted for this candidate`, `COMPARABLE`, `value[2] masked 556`
accepted only via `--extra-mask`, shape rows pass (3 distinct corpora, per-slot volume >=18 000, own-rows R2 > 0
sanity for value_1..3, phase/mulligan unchanged 268/0 masks, policy 14 heads, lineage cycle 9 / laps == 9, chain depth
9), and record all distribution diagnostics (`value[slot]` dR2, trio dR2, phase(rows), mulligan(rows), served_net1282
trio mean). If the gate refuses for any reason other than the declared 556 extra mask -> stop, record gate finding
(not a strength NO-GO); never alter metrics/weights or use `--gate-off`.

### 5.4 Locked 4k pooled one-brick swap cell (Stage 3, ~25 min)

```
py -3 ml/league_run.py --axis bundle --pairs zero_world_handall:zero_world --swap `
  --games 2000 --concurrency 12 --seed 33101 --extra-mask `
  --members zero_world_handall=C:/ares/bundles/zero_world_handall/models,zero_world=C:/ares/bundles/zero_world/models `
  --out C:/ares/tmp/coplan17/handall_cell
```
Save log `C:/ares/tmp/coplan17/handall_cell.log`; fresh out dir; expected ~25 min (last cell 716+718 s = 24 min); one
cell at a time, no generation/other JVM during the cell. Required log/JSON checks: declared extra-mask line + both
owner gates print `comparable on served_net1282`; `[LEAGUE] net counts [3, 3] as expected`; `failedGames=0` in both
direction JSONs; swap guard prints forward/reverse/pooled with direction gap <= 5 pts; JSON/command/members sidecars
written; both bundles' non-model flags equal (only value_2 differs). Missing/failed/crashed/zero-game/log error =
**VOID (implementation)**: fix and rerun identical config (never record NULL; never `--gate-off`).

**Pre-registered verdict rule (same standard as rounds 9-16):**
- **PASS:** pooled >= **52.0 %** and 95 % CI low **> 50.0 %**.
- **NULL:** pooled < **51.5 %** closes **this one-brick full-hand-parity value_2 member (`v_c8_hall`, `--drop-hand-all`
  556 dropped, cycle8 36k seed1) in `zero_world_handall` on `zero_world`** (METHOD 12: not identity-only, not the
  remaining slots/all-members, not other corpora).
- **Band 51.5-52.0 %:** repeat fresh seed **33102** with identical command/out `C:/ares/tmp/coplan17/handall_cell2`
  (4 000 pooled); adopt only if combined 8 000-game pooled >= 52.0 % and CI low > 50.0 %; otherwise NULL. No lucky
  seed rerun, no single-seed accept, no post-hoc bar change.
- If PASS: fresh-seed confirm **33110**, 2 000/direction, same command/out `C:/ares/tmp/coplan17/handall_confirm`;
  must also reach pooled >= 52.0 % and CI low > 50.0 %; then anchors in Stage 6. Stop Stage 4 (do not run another
  mask cell after a PASS).

## 6. Stage 4 - conditional `v_world_hm` value_3 member on reconstructed `world_c8` (only if Stage 3 final NULL/band fail, elapsed <= 2:00)

### 6.1 Reconstruct `world_c8` temp mix, train `v_world_hm`, delete mix (~5 min, peak C: ~165.7 GiB)

1. Snapshot input pack manifests/bytes to `C:/ares/tmp/coplan17/input_packs_pre.json` (`world_ps0` and `cycle8`: file
   count 74 each, total bytes 7 389 886 256 / 14 464 805 919, manifest SHA). Assert `C:/ares/pack/world_c8` absent and
   `obsSize=1282` / `observationHash=bb5a02d3f816b7bb` / equal `observationLayout` in both input manifests.
   Merge (never pass `--overwrite`; `pack_merge.py` refuses existing output):
```
py -3 ml/pack_merge.py --packs C:/ares/pack/world_ps0,C:/ares/pack/cycle8 --out C:/ares/pack/world_c8
```
   Save log `C:/ares/tmp/coplan17/merge_world_c8.log`. Require manifest `merged=true`, `source` lists both absolute
   paths, obsSize 1282, observationHash `bb5a02d3f816b7bb`, rows **4 248 413**, 14 types; read labels from
   `world_c8/types/*.lab.npz` (manifest carries no kept/games fields): all-type kept **3 942 923**; `PICK_PHASE` raw
   432 000 / kept 397 042 / 54 000 games (sanity); input pack bytes/manifests unchanged post-merge. Archive manifest to
   `C:/ares/tmp/coplan17/world_c8.manifest.json`. If space refused: run `ml/disk_audit.py` first and delete only per
   classes (never input packs/models/bundles); expected peak free ~165.7 GiB is ample.

2. Train locked `v_world_hm` (same `v_world` recipe except 536 identity mask):
```
py -3 ml/train_value.py --packed C:/ares/pack/world_c8 --out C:/ares/runs/zero_world_worldmask/v_world_hm `
  --names D:/ares/tmp/names_2026-12a.json --drop-hand-identity `
  --target margin --target-clip 3 --margin-scale 20 --hidden 512,256 --scale max99 --clip 40 `
  --epochs 4 --batch 4096 --lr 1e-3 --weight-decay 1e-3 --val-fraction 0.1 --rows-per-game 0 --seed 1
```
   Save log `C:/ares/tmp/coplan17/train_worldmask.log`; assert out dir absent first. Require exit 0 and metrics:
   `data="C:/ares/pack/world_c8"`, `games=54000`, `rows_train=3548053`, `rows_val=394870`, `dropped_columns=536`,
   `masked_gain <= 1e-6`, `drop_hand_identity=true`, `drop_hand_all=false`, config epochs 4 / batch 4096 / lr 1e-3 /
   wd 1e-3 / seed 1 / rows_per_game 0 / scale max99 / clip 40, target margin; finite best_epoch/val_r2/auc, `val_r2 > 0`
   (sanity; expected near v_world 0.588, record exact); export 1282-wide hidden [512,256] weightsCount **791 045**;
   `w1` exactly zero on 421..688 and 729..996, `std=1.0`, `mean=0`, per-column export invariance; weights hash distinct
   from `v_world`, `v_c8`, `v_c8_hm`, `v_c8_hall`. Non-finite/crash/count/mask/export failure = **VOID** (fix/rerun
   identical config; never overwrite existing out). Genuine flat fit (`val_r2 <= 0`) = scientific STOP/NO-GO without
   cell.
3. After export checks and archiving the manifest, delete ONLY the exact reconstructed mix `C:/ares/pack/world_c8`
   (it is a mix whose member exists, L521; input packs stay byte-untouched); record C: free restored (~187.5 GiB).
   Never delete input packs/models/bundles.

### 6.2 Bundle, gate, cell (`~30-35 min`)

- Bundle `C:/ares/bundles/zero_world_worldmask`: fresh copy of `zero_world`, replace ONLY `models/value_3` six files
  with `C:/ares/runs/zero_world_worldmask/v_world_hm`; update all four model-path flags to own paths;
  `built_from.value[2]` -> `C:/ares/runs/zero_world_worldmask/v_world_hm`; preserve other built_from entries and
  `flags_from`; lineage cycle 9 note ("one-brick true-identity mask 536 dropped value_3 <- v_world_hm, world_c8 54k,
  4 epochs seed1...; value_1/v_c7, value_2/v_c8, phase/policy/mulligan unchanged"). Assert non-model flags equal,
  all other model trees byte-identical to `zero_world`, new value_3 hash distinct, corpora cycle7/cycle8/world_c8
  distinct, games 36k/36k/54k; refuse existing bundle.
- Gate:
```
py -3 ml/brick_gate.py C:/ares/bundles/zero_world_worldmask --common-pack C:/ares/pack/served_net1282 `
  --lineage-cycle 9 --champion C:/ares/bundles/2026-12-12_ach1282/models --extra-mask
```
  Save log `C:/ares/tmp/coplan17/brick_gate_worldmask.log`; require exit 0, declared extra-mask line, COMPARABLE,
  `value[3] masked 536` accepted only via flag, all shape rows pass, own-rows R2 > 0 for all 3 values; record
  diagnostics; never `--gate-off`; gate refusal for non-mask reason stops/records (no cell).
- Cell:
```
py -3 ml/league_run.py --axis bundle --pairs zero_world_worldmask:zero_world --swap `
  --games 2000 --concurrency 12 --seed 33103 --extra-mask `
  --members zero_world_worldmask=C:/ares/bundles/zero_world_worldmask/models,zero_world=C:/ares/bundles/zero_world/models `
  --out C:/ares/tmp/coplan17/worldmask_cell
```
  Save log `C:/ares/tmp/coplan17/worldmask_cell.log`; same required log/JSON checks as Stage 3 (both gates comparable +
  declared line, net counts [3,3], failedGames 0, swap guard both directions/pooled gap <=5, sidecars). Same
  pre-registered verdict rule and PASS/NULL/band bars (NULL closes one-brick identity-mask `value_3`/`v_world_hm`
  world_c8 54k seed1 variant; band repeat fresh seed 33104 out `C:/ares/tmp/coplan17/worldmask_cell2`; confirm fresh
  seed 33120 out `worldmask_confirm` if PASS, must also >=52.0 & CI low >50.0, then anchors).

## 7. Stage 6 anchors if PASS, and RULE ZERO hand-over if NULL/band fail

**Anchors (only after fresh-seed confirm PASS; fixed rulers only, never training data; no deploy/push/main/served edit):**
1. NETWORK 4k anchor seed 18101 (baseline 58.6 %, L762, mean 100.8/89.4):
   `py -3 ml/bundle_vs_network.py --bundle C:/ares/bundles/<winner> --games 4000 --seed 18101 --out C:/ares/tmp/coplan17/net_<winner>.json` (save log).
2. Champion-brick anchor 4 000 games/direction vs `champion_nosell_l5` using the L765 design (baseline pooled 43.24 %,
   [42.16, 44.33], seed 0/unseeded, separate one-direction cells pooled; forward gate-on with candidate `--extra-mask`,
   reverse declared ruler-side `--gate-off` only because the champion control bundle cannot prove distinct corpora):
   forward `py -3 ml/league_run.py --axis bundle --pairs <winner>:champion_nosell_l5 --games 4000 --concurrency 12 --seed 0 --extra-mask --members <winner>=C:/ares/bundles/<winner>/models,champion_nosell_l5=C:/ares/bundles/champion_nosell_l5/models --out C:/ares/tmp/coplan17/champ_<winner>_fwd`
   and reverse `py -3 ml/league_run.py --axis bundle --pairs champion_nosell_l5:<winner> --games 4000 --concurrency 12 --seed 0 --gate-off --members champion_nosell_l5=C:/ares/bundles/champion_nosell_l5/models,<winner>=C:/ares/bundles/<winner>/models --out C:/ares/tmp/coplan17/champ_<winner>_rev`.
   (If the forward anchor's opponent sanity gate refuses the champion control bundle's unprovable remapped value_2/3,
   record that gate finding and run the declared L765 ruler-side `--gate-off` convention for that ruler anchor only;
   never on Stage 3/4/confirm candidate cells.) Save logs/JSONs; record 0 failed, forward/reverse/pooled/gap. Candidate
   remains a one-member finding; a fresh plan handles freeze/deploy; no deploy.

**RULE ZERO hand-over after both cheap hand-mask variants close (never "closed, therefore done"):**
1. **First next attempt - policy listwise search-ranking distillation pilot:** fix `ml/distill.py` loudly before any
   run: `read_rankings` must skip/parse the breakdown header line (no `step`/`ids`/`scores`; verified real format in
   `C:/ares/spl/junk_treat/RANKING.000001.jsonl`: first line `{"game":...,"breakdown":...}`, then scored decision
   lines with `step`,`type`,`ids`,`scores`); refuse existing `--out` (replace silent `shutil.rmtree`) with a test; write
   truthful provenance (distiller/trainer, head list, data raw corpus, prev relationship) and resolve chain/lap
   semantics with `brick_gate.laps` / `comparable.check` before a candidate bundle is gated (copying the parent's
   `MODEL_INFO.json` unchanged would misstate trainer/prev; setting prev=parent gives depth 10 vs lineage cycle 9).
   Pilot: fresh search-on self-play raw corpus from `zero_world` vs `zero_world` with RANKING sidecars (~4 000 games,
   seed 27001, ~30-40 min at ~2-2.5 games/s, ~5-9 GiB raw, delete raw after pilot if NO-GO; no pack until GO), then a
   game-disjoint offline screen on the live decision head(s) (start BUILD_CARD since `rankThis` makes policy decide
   build-or-stop; possibly also other ranked heads) against the parent and a CE control on held-out top-1/top-3
   agreement, search-score KL/regret, and STOP/act calibration (pre-registered bars before seeing results). GO licenses
   only a separately signed one-brick policy swap bundle/gate/4k cell; no corpus before a fresh signed pilot. Cost
   ~2-3 h pilot + ~1 h cell if GO.
2. **Coherent all-member true-mask ensemble (only with a fresh signed corpus decision):** needs exact true-mask
   `value_1` on regenerated `cycle7` (36 000 search-on games seed 7201, ~3-4 h, ~40-50 GB raw+pack; or a fresh corpus)
   plus existing `v_c8_hm`, `v_world_hm`, `phase_w8_hm`; prior low given identity-only nulls. Partial 2-of-3 or
   value+phase bundles are confounded and still leave `value_1` visible; inference zeroing rejected.
3. **Stage 4b stateful recurrence** with a fresh signed uncapped corpus (~4k games, ~50 GB raw deleted at pack,
   seed 26001; 3-6 h offline pilot + multi-day Java only if GO; prior low L771/L776). Deferred.
4. **Owner constraint change** (teacher/data source/new label/ruler) only with explicit owner sign and cost; L769
   stands; ruler built (L779) and not a strength lever; never present closure as an endpoint.

## 8. Stop rules, disk/retention, no-silent-no-op table, what NOT to do

- **Stop rules:** one cell at a time; no generation; no other JVM/GPU training during a cell; locked Stage 1-4
  commands/configs/seeds/bars; no post-hoc tuning, no seed shopping, no bar change; VOID != NO-GO; `--extra-mask` is
  only the declared 556/536 input ablation for the candidate (never `--gate-off`); never `--gate-off` on Stage 3/4/
  confirm candidate cells (only declared L765 ruler-side reverse champion anchor if PASS); band repeat only the fixed
  fresh seed for that variant; no combined test across Stage 3/4; no ledger edits by co-planner (implementer appends
  rows after verdict); no post-hoc sequential-ruler use.
- **Disk/retention:** Stage 1/3 no new corpus/pack; train run ~3 MB, bundle copy ~40-60 MB, JSON/logs <10 MB under
  `C:/ares/tmp/coplan17/`; C: stays ~187.5 GiB. Stage 4 temp mix `C:/ares/pack/world_c8` ~20.35 GiB on C: only, peak
  free ~165.7 GiB, input packs untouched (pre/post byte+manifest snapshot), manifest archived to
  `C:/ares/tmp/coplan17/`, exact mix deleted only after training/export checks (free restored ~187.5 GiB); no D:
  writes; never delete models/bundles/input packs; if any run refuses space run `ml/disk_audit.py` first and delete
  only per classes.
- **What is NOT done:** no Java/engine/layout/model-format/flag change; no corpus generation/pack retention; no
  policy training/distill in this plan; no multi-brick/all-member/masked-majority bundle; no inference weight-zeroing;
  no champion/NETWORK data/teacher/opponent corpus (L769; gate/rulers `served_net1282`, `champion_nosell_l5`,
  `bundle_vs_network` only diagnostics/anchors); no external-opponent corpus; no hand-written card rules/properties;
  no recycling closed levers; no deletion of models/bundles; no edits to `zero_world`, served player or `main`; no
  deploy/push; no old-vs-new champion comparison; no output overwrite (run/bundle/out dirs must be absent; never
  `--force`/`--overwrite`).

| path / check | loud check / test |
|---|---|
| Stage 0 preflight | `ml/disk_audit.py` (~187.6 GiB); `test_hand_mask.py` + `test_pack_merge.py` pass; names 1282, 536/556 columns 421..688/729..996/1236..1255 suffix-equal; RUN flags/built_from; model tree hashes; pack manifests/recipes/bytes; train_metrics baselines; probe GO + M_truehand numbers; all target paths absent; `C:/ares/tmp/coplan17` created for logs/manifests; no `java` running |
| Stage 1 train `v_c8_hall` | out dir absent pre-check; locked command (`--packed cycle8 --drop-hand-all --target margin --target-clip 3 --margin-scale 20 --hidden 512,256 --scale max99 --clip 40 --epochs 4 --batch 4096 --lr 1e-3 --weight-decay 1e-3 --val-fraction 0.1 --rows-per-game 0 --seed 1 --names ...`); exit 0; metrics data cycle8, games 36000, rows 2356780/262427, dropped_columns 556, masked_gain <=1e-6, drop_hand_identity true, drop_hand_all true, finite best_epoch/val_r2/auc; export 1282/[512,256]/791045; w1 zero on all 556, std1 mean0, per-column invariance; hash distinct; fail -> VOID, no overwrite |
| Stage 2 bundle `zero_world_handall` | fresh copy of zero_world; ONLY models/value_2 six files replaced; all four model-path flags point to new bundle; non-model flags JSON-equal; policy/value_1/value_3/phase/mulligan tree hashes equal; new value_2 hash distinct; built_from.value[1] new run, others preserved; lineage cycle 9; corpora cycle7/cycle8/world_c8 distinct; refuse existing output |
| Stage 2 gate | `brick_gate ... --common-pack C:/ares/pack/served_net1282 --lineage-cycle 9 --champion C:/ares/bundles/2026-12-12_ach1282/models --extra-mask`; exit 0; declared line; COMPARABLE; value[2] masked 556 accepted only with flag; shape rows/corpora/volume/phase/mulligan/policy 14/laps==9; own-rows R2>0 sanity all three; record diagnostics; never --gate-off; non-mask refusal stops/records |
| Stage 3 cell | `league_run.py --axis bundle --pairs zero_world_handall:zero_world --swap --games 2000 --concurrency 12 --seed 33101 --extra-mask --members ... --out C:/ares/tmp/coplan17/handall_cell`; fresh out; both gates comparable+declared line; net counts [3,3]; failedGames 0; swap guard forward/reverse/pooled gap<=5; sidecars; PASS >=52.0 & CI low>50.0; NULL <51.5; band 51.5-52.0 seed 33102 out handall_cell2 combined 8k >=52.0 & CI low>50.0; PASS -> confirm seed 33110 out handall_confirm + anchors |
| Stage 4 conditional | only if Stage 3 final NULL & elapsed<=2:00; pre snapshot inputs; `pack_merge.py --packs world_ps0,cycle8 --out C:/ares/pack/world_c8` (never --overwrite); manifest rows 4248413/14 types/obs1282/hash bb5a.../merged/source; labels kept 3942923 & PICK_PHASE 397042/54000 sanity; input bytes unchanged; manifest archived; train `v_world_hm` locked (dropped 536, data world_c8, games 54000, rows 3548053/394870, masked_gain<=1e-6, drop_hand_identity true, drop_hand_all false, export 1282/791045, w1 zero on 536, distinct hash); delete only exact world_c8 after checks; bundle `zero_world_worldmask` value_3 only, all hash/flag/lineage assertions; gate `--extra-mask`; cell seed 33103 out worldmask_cell; same bars, band seed 33104, confirm seed 33120 |
| anchors if PASS | confirm fresh seed first (must PASS); NETWORK 4k seed 18101 via `bundle_vs_network.py` (baseline 58.6); champion 4k/direction L765 separate fwd/rev cells (`--pairs <winner>:champion_nosell_l5` `--games 4000 --concurrency 12 --seed 0 --extra-mask` and reversed with declared `--gate-off`), baseline 43.24; 0 failed; logs saved; no main/served/deploy edit |
| owner/disk/record | self-play only (cycle8, world_ps0; L769 no champion/NETWORK teacher/corpus); no generation; no D: writes; no model/bundle deletion; temp mix archived/deleted; co-planner writes only this file; implementer appends ledger rows after verdict; hand-over ranked and concrete |

## The one number

**556** - hand columns masked in the primary `v_c8_hall` (`M_truehand`): 268 V2 `hand:*_hand` (421..688) + 268
appended `cards:in_my_hand_*` (729..996) + 20 `hand:` summary columns (1236..1255), making own and opponent public
hand views identical on all 288 hand fields; locked cell bar pooled **>= 52.0 %** with 95 % CI low **> 50.0 %**, NULL
**< 51.5 %** (band 51.5-52.0 fresh seed 33102, combined 8k >= 52.0 & CI low > 50.0). The two prior identity-only nulls
were **48.33 %** (value_2, 536) and **49.34 %** (phase, 536); both remain facts about those single-brick variants, not
about full hand parity or a coherent all-masked ensemble. After this plan's cheap tests, the next named attempt is the
policy listwise search-ranking distillation pilot (with the `distill.py`/RANKING/provenance prerequisites above), and
a clean all-member true-mask test only with a fresh signed corpus decision - never an endpoint.
