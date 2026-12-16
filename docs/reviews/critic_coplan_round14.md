# Review 45 - 16/12, round 14: the co-planner's plan (`docs/COPLAN_round14.md`)

Adversarial critic (METHOD 27/28), round 14. Read in full: `docs/COPLAN_round14.md`; `docs/LEDGER.md` L762, L765, L769,
L777-L784; my review 44; `docs/PLAN_ZERO.md`, `docs/NOW.md`; and the code/instruments/artefacts the plan cites
(read-only): `ml/train_value.py`, `ml/train_phase.py`, `ml/set_probe.py`, `ml/weight_probe.py`, `ml/action_token_probe.py`,
`ml/history_probe.py`, `ml/ares_data.py`, `ml/treatment_cell.py`, `ml/sequential.py`, `OnePlySearch.java`
(`valueModel.types`, `parseTypeNets`, `currentNets`, `rankOnly`, `bluePairs`/`pairs`), `BlueActionDecisions.java`,
`C:/ares/pack/cycle8` manifest/labels, `D:/ares/tmp/names_2026-12a.json`, `C:/ares/bundles/zero_world/RUN.json`,
`C:/ares/bundles/zero_world/models/value_1/model.json`, and the coplan12/coplan13 artefacts. No code, plan, ledger,
cell, generation or training was started. `ml/type_probe.py` and `ml/tests/test_type_probe.py` do not exist yet;
`C:/ares/tmp/coplan14` does not exist; `pytest` is not installed in the Python (`importlib.util.find_spec('pytest')`
is `None`; existing probes use `unittest` scripts). `zero_world` has no `ares.agent.valueModel.types` override; its
value bricks are 1282-wide, hidden `[512, 256]`, 791 045 exported weights including the 2 564 normalization buffers.

**VERDICT: SIGNED WITH CHANGES.** The per-type offline pre-screen is the correctly named cheap Stage 4a hand-over, the
data, split, counts, architecture arithmetic, masks and zero-generation/owner scope are verified, and the general
S-vs-G/G_cap/S_yperm design is a sensible first pre-screen. **But four changes are blocking before implementation: the
`S_yperm` validity gate uses an absolute AUC threshold of +0.002 that is well below one null standard error on this
validation set (~0.0033) and will VOID a clean pipeline by chance on a large fraction of runs; `G_matched` is not the
data/volume control the plan claims (same total steps as S, but S has ~9.2-9.6x more menu rows than it), and no
all-rows step-matched generalist control is present to separate fewer total updates from menu-only training; the
`S_steps` step arithmetic is off (39*60=2340 and 37*63=2331, not exactly 2304) and its positive-result / long-training
hand-over is not named; and the plan leaves menu-independent G/G_cap reuse, S_ft's exact baseline/order, gradient-clip
semantics, smoke validity suppression, and the missing-Python-pytest command loose.** Fix the changes below before
implementing.

---

## A. Data, split, counts and arms verification

Verified read-only from `C:/ares/pack/cycle8` with `train_phase.is_validation_game(game, 0.1)` (the same function
`train_value` re-exports and `set_probe` uses):

| claim | verified result |
|---|---|
| pack / layout | 14 types, `obsSize` 1282, layout 2026-12a, 36 000 games, 2 619 207 kept rows |
| game split | `is_validation_game(game, 0.1)` deterministic game-hash split: **train 2 356 780 / val 262 427 rows**, **3 600 val games**, zero game overlap |
| `PERFORM_BLUE_ACTION` | **271 793 kept rows / 36 000 games**; **train 244 632 / val 27 161**, **3 600 val games** |
| `BUILD_CARD` | **283 311 kept rows / 36 000 games**; **train 255 006 / val 28 305**, **3 600 val games** |
| hand block / mask | 268 `cards:in_my_hand_` columns contiguous 729..996; masked slice = the other **1 014** columns; 268 + 1014 = 1282, so the kept columns are a true slice, not `load_packed(drop_columns=...)`-zeroed width 1282 |
| learned params | 1014 -> 512 -> 256 -> 1 = **651 265**; 1014 -> 1024 -> 256 -> 1 = **1 302 017**; 2 x 651 265 = 1 302 530, gap 513 (0.039 %), matching the plan's exact arithmetic |
| menu steps at batch 4096 | `ceil(2356780/4096) = 576` per epoch, 4 epochs = **2304** G steps; blue `ceil(244632/4096) = 60` per epoch; build `ceil(255006/4096) = 63` per epoch |
| `S_steps` epochs | blue `ceil(2304/60) = 39`, build `ceil(2304/63) = 37`; **actual steps 39*60 = 2340 and 37*63 = 2331**, not exactly 2304 (see C) |
| row/step ratios | blue G/S rows `2356780/244632 = 9.63x`, steps `2304/240 = 9.60x`; build rows `2356780/255006 = 9.24x`, steps `2304/252 = 9.14x` — the plan's "9.6x" is exact only for blue, not build |
| scaling recipe | `train_value` `max99` is `percentile(|x|, 99.9)` with zeros -> 1.0, no mean subtraction, Java/forward clip 1e6 effectively no clamp; `set_probe` uses the same 99.9 percentile with no clamp in its manual loop; plan matches the percentile definition |
| `G_matched` expected composition | uniform random subset of all train rows has **~10.38 % blue** (blue subset expected ~25.4k menu rows) and **~10.82 % build** (build subset expected ~27.6k menu rows), versus S's 244 632 / 255 006 menu rows: **S has ~9.6x / ~9.2x more menu training examples than G_matched**, not the same menu volume |
| `S_yperm` null scale | a read-only simulation of 100 independent random predictions on these exact val rows (27 161 blue / 28 305 build, 3 600 games) gives null AUC SD **~0.0030-0.0033** and P(AUC > 0.502) **~30-40 % per seed**; across two seeds a clean pipeline has a very high chance of triggering the plan's `AUC > +0.002` VOID gate |

The plan's data statements, counts, split, architecture arithmetic, `G_cap` arithmetic and mask/slice requirement are
otherwise correct. One wording check for future work: `train_value.mask_features` zeroes `w1` columns and `mean` but sets
`std` for dropped hand columns to **1.0**, not zero; the plan's §6 wording "first-layer weights/mean/std zeroed" must be
corrected to the `mask_features` convention before an export design is written (zero std would divide by zero). This does
not block the pre-screen itself.

---

## B. Methodology and confounds: what the arms actually isolate

### B1. Primary `S` vs `G` is fair on menu-row passes, but total-step confound remains

`G` sees all 2 356 780 train rows for 4 epochs = 2304 optimizer steps. `S` sees only M's 244 632 / 255 006 train rows for
4 epochs = 240 / 252 steps. Each menu training row is seen **exactly 4 times by both G and S** (G interleaves it with all
other-type rows; S sees only menu rows). Thus the primary `S - G` comparison is a fair test of the deployable recipe
"train a menu-only model for 4 epochs vs the full-pack generalist for 4 epochs on the same held-out menu rows": if S wins,
it is not because S saw more menu examples than G. It does, however, have ~9.2-9.6x fewer total examples/updates, so the
mechanism combines "no other-type rows" with "fewer total optimizer steps". `S_steps` tests one direction (S underfit with
too few steps) but nothing tests the opposite direction: G's 4-epoch/2304-step training may be more overfit/less optimal
than a generalist trained with S's total step budget. `G_matched` does not fix this because it changes both row sampling
and menu-row volume (see B2).

### B2. `G_matched` is an equal-total-budget composition control, not a data-volume / menu-matched control

`G_matched` is a fixed random subset of all train rows of total size `N_M`, trained 4 epochs, so it matches S's **total
row count and total optimizer steps** (240/252 steps), but its menu rows are only ~10 % (expected ~25.4k blue / ~27.6k
build), whereas S trains on **all** 244 632 blue / 255 006 build menu rows. Therefore:

- `G_matched` does not isolate "specialization" from "more menu rows": S has both menu-only targeting and ~9.6x/~9.2x
  more menu training examples than `G_matched`. A positive `S - G_matched` means "spending the same total row/step budget
  on the menu rows beats spending it on a random mixture of all types", which is a valid equal-budget composition
  statement, but it is not "dilution with the same menu data" and it does not make `G_matched` an association or
  data-volume control. The plan's line 168 description of `G_matched` as "matched-data association control" is wrong:
  `G_matched` uses real labels and cannot test label association/leakage; only `S_yperm` (plus split/mask checks) does.
- The plan's §1 claim that `G_matched` separates "targeting from extra volume/steps" is therefore inaccurate. To make the
  attribution honest, **add a pre-registered all-rows, same-total-steps generalist control `G_short`** (or explicitly
  demote attribution to a diagnostic and name the competing schedule lever): train `G_short` on all 2 356 780 train rows
  with S's exact total update budget (blue 240 steps, build 252 steps; e.g., capture `G`'s state after those exact steps
  from its deterministic per-step/epoch order, or train the corresponding partial first epoch with final weights; same
  architecture/scale/seed; both seeds; evaluate on both menus). If S beats G(4 epochs) and G_cap but not `G_short`, the
  apparent menu-only gain is explained by fewer total updates/generalist schedule, not by menu specialization; a per-type
  model should not be licensed in that case. At minimum require `S - G_short` > 0 on both metrics with CI low > 0 both and
  both halves positive on both seeds, consistent with the other controls, or pre-register that `G_short >= S` blocks GO
  and names a generalist training-schedule next attempt. Keep `G_matched` as the equal-total-budget random-mix control,
  but rename/re-describe it, print its exact per-type composition, and assert it is not identical to S's menu rows.
- `G_cap` (all rows, 4 epochs, 1024x256, 1 302 017 params) is a sensible width control for "just widen the generalist".
  It does not match G to S on steps or rows; with `G_short` and `G_matched` added, the grid covers G at 4 epochs, G at
  equal total steps, equal-budget random mix, wider G, and S at 4 epochs; be explicit that `S_steps` (more menu epochs)
  remains the underfitting diagnostic. If the plan prefers not to add `G_short` as a GO conjunct, it must at least report
  it and never claim the current design separates "specialization" from "more menu data/steps".

### B3. `S_steps` arithmetic, step semantics and its missing next-attempt role

The plan says `S_steps` is trained for "the same number of optimizer steps as G at 4 epochs" and then uses
`epochs = ceil(total_steps_G / steps_per_epoch_M)` = 39 blue / 37 build. Whole-epoch ceilings give **2340 and 2331**
steps, not 2304. Either:
- run exactly 2304 optimizer steps with deterministic epoch reshuffling and stop at step 2304 (final weights at that
  step; no validation selection), or
- keep 39/37 whole epochs but state honestly that `S_steps` uses 2340/2331 steps (within 1.6 %/1.2 % of G) and record the
  exact counts and per-arm epochs.
Do not call it exact equality when it is not. The same formula must be computed from the actual run's row counts/epochs
for the smoke subset (not hard-coded 39/37): with `--games-limit 1500 --epochs 1`, `S_steps` epochs is
`ceil(steps_G_smoke / steps_per_epoch_M_smoke)`, and smoke must remain within its time box. `S_steps` is diagnostic for
the verdict, but its result determines the RULE ZERO next attempt: if `S_steps` shows a clean gain while S(4 epochs)
fails, the next attempt is a **longer-trained from-scratch specialist** (more menu epochs/steps), which must be named in
§6 just as `S_ft` is named. Pre-register the exact diagnostic "clean gain" rule before launch (e.g., vs G and vs
G_cap/G_matched/G_short: R2/AUC > 0, game-clustered CI low > 0 both, both halves positive on both seeds); otherwise
naming it after looking at the output is post-hoc selection.

### B4. `S_ft` exact semantics, baseline and next-attempt rule

`S_ft` is correctly diagnostic-only and must not convert an S NO-GO into a GO, but the plan leaves four implementation
choices unstated: (i) the baseline for its "clean gain" (§6 line 242 says R2 > 0/AUC > 0/CI low > 0/halves positive on
both seeds but not vs which model — specify vs G, and record whether it also beats G_cap/G_matched/G_short); (ii) that
`G`'s final-epoch state dict is deep-copied before S_ft so warm-starting cannot mutate the saved G state and G is not
retrained differently per menu; (iii) a fresh Adam optimizer for S_ft (no inherited G moments) and the exact deterministic
row order for its one epoch (prefer S's first-epoch `RandomState(seed)` permutation of menu train rows, frozen); (iv)
that S_ft's initial weights are exactly G's final-epoch weights (test equality before the first optimizer step). If G and
G_cap are trained once per seed, S_ft for blue and build must each start from that same recorded G final state of its
seed. Also fix §6's "If NO-GO: close ... for both menus" to be strictly per-menu: a menu that GOes is licensed for a
separate design even if the other menu is NO-GO; a mixed result is one GO menu + one NO-GO menu, not a global closure.

---

## C. Metrics and the `S_yperm` validity gate (blocking)

- **`S_yperm` absolute threshold is too tight and will false-VOID.** The plan requires `S_yperm` val R2 <= +0.002 AND
  val AUC <= +0.002 on both seeds, treating any value above +0.002 as a pipeline/label defect. Permuted training labels
  make `S_yperm` predictions independent of the validation outcome (train/val are game-disjoint; val labels untouched),
  so its true AUC is 0.5 and its true R2 <= 0. On the actual menu val sets (27-28k rows but only 3 600 game clusters;
  margin is constant within a game and target std ~1.59), the sampling SD of AUC at the null is about **0.0030-0.0033**:
  the +0.002 threshold is well below one SE. A simple read-only simulation of independent random predictions gives
  P(AUC > 0.502) ~30-40 % per seed on these rows; across two seeds a clean pipeline would be VOIDed on roughly half the
  runs. That is not a loud defect check; it is a coin-flip failure.
  **Fix:** make the validity gate null-aware and/or relative, for example require both:
  1. `S_yperm - G` R2 <= +0.002 and AUC <= +0.002 (same convention as prior probes' permutation/control bars; G is ~0.67
     R2/~0.91 AUC, so a real leakage/association signal would still show), and
  2. absolute `S_yperm` val association not significantly positive: e.g., point AUC <= 0.5 + 3-4 null SE (≈0.510-0.513
     on these val sizes; pre-register the exact tolerance or compute a game-clustered null/permutation CI and only VOID if
     the 99.5 %+ CI excludes 0.5 / R2 is significantly above 0), not a raw +0.002 point threshold.
  Apply the corrected criterion to GO conjunct 4 and to the VOID rule; compute/print the game-clustered null SE or CI
  in the JSON. Do not let ordinary null fluctuation turn a valid run into VOID, and do not let the two-seed rule mean two
  independent chances to trip a too-tight threshold.

- **ROC/AUC draws convention** matches existing `hp.auc_labels`/`hp.auc_weighted` (y=0 maps 0, y=0.5 draws are in the
  negative/non-positive bucket); keep it consistent with prior probes and state that draws (~1.06 % of rows) are handled
  that way. `hp.cluster_bootstrap` and `hp.half_gains` use the requested 200 game-clustered resamples and seeded game
  halves; ensure all three comparisons (`S-G`, `S-G_cap`, `S-G_matched`, plus `S-G_short` if added) use the same per-menu/
  per-seed bootstrap/half seeds so comparisons are paired, and verify finite non-NaN metrics/CIs/halves (existing
  `hp.half_gains` can return NaN if a half has <10 rows; refuse rather than ignore).
- **Both seeds (34001/34002) required for GO, per menu independently** is a defensible pre-registered strict rule; no
  fresh-seed chase. The control bars are R2 > 0/AUC > 0 with CI low > 0 and both halves positive; the primary S-G bars
  are R2 >= +0.005 and AUC >= +0.002 with CI low > 0 and both halves positive; all on both seeds. That is suitably
  conservative. If a mixed GO/NO-GO across menus occurs, report per menu as §5.4 says and fix §6's global wording.

---

## D. Feasibility, memory, reuse and determinism

- **Train menu-independent `G` and `G_cap` once per seed, not once per menu.** G (all 2 356 780 train rows, 512x256) and
  G_cap (all rows, 1024x256) do not depend on the menu; the plan's "per menu M in order" listing would naively train
  them twice per seed (4 extra heavy runs) and risks different cached weights if the loop is edited later. Train them once
  per seed (2 runs each total for both seeds), evaluate each on both menus' val rows, and retain G's final-epoch state
  for S_ft. If the implementer instead retrains per menu, assert bit-identical predictions/weights via fixed seed+order;
  better to reuse explicitly and test. S_steps/S_ft/S/G_matched/S_yperm are menu-specific and can be trained per menu.
- **Masked loading must stream only the 1014-column float16 matrix.** 2 619 207 x 1014 x 2 bytes ≈ 5.3 GB; the full
  1282 float16 matrix is ~6.7 GB and a full float32 copy ~10.6 GB. With 23 GiB free host RAM (plus CUDA/PyTorch context)
  the implementation must allocate only `masked` (~5.3 GB) and labels, read each packed type in chunks/type-at-a-time
  (`d["obs"].take(idx)` per type is <= ~738 MB for the largest type), and slice the 1014 columns before storing; do not
  materialize a full 1282 or float32 pool. The max99 sample is 200 000 rows (~0.8 GB float32) and must be taken from
  `train_idx` only with the fixed `default_rng(34001+11)`; assert no val row in the sample and `std > 0`/finite. Record
  peak RAM/VRAM in smoke and full run. The plan's 5.3 GB / 23 GiB statement is credible only with this streaming loader.
- **Full-run GPU time is credible but do not hide duplicated work.** On the 3070 Ti, the round-12 set_probe full run was
  171 s (load 34 s; 4-epoch 2.36M MLP arms 14-19 s each; earlier weight_probe logged up to ~104 s per full arm), so G,
  G_cap, G_matched, S, S_yperm, S_steps (2340/2331 steps), S_ft and (if added) G_short across both seeds/menus fit in
  roughly **5-15 min GPU** only if G/G_cap are reused and the loader is streaming; with per-menu G/G_cap duplication or
  CPU fallback it is larger. The 2-3 min smoke on `--games-limit 1500 --epochs 1 --seeds 34001` is credible; record
  peak RAM/VRAM/time and fail as VOID/time-box, not NO-GO.
- **Smoke must not run the scientific verdict gates.** With 1500 games/epochs 1, a random `S_yperm` can cross any null
  threshold and the locked full-run counts/GO criteria do not apply; smoke should train all arms, check finite
  outputs/params/split/shape/difference (`S != S_yperm`), record memory/time, and write a smoke output marked
  `smoke=true`/no GO-NO-GO, exiting 0 on liveness. Only the full locked run applies the corrected S_yperm validity rule
  and GO/NO-GO bars. Also ensure smoke computes S_steps epochs from its own subset step counts, takes the matched subset
  size from the subset's menu train rows, and does not assert the full-run counts.
- **Determinism/pre-registration details to state:** exact gradient-clipping setting (set_probe's manual loop does no
  `clip_grad_norm_`; `train_value.fit_value` clips 5.0 — choose one and apply identically to all arms; if reusing
  `train_value.fit_value` it selects the best validation epoch, so either copy set_probe's final-epoch manual loop or add
  a tested final-epoch path); input scale/clip (`x/std`, no mean, effectively no clamp as planned); exact epoch
  permutation implementation (`np.random.RandomState(seed).permutation(train_idx)` vs torch generator) shared by the
  deterministic-order tests; device/seed/version printed; G_matched/S_yperm selection seeds fixed and independent of model
  seed as planned. Keep the plan's `max99` shared across all arms/seeds/menus, but add tests that the shared vector is
  identical across arms/seeds/menus and that changing a val row cannot change it.

---

## E. Loud checks, tests, commands, record and plan-level

- **Owner constraints respected:** existing self-play `cycle8` only; no generation/new pack; no champion/NETWORK
  data/teacher; fixed rulers only; no hand-written rules; no Java/cell/production training; no `main`/served edit; no
  deletion of models/bundles; no D: writes (names file read-only on D:); C: output only JSON/log under
  `C:/ares/tmp/coplan14` <10 MB; no owner question needed. Stage 6's GO licenses only a separate signed
  member/gate/4k-cell design; Stage 4a/4b hand-over otherwise satisfies RULE ZERO once `S_steps` and schedule findings
  are added.
- **Loud checks/tests to add or tighten** (beyond the plan's list):
  - `S_yperm` corrected null-aware/relative validity rule with a test; `G_matched` composition/menu-fraction/deterministic
    subset across seeds and "not identical to menu rows" test; clarify the plan's "identical to an arm's set" wording;
  - `G`/`G_cap` menu-independent reuse test (or bit-identical retraining assertion), G state preserved for S_ft, S_ft
    initial weights equal G final, fresh optimizer, exact one-epoch order;
  - shared max99 vector identical across arms/seeds/menus, train-only sample, zeros -> 1.0, finite std; test that val
    rows cannot affect it; test masked loader returns 1014 columns and never full/float32;
  - `S_steps` exact step count/ceil-honest test and smoke-relative epoch formula; diagnostic clean-gain computation for
    `S_steps` and `S_ft` (vs G and controls) recorded;
  - gradient-clipping/final-epoch determinism regression (if adding final-epoch path, test no validation selection);
  - smoke output has no GO/NO-GO and does not apply full-run count/null gates; full-run refuses overwrite; missing
    keys/widths/counts/non-finite/split overlap tests as planned; add 14-types/keep-mask length/label-shape checks;
  - **test command correction:** `py -3 -m pytest ...` fails here because pytest is not installed; use
    `py -3 ml/tests/test_type_probe.py` (unittest, matching `test_set_probe.py`) or `py -3 -m unittest ...` as the
    primary command and drop/declare pytest as optional. Update the §5.3/table command.
- **Record/plan copy corrections:** build vs blue ratio (~9.24x rows/~9.14x steps for BUILD_CARD, ~9.63x/~9.60x for blue,
  not 9.6x for both); `S_steps` 2340/2331 vs 2304; `G_matched` is equal-total-budget composition control not
  "matched-data association control"/"volume control"; `mask_features` uses std=1.0 for dropped columns, not zero;
  per-menu mixed GO/NO-GO closure wording; smoke S_steps formula; no-silent-no-op table should include the new controls
  and corrected thresholds. The data counts, split, params, 1014 slice requirement and disk claims are otherwise right.
- **No remaining record claim needs owner action; no new pack/deletion; C: ~187.7 GiB.**

---

## The one number

**0.502** — the plan's `S_yperm` AUC validity cutoff is only **+0.002** above chance, while the null AUC standard
deviation on these 3 600-game menu val sets is **~0.0033**; a clean pipeline crosses that cutoff with probability ~30-40 %
per seed (~roughly half across two seeds) and is false-VOIDed. Use a null-aware / relative validity rule, not +0.002.

---

## What I sign, and what I refuse

**SIGNED:**

- the Stage 4a per-type dedicated value critic offline pre-screen on existing self-play `cycle8`, zero generation/Java,
  zero disk growth, as the named cheap next step from round 13/Review 44;
- the verified counts/split (2 619 207 total; 2 356 780/262 427 train/val; 36 000/3 600 games; blue 271 793 with
  244 632/27 161; build 283 311 with 255 006/28 305; both 3 600 val games), the 1014-column masked slice, target
  `clip(margin/20,-3,3)`, shared max99 definition (99.9 percentile, train-only), both seeds 34001/34002, final-epoch
  weights, deterministic order, and the exact parameter counts (651 265 / 1 302 017);
- the primary S-vs-G intent (both see each menu train row 4 times; S has ~9.2-9.6x fewer total steps), G_cap as width
  control, S_yperm as the label-association sanity control (with the corrected null-aware threshold), S_steps/S_ft as
  diagnostics only, and the pre-registered per-menu GO/NULL bars, two-seed rule, CI/halves, and VOID-vs-NO-GO
  distinction;
- the owner-constraint compliance, the 2-4 h zero-generation budget, the no-silent-no-op spirit, and the RULE ZERO
  Stage 4a/4b hand-over once the changes below are made.

**REFUSED / CHANGES BEFORE IMPLEMENTATION (9):**

1. **Fix `S_yperm` validity (blocking):** replace the absolute `R2 > +0.002 OR AUC > +0.002` per-seed VOID gate with a
   null-aware and/or relative criterion (e.g., require `S_yperm - G` R2 <= +0.002 and AUC <= +0.002 plus absolute
   S_yperm AUC <= 0.5 + ~3-4 null SE (~0.510-0.513) and no game-clustered CI evidence above chance; pre-register exact
   tolerance; test it). Keep the val-labels-untouched/permutation-nonidentity checks and apply the corrected gate in GO
   conjunct 4 and VOID handling. Do not let two seeds double the false-VOID chance.
2. **Fix the control design/interpretation (blocking):** rename/describe `G_matched` as an equal-total-budget random-mix
   composition control; state explicitly that S has ~9.6x (blue) / ~9.2x (build) more menu rows than `G_matched` and that
   `G_matched` is not a data-volume or association control; remove the claim that the current controls isolate
   specialization from total steps. Add pre-registered `G_short` (all train rows, same architecture/scale/seed as G,
   same total optimizer steps as S: blue 240 / build 252, both seeds, evaluated both menus; final weights/checkpoint from
   G's deterministic step order) as a required control (`S-G_short` R2>0/AUC>0, CI low>0 both, both halves positive both
   seeds) or, at minimum, pre-register that `G_short >= S` blocks GO and names the generalist step-schedule next attempt.
3. **Fix `S_steps`, diagnostic gain rules and RULE ZERO hand-over:** either run exactly 2304 steps for S_steps (final
   weights at step 2304) or state honestly 39/37 whole epochs = 2340/2331 steps; compute smoke epochs from actual subset
   counts. Pre-register exact clean-gain rules for `S_steps` and `S_ft` (baseline(s) and CI/halves/both seeds), and add
   "if `S_steps` shows a clean gain, a separate signed longer-trained from-scratch specialist is the next attempt" to §6
   (and name the generalist fewer-steps/epoch-schedule next attempt if `G_short` is positive/beats S). Keep S_ft/S_steps
   unable to convert S's NO-GO into a GO.
4. **Clarify S_ft mechanics:** specify its baseline vs G (and whether it also beats controls), deep-copy/retain G's
   final-epoch state, fresh Adam optimizer, exact one-epoch permutation/order (same as S epoch 1), assert initial weights
   equal G final at step 0, and test that G state is not mutated. Fix §6 "close for both menus" to per-menu closure and
   preserve a GO menu if only the other menu is NO-GO.
5. **Reuse menu-independent G and G_cap:** train `G` and `G_cap` once per seed (not once per menu), evaluate both on
   blue and build val rows, and retain G's final-epoch state for S_ft; test reuse/identical outputs. Keep all per-menu
   arms (S, G_matched, S_yperm, S_steps, S_ft, and G_short if added) using the same canonical row order/split/scale.
6. **Lock loader/memory and training-semantics details:** stream per-type/chunk into only the masked 1014-column float16
   matrix (~5.3 GB), never a full 1282 or float32 pool; record peak RAM/VRAM/time in smoke and full run; specify whether
   gradient clipping is none (set_probe manual loop) or 5.0 (`train_value.fit_value`), use a tested final-epoch trainer
   (not fit_value's best-validation epoch), and print device/version/seeds/order. Keep the shared max99 sample train-only
   with fixed `default_rng(34001+11)` and add tests that it is identical across arms/seeds/menus and unaffected by val rows.
7. **Loud checks/tests/smoke/commands:** add the tests/changes in E (S_yperm null-aware boundary; G_matched composition
   and across-seed determinism; G/G_cap reuse; shared scaling; S_ft/S_steps; masked loader; 14 types/keep/label shapes;
   output/log overwrite, non-finite/split/width/count refusals). Smoke must train all arms but mark itself `smoke=true`
   and skip GO/NO-GO/full-count/S_yperm-validity gates, computing S_steps epochs from the subset; record RAM/VRAM/time and
   time-box failure as VOID, not NO-GO. Replace the missing-pytest primary command with
   `py -3 ml/tests/test_type_probe.py` (unittest) or equivalent; keep fallback.
8. **Record/copy corrections:** fix build vs blue ratios (~9.24x/9.14x vs ~9.63x/9.60x), exact S_steps steps
   2340/2331 vs 2304, G_matched description (equal-total-budget composition control, not volume/association control),
   §6 mixed GO/NO-GO wording, and the GO export wording: `mask_features` sets dropped-column `w1=0`, `mean=0`,
   **`std=1.0`** (not zero); update the no-silent-no-op table with all additions.
9. **Add G_short-related record/next-attempt policy:** if added as control, record its predictions/CI/halves in JSON and
   include it in Stage 0/6 descriptions; if it beats S or reveals G 4-epoch overfitting, explicitly name generalist
   training-budget/schedule (not per-type architecture) as the next measured attempt; do not silently discard it.
