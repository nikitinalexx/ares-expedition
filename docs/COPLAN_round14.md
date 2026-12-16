# COPLAN round 14 - the zero lineage: the per-type dedicated value critic pre-screen on `cycle8` (16/12)

Co-planner proposal for the adversarial critic. Read: `docs/LEDGER.md` L761-784 (especially L769 owner decision, L771/L776
NO-GOs, L777-779 round 10, L780-781 round 11, L782 round 12, L783-784 round 13), `docs/COPLAN_round13.md`,
`docs/reviews/critic_coplan_round13.md`, `docs/COPLAN_round12.md`, `docs/reviews/critic_coplan_round12.md`, `docs/METHOD.md`,
`docs/PLAN_ZERO.md`, `docs/NOW.md`, and the instruments `ml/train_value.py`, `ml/set_probe.py`, `ml/weight_probe.py`,
`ml/history_probe.py`, `ml/sequence_probe.py`, `ml/action_token_probe.py`, `ml/ares_data.py`, `ml/treatment_cell.py`,
`ml/sequential.py`, `OnePlySearch.java` (`valueModel.types`, `parseTypeNets`, `rankThis`, `bluePairs`, `pairs`),
`BlueActionDecisions.java`. Read-only checks: `C:/ares/pack/cycle8` manifest/labels/row counts, `D:/ares/tmp/names_2026-12a.json`,
`C:/ares/bundles/zero_world/{RUN.json,models/value_1/model.json}`, `C:/ares/tmp/coplan12/set_probe.{json,log}`,
`C:/ares/tmp/coplan13/bluepairs_cell.log`. Verified read-only: C: has **187.7 GiB free**, no JVM running, `ml/type_probe.py`
does not exist yet, `D:/ares/tmp/names_2026-12a.json` exists (1282 names, 268 `cards:in_my_hand_`). No code, ledger, cell,
generation or training was written or started by the co-planner; this file is the only write.

## 1. State read and the data verification that decides the plan

1. **Real best and rulers.** `zero_world` (zero lineage, cycle 9): **58.6 % [57.1, 60.1]** vs NETWORK at 4 000 (L762);
   **43.24 % [42.16, 44.33]** vs `champion_nosell_l5` at 4 000/direction (L765); served champion 65.3-66.6. Search carries:
   as-is 58.6 %, search=off 15.8 %, sell=true 0.8 % (L762). Every non-search lever measured is closed/null (L761-784):
   own-play ladder, PS-0/worlds/profiles, contested economy, policy lap, target clip, junkMargin, mulligan, card rotation,
   determinize/playout flags, corpPlayout, donor bricks, row weighting, candidate token, hand set encoder, history delta,
   sequence K=16, blue tree (cost), pairsTop=3, bluePairs K=2; search-off policy-only corpus null at 18k/36k. The sequential
   ruler is built and calibrated (L779) and is **not** a strength lever; it is not used here.
2. **Owner constraint (L769), unchanged.** Self-play only; develop as if no stronger teacher exists; champion/NETWORK only
   fixed external rulers/diagnostic partners; no champion games/models/data as teacher or corpus; no external-opponent
   corpora; no hand-written rules in the deployed player; old-vs-new parked; no push to `main`; no served-player edit; never
   delete models/bundles; keep a pack only while a brick of the current best trio/seed was trained on it (live packs
   `cycle8` 13.5, `world_ps0` 6.9, `seed_zero` 8.6 GiB + small rulers).
3. **The data, verified read-only from `C:/ares/pack/cycle8`** (names file `D:/ares/tmp/names_2026-12a.json`, `obsSize` 1282,
   layout 2026-12a, 14 types, 36 000 games, 2 619 207 kept rows after the `keep` mask; identical to `set_probe`/`weight_probe`):
   - Game-disjoint split: `train_phase.is_validation_game(game, 0.1)` (deterministic game hash, 10 % of games; same as
     `v_c8`/`weight_probe`/`set_probe`) -> **train 2 356 780 / val 262 427 rows, 3 600 val games**, zero game overlap.
   - `PERFORM_BLUE_ACTION`: **271 793 kept rows / 36 000 games** (train **244 632** / val **27 161**; val 3 600 games).
   - `BUILD_CARD`: **283 311 kept rows / 36 000 games** (train **255 006** / val **28 305**; val 3 600 games).
   - Masked snapshot = **sliced 1 014 columns** (all columns not starting `cards:in_my_hand_`, 268 hand identity columns at
     729..996 dropped). It is a slice, not `load_packed(drop_columns=...)`-zeroed width-1282 data (Review 43).
   - Both seats (0 and 3) are in the pack; rows are perspective-oriented to the acting seat; the deployed value recipe trains
     on all kept rows, both seats, with the hand block masked. `zero_world` has no `ares.agent.valueModel.types` override:
     a dedicated per-type critic is supported by the engine (`parseTypeNets`, `typeModels.get(decision.type())` lines
     1070-1079 / 1993-1996) but is currently off.
   - Exact 1014-column MLP learned params: `1014*h1+h1 + h1*256+256 + 256+1`; hidden `[512,256]` = **651 265**; wider
     control `[1024,256]` = **1 302 017** (~2.0x, gap 513 = 0.04 %, matched to 2 x 651 265).
4. **Why this is the right next spend and the confound the design must cancel.** RULE ZERO hand-over from COPLAN round 13 /
   Review 44 change 9: Stage 4a is a cheap offline pre-screen (1-2 h, zero generation, zero Java, existing self-play
   `cycle8`) of whether a per-type dedicated value critic beats the generalist on its own menu's held-out rows. Honest
   prior is **low**: old-line per-type `BLUE_INPUT` critic was neutral (L182b); set/action-token/history probes all came
   back near-null; the specialist sees ~9.6x fewer rows than the generalist. Two confounds must be handled explicitly:
   **(a) data volume/optimizer steps** - the generalist sees the same menu rows plus 2.1 M other-type rows, hence ~10x
   more optimizer steps at 4 epochs; a data-and-step-matched mixed generalist control (`G_matched`) and a step-matched
   specialist diagnostic (`S_steps`) separate targeting from extra volume/steps; **(b) model capacity** - a wider
   generalist control (`G_cap`, 1024x256, 1,302,017 params) rules out "just widen the generalist". A **permuted-label
   specialist** (`S_yperm`) is the label-leakage/association sanity control, and a warm-start diagnostic (`S_ft`) asks
   whether the generalist's representation + menu fine-tuning works where from-scratch specialization does not. Two
   training seeds are required (no single-seed accept). A NO-GO is a real closure of the from-scratch per-type masked
   MLP on `cycle8`, not of all type-conditional architectures or new data (METHOD 12).

## 2. Recommendation

**Primary spend (the whole 2-4 h): implement and run ONE locked, zero-generation offline pre-screen `ml/type_probe.py` on
`C:/ares/pack/cycle8` for menus `PERFORM_BLUE_ACTION` and `BUILD_CARD`, comparing the generalist `G` against the specialist
`S` on the SAME held-out menu rows with game-disjoint split, two training seeds (34001, 34002), and pre-registered controls
`G_cap`, `G_matched`, `S_yperm` (plus diagnostics `S_steps`, `S_ft`). No Java, no engine, no layout change, no new corpus,
no cell, no generation.** If GO: a separate signed one-brick member/gate/4k cell design is required before any build. If
NO-GO: close this per-type critic design on `cycle8` for those two menus and hand Stage 4b / the named next attempts to a
fresh co-planner/critic.

Ordered and clocked (one cell at a time; no cell/generation in this plan; the offline GPU probe must not overlap a running
cell):

| clock | stage | output / decision |
|---|---|---|
| 0:00-0:15 | Stage 0 read-only preflight: `ml/disk_audit.py`, confirm `cycle8`/names/zero_world RUN, exact counts/split, free GiB, no JVM/cell running | clean state, baselines, hashes |
| 0:15-1:15 | Stage 1 implement `ml/type_probe.py` + `ml/tests/test_type_probe.py`; loud checks, final-epoch semantics, exact params; 2-3 min GPU smoke on subset | script live, all arms train, finite, controls differ, smoke RAM/time recorded |
| 1:15-2:00 | Stage 2 full locked probe on `cycle8` (both menus, 2 seeds, 4 epochs, controls, 200-resample clustered bootstrap + halves) | JSON + log + arm table |
| 2:00-2:30 | Stage 3 apply pre-registered GO/NO-GO per menu; write JSON/log and exact summary for ledger rows; if GO draft separate design brief; if NO-GO name next attempt | signed GO/NO-GO, queue not empty |

Soft budget up to 4 h. If implementation slips, time-box and never alter the locked arms, split, seeds or bars. A
pipeline/smoke/resource failure is **VOID (implementation)** (METHOD 14): fix and rerun the identical locked config, never
record it as a scientific NO-GO.

## 3. Ranked alternatives (honest priors, costs, verdict rule)

| # | spend | mechanism and evidence | cost | verdict / rule |
|---|---|---|---|---|
| **1** | **Per-type dedicated value critic pre-screen on `cycle8` (this plan)** | RULE ZERO hand-over from round 13 / Review 44 change 9; engine already supports per-type critics (`valueModel.types`); cross-type learning may dilute/confuse menu-specific value scales or may be the only reason the generalist is strong. Prior **low** (specialist has ~1/9.6 data; set/action/history probes near-null; L182b), but cheap, zero generation, zero Java, existing self-play pack, and directly tests a deployable engine feature with exact confound controls. | 1-2 h offline (script/tests ~1 h, GPU ~5-15 min, analysis ~20-30 min); 0 generation, 0 Java, 0 cells; logs <10 MB on C:. | **PRIMARY.** GO per menu iff `S` beats `G` on M's held-out rows on **both** R2 >= +0.005 and AUC >= +0.002, 200-resample game-clustered CI low > 0 both, both game halves positive both, **and** beats `G_cap` and `G_matched` on both metrics with CI low > 0 both/halves positive, on **both seeds**, with `S_yperm` clean. GO licenses only a separate signed one-brick member/gate/4k cell design; NO-GO closes this from-scratch per-type masked MLP design on `cycle8` for both menus. |
| **2** | **Stateful online recurrence trained game-interleaved with truncated BPTT on a new uncapped self-play corpus** (Stage 4b) | Named hand-over from COPLAN round 13 / Review 44. Direct negative priors L771 (40-col public last-round delta R2 +0.00244/AUC -0.00151) and L776 (GRU K=16 snapshots `M_seq-M0` R2 -0.00125/AUC +0.00145). A true recurrent hidden state is strictly larger; needs a new uncapped corpus (~4 000 games, ~35-40 min at ~1.8 games/s, ~50 GB raw deleted at pack) and game-interleaved truncated BPTT, not the capped `cycle8`. | Generation ~35-40 min + pack + offline pilot 3-6 h; Java stateful build days only if GO (forked hidden state across candidates/determinizations/afterstates). | **Named next after Stage 4a NO-GO; not this 2-4 h.** Separate signed pilot + corpus decision required. GO only if it beats masked M0, capacity-matched M0_cap and shuffled-history control with R2 >= +0.005 & AUC >= +0.002, clustered CI low > 0 both, both halves positive; prior low. Do not spend the corpus without a fresh signed plan. |
| **3** | **Warm-start / residual per-type specialist** (`S_ft`: generalist init + menu fine-tune) | Tests the data-volume confound directly: the generalist's shared representation plus menu-specific adaptation instead of from-scratch menu-only training. Run here **only as a diagnostic arm** (not a GO conjunct) so a from-scratch NO-GO is interpreted and the next attempt is named from data. | ~seconds per seed inside Stage 2; if diagnostic positive, separate signed pre-screen/cell design (~1-2 h more). | **Diagnostic in this plan; separate signed attempt only if it shows a clean gain and `S` NO-GO.** Never silently converts a pre-registered `S` NO-GO into a GO. |
| **4** | **New self-play corpus kind (e.g. multi-past-self league corpus on the zero lineage)** | Cycle8 already is a two-past-self league corpus; old-line league/foreign/diverse/contested-economy corpora were null or negative (L484, L764/L766); no new measured deficit is named that a corpus of the same kind fixes. Generation 18k ~2-3 h + pack + train + cell + disk; prior mixed/negative. | 4-7 h + disk; not this 2-4 h. | **Not chosen without a new measured mechanism/falsifier.** |
| **5** | **Search-side / closed levers / teacher or champion data** | bluePairs K=2 null (L784); pairsTop=3 null (L778); blue tree closed by cost (L780); corpPlayout, determinize, playoutExtra, junkMargin, mulligan, card rotation, sell, policy lap all null; `fullTypes`/value-gated stop old-line negative (L79/L95/L102/L218) and the code note (lines 2638-2640) states afterstate-vs-stop is off-distribution; champion/NETWORK as teacher or corpus declined by owner (L769); no external opponent corpora; no hand-written rules. | — | **Rejected; do not recycle without a new mechanism.** |

## 4. Stage 0 - read-only preflight (0:00-0:15)

- `py -3 ml/disk_audit.py`: record free GiB (expected **187.7 GiB**; live packs `cycle8`, `world_ps0`, `seed_zero` + small
  rulers). No deletion planned; no D: writes.
- Confirm `C:/ares/pack/cycle8/manifest.json`: `obsSize` 1282, 14 types, 36 000 games, 2 619 207 kept rows; confirm exact
  per-menu counts and split above: blue 271 793 kept (train 244 632 / val 27 161, 3 600 val games); build 283 311 kept
  (train 255 006 / val 28 305, 3 600 val games); `D:/ares/tmp/names_2026-12a.json` exists and is 1282 names with 268
  `cards:in_my_hand_` (read-only; no D: write).
- Confirm `C:/ares/bundles/zero_world/RUN.json`: search=oneply, symmetric=true, pairs=true, phasePlayout=true,
  playout=MULLIGAN, junkGate=MULLIGAN, junkMargin=117, determinize=true, samples=1, 13 types (incl.
  `PERFORM_BLUE_ACTION`), sell=false, **no `ares.agent.valueModel.types`**; value trio `zero_cycle7/v_c7`,
  `zero_cycle8/v_c8`, `zero_world/v_world`, each 512x256 (1282-wide with 268 hand mask zeroed); layout 2026-12a.
  Confirm baselines: `zero_world` 58.6 % [57.1, 60.1] vs NETWORK 4 000 (seed 18101, L762); 43.24 % [42.16, 44.33] vs
  `champion_nosell_l5` 4 000/direction (L765); cell SE ~0.79 at 4 000 pooled. Sequential ruler exists and is NOT used
  post-hoc.
- Confirm no JVM cell/generation is running (one cell at a time; this plan runs no cell/generation). No owner question:
  L769 governs; all work uses existing self-play `cycle8` only.

## 5. Stage 1-3 - the locked `ml/type_probe.py` pre-screen

### 5.1 Data, split, target, metrics (identical for every arm/menu/seed)

- Input: existing `C:/ares/pack/cycle8` (read-only), names file `D:/ares/tmp/names_2026-12a.json` (read-only). Zero
  generation; zero new pack.
- Pool: all kept rows across all 14 types, both seats (empty `TYPES_FILTER`, `keep` mask honoured), expected 2 619 207
  rows / 36 000 games. Load full 1282 observations, slice the **1 014 masked columns** (`kept` = columns not starting
  `cards:in_my_hand_`; assert hand indices are the contiguous 268 at 729..996 and `kept` length 1 014). Do **not** use
  `load_packed(drop_columns=...)` zeroed width-1282 as masked input. Store only masked float16 (`~5.3 GB`) plus labels;
  chunked reads, no full float32 copy (23 GiB free RAM).
- Split: **by game** via `train_phase.is_validation_game(game, 0.1)` (same deterministic game-hash split as
  `weight_probe.py`/`set_probe.py`), train 2 356 780 / val 262 427 rows, 3 600 val games; assert zero game overlap across
  train/val for every type. The generalist's training games and the specialist's training games are the **same train
  games**; the specialist's training rows are exactly the menu's train rows; the generalist's training rows are all
  kept train rows (so both see each menu training row the same 4 times over 4 epochs; no val game or val row ever enters
  any training set). Evaluation for menu M uses **all** kept rows of M in the val games (blue 27 161 rows / 3 600 games;
  build 28 305 / 3 600), identical rows for every arm and both seeds.
- Target: `y = clip(margin/20, -3, 3)` float32; labels `hp.auc_labels(y)` (draws 0.5 convention of the existing metrics).
- Scaling: ONE shared max99 vector, fitted on training rows only: deterministic 200 000-row sample of all training rows
  (`rng = np.random.default_rng(34001 + 11)`, without replacement), per-column `std = percentile(|x|, 99.9)` with zeros
  -> 1.0, no mean subtraction (`z = x / std`, clip 1e6, no clamp in effect), identical for all arms/seeds/menus. No
  validation row in the sample; assert positive finite std.
- Metrics: held-out margin R2 (`hp.r2_score_weighted`) and sign AUC (`hp.auc_weighted`, `hp.auc_labels`) on the menu's
  val rows. Paired differences vs the comparison baseline with **200-resample game-clustered bootstrap 95 % CI**
  (`hp.cluster_bootstrap(val_games, y_val, pred_arm, pred_base, 200, base_seed + 9000)`, identical resample seed per
  menu/seed so comparisons are paired) and **two disjoint held-out game halves** (`hp.half_gains(val_games, y_val,
  pred_arm, pred_base, base_seed)`, identical half split per menu/seed). Report diagnostics only (per-seat 0/3,
  per-round bands). All predictions checked finite.

### 5.2 Locked arms, exact architecture and training semantics

Every arm is a masked 1014-column MLP, ReLU hidden layers, linear head, no dropout, Adam lr 1e-3 weight_decay 1e-3,
batch 4096, MSE loss on `y`, **final-epoch weights only (no early stopping, no validation-based epoch/model selection)**,
`torch.manual_seed(seed)` + deterministic `np.random.RandomState(seed)` epoch permutations, same base seeds
**34001 and 34002** (run every arm on both seeds), device cuda if available else cpu, fixed cudnn deterministic.
Rows/split/order/scaling as §5.1. Learned-parameter counts exclude buffers and are asserted/printed exactly:

Per menu `M` in order `PERFORM_BLUE_ACTION`, then `BUILD_CARD`:

1. **`G` (generalist baseline, deployed masked recipe analogue):** all kept training rows (2 356 780; both seats, all 14
   types), hidden `[512, 256]` (**651 265** learned params), 4 epochs, both seeds. This is the comparison baseline.
2. **`S` (specialist, primary candidate):** ONLY `M`'s kept training rows (**244 632** blue / **255 006** build), hidden
   `[512, 256]` (**651 265**), 4 epochs, both seeds. Same architecture/initial seed/scaling/target as `G`; 9.6x fewer
   total rows and optimizer steps at 4 epochs (the deployment-recipe comparison the hand-over specifies).
3. **`G_cap` (capacity control, wider generalist):** all kept training rows (2 356 780), hidden `[1024, 256]`
   (**1 302 017** learned params, ~2.0x `G`/`S`), 4 epochs, both seeds. Rules out "the generalist only lacked width";
   `S` must beat it on both metrics.
4. **`G_matched` (data-and-step-matched mixed control):** a deterministic random subset of all kept training rows of
   total size = `N_M` (244 632 blue / 255 006 build), sampled without replacement from the training split only
   (`np.random.RandomState(34078 + menu_order).choice(train_idx, size=N_M, replace=False)`; menu_order 0 blue, 1 build;
   same subset for both model seeds), hidden `[512, 256]` (**651 265**), 4 epochs, both seeds. It has the same total
   rows/steps as `S` but ~10 % of its rows are the menu type and ~90 % mixed; `S` must beat it on both metrics. Print
   its exact per-type composition and assert subset of train, no duplicates, exact size.
5. **`S_yperm` (permuted-label validity control):** `S`'s exact menu train rows/split/architecture/hyperparameters/both
   seeds, but `y` permuted across the menu's training rows only with a fixed permutation
   (`np.random.RandomState(34778 + menu_order).permutation(len(menu_train_idx))`); val labels untouched; assert
   permutation is not identity and val targets unchanged. Expected R2 <= 0 and AUC ~0.5; **if `S_yperm` val R2 > +0.002
   or AUC > +0.002 on either seed the probe is VOID (pipeline/label defect), not GO/NO-GO.** This is the association/
   label-leakage control (analogue of prior probes' `M_perm`; `G_matched` is the matched-data association control).
6. **`S_steps` (diagnostic only, never a GO conjunct):** `S`'s menu rows, hidden `[512, 256]`, both seeds, trained for
   the same number of optimizer steps as `G` at 4 epochs: `epochs = ceil(total_steps_G / steps_per_epoch_M)` where
   `steps_per_epoch_G = ceil(2356780/4096) = 576`, `total_steps_G = 4*576 = 2304`, `steps_per_epoch_M = ceil(N_M/4096)`
   (blue 60 -> **39 epochs**; build 63 -> **37 epochs**); final epoch only. Separates "specialist underfit/too few steps"
   from "other-type data helps"; reported, never changes the verdict.
7. **`S_ft` (diagnostic only, never a GO conjunct):** warm-start per-type fine-tune: initialize from the same seed's
   trained `G` final-epoch weights, then train 1 epoch on `M`'s train rows with the same Adam lr 1e-3 wd 1e-3 batch 4096,
   hidden `[512, 256]` (651 265), both seeds; evaluated on the same menu val rows. A clean diagnostic gain names
   warm-start specialization as a separate signed next attempt; it cannot turn `S`'s NO-GO into a GO.

No other variants, no architecture search, no hyperparameter or epoch tuning after seeing validation. All arm parameters
and seeds are printed; seconds and peak RAM/VRAM recorded.

### 5.3 Loud checks and tests (METHOD 4; `ml/type_probe.py` + `ml/tests/test_type_probe.py`)

Exit non-zero on any of: names file missing/length != 1282; hand prefix count != 268 or hand not contiguous 729..996;
pack `obsSize` != 1282; kept slice shape != 1014; full-load count mismatch against 2 619 207 rows / 36 000 games (except
`--games-limit` smoke) or per-menu counts mismatch against the locked numbers; missing any of `obs/keep/game/seat/round/
margin`; non-finite obs/margin; train/val game overlap; `<10 000` train or `<1 000` val rows in a full run; `G_matched`
subset not train-only, wrong size, duplicate rows, or identical to an arm's set; `S_yperm` permutation identity or val
target changed; wrong learned-param count (651 265 / 1 302 017); non-finite training loss or predictions; NaN metrics;
`max99` scaling sample containing a val row or non-positive std; output JSON exists without `--overwrite`.
Print/write: column slice resolution, counts/split per menu, per-arm params, seeds, per-arm R2/AUC, all paired gains with
CIs/halves, diagnostics, seconds, device, peak RAM/VRAM; write `C:/ares/tmp/coplan14/type_probe.json` and log.

Tests (`ml/tests/test_type_probe.py`, `py -3 -m pytest ml/tests/test_type_probe.py -q`, fallback
`py -3 ml/tests/test_type_probe.py`): column slice/kept mask (1014, hand not in kept); param counts/width match for
`G_cap` 1,302,017; matched subset selection (exact size, train-only, no duplicates, deterministic, differs from menu
rows); label permutation (changed, val unchanged); final-epoch state returned (no validation selection); split overlap
refusal; missing-key/non-finite refusal; wrong-count/wrong-width refusal; output-overwrite refusal; deterministic
order/seed. A 2-3 min GPU smoke on a subset (`--games-limit 1500 --epochs 1 --seeds 34001`, output
`C:/ares/tmp/coplan14/type_probe_smoke.json`) must train every arm, produce finite predictions, pass param/split/perm
checks, differ between `S` and `S_yperm`, and print peak RAM/VRAM/time; a resource/time-box failure is VOID
(implementation), not NO-GO.

### 5.4 Pre-registered GO / NO-GO (evaluated per menu; both seeds required)

For each menu `M` in `{PERFORM_BLUE_ACTION, BUILD_CARD}` independently, **GO for menu M iff every one holds on BOTH
seeds 34001 and 34002**:

1. **vs generalist (primary):** `S - G` on M's held-out rows: R2 >= **+0.005** AND AUC >= **+0.002**; 200-resample
   game-clustered 95 % CI low > 0 for both; both disjoint held-out game halves positive for both metrics.
2. **vs capacity control:** `S - G_cap`: R2 > 0 AND AUC > 0; clustered 95 % CI low > 0 for both; both halves positive
   for both.
3. **vs data-and-step-matched mixed control:** `S - G_matched`: R2 > 0 AND AUC > 0; clustered 95 % CI low > 0 for both;
   both halves positive for both.
4. **permuted-label validity:** `S_yperm` val R2 <= +0.002 AND AUC <= +0.002 on both seeds (otherwise VOID/pipeline).
5. **integrity:** all rows/split/seeds/epochs/scaling identical across arms; param counts exact; no NaN/leak; smoke
   liveness passes; `S_steps`/`S_ft` are diagnostics only and never alter the verdict.

**NO-GO** for a menu if any conjunct fails on either seed. No partial GO, no retuning, no fresh-seed chase, no post-hoc
change of bars; pipeline/VOID failures are fixed and rerun with the identical locked config, never recorded as NO-GO.
A NO-GO falsifies **this from-scratch 512x256 masked-1014-snapshot critic trained only on the menu's rows
(`PERFORM_BLUE_ACTION` / `BUILD_CARD`) on `cycle8`** (METHOD 12); it does not falsify warm-start/residual per-type
critics, other architectures, or new data. A GO licenses **only a separate signed one-brick/member/gate/4k-cell design**:
no Java, bundle, export, cell or production training in this plan.

## 6. What a GO licenses, and the RULE ZERO hand-over (never "closed, therefore done")

- **If GO (per menu):** implementer records the GO adjudication; a fresh separate design brief (not code here) must
  specify: retrain the specialist on all 36 000 games (both seats) with the same locked recipe (masked 1014 columns,
  max99 train-only, 4 epochs, final epoch, exact seed(s)/ensemble decision); export in the deployed 1282-wide layout
  with the 268 `cards:in_my_hand_` columns provably masked (first-layer weights/mean/std zeroed, as `v_c8`/`mask_features`),
  register it via `ares.agent.valueModel.types=<MENU>:<model dir>` while keeping the general trio for all other types;
  verify the bundle gate/comparability shape with `ml/comparable.py`/`brick_gate.py`; 20-game liveness preflight showing
  `[SEARCH] ... dedicated: [MENU]`, dedicated-model calls >0, actual returned-choice changes >0, 0 failed, wall <=2.5x
  baseline; then one 4 000-game pooled (2 000/direction) one-seat A/B swap vs `zero_world` (PASS pooled >= 52.0 % & CI
  low > 50.0 %; NULL < 51.5; band 51.5-52.0 repeat fresh seed 31102, adopt only combined 8k >= 52.0 & CI low > 50.0;
  no `--gate-off` on candidate; byte-identical copy/declared treatment cell or league with own model path); if PASS,
  fresh-seed confirm 31110 and fixed anchors (NETWORK 4k seed 18101 baseline 58.6; champion anchor 4k/direction baseline
  43.24, declared ruler-side gate-off only as L765). No `main`/served edit in this plan.
- **If NO-GO:** close the from-scratch per-type masked-snapshot critic design on `cycle8` for both menus. RULE ZERO
  hands the search to these concrete named next attempts, ranked:
  1. **Warm-start/residual per-type specialist** only if the `S_ft` diagnostic shows a clean gain (R2 > 0, AUC > 0,
     clustered CI low > 0, both halves positive on both seeds) despite `S` NO-GO: a separate signed pre-screen/cell
     design (generalist init + menu fine-tune) is the next cheap attempt; otherwise do not promote it silently.
  2. **Stage 4b - stateful online recurrence trained game-interleaved with truncated BPTT per game** on a new uncapped
     self-play corpus (4 000 games, seed 26001, `--max-rows-per-game-type 0`, ~35-40 min at ~1.8 games/s, ~50 GB raw
     deleted at pack; `seq4k` stats from L776: ~671.6 rows/game, 12.7 MB/game raw): needs a fresh signed pilot + corpus
     decision; must beat masked M0, capacity-matched M0_cap and a shuffled-history control on held-out R2 >= +0.005 &
     AUC >= +0.002 with clustered CI low > 0 both and both halves positive; GO only licenses a separate multi-day Java
     stateful design (hidden-state forking across candidates/determinizations/afterstates). Prior **low** given
     L771/L776; do not spend the corpus before a fresh signed plan.
  3. **Other self-play corpus kind (e.g. multi-past-self zero-lineage league corpus)** only with its own measured
     mechanism/falsifier; old-line prior mixed/negative (L484/L764/L766).
  4. **Constraint changes (owner)**: a new data source/teacher was declined by the owner (L769); a new label/ruler
     needs its own signed proposal and cost; never "closed, therefore done".
- No owner decision is requested: L769 already governs; every stage uses existing self-play `cycle8` and the zero
  lineage's own bricks; no `main`/served edit; no deletion; no D: writes.

## 7. Stop rules, disk, no-silent-no-op table, and what is NOT done

- **Stop rules:** one cell at a time (no cell in this plan); no generation and no JVM cell during the offline GPU run;
  pre-registered single split, seeds 34001/34002, arms and bars; no early stopping, tuning, seed shopping or post-hoc
  change of bars; `S_yperm` failing validity = VOID (fix/rerun), not NO-GO; pipeline/resource failure = VOID
  (implementation); GO/NO-GO exactly as §5.4 per menu; no `--gate-off` (no cell here); no sequential-ruler post-hoc
  use; no ledger edits by the co-planner (implementer appends rows after the verdict).
- **Disk/retention:** `cycle8` read-only; no new pack/corpus/mix; no deletion of models/bundles; only JSON/log under
  `C:/ares/tmp/coplan14/` (<10 MB); C: stays ~187.7 GiB free; no D: writes (existing D: names file read only).
- **What is NOT done:** no Java/engine/layout/model-format/bundle; no cell; no corpus generation/pack/merge; no Stage 4b
  corpus; no production/warm-start model trained for deployment; no champion/NETWORK games/data/teacher/opponent
  (L769); no external-opponent corpus; no hand-written card properties/mechanics/tags/prices/decision rules (learned
  nets from self-play outcomes only); no recycling of closed levers (own-play/PS-0 worlds/contested economy/policy lap/
  target clip/score-breakdown/row weighting/hand raw-unmask/history delta/sequence K=16/candidate token/set encoder/
  width-capacity-ensemble/determinize-playout flags/pairsTop/blue tree/bluePairs/corpPlayout/junkMargin/mulligan/card
  rotation/sell/donor bricks); no edits to `zero_world`, the served player or `main`; no old-vs-new champion comparison;
  no model/bundle deletion; no new feature block without a measured deficit.

| path / check | loud check / test |
|---|---|
| `ml/type_probe.py` | names 1282, hand 268 contiguous 729..996, pack obsSize 1282, masked 1014 **slice** not zeroed-1282; full counts 2 619 207 rows / 36 000 games and per-menu locked counts; required label keys; finite obs/margin; game-disjoint split (`is_validation_game` 0.1) no overlap; shared max99 scaling train-only deterministic 200k sample; target clip(margin/20,-3,3); final-epoch only; exact params `G/S/G_matched/S_yperm/S_steps/S_ft` 651 265 and `G_cap` 1 302 017; `G_matched` train-only exact-size fixed subset (composition printed); `S_yperm` changes labels, leaves val untouched, non-identity; finite loss/preds/metrics; overwrite refusal; JSON+log output with arm/CIs/halves/diagnostics/seconds/RAM |
| `ml/tests/test_type_probe.py` | unit tests for slice/mask/column ranges, param counts/width match, matched subset (size/train-only/no dups/deterministic), label permutation, final-epoch state, split overlap refusal, missing keys/non-finite refusal, wrong counts/width refusal, overwrite refusal; `py -3 -m pytest ml/tests/test_type_probe.py -q` passes |
| smoke | 2-3 min GPU subset run (`--games-limit 1500 --epochs 1 --seeds 34001`) trains all arms, finite preds, params/split/perm checks pass, `S != S_yperm`, peak RAM/VRAM/time recorded; failure/time-box = VOID not NO-GO |
| full run | `--menus PERFORM_BLUE_ACTION,BUILD_CARD --epochs 4 --batch 4096 --seeds 34001,34002` on `cycle8`, no cell/generation overlapping; JSON/log `C:/ares/tmp/coplan14/type_probe.{json,log}`; per-menu/per-seed arm table, paired gains with 200-resample clustered CIs and two halves, diagnostics |
| verdict | per menu on **both** seeds: `S-G` R2 >= +0.005 & AUC >= +0.002, CI low > 0 both, both halves positive both; `S-G_cap` and `S-G_matched` gains > 0 with CI low > 0 both and both halves positive; `S_yperm` val R2 <= +0.002 & AUC <= +0.002; diagnostics (`S_steps`, `S_ft`) reported only; no post-hoc changes |
| owner/disk/record | self-play `cycle8` only; zero generation; zero Java/cell; no D: writes; no model/bundle deletion; co-planner writes only this file; implementer records ledger rows after verdict |

## The one number

**+0.005 R2 / +0.002 AUC** — the per-type specialist `S` (244 632 blue or 255 006 build training rows) must beat the
generalist `G` (2 356 780 rows) on its own held-out menu rows (27 161 blue / 28 305 build val rows, 3 600 val games) by
at least **+0.005 R2 and +0.002 AUC**, with 200-resample game-clustered 95 % CI lows > 0 and both game halves positive on
both metrics, **and** beat the wider capacity control `G_cap` (1 302 017 params) and the data-and-step-matched mixed
control `G_matched` on both metrics, on **both seeds 34001 and 34002**, with the permuted-label control `S_yperm` clean;
a GO licenses only a separate signed one-brick/member/gate/4k-cell design, a NO-GO closes the from-scratch per-type
masked critic design on `cycle8` for both menus and hands over the warm-start diagnostic (if positive), Stage 4b
stateful recurrence, and further self-play/constraint proposals.
