# COPLAN round 16 - the zero lineage: true-mask phase critic on reconstructed `world_c8`, one-brick cell (16/12)

Co-planner proposal for the adversarial critic. Read in full: `docs/LEDGER.md` rows L761-787 (L762/L765 rulers, L769
owner decision, L771/L776 NO-GOs, L777-785 prior rounds, L786-787 round 15), `docs/COPLAN_round15.md`,
`docs/reviews/critic_coplan_round15.md`, `docs/COPLAN_round14.md`, `docs/reviews/critic_coplan_round14.md`,
`docs/METHOD.md`, `docs/PLAN_ZERO.md`, `docs/NOW.md`; code/instruments `ml/train_value.py`, `ml/hand_mask_probe.py`,
`ml/brick_gate.py`, `ml/league_run.py`, `ml/comparable.py`, `ml/make_bundle.py`, `ml/pack_merge.py`, `ml/distill.py`,
`ml/treatment_cell.py`, `ml/type_probe.py`, `ml/set_probe.py`, `ml/action_token_probe.py`, `ml/sequential.py`,
`OnePlySearch.java` (`phaseModels`, `choose`, `roundScore`, `leafValue`, `symmetricScore`, `valueAt`, `buildPublic`).
Read-only verification done for this plan (no code/ledger/cell/generation/training was written or started by the
co-planner; this file is the only write): `D:/ares/tmp/names_2026-12a.json`; manifests/labels of
`C:/ares/pack/{world_ps0,cycle8,seed_zero}`; `C:/ares/bundles/zero_world/{RUN.json,models/*/train_metrics.json}`;
`C:/ares/tmp/coplan15/{hand_mask_probe.json,brick_gate_handmask.log,handmask_cell.log}`;
`C:/ares/tmp/league_champ_anchor4k_v2`; `C:` free **187.6 GiB** (201,468,985,344 bytes); 23 GiB RAM; RTX 3070 Ti 8 GiB.
No JVM/cell was started.

## 1. State read, what the round-15 null says, and what it does not say

1. **Real best and rulers.** `zero_world` (zero lineage, cycle 9): **58.6 % [57.1, 60.1]** vs NETWORK at 4 000
   (mean 100.8 vs 89.4, L762); **43.24 % [42.16, 44.33]** vs `champion_nosell_l5` at 4 000/direction (gap 6.76, L765);
   served champion 65.3-66.6. Search carries: as-is 58.6 %, search=off 15.8 %, sell=true 0.8 % (L762). Owner constraint
   (L769), unchanged: self-play only; develop as if no stronger teacher exists; champion/NETWORK fixed external
   rulers/diagnostic partners only; no champion games/models/data as teacher or corpus; no external-opponent corpora;
   no hand-written rules deployed (generator-only flags allowed); old-vs-new parked; no push to `main`; never delete
   models/bundles; keep a pack only while a brick of the current best trio/seed was trained on it; no D: writes.
2. **Verified defect and round-15 result.** The deployed `--drop-prefix cards:in_my_hand_` dropped only the appended
   268 `cards:in_my_hand_*` columns (729..996); the V2 `hand:<Card>_hand` identity bits (421..688) stayed active with
   **137 216/137 216** nonzero first-layer weights in `v_c7`, `v_c8`, `v_world`, phase and champion bricks (Review 46).
   Round 15 added `--drop-hand-identity` (536 cols = 268 V2 + 268 appended, suffix-mapped duplicate check before zeroing)
   and `--extra-mask` (declared gate flag accepting only `dropped > 268`, every other gate check still refuses). The
   offline probe on `cycle8` was GO (`M_trueid` fit essentially equal/slightly better than `M_visible`). `v_c8_hm` was
   trained with the deployed recipe on `cycle8` seed 1 (best_epoch 1, R2 0.6308/AUC 0.9218 vs `v_c8` 0.6341/0.9225,
   dropped 536, masked_gain 0.0), and `zero_world_handmask` replaced **only `value_2`**. Its one-brick 4k pooled swap
   cell (seed 31101) reads **48.33 %** (47.78 % forward [0.4559, 0.4997], 48.88 % reverse [0.4893, 0.5331], gap 1.1,
   0 failed, net counts [3,3]) - below the 51.5 NULL line, about 2.1 SE below parity (L787).
3. **What this NULL closes and what it does not (do not overclaim).**
   - It closes **one variant**: replacing the single member `value_2` with a cycle8-trained true-identity-mask member
     inside the `zero_world` ensemble. It is a slight negative, not a positive signal.
   - It does **not** show "true masking is dead", "hand identity is useful", or "all bricks masked is neutral": the
     ensemble averages three value nets, and **`value_1` (`v_c7`), `value_3` (`v_world`) and the phase critic still
     see the V2 identity block at play** (137 216 nonzero w1 entries each). One masked member may simply be a slightly
     weaker third vote next to two hand-visible members, or the symmetric-score calibration may require consistency
     across all members. Equally, the null does **not** license expecting all-masked to win: offline `M_trueid` fit
     was unchanged, so there is no offline positive signal either.
   - It does **not** test the phase critic (the single net that scores the phase-playout leaf), full hand parity
     (identity+summary, `--drop-hand-all` 556), or the remaining value members.
   - **Phase critic mechanics (read-only code check):** `OnePlySearch.choose` loads the phase critic into
     `currentNets` for `PICK_PHASE`; with `phasePlayout=true` each phase candidate is scored by `roundScore` ->
     `leafValue` -> `symmetricScore(my full obs, buildPublic(opponent))`, using `nets()` = the phase critic. So the
     phase critic has the same own-hand-visible/opponent-public-zeroed asymmetry; round-15 diagnostic measured
     identity-zeroing shift 0.384 logit and R2 0.6549 -> 0.5923 on deployed phase. It is a distinct, single-net brick
     (not diluted 1-in-3) and directly decides the plan.

## 2. Recommendation after the one-member null

**Primary spend (first 2-4 h): the true-mask phase critic as ONE brick on the deployed phase critic's exact corpus and
recipe, then ONE 4 000-game pooled (2 000/direction) one-brick swap cell against `zero_world`.**

The deployed phase critic was trained on `C:/ares/pack/world_c8` (54 000 games, PICK_PHASE kept 397 042 rows:
train 357 280 / val 39 762, 5 401 val games; 6 epochs, batch 4096, lr 1e-3, wd 1e-3, seed 1, margin target,
hidden [512,256], max99, clip 40). `world_c8` is deleted from disk, but it is **exactly reconstructible** from the two
live packs: `world_ps0` (18 000 games, 144 000 PICK_PHASE raw / 132 861 kept) + `cycle8` (36 000 games, 288 000 raw /
264 181 kept) = **4 248 413 rows total, 432 000 PICK_PHASE raw, 397 042 kept, 54 000 games, zero game-id overlap**,
matching `v_world`/phase `train_metrics` row counts. Reconstruct the temporary mix with `ml/pack_merge.py`, train
`phase_w8_hm` with `train_value.py --types PICK_PHASE --drop-hand-identity` (same 6-epoch/seed-1 recipe; only the 536
identity columns masked), archive its manifest and delete the reconstructed mix, build `zero_world_phasemask` as a copy
of `zero_world` with **only `models/phase`** replaced, gate with the declared `--extra-mask` (never `--gate-off`), run
the one-brick 4k swap cell at a fresh seed 32101. Zero generation, zero Java/layout/format change, no new instrument
code required; temp disk peak ~+21.9 GiB (187.6 -> ~165.7 GiB) restored after training; total first go/no-go ~0:45-1:30.
The cell is the verdict; offline fit/gate diagnostics are not play ordering (L524/L668).

Why this exact-corpus design rather than training phase on `cycle8` alone (the hand-over's shorthand): training phase
on `cycle8` (36k) would confound the mask with a smaller corpus missing the PS-0 world rows; the 54k `world_c8`
reconstruction isolates the mask as the only intended change against the deployed 54k phase brick. One unavoidable
minor caveat is declared: original `world_c8` merge order is not recorded, so reconstructed order is `world_ps0` then
`cycle8`; seed-1 shuffling can produce a slightly different fit than the original merge order would, but corpus,
volume, rows, labels and recipe are identical.

Why not all-three value members as the primary, and what happens next, are in §3.

## 3. Ranked alternatives, all-three-mask evaluation, and RULE ZERO hand-over

| # | spend | mechanism / evidence | cost | verdict / rule |
|---|---|---|---|---|
| **1** | **True-mask phase critic (`phase_w8_hm`) on reconstructed `world_c8` 54k, 536 identity cols masked + one-brick phase swap cell vs `zero_world` (this plan)** | Same verified defect in a distinct, undiluted, single-net brick; phase critic directly scores PICK_PHASE round playouts via symmetric own-vs-opponent views; exact corpus/recipe recovery from live packs; no generation/Java. Prior genuinely open/small: offline value `M_trueid` fit was unchanged, and the one-member value null is slightly negative; phase could help (consistent public-view correction, fewer hand cards as phase cue) or slightly hurt (loses useful own-hand info). Cheap clean test closes phase variant. | Temp pack merge ~21.9 GiB (2-5 min, deleted after training), train ~20-40 s, bundle ~40 MB, gate ~5 min, cell ~26-45 min; C: peak ~165.7 GiB then back ~187.6; logs <10 MB under `C:/ares/tmp/coplan16/`. | **PRIMARY.** Train locked recipe; gate with `--extra-mask` (536 accepted, declared line, other failures refuse; require phase(rows) diagnostic >= 0.8818 and own AUC >= 0.8630 or record quality STOP without cell). Cell PASS pooled >= 52.0 % & 95 % CI low > 50.0; NULL < 51.5 closes one-brick true-identity-mask phase (`world_c8`, seed1) variant on `zero_world`; band 51.5-52.0 repeat fresh seed 32102, combined 8k >= 52.0 & CI low > 50.0. |
| **2** | **`M_truehand` value member (556 = +20 hand summary cols) on `cycle8`, one-brick `value_2` swap** | Named hand-over #3; probe already measured `M_truehand` R2 0.64681/0.66636, AUC 0.90532/0.90781 vs visible 0.67355/0.67243, 0.91009/0.90789 (lower fit, not collapsed). It is the nearest cheap test of **full** hand/public parity (identity+summary), because identity-only masking leaves the 20 summary cols mismatched. | No merge; train ~1.5 min + gate + one 4k cell ~30-45 min; no new pack. | **Named next after phase NULL** (or after phase PASS and confirmation follow-up). Train `--drop-hand-all` seed1 recipe on cycle8, replace `value_2` in `zero_world_handall`, gate `--extra-mask`, cell vs `zero_world` with same PASS/NULL/band bars; fresh seed. |
| **3** | **True-mask remaining value member `v_world_hm` (value_3 on reconstructed `world_c8`, 54k, 536 mask, same v_world recipe seed1) one-brick swap** | Exact-corpus clean true-mask on the 54k world member; same reconstruction as primary (mix can be recreated or trained in the same sitting if a fresh signed plan permits). It tests the same identity-only treatment on `value_3` (value_2 variant already null); expected small/unknown, likely near-null. | Merge if not present ~2-5 min + train ~2-3 min + gate + cell ~30-45 min; temp mix deleted after training. | **Named after #1/#2 close**; one-brick `zero_world_worldmask` replacing only `value_3`; gate `--extra-mask`; same cell bars. Do not bundle silently with phase in the primary. |
| **4** | **All-three value-members true mask (evaluated here, not primary; clean exact isolation infeasible cheaply)** | Stronger conceptual test of ensemble consistency, but: (a) `value_1` is `v_c7` trained on deleted `C:/ares/pack/cycle7` (36 000 games, seed 7201, R2 0.639/AUC 0.9123); exact true-mask `v_c7` requires regenerating ~36 000 games (~3-4 h at 2-3 games/s, ~50 GB raw + pack) - outside 2-4 h and needs its own signed corpus decision; (b) `value_3` exact `world_c8` is reconstructible (`world_ps0`+`cycle8`, above); `value_2` exact `cycle8` exists (`v_c8_hm`); (c) **inference-only zeroing of V2 weights on existing `value_1..3` is rejected as a true-mask test**: it does not retrain the other weights, `train_metrics` would still say 268 dropped (forging 536 would falsify provenance; a new gate bypass would be required), and the round-15 deployed-brick diagnostic shows zeroing identity drops R2 0.6985->0.6503 / 0.7010->0.6148 / 0.6988->0.6695 (far beyond the gate's -0.01 slot tolerance), so it is a known-damaging ablation, not a clean mask treatment; (d) a "full masked trio" on available packs would have to use nested `world_ps0` (18k), `cycle8` (36k), `world_c8` (54k) and drop `v_c7`, changing ensemble/corpora/role as well as the mask; not one-variable. | Exact re-train of all three needs a new cycle7 regeneration + corpus sign (~4-5 h+), or a generated fresh world; not this 2-4 h. | **Not primary; defer to a fresh signed design only after #1-#3 close and only with explicit corpus/disk plan.** If reopened without new generation, the only clean available step is two-of-three exact replacements (`value_2`=v_c8_hm + `value_3`=v_world_hm, plus optionally phase) with `value_1` still hand-visible - declared as partial parity, not "all-three". |
| **5** | **Policy listwise search-ranking distillation via existing `ml/distill.py`** | Distinct dense-ranking objective (soft target over full search score vector per menu, warm-start parent policy); existing `distill.py` reads `RANKING.*.jsonl`. Prior low-moderate: policy lap swap null (L763), policy donor null (L767), old-line policy CE saturating; but dense listwise objective on zero lineage is untested. Needs a fresh search-on self-play raw corpus with RANKING sidecars (~4 000 games, seed 27001, ~30-40 min, raw ~5-10 GiB deleted after; no pack until GO), plus offline held-out game-disjoint screen (teacher-score regret/top-1/STOP calibration vs parent and CE control). | ~2-3 h pilot + separate signed one-brick policy swap bundle/gate/cell if GO; zero Java change. | **Named next architecture/learning-signal attempt after the cheap true-mask bricks close.** No corpus without a fresh signed pilot; no strength claim without separate signed cell. |
| **6** | **Stage 4b stateful online recurrence with new uncapped self-play corpus** | Named hand-over; direct negatives L771 (40-col delta null), L776 (K=16 snapshot GRU null on `seq4k`: R2 -0.00125, AUC +0.00145), snapshot already visible-state; needs ~4 000 uncapped games ~50 GB raw deleted at pack (`--max-rows-per-game-type 0`, seed 26001) and multi-day Java for forked hidden state if GO. | ~40 min gen + pack + 3-6 h offline pilot + multi-day Java only if GO; large disk spend. | **Deferred; not next 2-4 h.** Only with fresh signed corpus/pilot after cheaper lines close; pre-registered bars from COPLAN14 §8 restated there. |
| **7** | **Owner constraint change / new corpus kind / new label** | Only if all cheaper levers close; L769 forbids teacher/champion data; ruler already built (`sequential.py`, L779) and not a strength lever; old-vs-new champion parked. | Proposal with explicit owner sign/cost. | **Never "closed, therefore done":** name next lever with cost; do not proceed without owner sign. |

Other quick checks: no new cheap self-play-only mechanism with a measured deficit is currently named beyond the phase/
hand parity line; search flags (`determinizeSamples=4`, `playoutExtra`), `junkMargin`, mulligan, policy lap, policy donor,
bluePairs/pairsTop, corpPlayout, donor bricks, contested economy, policy-only corpus, history/sequence/action-token/
set-encoder/per-type/weighting/target/clip/row-distribution are measured closed/null (L761-787 and COPLAN 8-15).
Search-parity code asymmetries (`choosePayment/rankBuildSlot/rankBlueSlot/chooseCorporation` use plain logit vs
symmetric score) remain speculative, need Java+preflight+cell, no measured deficit yet; not chosen over a cheap
pre-registered one-brick test.

## 4. Stage 0 - read-only preflight (0:00-0:15)

- `py -3 ml/disk_audit.py`: record free GiB (expected **187.6 GiB**; live packs cycle8 14.46, seed_zero 9.27,
  world_ps0 7.39 + small rulers). No deletion planned at start; no D: writes.
- Run existing tests: `py -3 ml/tests/test_hand_mask.py`, `py -3 ml/tests/test_pack_merge.py` (must pass; they cover
  536 mask selection/mask_features/extra-mask and pack merge row equality).
- Confirm names `D:/ares/tmp/names_2026-12a.json` is 1282; V2 identity 268 contiguous at 421..688 (`hand:*_hand`);
  appended identity 268 at 729..996 (`cards:in_my_hand_*`); summary 20 at 1236..1255; suffix sets equal.
- Confirm live packs: `world_ps0` manifest obsSize 1282, observationHash `bb5a02d3f816b7bb`, rows 1 422 675, games
  18 000, PICK_PHASE raw 144 000 / kept 132 861; `cycle8` obsSize 1282, rows 2 825 738, games 36 000, PICK_PHASE raw
  288 000 / kept 264 181; game-id sets disjoint (overlap 0); combined kept 397 042 / games 54 000; val split
  `is_validation_game(game, 0.1)` = 357 280 train / 39 762 val rows, 5 401 val games (matches deployed `phase`
  train_metrics `rows_train` 357 280 / `rows_val` 39 762).
- Confirm `C:/ares/bundles/zero_world/RUN.json`: lineage cycle 9, flags (search oneply, symmetric true, pairs true,
  phasePlayout true, playout MULLIGAN, junkGate MULLIGAN, junkMargin 117, determinize true, determinizeSamples 1,
  13 types, sell false, layout 2026-12a), value trio `zero_cycle7/v_c7`, `zero_cycle8/v_c8`, `zero_world/v_world`,
  phase `zero_world/phase`, mulligan `zero_cycle1/mulligan_nomask`, policy `zero_world/policy`. Confirm deployed
  phase `train_metrics`: data `C:/ares/pack/world_c8`, games 54 000, epochs 6, batch 4096, lr 1e-3, wd 1e-3, seed 1,
  best_epoch 6, val R2 0.5309/AUC 0.9105, dropped 268; read-only weight audit: V2 identity block w1 nonzero
  137 216/137 216 (max ~0.1713, mean abs ~0.00868 on phase), appended block w1 zero/std 1 (expected; define exact from
  review 46).
- Confirm baselines: `zero_world` 58.6 % [57.1, 60.1] vs NETWORK 4 000 (seed 18101, L762); 43.24 % [42.16, 44.33]
  vs `champion_nosell_l5` 4 000/direction (L765); cell SE ~0.79 at 4 000 pooled; gate phase(rows) baseline deployed
  phase AUC 0.8984 vs champion 0.8918 on 8 000 rows of `served_net1282` (round 15 gate log). Confirm no JVM/cell/
  generation running; output dirs `C:/ares/tmp/coplan16`, `C:/ares/runs/zero_world_phasemask`,
  `C:/ares/bundles/zero_world_phasemask`, `C:/ares/pack/world_c8` do not exist.

## 5. Stage 1-2 - temporary pack merge, locked phase training, bundle, gate (0:15-0:55)

### 5.1 Reconstruct exact `world_c8` (Stage 1, ~2-5 min)

Refuse if `C:/ares/pack/world_c8` already exists; do not touch input packs `world_ps0`/`cycle8` (read-only):
```
py -3 ml/pack_merge.py --packs C:/ares/pack/world_ps0,C:/ares/pack/cycle8 --out C:/ares/pack/world_c8
```
Require in `C:/ares/pack/world_c8/manifest.json`: `merged=true`, `source` lists both input packs, obsSize 1282,
observationHash `bb5a02d3f816b7bb`, rows **4 248 413**, types all 14 union with `PICK_PHASE.rows=432000`; kept
PICK_PHASE 397 042 / 54 000 games; no NaNs. Record manifest copy to `C:/ares/tmp/coplan16/world_c8.manifest.json`.
Peak C: ~165.7 GiB (pack_merge refuses if input*1.1 > free; 24 GiB needed, ample). If space refused, run
`ml/disk_audit.py` first and delete only per classes; never delete input packs/models/bundles; no D: writes.

### 5.2 Train the one true-mask phase critic (Stage 2a, ~20-60 s)

```
py -3 ml/train_value.py --packed C:/ares/pack/world_c8 --out C:/ares/runs/zero_world_phasemask/phase_w8_hm `
  --names D:/ares/tmp/names_2026-12a.json --types PICK_PHASE --drop-hand-identity `
  --target margin --target-clip 3 --margin-scale 20 --hidden 512,256 --scale max99 --clip 40 `
  --epochs 6 --batch 4096 --lr 1e-3 --weight-decay 1e-3 --val-fraction 0.1 --rows-per-game 0 --seed 1
```
(Redirect stdout/stderr to `C:/ares/tmp/coplan16/train_phase_w8_hm.log`.) Locked recipe matches deployed phase
except the 536-column true identity mask. Require exit 0 and in `train_metrics.json`: `data="C:/ares/pack/world_c8"`,
`games=54000`, `rows_train=357280`, `rows_val=39762`, `dropped_columns=536`, `masked_gain=0.0`,
`drop_hand_identity=true`, `drop_hand_all=false`, target margin, epochs 6, seed 1, best_epoch/val_r2/auc finite;
export `model.json` kind `value_mlp`, obsSize 1282, hidden [512,256], weightsCount **791045**; `weights.bin` hash
distinct from deployed phase `06e9bd82addba7af...`; first-layer `w1` exactly zero on all 536 dropped cols
(421..688 and 729..996), `mean=0`, `std=1.0`, invariance check (`masked_gain` 0 / exported forward invariance).
Record val R2/AUC; if non-finite/crash/wrong mask -> VOID (fix and rerun identical config), not a scientific NO-GO.

If training/export succeeds: copy `world_c8/manifest.json` to `C:/ares/tmp/coplan16/world_c8.manifest.json` if not
already; archive `train_metrics`/model hashes; then archive the mix manifest and delete **only** the reconstructed
`C:/ares/pack/world_c8` directory (verified exact path; it is a mix whose member exists per L521; inputs remain);
record C: free (~187.6 GiB). Keep input packs untouched; no models/bundles deleted.

### 5.3 Build `zero_world_phasemask` (Stage 2b, ~1 min)

Make a fresh copy of `C:/ares/bundles/zero_world` to `C:/ares/bundles/zero_world_phasemask`; replace ONLY
`models/phase` with the six files (`model.json`, `weights.bin`, `model.pt`, `train_metrics.json`, `history.json`,
`reference.json`) from `C:/ares/runs/zero_world_phasemask/phase_w8_hm`. Update `RUN.json`:
`flags` model paths (`ares.agent.models`, `ares.agent.valueModel`, `ares.agent.valueModel.phase`,
`ares.agent.valueModel.mulligan`) point to the new bundle's own `models/...`; `built_from.phase` =
`C:/ares/runs/zero_world_phasemask/phase_w8_hm`; preserve `built_from.policy`, `built_from.value[1..3]`,
`built_from.mulligan`, `flags_from`, and set `lineage` `{name:"zero", cycle:9, note:"COPLAN round 16: one-brick
true-identity-mask phase critic phase_w8_hm trained on reconstructed world_c8 (54k, 6 epochs, seed1, dropped 536);
value trio/policy/mulligan unchanged"}`. Loud assertions: every non-model flag JSON-equal to `zero_world`; byte hashes
of `policy/*`, `value_1/*`, `value_2/*`, `value_3/*`, `mulligan/*` equal to `zero_world`; new phase hash distinct;
old phase hash `06e9bd82addba7af...` changed; `value` corpora still cycle7/cycle8/world_c8 distinct, games
36000/36000/54000; policy chain 9; no model or other file changed; log `built_from` paths consistent with
`brick_gate.parts`. (Refuse if output bundle exists; no `--force` over another bundle.)

### 5.4 Gate (Stage 2c, ~5 min; no `--gate-off`)

```
py -3 ml/brick_gate.py C:/ares/bundles/zero_world_phasemask --common-pack C:/ares/pack/served_net1282 `
  --lineage-cycle 9 --champion C:/ares/bundles/2026-12-12_ach1282/models --extra-mask
```
Save log `C:/ares/tmp/coplan16/brick_gate_phase_mask.log`. Require exit 0 and all of: printed
`[GATE] DECLARED extra mask ablation: dropped > 268 accepted for this candidate`; `COMPARABLE`; phase `masked 536`
accepted only by `--extra-mask`; phase absolute AUC >= 0.8630 (own-rows `phase_w8_hm` AUC from train_metrics, must
be >0/finite); value trio/policy/mulligan/lineage cycle 9 shape rows pass; value sanity R2>0; record phase(rows)
AUC on 8 000 `served_net1282` PICK_PHASE rows against its bar champion 0.8918 - 0.01 = 0.8818. **Pre-registered
quality STOP (stricter than lineage mode's diagnostic demotion of the phase(rows) row):** if the gate reports
phase(rows) AUC < 0.8818, or the gate's own phase absolute AUC check fails (<0.8630) / any non-diagnostic gate check
refuses, do NOT run the cell; record the candidate/gate finding (not a strength NO-GO; hand over per §6.4). Never
bypass with `--gate-off`; never alter train_metrics/weights to pass.

## 6. Stage 3-4 - locked 4k pooled one-brick cell, verdict, anchors, hand-over (0:55-1:50; PASS adds confirm/anchors)

### 6.1 Locked cell (one cell at a time; no generation during cell; background/adequate timeout)

```
py -3 ml/league_run.py --axis bundle --pairs zero_world_phasemask:zero_world --swap `
  --games 2000 --concurrency 12 --seed 32101 --extra-mask `
  --members zero_world_phasemask=C:/ares/bundles/zero_world_phasemask/models,zero_world=C:/ares/bundles/zero_world/models `
  --out C:/ares/tmp/coplan16/phase_mask_cell
```
Save log `C:/ares/tmp/coplan16/phase_mask_cell.log`; fresh out dir; expected ~26-45 min (2 000/direction = 4 000
pooled, SE ~0.79). Required log/JSON checks: both owner gates print comparable on `served_net1282` and the declared
extra-mask line; `[LEAGUE] net counts [3, 3] as expected`; `failedGames=0` in both direction JSONs; swap guard prints
forward/reverse and pooled with direction gap <=5 pts; JSON/command/members sidecars written; both non-model flags equal
(phase mask only in candidate). Missing/failed/crashed/log error = **VOID (implementation)**, fix and rerun identical
config; never record as NULL.

**Pre-registered verdict rule (same standard as rounds 9-16):**
- **PASS:** pooled >= **52.0 %** and 95 % CI low **> 50.0 %**.
- **NULL:** pooled < **51.5 %** closes **this one-brick true-identity-mask phase critic (`phase_w8_hm`, world_c8 54k,
  seed1, 536 dropped) in `zero_world_phasemask` on `zero_world`** (METHOD 12: not identity+summary, not all-brick mask,
  not all-masked value ensemble, not other corpora).
- **Band 51.5-52.0 %:** repeat fresh seed **32102** with identical command/out `C:/ares/tmp/coplan16/phase_mask_cell2`
  (4 000 pooled); adopt only if combined 8 000-game pooled >= 52.0 % with CI low > 50.0 %; otherwise NULL. No lucky
  seed rerun, no single-seed accept, no post-hoc bar change.

### 6.2 Only if PASS: confirm + fixed-ruler anchors (no deploy/main/served edit)

1. Fresh-seed confirm **32110**, 2 000/direction, same command/out `C:/ares/tmp/coplan16/phase_mask_confirm`; must
   also reach pooled >= 52.0 % and CI low > 50.0 %.
2. NETWORK 4k anchor seed **18101** (baseline 58.6 %, L762, mean 100.8/89.4):
   ```
   py -3 ml/bundle_vs_network.py --bundle C:/ares/bundles/zero_world_phasemask --games 4000 --seed 18101 `
     --out C:/ares/tmp/coplan16/net_phase_mask.json
   ```
   Save log; fixed ruler only, never training data.
3. Champion-brick anchor 4 000 games/direction vs `champion_nosell_l5` using L765 design (baseline pooled 43.24 %,
   [42.16, 44.33], seed 0/unseeded as L765, declaration of ruler-side gate convention):
   forward `--pairs zero_world_phasemask:champion_nosell_l5 --games 4000 --concurrency 12 --seed 0 --extra-mask --members ... --out C:/ares/tmp/coplan16/champ_anchor_phase_fwd`
   and reverse `--pairs champion_nosell_l5:zero_world_phasemask --games 4000 --concurrency 12 --seed 0 --gate-off --members ... --out C:/ares/tmp/coplan16/champ_anchor_phase_rev`
   (the reverse `--gate-off` is the declared ruler-side L765 convention only because the champion control bundle
   cannot pass strict distinct-corpora provenance; never on Stage 4/confirm). Pool forward/reverse per L765; record
   0 failed and direction gap. Candidate remains a one-member finding; follow-up fresh plan handles multi-brick,
   freeze/ship gate; no deploy/push to `main`.

### 6.3 The one number

**536** - number of hand-identity columns (`268 V2 hand:*_hand` at 421..688 + `268 cards:in_my_hand_*` at 729..996)
provably masked in the primary phase member `phase_w8_hm` (deployed phase and `value_1`/`value_3` still have
137 216/137 216 nonzero w1 entries on the V2 block); the locked cell bar is pooled **>= 52.0 %** with 95 % CI low
**> 50.0 %**, NULL **< 51.5 %**.

### 6.4 RULE ZERO hand-over if NULL / band fail / quality STOP (never "closed, therefore done")

1. **First:** `M_truehand` value member on `cycle8` (`train_value.py --packed C:/ares/pack/cycle8 --drop-hand-all`, 556 dropped,
   all decision types, 4-epoch value recipe seed 1; `value_2` swap, gate `--extra-mask`, 4k cell; §3 #2) - tests full
   identity+summary hand parity; cheap.
2. **Second:** `v_world_hm` true-mask `value_3` on reconstructed `world_c8` (54k, 4 epochs seed1, 536 dropped;
   `value_3` swap, gate `--extra-mask`, 4k cell; §3 #3).
3. **Third (fresh signed design only):** partial/full all-member true-mask if #1/#2 signal; clean exact all-three
   needs a new/regenerated `cycle7`-like corpus (36k games seed 7201 ~3-4 h/50 GB) or declared fresh masked trio on
   available packs with composition caveat; inference weight-zeroing is not accepted as true-mask.
4. **Fourth:** policy listwise search-ranking distillation (`ml/distill.py`, fresh search-on self-play raw corpus with
   RANKING sidecars ~4k games, game-disjoint offline pilot, then separately signed one-brick policy swap/cell).
5. **Fifth:** Stage 4b stateful online recurrence only with fresh signed uncapped self-play corpus (~4k games,
   ~50 GB raw deleted at pack, seed 26001) and multi-day Java if GO; prior low (L771/L776).
6. **Sixth:** explicit owner-constraint proposal (new data source/teacher/label) with cost; only with owner sign.
Never present closure as endpoint; every close names the next attempt.

## 7. Stop rules, disk/retention, no-silent-no-op checks, what NOT to do

- **Stop rules:** one cell at a time; no generation during a cell; no new generation in this plan; locked Stage 1-4
  merge/training/bundle/gate/cell config, seeds and bars; no post-hoc tuning, no seed shopping, no early stop change;
  VOID != NO-GO; `--extra-mask` only for declared 536/556 input ablation on candidate, never `--gate-off` on candidate
  cell/confirm; `--gate-off` only declared ruler-side champion anchor if PASS; band repeat only fresh seed 32102,
  combined 8k required; no ledger edits by co-planner (implementer appends rows after verdict); no sequential-ruler
  post-hoc analysis.
- **Disk/retention:** no corpus generation; temporary reconstructed mix `C:/ares/pack/world_c8` ~21.9 GiB on C: only,
  input packs read-only, deleted after phase member training/export with manifest archived to
  `C:/ares/tmp/coplan16/`; C: peak ~165.7 GiB, returns ~187.6 GiB; train output ~3 MB, bundle copy ~40-60 MB, logs/
  JSONs <10 MB under `C:/ares/tmp/coplan16/`; no D: writes; never delete models/bundles/input packs; if any run
  refuses space run `ml/disk_audit.py` first and delete only per classes; existing live packs untouched.
- **What is NOT done:** no Java/engine/layout/model-format/flag change; no new instrument script required (existing
  `train_value --drop-hand-identity/--types PICK_PHASE`, `--extra-mask`, `pack_merge`, `brick_gate`, `league_run`,
  tests cover); no cycle7 regeneration; no inference weight-zeroing bundle/gate bypass; no all-member/multi-brick
  change in primary; no `M_truehand` in primary; no policy training/corpus; no Stage 4b corpus; no champion/NETWORK
  data/teacher/opponent corpus (L769); no external-opponent corpus; no hand-written card properties/mechanics/tags/
  prices/decision rules; no recycling of closed levers; no edits to `zero_world`/served player/`main`; no old-vs-new
  champion comparison; no model/bundle deletion; no deploy/push; no post-hoc sequential analysis.

| path / check | loud check / test |
|---|---|
| Stage 0 preflight | `ml/disk_audit.py`; `ml/tests/test_hand_mask.py`; `ml/tests/test_pack_merge.py`; names 1282 & 268+268+20 columns; manifests/obsHash/counts/game disjoint; RUN flags/phase metrics/hash/weight leak; no JVM/cell; output dirs absent |
| pack merge | `ml/pack_merge.py --packs C:/ares/pack/world_ps0,C:/ares/pack/cycle8 --out C:/ares/pack/world_c8`; refuse existing; manifest rows 4 248 413, PICK_PHASE 432 000 raw / 397 042 kept / 54 000 games, obsSize 1282, hash bb5a02d3f816b7bb, source both, merged true; manifest archived; input packs byte-untouched; mix deleted only after export checks |
| train `phase_w8_hm` | locked command above; exit 0; metrics data `C:/ares/pack/world_c8`, games 54 000, rows 357 280/39 762, dropped_columns 536, masked_gain 0.0, drop_hand_identity true, seed1/epochs6/batch4096/lr1e-3/wd1e-3; export 1282/[512,256]/791045; w1 zero on all 536, mean0/std1, invariance; new weights hash != deployed phase; fail non-finite/overwrite -> VOID |
| bundle `zero_world_phasemask` | copy zero_world; ONLY models/phase files replaced; flags self-contained for new bundle and all non-model flags equal; built_from.phase new run; lineage cycle 9; policy/value_1..3/mulligan hashes byte-equal; phase hash distinct/old changed; refuse existing output |
| gate | `brick_gate.py ... --common-pack C:/ares/pack/served_net1282 --lineage-cycle 9 --champion C:/ares/bundles/2026-12-12_ach1282/models --extra-mask`; exit 0, declared line, phase masked 536 accepted only via flag, phase own AUC >= 0.8630, shape rows/policy 9 laps/value sanity >0; record phase(rows) AUC and apply pre-registered 0.8818 quality STOP if lower; never `--gate-off` |
| 4k cell | `league_run.py --axis bundle --pairs zero_world_phasemask:zero_world --swap --games 2000 --concurrency 12 --seed 32101 --extra-mask --members ... --out C:/ares/tmp/coplan16/phase_mask_cell`; fresh out; both gates comparable + declared line; net counts [3,3]; failedGames 0; swap guard both directions/pooled gap<=5; JSON/sidecars; PASS >=52.0 & CI low>50.0; NULL <51.5; band 51.5-52.0 seed 32102 combined 8k >=52.0 & CI low>50.0 |
| anchors if PASS | confirm seed 32110 2k/direction PASS first; NETWORK 4k seed 18101 via `bundle_vs_network.py` (baseline 58.6); champion 4k/direction L765 design baseline 43.24, declared ruler-side gate-off only reverse; 0 failed; logs saved; no main/served edit |
| owner/disk/record | self-play zero lineage packs/bricks only; no generation; no D: writes; no model/bundle deletion; temp mix archived/deleted; co-planner writes only this file; implementer records ledger row after verdict; hand-over alternatives named |
