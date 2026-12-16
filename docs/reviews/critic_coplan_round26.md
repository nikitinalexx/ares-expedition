# Review 57 - round 26: the co-planner's plan (`docs/COPLAN_round26.md`)

Adversarial critic (METHOD 27/28), round 26. Read in full: `docs/COPLAN_round26.md`; `docs/COPLAN_round25.md`;
`docs/reviews/critic_coplan_round25.md`; `docs/LEDGER.md` rows L762-L798; `docs/METHOD.md`; `docs/DESIGN.md`;
`docs/WHAT_IS_TRUE.md`; `docs/NOW.md`; code `ml/train_value.py`, `ml/train_phase.py`, `ml/ares_data.py`,
`ml/pack_dataset.py`, `ml/pack_merge.py`, `ml/decision_audit_common.py`, `ml/decision_value_audit.py`, `ml/brick_gate.py`,
`ml/comparable.py`, `ml/league_run.py`, `ml/bundle_vs_network.py`, `ml/tests/`; Java `ObservationBuilder.java`
(`names`, `scales`, observation score block), `WinPointsService.java`, `DecisionLogs.java` (`finish`), `MlpValueModel.java`,
`OnePlySearch.java`; artifacts `C:/ares/tmp/coplan25/{decision_profile.json,audit_report.json}`,
`C:/ares/bundles/zero_world/{RUN.json,models/*/{model.json,weights.bin},models/policy}`,
`C:/ares/runs/{zero_cycle7/v_c7,zero_cycle8/v_c8,zero_world/v_world}/train_metrics.json`,
`C:/ares/pack/{cycle8,world_ps0}/manifest.json`, `D:/ares/tmp/names_2026-12a.json` (read-only), and read-only counts on the
pack `.lab.npz` labels. No code, plan, ledger, training, generation or cell was edited or run by the critic; this file is
the only write.

**VERDICT: SIGNED WITH CHANGES (Stage 0 read-only preflight may proceed; Stages 1-4 are NOT signed as written until the
blocking changes below are incorporated).** The direction is the right cheap next step after round 25's measured
`AUDIT_TARGET_CUE`: a held-out-game-disjoint pre-screen of a counterfactual score-twin consistency fine-tune on ONE value
member, then gate and a single 4 k A/B-swap cell. The empirical state claims in §1.1 largely check out, including the
game-disjoint 10 % split counts and the heldout row counts. Two things are wrong as written: (i) the plan asserts an
**"exact game-semantics local identity"** for `margin`, but the deployed margin model is trained on a **clipped** target
(`clip(margin/20, -3, 3)`, i.e. flat beyond ±60 margin points) on **7.9 % of cycle8 rows and 20.2 % of world_ps0 rows**,
so a constant ±0.05 twin target is false on those rows and conflicts with the MSE anchor; and (ii) `train_value.py`'s
metrics/config schema and refusal matrix do not cover several locked fields/flags the screen validator claims to require
(and `--target-clip` is hardcoded on the packed path). Those are fixable before the instruments are built; the rest is
precision and honesty.

---

## A. Verified state, split/leakage facts, and arithmetic

All read-only checks below were done by the critic on the actual files.

1. **Held-out split is real and matches the parent validation rows.** Recomputing the deterministic game-hash split
   (`(game.astype(uint64)*0x9E3779B97F4A7C15)>>40; (mixed%1000)<100`) on the pack labels gives exactly:
   - `cycle8`: kept **2 619 207**, held out **262 427** rows, **3 600** held-out games (36 000 games total);
   - `world_ps0`: kept **1 323 716**, held out **132 443** rows, **1 801** held-out games (18 000 games total);
   - total kept **3 942 923**, held out **394 870**; game-id overlap between packs **0**.
   `v_world` `rows_train=3 548 053`, `rows_val=394 870`, `games=54 000`, `data=C:/ares/pack/world_c8`;
   `v_c8` `rows_val=262 427`, `data=C:/ares/pack/cycle8`; `v_c7` data `C:/ares/pack/cycle7`. The counts in §1.1 are thus
   verified: the canonical 10 % validation games were not gradient-trained by `v_world`/`v_c8` (the trainer's
   `train_mask = ~validation`, `permutation = rng.permutation(train_idx)`, and `stats_idx` sampled from `train_idx`;
   `init_from` overrides mean/std from the source). Parent `best_epoch=1` is confirmed in all three `train_metrics.json`.
   Because `train_metrics.json` does not record `val_fraction`, record the code/formula/count proof in preflight rather than
   claiming a recorded field.
2. **Target/feature arithmetic is consistent in the unscaled sense.** Java `DecisionLogs.finish` labels
   `margin = countWinPoints(me, game) - countWinPoints(other, game)`; `ObservationBuilder` columns 727/728 are
   `countWinPoints(player, game)` and `countWinPoints(opponent, game)` (raw scale 1, names verified:
   `score:my_winning_points` / `score:opponent_winning_points`). `train_value.py` trains `y = clip(margin/20, -3, 3)`
   and the Java/numpy forward returns the raw model output = margin/20 units. Therefore +1 own VP corresponds to **+0.05
   output units** (not +1.0), and the plan's `delta_own_scaled=+1/margin_scale=+0.05`,
   `delta_op_scaled=-1/margin_scale=-0.05` is arithmetically right. `--drop-prefix cards:in_my_hand_` drops 268 columns at
   729..996 (`hand_mask_columns` verifies this), so it does not touch 727/728. `decision_audit_common.load_value_model` is
   torch-free and checks obs 1282, hidden [512,256], clip 40, weightsCount 791045, observationHash `bb5a02d3f816b7bb`, and
   weights SHA; basenames enforce the parent hashes; candidate basename `v_cue_twin` is not in the expected map, so the
   screen must explicitly validate candidate metadata/hash/SHA. All five parent models' metadata and `weights.bin` SHA-256
   were rechecked correct.
3. **Parent/pack provenance verified.** `zero_world/RUN.json` has the exact 16 flags claimed, `commit=fb944acb`, policy 14
   head dirs; `cycle8` manifest is generator `zero_cycle7` (`AGENT:AGENT_V2:1`, noSwap, sell=false); `world_ps0` is
   generator `zero_cycle8` (`AGENT:AGENT`, phase profile PS-0, sell=false); both `source` start `C:/ares/spl/`, obs 1282,
   hash `bb5a02d3f816b7bb`, `SELL_CARDS` absent, 12 present types. `C:/ares/pack/served_net1282`,
   `C:/ares/bundles/2026-12-12_ach1282/models`, and `C:/ares/bundles/champion_nosell_l5/models` exist (gate/ruler only).
   Free C: at review is ~187.1 GiB. `D:/ares/tmp/names_2026-12a.json` is 1282 names with 727/728 exact; scales verified
   (mc 393, mc_income 121, plants 83, heat 200, score raw 1, milestones 1).
4. **Round-25 artifacts match §1.1.** `decision_profile.json`: games 200, seed 45100, threads 14, totalMenus 138 571,
   otherMenus 71, countGe2Menus 97 324, searchPublishedMenus/directPathMenus 87 287/10 037, ranked/unranked
   87 287/10 037, noFinite 0, singleFinite 453, all error counters 0; Gate C clean. `audit_report.json`: verdict
   `AUDIT_TARGET_CUE`, target `score_my_points`; Gate A1 own-VP cycle8 +0.24733 CI[+0.24542,+0.24925], world_ps0
   +0.23881 CI[+0.23669,+0.24094], per-model values and op-P ones match; Gate A2 none; Gate B top-5 values match
   (headroom 143.875 / 55.975 / 41.08 / 28.895 / 9.345); Gate C clean; calibration cycle8 R2 .6179 AUC .8998 slope 1.096
   pred 2.791/actual 2.155 RMSE 21.07, world_ps0 R2 .5835 AUC .9140 slope 1.282 pred 4.602/actual 4.075 RMSE 29.73.
   Note the audit's own derivative was measured on **all kept rows** sampled (not heldout), while the new screen will
   sample heldout only; parent derivatives on the screen's heldout sample may differ slightly from the audit's numbers.
5. **`train_value.py` actual capabilities checked.** It already has `--packed` (comma list), `--init-from`, `--val-fraction`,
   `--drop-prefix`, `--target margin`, `--margin-scale`, `--target-clip`, `--hidden`, `--scale`, `--clip`, `--epochs`,
   `--batch`, `--lr`, `--weight-decay`, `--seed`, `--rows-per-game`, `--device`; `fit_value` has no `cue_twin` arg today and
   `main` has no `--cue-twins`/`--cue-twin-weight`, so those are properly new code. `fit_value`'s `init_from` copies all
   weights and the source `mean/std`/clip, preserving the `value_mlp` layout and export; `export_check` compares numpy vs
   torch on validation reference rows. **Two concrete code traps:** `train_value.py` line 1383 hardcodes
   `np.clip(pool["margin"] / args.margin_scale, -3.0, 3.0)` on the packed path, ignoring `args.target_clip` (the global
   `TARGET_CLIP` is only used by `fit_stream`), and `metrics["config"]` currently records only batch/epochs/lr/optimizer/
   momentum/weight_decay/seed/rows_per_game/games_limit/include_afterstates/scale/clip — not `target_clip`, `margin_scale`,
   `val_fraction`, `drop_prefix`, or hand-drop flags. `load_exported_value` does not verify `weights.bin` against
   `model.json.weightsSha256`/metadata.
6. **Gate/cell tooling checked.** `comparable.check` in lineage mode requires policy laps == `--lineage-cycle` (9 matches
   `zero_world`'s unchanged policy chain), 3 distinct value corpora (candidate `data="cycle8,world_ps0"` is distinct from
   `cycle7` and `cycle8`), `dropped_columns==268`, effective volume 54 000 >= 18 000, `val_r2>0` sanity, phase/mulligan
   masks; all expected to pass if the candidate trains sanely. `brick_gate.py` accepts the locked command and flags;
   `league_run.py`'s `--axis bundle --pairs a:b --swap --games 2000 --members ...` produces two direction files and
   `check_swap_pair` computes `a_forward` from `a-vs-b.json` and `1 - aScore` from `b-vs-a.json` with a 5-point direction
   gap guard; `--games 2000` per direction = 4 000 pooled. `bundle_vs_network.py` supports `--opponent RANDOM`,
   `--games 200`, `--seed`, `--out`, and expects candidate model paths in RUN.json. It **overwrites** an existing `--out`
   rather than refusing it, and the plan's RANDOM command does not pin `--seed`.

---

## B. Scientific judgment and owner constraints

1. **Acceptable primary, with honest framing required.** The plan uses only the two zero-lineage self-play packs, writes
   C: only, makes no Java/engine/layout/model-format/deployed-flag change, preserves pure-Java inference, runs no
   generation/training during a cell, does not use `--gate-off`/`--extra-mask`, keeps `served_net1282`/champion models
   only as gate/ruler in Stage 3/4 (never teacher/corpus), keeps a 6 h box, and hands every rejection/null to named RULE
   ZERO attempts (no audit-only round, no closure endpoint). The twin loss is an **offline training regularizer on a
   deployed learned MLP**, not a hand-written deployed rule; that is compatible with the owner constraint, but it must be
   stated plainly in §1.2/§4/§5 and in the screen output: **it adds no new games, no teacher, no corpus, and no new
   observational information; it adds a hand-specified counterfactual sensitivity prior to the same 54 000-game corpus.**
   The audit finding that motivated it was in-sample on at least one member, and §1.3 already labels the play-gain prior
   low-moderate; keep that language and do not describe this as "new data" or as proof of live-search mispricing.
2. **The "exact game-semantics local identity" wording is false for the trained target and must be corrected (blocking
   combined with C.1).** Even for unclipped margin, the identity `M(x+e_own)=M(x)+1` is a counterfactual modeling
   assumption holding the continuation fixed; it is off the manifold of legal states (the round-25 audit itself disclosed
   that current VP is redundant with TR/cards/milestones/awards and the perturbation is off-manifold). For the actual
   training target `clip(margin/20,-3,3)`, the model is trained to be **flat** beyond ±60 margin points. Measured on kept
   rows at review: **7.89 % of cycle8 rows and 20.19 % of world_ps0 rows have |margin| >= 60**. A constant twin target of
   +0.05/-0.05 in output units on those rows directly conflicts with the MSE anchor (whose target derivative is 0 there;
   the clipped-target derivative is `(clip(m-1)-clip(m))/20` / `(clip(m+1)-clip(m))/20`). The plan must either:
   - compute the twin target **per row as the derivative of the clipped target** (in output units,
     `delta_own_row=(clip(m+1,-60,60)-clip(m,-60,60))/20`, `delta_op_row=(clip(m-1,-60,60)-clip(m,-60,60))/20`), and
     justify the bar band against the resulting expected mean (≈0.92 on cycle8, ≈0.80 on world_ps0 before model error;
     the [0.75,1.25] band may then be tight on world_ps0 and must be pre-registered with that expected value), or
   - keep the constant ±0.05 but explicitly restrict the twin term to rows where the clipped target is not saturated
     (e.g. `|margin| <= (target_clip-1)*margin_scale`, and near-boundary rows only where the clipped derivative is
     ±0.05), report the excluded fraction, and **rename** the identity as an unclipped-margin sensitivity prior rather than
     an exact game identity;
   - or explicitly declare a different, unclipped target objective (new plan; not this one).
   Also state explicitly that the identity is not a claim that the observational model's continuation changes, and that
   the audit's +1 VP derivative measured on all rows is not the live symmetric search score. Do not call the loss an
   "exact game-semantics local identity" anywhere in §1.2 or the output schema.
3. **Primary creates a real mechanism, but it is still same-corpus.** The counterfactual derivative constraint is a real
   mechanism aimed at a measured function-sensitivity defect and the held-out screen is a genuine cheap falsifier; that
   is why the direction can be signed after the changes. The owner's same-data skepticism is respected only if the plan
   discloses the same-corpus/offline-regularizer nature and keeps the low-moderate play prior, pre-registered bars, and
   RULE ZERO handover.

---

## C. Blocking defects in the locked design/instruments

### C.1 Twin target / clipped target / semantics (blocking; ties B.2)

As measured above, the packed-path label is `clip(margin/20, -3, 3)` on 100 % of rows, with 7.89 % (cycle8) / 20.19 %
(world_ps0) of kept rows at `|margin| >= 60`. The plan's §1.2 identity and §3.2a loss `((f(x+e727)-f(x)-0.05)^2) +
((f(x+e728)-f(x)+0.05)^2)` is **not** the derivative of the trained target on those rows, and weight 50 makes that
conflict material (a twin loss of 0.0029 per row initially × 50 ≈ 0.145, comparable to a meaningful fraction of the MSE
anchor; the allowed R2 drop -0.010 corresponds to only ~0.029 MSE on the parent constant 2.897). Fix per B.2: clip-aware
per-row twin targets or a pre-registered saturated-row exclusion, update the `cue_twins` metrics object to record the exact
formula/policy and excluded fraction, add a unit test for the ±60 boundary (m=59,60,61,-59,-60,-61), and state the
assumption/units honestly. Keep `delta_scaled_own=+0.05` only where the clipped target is linear. The arithmetic of
`margin_scale=20` and raw columns 727/728 is otherwise confirmed correct.

### C.2 `train_value.py` metric/config schema, hardcoded target clip, and preflight validation (blocking)

1. `train_metrics.json` `config` does not currently record `target_clip`, `margin_scale`, `val_fraction`, `drop_prefix`
   (nor `drop_hand_identity`/`drop_hand_all`). The plan's §3.2b validator says it validates all of those locked fields,
   but §3.2a only promises adding `cue_twins`/`cue_twin_weight` to `config` and a `cue_twins` object. **Pin the exact
   schema**: add these keys to `config` (or to an explicit `locked_config` object) and to `cue_twins`, with tests for
   truth-table mismatches; otherwise "locked exact validator" cannot be implemented as written. Keep legacy behavior
   bit-identical when `--cue-twins` is off except for the documented new config keys (or make new keys conditional and
   state that in tests).
2. `--target-clip` is a silent no-op on the packed path (line 1383 hardcodes `-3.0, 3.0`). Either wire `TARGET_CLIP` into
   that line (default 3.0 preserves current outputs) or loudly refuse `--target-clip != 3.0` under `--cue-twins` and
   record/validate `target_clip=3.0`; test both default bit-identity and refusal. Do not claim the locked run's
   `--target-clip 3.0` was verified by the trainer if the flag does nothing for other values.
3. `load_exported_value` does not verify `weights.bin` against `model.json.weightsSha256` / kind / obsSize / hidden / clip /
   observationHash / weightsCount. Under `--cue-twins`, perform this metadata and SHA validation **before**
   `os.makedirs(args.out)` (and require exact locked parent `value_3` path and expected weightsSha for the locked run, or
   record `init_from` path/SHA and let the screen enforce both; remove the question mark in §3.2a). Record the source SHA
   and test corrupted/mismatched init-from refusal before output creation.

### C.3 Loud refusal matrix gaps and output/lifecycle (blocking per METHOD 4)

1. **`--train-columns` interaction is unhandled.** If `--train-columns` is passed with `--cue-twins`, existing `fit_value`
   freezes/projects every undeclared column; if 727/728 are not selected, the twin gradient is projected away and the
   run is a silent no-op (and if they are selected, it is a different intervention than the locked design). Explicitly
   refuse `--train-columns` with `--cue-twins` (or define and test support, including column membership and frozen-delta);
   include it in the refusal matrix.
2. Disallow every other combination that can silently change/no-op the locked treatment: refuse existing `--out` for the
   `--cue-twins` run (currently `os.makedirs(args.out, exist_ok=True)` reuses stale outputs), validate names length/indices
   and compute the drop set **before** `os.makedirs`, refuse `drop_hand_identity`/`drop_hand_all` if they would alter the
   lock (or validate their counts), and require the exact locked `--packed` pair/order and `--names` path (or validate
   metrics exact in the screen; the plan currently says "requires `--packed` path contains both ... exact pair order" —
   pin whether trainer refuses other packs or only records them; a flag/argument that cannot be checked must fail loudly).
   Also define what happens if training crashes after creating `out`: a partial `v_cue_twin` must not be silently reused;
   archive/remove only the newly created partial output before an identical-config VOID rerun (never touch parent/frozen
   bundles).
3. Ensure all validation occurs before any filesystem write/output-dir creation, with tests asserting the output path
   stays absent on every refusal class (the plan's `test_cue_twin_train.py` covers most but add these cases).

### C.4 Screen verdict/VOID ambiguity and candidate-identity check (blocking correctness)

§3.2c puts "liveness/validity" (including candidate trio derivative shift ≥ ±0.10, "candidate predictions not identical
to parent", finite output) inside **bar 1 of the GO bars**, then says **VOID** is any liveness/sample error while
**FILTER_REJECT** is any substantive bar 1-4 failure. These conflict: a valid trained candidate whose predictions are
identical to the parent, or whose trio shift is < 0.10, is a measured failure of the treatment, not an instrument VOID.
Separate:
- **VOID (exit 1, no valid report):** schema/hash/model-metadata/names/pack/heldout/sample/sampling-count/finite-input/
  output-write/atomicity/internal consistency errors, missing/insufficient sample structure, failed schema bootstrap;
- **FILTER_REJECT (exit 3, valid report written):** all substantive candidate-checks and bars, including candidate not
  identical to parent (positive learning/change check in the substantive gate) and trio-shift liveness bar 1 if retained.
State exact condition ids and precedence, and add boundary/verdict tests. Also require explicit expected parent tree
hashes (not just weights SHA) in `validate_parent_models`, and candidate weightsSha differs from all known zero_world
hashes, not only parent value_3.

### C.5 Screen fit scope, sampling, bootstraps, and power (required; mostly precision)

1. **Fit scope disclosure:** the fit comparison uses the 10 cue types (400 rows/type = 4 000 rows/pack, 8 000 pooled) and
   excludes `PICK_PHASE`/`MULLIGAN` (and absent `SELL_CARDS`); state that explicitly in `fit`/`power_disclosure`, because
   those two types use the dedicated phase/mulligan critics and the sample is not the full validation distribution. The
   sampling itself is feasible: heldout counts per cue type are all >= 3 600 (cycle8) and >= 1 801 (world_ps0), so 400 per
   type/pack is achievable with seed 46110; record per-type heldout counts and exact 4000/pack totals.
2. **Held-out proof and formula:** `cue_twin_common.heldout_mask` must exactly reproduce
   `train_phase.is_validation_game`, including `np.uint64` multiplication/shift overflow for game ids with the high bit
   set; test against fixture arrays including boundary hash values and assert all sampled rows satisfy it and cross-pack
   game ids are disjoint. Record parent `rows_val` proof as counts + formula + code (not a nonexistent recorded
   `val_fraction`). Note the parents' `best_epoch=1` was selected on these same validation rows, so the heldout screen is
   conservative for the candidate only if candidate uses fixed epoch 1 with no early-stop choice; state that.
3. **Bootstrap exactness:** pin whether an `insufficient_rows` (pack,cue) consumes the cue RNG draw or is skipped (the
   plan says one rng stream in locked order but not this case), pin the exact cluster-sufficient-statistic formula for
   `delta_R2`, and require non-zero/non-degenerate SST/AUC classes; include a deterministic fixture test for every cue
   ordering/series. For the trio bar, either add the pooled ensemble `delta_R2` CI low bound (and report its point/CI)
   or explicitly disclose why only the member has a CI; report AUC delta without CI as disclosed. Include a
   `power_disclosure` with sample sizes/game clusters (~3 500-3 800) and the pre-registered arbitrary thresholds.
4. **A2 safety mapping:** spell out parent series for member (`parent_value_3`) vs trio (`parent_trio`), candidate series
   (`candidate_value_3`, `candidate_trio`), the same eligible rows/status, and `set(cand_fires) <= set(parent_fires)` for
   each; include insufficient cues as non-firing and report all means/CIs. Bar 4 is otherwise the right use of the
   round-25 rule.

### C.6 Minor bug/path/ops fixes (required, non-blocking individually)

1. **Typo/contradiction in Stage 3.1:** it names `C:/ares/runs/coplan26/build_bundle.py` then says the script is
   `C:/ares/tmp/coplan26/build_bundle.py`; pin the single tmp path and ensure the script refuses an existing
   `zero_world_cue_twin` destination, never deletes a pre-existing bundle, verifies candidate value_3 tree/hash equals the
   run dir, asserts zero_world pre/post tree hash and `RUN.json` untouched, and checks the screen verdict is GO before
   building.
2. **RANDOM sanity reproducibility/out refusal:** `bundle_vs_network.py` has no existing-`--out` refusal and the plan's
   RANDOM commands omit `--seed`. Add explicit pre-existence checks (or a small wrapper refusal) and pin seeds for base
   and candidate (distinct fresh seeds, recorded), while keeping the stated bars (`aScore >= base-0.05` and `>=0.95`,
   `failedGames=0`, net counts `[3]`, exit 0). Keep the 200-game RANDOM sanity sequential before the 4 k cell.
3. **Cell/confirm/anchor commands verified consistent:** `p = 0.5*(aScore_forward + (1-aScore_reverse))` matches
   `league_run.check_swap_pair`; `--games 2000` per direction = 4 000 pooled; PASS ≥ 0.520 with 95 % CI low > 0.500,
   NULL < 0.515, 0.515-0.520 or CI-low ≤ 0.500 INCONCLUSIVE is internally consistent (normal CI at p=0.52 is already
   >0.50); confirm seed 45104 only after PASS, anchors 45105/45106 report-only; note the champion-bricks anchor command
   is 2 000/direction, not the L765 4 000/direction unless time permits 4 000 (plan already says record honestly).
4. Keep the two frozen-dir tests excluded from execution and all new tests on cleaned non-frozen temp paths; list all new
   test suites in the pre-use gate; keep 6 h box and hand off rather than compress tests; no model/bundle deletion; no D:
   writes; no main push/served edits; no `--gate-off`/`--extra-mask`.

---

## D. What the plan gets right

- Correct target (`AUDIT_TARGET_CUE: score_my_points`), correct selection of the member with the lowest own-VP derivative
  in both audit packs (`value_3`), correct isolation of one brick, correct zero-lineage pack choice, and correct
  held-out-game-disjoint screen on the canonical 10 % games whose counts/row totals were verified.
- Correct arithmetic of raw score-column perturbations (+1 raw at 727/728), model margin-scale units (+0.05 output units
  per VP), torch-free analyzer (no `critic_probe`/`train_value` imports), exact 32-cue table/real-unit deltas reproduction,
  game-clustered ratio bootstrap seeds/B=4000, and A2 safety reuse.
- Correct loud-validation philosophy (flags fail before output creation, screen refuses existing out/log/meta, atomic
  JSON, schema/hash/metadata validation, no silent no-op, tests for every refusal class), correct screen-before-bundle
  filter, correct brick-gate command with no bypass flags, correct swap cell and confirm-only-after-PASS discipline, and
  correct RULE ZERO handover (trio-wide twin repair, residual-target model with exact score addition, type-focused pilots,
  constraint-change proposal; never an endpoint, no second audit-only round).
- Honest disclosure of in-sample audit limits, low-moderate play prior, and C:-only/retention/ops constraints.

---

## E. Required changes before Stage 1+ implementation (blocking unless marked)

1. **Fix twin-target semantics and clip mismatch (blocking; C.1/B.2).** Make the twin target clip-aware per row
   (`clip(m±1,-60,60)-clip(m,-60,60)` in margin/20 units) or pre-register a saturated-row exclusion (`|margin| >= 60`)
   with periodic-boundary rules; record the policy/fractions in `cue_twins`; update tests at m=±59/60/61; rewrite §1.2 so
   the identity is an unclipped-margin counterfactual sensitivity **assumption** (off-manifold, continuation fixed), not
   an exact game-semantics identity; justify the [0.75,1.25]/CI bars against the clipped target's expected average
   (cycle8 ~0.92, world_ps0 ~0.80 before model error) or state the explicit choice.
2. **Pin `train_metrics.json` schema and fix `--target-clip` (blocking; C.2).** Add/lock `target_clip`, `margin_scale`,
   `val_fraction`, `drop_prefix` (and hand-drop fields) to `config`/`cue_twins` and test every mismatch; wire `TARGET_CLIP`
   into line 1383 or refuse non-3.0 with `--cue-twins`; validate `--init-from` metadata + recomputed `weights.bin` SHA
   (and exact parent path/hash for the locked run) before `os.makedirs`; remove the §3.2a question mark; add corruption
   tests before output creation.
3. **Complete the loud refusal matrix/output lifecycle (blocking; C.3).** Refuse `--train-columns` with `--cue-twins`
   (unless explicitly supported and tested for 727/728 projection), existing `--out`, names/drop-set computation before
   `os.makedirs`, and all conflicting flags; pin locked `--packed` pair/order/names validation; test no output path is
   created on any refusal; define cleanup/archival of a newly created partial run dir on VOID/rerun.
4. **Resolve screen VOID vs FILTER_REJECT (blocking; C.4).** Separate validity/VOID checks from substantive bars; put
   "candidate predictions differ from parent" and trio-shift liveness in the substantive FILTER_REJECT domain; pin exact
   condition ids/precedence/exit mapping and boundary tests; require all expected parent tree hashes in the screen and
   candidate SHA differs from all known zero_world hashes.
5. **Pin screen sampling/fit/bootstraps/power (required; C.5).** Disclose fit is on the 10 cue types (4 000 rows/pack,
   8 000 pooled, phase/mulligan excluded); pin heldout mask exactness incl. uint64 high-bit tests and per-type heldout
   counts; pin RNG consumption for insufficient cues and exact cluster R2 formulas; add ensemble pooled delta-R2 CI (or
   explicit disclosure); define A2 parent/candidate series cleanly; include a concrete power disclosure.
6. **Fix ops/path/preflight details (required; C.6).** Correct the `build_bundle.py` path typo, pin bundle absence/
   zero_world untouched/candidate tree assertions and GO-gated build; add RANDOM seeds and external out-existence refusal;
   keep the verified commands/seeds/bars and pre-use gate; keep frozen-dir exclusions and regression suites; keep C:-only,
   no deletion, no D: writes, no main push/served edits, no `--gate-off`/`--extra-mask`, one cell at a time, no training/
   generation during the cell.

## The one number

**The arithmetic of the twin is right (+1 raw score point = +0.05 model output units; cols 727/728 are raw
`countWinPoints`; `margin` uses the same service; heldout split counts 262 427 + 132 443 = 394 870 equal `v_world`
`rows_val` and 262 427 equals `v_c8` `rows_val`, with 0 cross-pack game overlap) — but the target is clipped at ±60
margin points on 7.89 % of cycle8 and 20.19 % of world_ps0 kept rows, so a constant ±0.05 twin target is not the
derivative of the trained label there and §1.2's "exact game-semantics local identity" must be corrected before Stage 1.**
