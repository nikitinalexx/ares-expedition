# Review 47 - 16/12, round 16: the co-planner's plan (`docs/COPLAN_round16.md`)

Adversarial critic (METHOD 27/28), round 16. Read in full: `docs/COPLAN_round16.md`; `docs/LEDGER.md` L761-L787; my
review 46; `docs/PLAN_ZERO.md`, `docs/NOW.md`; and the code/instruments/artefacts the plan cites (read-only):
`ObservationBuilder.java` (`buildPublic`, `FROM_HAND`), `OnePlySearch.java` (`phaseModels`, `choose`, `roundScore`,
`leafValue`, `symmetricScore`, `valueAt`), `ml/train_value.py` (round-15 `--drop-hand-identity`/`--drop-hand-all`,
`hand_mask_columns`, `verify_hand_identity_duplicates`, `mask_features`), `ml/pack_merge.py`,
`ml/brick_gate.py`, `ml/league_run.py`, `ml/comparable.py`, `ml/make_bundle.py`, `ml/distill.py`,
`ml/treatment_cell.py`, `ml/type_probe.py`, `ml/hand_mask_probe.py`, `C:/ares/pack/{world_ps0,cycle8}` manifests and
labels, `C:/ares/tmp/coplan15` probe/gate/cell artefacts, `C:/ares/runs/zero_world/phase`, `C:/ares/bundles/zero_world`,
and `C:/ares/tmp/league_champ_anchor4k_v2`. No code, plan, ledger, cell, generation or training was started.
`C:/ares/pack/world_c8` and `C:/ares/pack/cycle7` are absent; `C:/ares/runs/zero_world_phasemask`,
`C:/ares/bundles/zero_world_phasemask` and `C:/ares/tmp/coplan16` do not exist yet; the round-15 bundle
`C:/ares/bundles/zero_world_handmask` exists; `C:` has **187.6 GiB** free; `ml/distill.py`,
`ml/tests/test_hand_mask.py`, `ml/tests/test_pack_merge.py` exist.

**VERDICT: SIGNED WITH CHANGES.** The primary design is a clean, cheap, correctly motivated next variant: the true-mask
phase critic is a distinct single-net brick (not diluted 1-in-3), its exact 54k corpus is reconstructible from the two
live packs, and the row counts, game split, phase recipe/metrics, V2 weight leak, parameter arithmetic, cell bars and
owner constraints are verified. **But three plan/command details need fixing before implementation: `pack_merge.py`
currently *deletes* an existing `--out` directory (`shutil.rmtree`) and never refuses an existing `world_c8` as the plan
states; it checks only `obsSize` and not `observationHash`/layout equality across inputs; and the manifest it writes does
not carry `kept` or `games` fields, so the plan's `kept 397 042 / 54 000 games` checks must read the output labels while
the pre-merge guard and `C:/ares/tmp/coplan16` creation must be explicit. In addition, the pre-registered phase(rows)
quality STOP `<0.8818` is only prose because lineage-mode `brick_gate` demotes that failure to a diagnostic and prints
only a log, so it needs an executable post-check; the Stage 5 champion anchor commands are shorthand/incomplete; and the
no-silent-no-op table/record should name the overwrite/labels/quality-check guards and the handover recipe flags.** Fix
the changes below before implementing.

---

## A. Verified data, reconstruction and phase-recipe claims

Verified read-only against `C:/ares/pack/world_ps0`, `C:/ares/pack/cycle8`, `D:/ares/tmp/names_2026-12a.json`,
`C:/ares/runs/zero_world/phase` and `C:/ares/bundles/zero_world`:

| claim | verified result |
|---|---|
| live pack manifests | `world_ps0`: 14 types, `obsSize` 1282, `observationHash` **`bb5a02d3f816b7bb`**, rows **1 422 675**, 18 000 games; `cycle8`: 14 types, 1282, same hash **`bb5a02d3f816b7bb`**, rows **2 825 738**, 36 000 games |
| `PICK_PHASE` rows | `world_ps0` raw **144 000**, kept **132 861** (18 000 kept games; train 119 525 / val 13 336; 1 801 val games); `cycle8` raw **288 000**, kept **264 181** (36 000 kept games; train 237 755 / val 26 426; 3 600 val games) |
| combined | rows **4 248 413**; `PICK_PHASE` raw **432 000**, kept **397 042**, **54 000 games**; `PICK_PHASE` game-id overlap **0**; combined kept-games union 54 000; all-type kept = 1 323 716 + 2 619 207 = **3 942 923**, matching `v_world` phase corpus row totals (3 548 053 + 394 870) |
| game-hash split `is_validation_game(game,0.1)` | combined `PICK_PHASE`: train **357 280** / val **39 762**, **5 401 val games**, matching deployed `phase` `train_metrics` `rows_train=357 280` / `rows_val=39 762` |
| deployed phase recipe/metrics | `data=C:/ares/pack/world_c8`, games 54 000, target margin, optimizer adam, epochs **6**, batch 4096, lr 1e-3, wd 1e-3, seed 1, rows_per_game 0, scale max99, clip 40; **best_epoch 6**, val R2 **0.5309**, AUC **0.9105**, dropped **268**, `masked_gain 0.0`, export hash **`06e9bd82addba7af...`**, 1282-wide hidden [512,256], 791 045 values |
| deployed phase V2 leak | `w1[:,421:689]` nonzero **137 216 / 137 216**, max 0.171284, mean abs 0.008685; appended `w1[:,729:997]` zero, std 1.0; `hand:` names total 288 = 268 identity 421..688 + 20 summary 1236..1255; identity suffixes equal appended 729..996 (different order) |
| `pack_merge.py` CLI/schema | supports `--packs A,B --out C`; writes `obsSize`, `types`, `rows`, `observationHash` from the first manifest, `observationLayout`, `source` list of absolute paths, `merged: true`, and `recipe`; merges `obs.f16` + all 8 label fields incl `keep` + candidates with shifted offsets; test `test_pack_merge.py` exists and checks row/candidate equality |
| disk | input packs 6.882 + 13.471 = **20.35 GiB**; `pack_merge` guard is `needed*1.1 = ~22.4 GiB`; C: 187.6 GiB free, ample; output mix deleted after phase training/export |

The plan's counts, split, deployed phase recipe/metrics, weight-leak audit and geometry are correct. `pack_merge` output
will have `PICK_PHASE.rows=432 000`, `rows=4 248 413`, `obsSize=1282`, `observationHash=bb5a...`, `merged=true`,
`source=[abs paths]` and both recipes (if present), as required. **Manifest caveats to fix in the plan:** `pack_merge`
does not write top-level `kept` or `games` fields, and does not write `PICK_PHASE` kept counts; the `397 042 kept / 54 000
games / 5 401 val games` claims must be computed by reading the merged `PICK_PHASE.lab.npz` `keep`/`game` arrays (not
asserting nonexistent manifest keys). Also `pack_merge` has no `--out` refusal: `main()` lines 187-188 do
`if os.path.isdir(args.out): shutil.rmtree(args.out)`, silently deleting an existing `C:/ares/pack/world_c8`; the plan's
"Refuse if world_c8 already exists" is not enforced by the command. The run must either add an explicit guard/refusal in
the caller (assert path absent before launching; never call `pack_merge` into an existing directory) or extend
`pack_merge.py` with a loud refusal/`--overwrite` option and a test; do not silently rmtree an existing output. It also
does not check `observationHash`/`observationLayout` equality across inputs (only `obsSize`): assert both inputs' manifest
hashes equal `bb5a...` and layouts equal before merging (preflight mentions only `world_ps0`'s hash and `cycle8`'s
obsSize), and verify the two input pack trees/bytes are untouched before/after. The plan's "24 GiB needed" is a safe
overestimate of the actual `needed*1.1 = ~22.4 GiB`; keep the guard, record actual peak/free.

The plan's minor caveat that merge order can change the fit is conservative: `train_value.load_packed` orders selected
rows by `(game, seat, step)` and with `--types PICK_PHASE` the reconstructed pack's sorted `PICK_PHASE` rows and labels
should be identical to the deleted `world_c8`; either way the masked model is validated against the locked counts and
gate, not assumed identical to the old hash. The training command's row sort also makes the order caveat harmless.

---

## B. Training/instruments and D. Stage 3-5 feasibility

- **`train_value.py` supports the exact locked command (verified in current code):** `--types PICK_PHASE` filters the
  pack to `PICK_PHASE`; `--drop-hand-identity` requires `--packed` + `--names` and refuses raw/stream; it calls
  `hand_mask_columns` (checks 421..688 V2, 729..996 appended, summary 1236..1255, suffix sets equal) and
  `verify_hand_identity_duplicates(args.packed, names)` on raw rows **before** `load_packed` zeroes them; `load_packed`
  then zeroes the 536 columns; `mask_features` zeroes `w1`/mean and sets `std=1.0`; export invariance checks every
  dropped column individually; metrics record `dropped_columns=536`, `masked_gain=0.0`, `drop_hand_identity=true`,
  `drop_hand_all=false`. All required plan metrics/flags exist. The command's explicit flags (`--target margin
  --target-clip 3 --margin-scale 20 --hidden 512,256 --scale max99 --clip 40 --epochs 6 --batch 4096 --lr 1e-3
  --weight-decay 1e-3 --val-fraction 0.1 --rows-per-game 0 --seed 1`) match the deployed phase recipe (a fresh
  `phase_w8_hm` with masked identity is not expected to reproduce hash `06e9...`; require distinct hash and all
  invariant checks). Note deployed `train_value.fit_value` selects best validation epoch (original phase best_epoch 6);
  plan correctly requires recording best_epoch/val metrics, not exact hash equality.
- **Command/output hygiene to add:** `C:/ares/tmp/coplan16` does not exist (correct), but Stage 1/2 redirect stdout to
  `C:/ares/tmp/coplan16/train_phase_w8_hm.log` and archive the manifest there; create the output directory after
  confirming a fresh state, and make the "overwrite -> VOID" rule executable: `train_value.py` uses
  `os.makedirs(args.out, exist_ok=True)` and would silently overwrite `C:/ares/runs/zero_world_phasemask/phase_w8_hm`,
  so assert the run output/bundle/out dirs are absent before invoking (or add refusal). Record input pack hashes before
  and after merge; delete only the exact reconstructed `C:/ares/pack/world_c8` directory after archiving the manifest
  and verifying export/mask checks.
- **Bundle `zero_world_phasemask`:** copying `zero_world` and replacing only `models/phase`'s six files, updating all
  four RUN model-path flags to the new bundle's own paths, `built_from.phase` to the new run path, preserving
  `built_from.policy/value/mulligan`, `flags_from`, lineage cycle 9/note, and asserting non-model flags equal, unchanged
  policy/value_1..3/mulligan byte hashes, phase hash distinct and old phase hash changed, corpora cycle7/cycle8/world_c8,
  policy chain 9 is the right shape. Note `brick_gate.parts` reads `built_from`, so `built_from.phase` must point to the
  run directory carrying `model.json`, `weights.bin`, `train_metrics.json` (it does); refuse an existing bundle directory.
- **Gate command:** `brick_gate.py C:/ares/bundles/zero_world_phasemask --common-pack C:/ares/pack/served_net1282
  --lineage-cycle 9 --champion C:/ares/bundles/2026-12-12_ach1282/models --extra-mask` is supported by current code:
  `brick_gate.gate/_gate/gate_pieces` and `comparable.check` thread `allow_extra_mask`, phase dropped 536 is accepted
  only with the flag and the declared line is printed; `--champion` is the champion models root (path exists; the
  round-15 log shows phase(rows) candidate 0.8984 against champion 0.8918 on 8 000 `served_net1282` rows, with
  `TOLERANCE_AUC_SAME_ROWS=0.01`, so the plan's 0.8818 quality threshold and own AUC 0.8630 bar are consistent with the
  code). **But in lineage mode `comparable.check` demotes `phase(rows)` failures to diagnostics, so `brick_gate.py`
  exits 0 and only prints the row; the pre-registered quality STOP (`phase(rows) AUC <0.8818`) must be enforced by an
  executable post-check parsing the saved gate log/JSON (or a small checked wrapper that refuses a cell record) and
  recording the exact value — not by eyeballing prose.** The plan's gate also should state whether the champion
  baseline row's 0.8818 is the champion's measured AUC minus 0.01 (it is: `0.8918 - 0.01`), and preserve the
  `--extra-mask` declared line/never `--gate-off`.
- **Cell:** `league_run.py --axis bundle --pairs zero_world_phasemask:zero_world --swap --games 2000 --concurrency 12
  --seed 32101 --extra-mask --members zero_world_phasemask=C:/ares/bundles/zero_world_phasemask/models,zero_world=C:/ares/bundles/zero_world/models
  --out C:/ares/tmp/coplan16/phase_mask_cell` is supported by current `league_run.py` (`--extra-mask` added round 15;
  `gate_member` passes `GATE["extra_mask"]` to both gates; candidate/opponent non-model flags equal; both lineage 9).
  Keep no `--gate-off`, fresh out dir, expected ~26-45 min, required both gate lines/net counts/failed 0/swap gap<=5;
  PASS >=52.0 & CI low>50.0, NULL <51.5, band 51.5-52.0 seed 32102 combined 8k >=52.0 & CI low>50.0 are consistent.
- **Stage 5 anchors:** the NETWORK command is concrete (`bundle_vs_network.py --bundle zero_world_phasemask --games 4000
  --seed 18101 --out ...`), save log, baseline 58.6. The champion anchor prose (lines 232-239) is shorthand and needs
  fully executable commands: include `py -3 ml/league_run.py --axis bundle` and explicit `--members
  zero_world_phasemask=C:/ares/bundles/zero_world_phasemask/models,champion_nosell_l5=C:/ares/bundles/champion_nosell_l5/models`
  for forward (`--extra-mask`, seed 0/unseeded as L765) and reverse (`--gate-off` as the declared ruler-side L765
  convention only; champion is candidate in reverse), with the candidate gate never gate-off on Stage 4/confirm; save
  both logs/JSONs, record 0 failed and pooled/direction gap; fresh seed 32110 confirm PASS first; no main/served edit.
  `champion_nosell_l5` path and seed-0/unseeded L765 convention are correct/available.
- **Owner constraints/disk:** self-play `cycle8`/`world_ps0` only; no generation/new corpus/pack; no champion/NETWORK
  data/teacher; no hand-written rules; no Java/layout/model-format change; no model/bundle deletion; no D: writes; C:
  187.6 GiB; temp mix ~20.35 GiB on C: only, deleted after export checks; small run/bundle/log outputs; no owner
  question. Offline GPU not overlapping cell; one cell at a time; VOID vs NO-GO rules appropriate. `world_c8` deletion is
  of the reconstructed temporary mix (inputs live; archive manifest), consistent with retention; never delete input packs.

---

## E. RULE ZERO, deferred alternatives, record and no-silent-no-op table

- **RULE ZERO hand-over is concrete and ranked:** M_truehand on cycle8 (556 identity+summary), v_world_hm value_3 on
  reconstructed world_c8, fresh-signed partial/full all-member mask (cycle7 regeneration/fresh corpus only; inference
  zeroing rejected as not true-mask/provenance-damaging), policy listwise distill via existing `ml/distill.py`, deferred
  Stage 4b recurrence (~50 GB/new corpus, prior low), owner constraint change. `C:/ares/pack/cycle7` is indeed absent;
  `v_c7` metrics data cycle7, so exact all-three mask genuinely needs new corpus/regeneration; inference-zeroing
  diagnostic drops (0.6985→0.6503, 0.7010→0.6148, 0.6988→0.6695) are consistent with L786 and support rejecting it as
  a true-mask test. No endpoint; costs and owner constraints stated.
- **Handover recipe flags to make explicit:** future M_truehand/v_world_hm entries say "4-epoch value recipe seed1"
  and `--drop-hand-all`/`--drop-hand-identity` but should name `--target margin --target-clip 3 --margin-scale 20
  --hidden 512,256 --scale max99 --clip 40 --packed ... --names ...` (train_value default target is `outcome`, not
  margin) before the next plan; they are handover names now, not this plan's code, but keep them executable.
- **Record/table corrections:** (1) `pack_merge` does not refuse existing out (it rmtree's it) and does not write
  top-level kept/games fields; add explicit pre-merge absent guard/input-hash+layout assertions and label-based kept/
  game checks; create `C:/ares/tmp/coplan16` for logs/manifest before redirection; (2) temp disk: actual input total
  20.35 GiB (guard ~22.4 GiB at 1.1), plan's 21.9/24 GiB are conservative; (3) make quality STOP `<0.8818` an
  executable log/JSON post-check rather than prose because lineage mode demotes phase(rows); (4) give full Stage 5
  anchor commands including `--axis bundle` and concrete `--members`; (5) add these guards to the no-silent-no-op
  table plus `train_value` output overwrite pre-check and bundle/out existence refusal; (6) data counts/split/phase
  metrics/weights/gate log baselines verified, correct as written otherwise (including `world_ps0`/`cycle8` PICK counts
  and deployed phase `data=C:/ares/pack/world_c8` rows 357 280/39 762, best_epoch 6, R2 0.5309/AUC 0.9105, dropped 268,
  V2 137 216 nonzero w1 max ~0.1713 mean ~0.00868, appended zero/std1). The plan's "no new instrument code required"
  remains true if the guard/quality checks are implemented as explicit calls/checks rather than silent assumptions.

---

## The one number

**4 248 413** — the reconstructed `world_c8` total rows = `world_ps0` 1 422 675 + `cycle8` 2 825 738; its `PICK_PHASE`
raw 432 000 / kept **397 042** / games **54 000** splits to **357 280 train / 39 762 val** rows (5 401 val games),
matching deployed phase `train_metrics`. The manifest does not store the kept/games counts — verify them from
`PICK_PHASE.lab.npz`, and guard `pack_merge`'s existing-output `rmtree` before trusting the path.

---

## What I sign, and what I refuse

**SIGNED:**

- the true-mask phase critic as the next clean one-brick test on `zero_world` (round-15 value_2 null overclaims nothing;
  phase is an undiluted single brick with the same V2-hand-visible/opponent-public-zeroed asymmetry, verified deployed
  phase has 137 216/137 216 nonzero V2 `w1` entries);
- the verified counts/split/recipe/metrics (world_ps0 1 422 675 / cycle8 2 825 738 / combined 4 248 413 rows; PICK
  397 042 kept / 54 000 games; train 357 280 / val 39 762 / 5 401 val games; deployed phase data world_c8, games 54 000,
  6 epochs, seed 1, best_epoch 6, R2 0.5309, AUC 0.9105, dropped 268, hash 06e9...; current `train_value` supports the
  exact `--types PICK_PHASE --drop-hand-identity` packed command and metrics fields; `--extra-mask` gate/cell hooks and
  gate phase baseline 0.8984 vs champion 0.8918 on 8 000 rows; `zero_world_phasemask` bundle shape/model-path/built_from
  assertions; cell PASS/NULL/band and fixed-ruler anchors in principle; owner constraints, temp-mix disk/retention,
  no generation/Java/main edits, and the RULE ZERO hand-over with deferred all-three and Stage 4b rationale).

**REFUSED / CHANGES BEFORE IMPLEMENTATION (6):**

1. **`pack_merge` safety and manifest verification:** `pack_merge.py` deletes an existing `--out` with `shutil.rmtree`
   and does not refuse `world_c8` as the plan states, and `merge()` checks only `obsSize`; add an explicit absent-output
   guard/refusal (or `--overwrite` refusal in `pack_merge.py` + test) before running, assert both input manifests have
   `obsSize=1282`, `observationHash=bb5a02d3f816b7bb` and matching layout, verify input pack bytes untouched, and compute
   kept `PICK_PHASE` 397 042 / 54 000 games / 5 401 val games by reading the merged `PICK_PHASE.lab.npz` labels (the
   manifest has no kept/games fields). Create `C:/ares/tmp/coplan16` before redirecting logs/archiving manifest; archive
   manifest before deleting only the exact reconstructed `C:/ares/pack/world_c8`.
2. **Stage 2 training/output loud checks:** keep the locked command and required metrics; add explicit pre-checks that
   `C:/ares/runs/zero_world_phasemask/phase_w8_hm` does not already exist (current `train_value` `os.makedirs` would
   overwrite silently, despite the plan's overwrite->VOID line), that `world_c8` merge output/inputs/labels verify, and
   that export checks cover width 1282/[512,256]/791045, `w1` zero on all 536, mean 0/std 1, per-column invariance,
   `dropped_columns=536`, `drop_hand_identity=true`, `drop_hand_all=false`, hash distinct from `06e9...`. Record
   best_epoch/val metrics (deployed phase recipe selects best validation epoch); do not expect exact old hash.
3. **Make the gate quality STOP executable and record it:** because lineage-mode `brick_gate` demotes `phase(rows)`
   failures to diagnostics and prints only a log, add an explicit post-gate check parsing the saved gate output/JSON for
   `phase(rows) AUC <0.8818` (champion 0.8918 - 0.01) and the mandatory gate exit 0 / declared extra-mask line / own
   phase AUC >=0.8630 / mask 536 only via `--extra-mask`; refuse the cell/record quality STOP if below; never use
   `--gate-off` or alter metrics to pass.
4. **Complete Stage 5 anchor commands and bundle/cell checks:** write the full forward/reverse `ml/league_run.py --axis
   bundle` commands with explicit `--members zero_world_phasemask=.../models,champion_nosell_l5=.../models`, seed
   0/unseeded L765 convention, forward `--extra-mask`, reverse declared `--gate-off` only, saved logs/JSONs, 0 failed;
   NETWORK command log; fresh 32110 confirm first; bundle copy/output absence guard, all model-path flags self-contained,
   `built_from.phase` consistency, non-model flag equality/hash checks, no `--gate-off` on Stage 4/confirm; create
   `C:/ares/tmp/coplan16` before cell logs.
5. **No-silent-no-op table and handover flags:** add the pack_merge guard/input-hash/label-kept checks, output
   overwrite refusal, executable phase(rows) quality STOP, exact anchor commands, and full recipe flags for future
   M_truehand/v_world_hm (`--target margin --target-clip 3 --margin-scale 20 --hidden 512,256 --scale max99 --clip 40
   --packed ... --names ...`) so the handover cannot silently train the default `outcome` target; keep Stage 4b deferred
   and hand-over ranked.
6. **Record corrections:** note `pack_merge` manifest lacks kept/games and does not refuse existing out (rmtree), actual
   input/temp size 20.35 GiB (guard ~22.4 GiB at 1.1), no-new-code claim conditional on explicit guards/checks, and
   keep all verified counts/metrics/gate baseline numbers as checked above.
