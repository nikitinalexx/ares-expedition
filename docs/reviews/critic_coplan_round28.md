# Review 59 - round 28: the co-planner's plan (`docs/COPLAN_round28.md`)

Adversarial critic (METHOD 27/28), round 28. Read in full: `docs/COPLAN_round28.md`; `docs/COPLAN_round27.md`;
`docs/reviews/critic_coplan_round27.md`; `docs/LEDGER.md` rows L762-L800; `docs/METHOD.md`; `docs/DESIGN.md`;
`src/main/java/com/terraforming/ares/services/agent/{MlpValueModel,OnePlySearch,ObservationBuilder}.java`;
`src/test/java/.../{ValueBatchParityTest,CriticHandBlindnessTest,ProcfileConfigTest}.java`; `ml/train_value.py`,
`ml/value_rows.py`, `ml/common_pack_score.py`, `ml/critic_probe.py`, `ml/value_oracle.py`, `ml/value_calibration.py`,
`ml/decision_audit_common.py`, frozen helpers `ml/cue_twin_common.py`, `ml/cue_twin_screen.py`,
`ml/cue_preserve_common.py`, `ml/cue_preserve_screen.py`, `ml/comparable.py`, `ml/brick_gate.py`, `ml/league_run.py`,
`ml/bundle_vs_network.py`, `ml/decision_profile_collect.py`, `ml/ares_data.py`; manifests of `C:/ares/pack/cycle8`,
`C:/ares/pack/world_ps0`, `C:/ares/pack/served_net1282`, `C:/ares/bundles/zero_world/RUN.json` and its model metadata,
round-27 candidate/report artifacts (`C:/ares/runs/coplan27/v_cue_preserve/train_metrics.json`,
`C:/ares/tmp/coplan27/cue_preserve_pilot.json`, `C:/ares/tmp/coplan27/*random*.json`, cell JSONs). No code, plan, ledger,
model, bundle, template or cell was edited or run by the critic; this file is the only write.

**VERDICT: SIGNED WITH CHANGES (Stage 0 read-only preflight may proceed; Stages 1-4 are NOT signed as written until the
blocking changes below are incorporated).** The residual-target value trio with exact score-difference addition is a
coherent, cheap, falsifiable same-data mechanism change in pure-Java inference, the state/hash/count facts largely check
out, and the direction is appropriately paired with a held-out screen and one locked 4 k cell. However the plan contains
several concrete implementation traps and schema/ops contradictions: (i) the liveness probe's validator call contradicts
its 20-game command; (ii) the trainer's `reference.json` inputs would be taken from the drop-masked `val` view and zero the
score columns; (iii) the trainer refusal list is ambiguous/omits a behavior-changing flag (`--stats`); (iv) the metrics
history/schema statements are factually wrong or under-specified; (v) the screen's `V_*` count/ids, per-slot fit/residual
formulas and report nesting are under-specified; (vi) the Java loader does not require score-column weight zeroing, and
other Python loaders would silently score residual models raw. All are fixable before instruments are built.

---

## A. Verified state, artifacts, arithmetic and tooling

1. **Repository / bundle / frozen state verified read-only.** HEAD is `c72992c5`; pre-existing dirty items are `M
   ml/gen_corpus.py`, deleted `src/test/.../TerraformingWindowUnitsTest.java`, and untracked historical docs plus
   `docs/COPLAN_round28.md`; no other worktree changes. `C:/ares/bundles/zero_world/RUN.json` has the exact 16 flags (12
   non-model + 4 model-path flags), `commit="fb944acb"`, `built_from.value` = cycle7/cycle8/world_c8, `lineage.cycle=9`
   (same `zero` cycle as the round-27 candidate), policy 14 heads. `value_1/2/3`, `phase`, `mulligan` metadata is
   `kind=value_mlp`, v1, obsSize 1282, hidden `[512,256]`, clip 40.0, weightsCount 791045, hash
   `bb5a02d3f816b7bb`, with weights SHA exactly the five in §1.1 (`0fe15677...`, `18b3bf4b...`, `7fe7c243...`,
   `06e9bd82...`, `6c830503...`). `zero_world` value games are 36 000/36 000/54 000; `effective_volume` is
   36 000/36 000/54 000. `C:/ares/bundles/champion_nosell_l5/models` (`lineage.cycle=5`) and
   `C:/ares/bundles/2026-12-12_ach1282/models` exist and are 1282-wide; `served_net1282` exists with no `SELL_CARDS`.
2. **Packs / names / disk verified.** `cycle8` manifest: obsSize 1282, hash `bb5a02d3f816b7bb`, rows 2 825 738,
   source **`C:/ares/spl/cycle8`** (lowercase on disk; plan's `C:/ARES/SPL/` is case-mismatched); `world_ps0`: obsSize
   1282, same hash, rows 1 422 675, source **`C:/ares/spl/world_ps0`**. No `SELL_CARDS` type; `SELL_CARDS_LAST_ROUND`
   present. `D:/ares/tmp/names_2026-12a.json` is 1282 names; `[727]=score:my_winning_points`,
   `[728]=score:opponent_winning_points`; manifest layout contains `layout 2026-12a`. Sample packed rows in both packs
   show columns 727/728 are exact integer `countWinPoints` values in float16 (non-integer count 0; max observed 196), so
   `score_diff = raw[:,727]-raw[:,728]` is exact after f16→float promotion. `C:/ares/tmp/coplan28`,
   `C:/ares/runs/coplan28`, `C:/ares/bundles/zero_world_residual` are absent; frozen `coplan27`,
   `runs/coplan27/v_cue_preserve`, `zero_world_cue_preserve` exist. Free C: 187.8 GiB > 180.
3. **Round-27 result verified.** `C:/ares/tmp/coplan27/cue_preserve_pilot.json` is `CUE_PRESERVE_GO`/0 with all 19
   conditions true (own +0.817/+0.765, op -0.825/-0.769, max A2 delta .082/.084, no fires; fit dR2 +0.0075 member /
   +0.0041 trio); candidate SHA `5cbcd053...`; round-26 candidate SHA `4ccff5c8...`. RANDOM base/candidate JSONs are
   99.5 %/100 %, failed 0; the 4 k cell JSONs pool to 49.85 % (0.496 forward, 0.501 reverse-read), guard pass. The plan's
   §1.1/§1.2 citations match.
4. **Observation / score semantics verified.** `ObservationBuilder.build` writes
   `winPointsService.countWinPoints(player,game)` and `countWinPoints(opponent,game)` raw at columns 727/728; scales()
   gives 1.0 after the kept-column prefix. `DecisionLogsTest` asserts `row.margin == mine - theirs` using
   `countWinPoints`, so the pack `margin` label is exactly the final own-minus-opponent winning-points difference.
   `buildPublic` preserves the score columns from the opponent's perspective (swapped), so in `OnePlySearch`
   `symmetricScore(mine, buildPublic(opponent))` with `opponentWeight=1` gives derivative +1 margin pt per own point to
   the symmetric logit (S_mine - (-S_mine))/2 = S_mine. The residual skip therefore works through both `logit` and the
   batch path if wired, and is inert across candidates of a menu that share the same current score difference.
5. **Java/Python contract verified.** `MlpValueModel.load` currently accepts only `kind=="value_mlp"`, v1, checks
   obsSize against `ObservationBuilder.size()` (1282), weights SHA/length, finite weights/std, and reference logits
   within 5e-3. `logit` and `batchLogits` compute identical arithmetic order (ValueBatchParityTest asserts bit equality);
   `value()` wraps logit. `OnePlySearch` consumes only `logit`/`batchLogits` (`.logit`/`batchLogits`/`meanLogit`), so a
   residual addition inside `MlpValueModel` reaches every live consumer without touching `OnePlySearch`. `train_value.py`
   trains `ValueNet` on `pool["margin"]/20` clipped, exports `model.json` with the legacy 8 keys, writes `history.json`
   from the epoch list (4 rows when `--epochs 4`), and `comparable.metrics`/`brick_gate` gate masks only by
   `dropped_columns == 268` (or `--extra-mask` >268); they do not read model kind/residual metadata.
6. **Known traps in the existing trainer confirmed.**
   - `load_packed` currently computes `score` through `PackedObs` after constructing the view with `drop_columns`; if
     727/728 are added to `drop_columns`, the existing `score` computation would read zeros. The plan's requirement to
     read raw source f16 arrays before masking is necessary, not optional.
   - `main` calls `os.makedirs(args.out, exist_ok=True)` at line 1601, before the names/drop/score-column block at
     lines 1664-1680; every residual refusal must explicitly run before makedirs and leave `--out` absent.
   - `val = pool["obs"][split]` at line 1741 is a `PackedObs` view whose drop columns (including 727/728 under the
     residual mask) are zeroed; `reference.json` built from `val[sample]` would not be raw input for the residual kind.
   - `train_value.py` argparse exposes `--stats {random,head}` (default random). `--stats head` changes mean/std
     statistics and therefore the model, yet the plan's refusal matrix does not lock it.
   - `ml/cue_twin_common.py` has 12 `V_*` ids: `V_candidate_model` and `V_candidate_weights_distinct_known` are separate;
     the plan's `V_candidate_models` collapses them while still saying 12.
   - `decision_audit_common.validate_profile(doc, check_liveness=True)` by default enforces `games==200`,
     `seed==45100`, `threads==14` and menu floors; the plan's liveness probe runs `--games 20 --seed 48100`.

---

## B. Scientific judgment, mechanism scope, owner constraints and prior

1. **Direction is acceptable after the blocking fixes.** It adds no games, teacher, corpus, external opponent,
   observation layout or deployed hand rule; it uses only the two zero-lineage packs; writes C: only; changes pure-Java
   inference for a model kind only (no ND4J/DL4J/CUDA, no served bundle/flag change); pre-registers a held-out
   game-disjoint screen, gate, liveness, RANDOM sanity and one 4 k pooled swap cell; keeps every closure named under
   RULE ZERO. The fixed residual skip is a model-architecture identity, not a learned hand-written decision rule; the
   coefficient 1/20 is a unit conversion, not tuned.
2. **Honest limits the plan must state more sharply.**
   - Exact score-difference addition only changes relative ranking among candidate afterstates that differ in current
     `ownPoints - oppPoints` (immediate TR/points/milestone/placement/blue/end-game effects). For the many menus whose
     candidates all share the same current score, the added term cancels exactly; any live change there comes from the
     retrained residual network weights, not from the skip. The plan should say this plainly rather than imply the skip
     itself re-ranks all candidate menus.
   - The screen's `S_preserve_A2_trio_delta <= 0.50` bound was calibrated against a warm-started round-27 candidate
     whose max delta was 0.084; for three from-scratch members (one trained on 18 000 world games against a 36 000-game
     parent slot) it is a strict, untested bar. The plan's "screen GO prior moderate-to-good" should be lowered/qualified
     for A2 preservation; a FILTER_REJECT on A2 is a finding about this from-scratch recipe, not evidence that residual
     scoring fails.
   - Residual target clipping at `M-S = ±60` plus unclipped inference addition means absolute predictions can exceed
     ±3 on saturated final margins (observed saturated `|margin|>=60` fraction ~7.9 % cycle8 / ~21.2 % world_ps0 in
     sampled pack rows; `|M-S|>=60` ~4.9 %/~13.1 %). Screen/parent fit bars use clipped `margin/20` targets, so the
     screen must report saturated vs unsaturated fit split; otherwise a FILTER_REJECT could be a clipping artifact.
   - Same-data/no-new-information honesty remains correct; owner skepticism is warranted and the plan already labels the
     play-gain prior low-to-moderate and names the type-focused `SELL_CARDS_LAST_ROUND` outcome-validated pilot first.
3. **RULE ZERO satisfied in form.** Every outcome branch (`FILTER_REJECT`, `GO`+build/gate fail, `NULL`/`INCONCLUSIVE`,
   `confirm` fail, `PASS`) names next attempts; none presents "closed" as an endpoint. The plan's alternative ranking
   and the fallback `SellLastRoundDiagnostic` specification are honest that no teacherless sale training run is licensed.

---

## C. Blocking defects and required precision

### C.1 Liveness probe contradicts `validate_profile` and the absent-log list (blocking)

- `residual_liveness.py` is specified to call `decision_audit_common.validate_profile` on both 20-game profiles, but
  `validate_profile` defaults to `check_liveness=True`, which refuses any document whose `games != 200`, `seed != 45100`,
  `threads != 14`, or whose menu floors are below the 200-game floors. The locked command uses `--games 20 --seed 48100`.
- Required: call `validate_profile(doc, check_liveness=False)` and add explicit liveness checks for `games==20`,
  `seed==48100`, `threads==14`, structural keys, zero error counters (`policyArgmaxMissing`, `invalidChoiceErrors`,
  `missingAfterChoiceErrors`, `nonFiniteErrors`), `noFiniteMenus==0`, finite fields, and exact candidate/parent model
  paths in the two profiles/logs; then define "profile differs" as differing `counters` or `byType` (deep comparison)
  and PASS iff valid + differing, STOP exit 3 iff both valid + identical. Test both paths with mocked subprocess
  outputs (no JVM).
- `§3.1` lists `decprofile_parent_run.log` and `decprofile_candidate_run.log` as absent targets, but the Stage-3
  command redirects only the combined `residual_liveness_run.log` and specifies no per-profile log writer. Either
  require `residual_liveness.py` to write those two per-profile logs (atomic, absent-checked, validated against JSON)
  or remove them from the absence list; pin which, and include them in the liveness tests.

### C.2 Residual reference inputs and raw score difference must bypass the drop-masked view (blocking)

- `pool["obs"][split]` and `PackedObs.__getitem__` zero all `drop_columns` (727/728 in residual mode). The existing
  `reference.json` path `val[sample].astype(np.float32)` would therefore contain zero score columns, while Python's
  residual absolute logits include `score_diff/20`; Java's absolute reference check on the exported bundle would then
  fail (or, worse, a wrong test could never detect a missing/incorrect residual contract).
- Required: pin that the trainer materializes `reference.json` input rows from the **raw source observation rows**
  (including exact raw columns 727 and 728 before any drop-zeroing), aligned with the sampled validation row indices,
  and that `reference.json` logits are Python absolute outputs (`raw residual forward + score_diff/20`). Require a
  synthetic test asserting `reference.inputs[:,727]-[728] == pool["score"]` on the sampled rows and that at least one
  sampled reference row has nonzero score difference; require Python absolute-forward vs reference ≤5e-3, and Java
  `MlpValueModel.load` on the exported model passing the reference check. Also pin that `load_packed` computes
  `score_diff` for every final selected row from source f16 memmaps before masking/zeroing (not from `PackedObs`), in
  final `(game,seat,step)` index order, as float32/float64 exact integer promotion.

### C.3 Flag/recipe refusal matrix is ambiguous and misses behavior-changing flags (blocking)

- The §3.2b sentence lists `--drop-prefix cards:in_my_hand_` under "Refuse any of:" while the locked training commands
  pass exactly that flag. Rewrite the contract as: accepted `--residual-score` requires exact equality for each listed
  recipe flag (or its default), and any deviation is refused before `os.makedirs(args.out)` with `--out` still absent.
- The refusal matrix omits `--stats`: existing argparse accepts `random` and `head`, and `--stats head` changes the
  exported mean/std and model. Refuse anything other than `--stats random` (default) for residual. Also pin the exact
  handling of `--batch-probe`, `--steps`, `--val-every`, `--train-eval-games`, `--train-eval-rows`, `--score-scale`,
  `--cue-twin-weight`, and any other argparse option not named in the locked command: either require defaults/zero or
  refuse deviations; no non-default flag that can alter weights, history or reference may be silently accepted.
- Pin the exact canonical `(packed -> out, slot, expected data string, rows_train/rows_val/games)` mapping in the
  trainer and in `residual_common` tests, including ordering (`cycle8,world_ps0` only for `res_both`), absolute C:
  checks, no `..`, no case/escape aliases, existing-output refusal, and D: relative/escape refusal before makedirs.

### C.4 Metrics, history and residual_score schema facts/under-specification (blocking)

- `history.json` is not a "one-row list as legacy": with `--epochs 4` the existing trainer writes four epoch rows.
  Pin exact residual history row keys (`epoch`, `train_loss`, `val_loss`, `constant_val_loss`, `auc`, `brier`, `batches`,
  no `twin_loss`/`preserve_loss`/`seen_loss`... as applicable) and length 4; require `best_epoch` selected by residual
  validation MSE and record the actual selected epoch (never assume/force 1).
- Pin the full top-level `train_metrics.json` key set for residual mode: all existing legacy keys (including
  `cue_twins` with its exact legacy disabled object, `weight_stats:null`, `token_twins:0`, `drop_hand_identity:false`,
  `drop_hand_all:false`, `brier:"null"`, `calibration` under the absolute predictions, `batch_probe:[]`, no `init_from`,
  no `cue_preserve`, no unexpected keys), the exact 23-key `config` (existing 22 + `residual_score:true` with exact
  values), and exact definitions for `val_r2` (absolute clipped-margin R2), `residual_val_r2` (residual target R2),
  `absolute_val_r2`, `constant_val_loss`/`best_val_loss`, `label_mean` (residual train-target mean), and whether
  `residual_val_r2`/`absolute_val_r2` appear top-level, inside `residual_score`, or both. Pin the exact split (train vs
  val vs all) and formula for every `residual_score` mean/sd/saturated counter and rounding. Validators/tests must
  reject legacy/268-mask/wrong-key/wrong-kind/missing/extra/NaN cases and accept only this exact schema.

### C.5 Screen schema, conditions and statistics under-specified (blocking)

- **`V_*` count/ids:** the plan says 12 but enumerates 11 (`V_candidate_models` combines model validation and
  distinctness). Pin the exact ordered tuple (either split into `V_candidate_model` + `V_candidate_weights_distinct_known`
  as in round 27, or keep a combined id and state 11), and make the report `liveness` validator, tests and manifest
  probe the same tuple.
- **Exact fit/residual bars:** pin `S_fit_residual_pooled` with units and target:
  `target_res = clip((margin - score_diff)/20, -3, 3)`,
  `pred_cand_res = candidate_abs_pred - score_diff/20 = raw residual forward`,
  `pred_parent_res = parent_abs_pred - score_diff/20`; compute pooled R2 = `1 - SSE/SST` on the 8000 pooled rows (not
  an average of pack R2s); report per-pack and pooled values, bootstrap CI, saturated/unsaturated split. Pin
  `S_fit_members_pooled_r2`/`auc`: pooled held-out rows across both packs, recomputed R2/AUC per slot against parent slot
  same rows, pass iff all three slots pass; report all three values and boundaries at exactly -0.010/-0.005.
- **Derivative bar per member:** the bar must require every candidate member (not only the trio mean) to have absolute
  margin derivative `+1.0` own / `-1.0` opp within `1e-4` on both packs; otherwise one unmasked member with a
  compensating wrong member can pass the trio average. Report per-member values and test a synthetic failing member.
- **Exact nested report schema:** enumerate exact keys/types/order for `candidate`, `parent_models`, `sampling`, `fit`,
  `a2_safety` (including per-slot member fires, trio fires, series means/CIs, `member_delta_vs_parent` per slot or trio
  as pinned, max delta and argmax), `gates` (exact 17 ids/order/value/bar shapes), `bootstrap` (cue/fit seeds, B=4000,
  game clusters, percentile, `insufficient_consumes_draw:false`, draw order), `hashes`, disclosures and
  verdict/code/exit mappings; VOID must leave no `<out>`, `<out>.log`, `<out>.log.meta.json`, temp, and sentinel intact.
  Include the exact excluded known candidate hashes (round-26 `4ccff5c8...`, round-27 `5cbcd053...`, plus parent
  hashes/tree prefixes) and exact per-slot candidate path/data/rows validation.

### C.6 Java/Python functional contract hardening and silent-wrong-scoring guards (blocking)

- **Java loader defense in depth:** for `kind=="value_mlp_residual"`, besides exact residual JSON keys/values, require
  the model weights to actually implement the contract: first-layer `w1` columns at own/opp are exactly `0` and
  `mean=0`, `std=1` (or at minimum `w1[:,own]==0` and `w1[:,opp]==0` and lower bound on derivative), so a mislabeled
  model that still reads score columns cannot double-count the score and break the exact ±1 derivative. Keep legacy
  metadata exact and reject legacy + `residual`, residual without residual, missing/extra keys, wrong versions,
  non-finite score observations, and non-finite results in both `logit` and `batchLogits`. Keep bit-for-bit legacy
  arithmetic and batch parity tests; add a test on a synthetic residual model with nonzero score-column `w1` rejected.
- **Python loaders:** many tools read `weights.bin`/`load_value_params`/`numpy_forward` and would silently ignore
  `value_mlp_residual` metadata (`train_value.load_value_params`, `train_policy_ce.load_value_params`, `value_check`,
  `value_auc`, `clip_probe`, `diagnostics`, `card_*`, etc.). Require that every such loader/forward path either
  implements the exact residual absolute add/derivative or refuses `value_mlp_residual` loudly; in particular
  `value_rows.py` must validate kind and metadata and must not expose a `predict(params, obs, meta=None)` path that can
  silently drop the residual add for a residual model without raising. `residual_common` must stay torch-free and avoid
  circular import with `decision_audit_common`; tests must prove a residual model cannot be scored raw by any entry used
  in the pipeline and that legacy scoring is bit/behavior-identical.
- **Gate/comparable mask:** `comparable.metrics`/`brick_gate` currently check only `dropped_columns`; update them to
  require exact residual kind + exact residual metadata + `dropped_columns==270` + `masked_gain==0.0` +
  `residual_score` exact object + `network_weights_on_score_columns_zero==true`, reject residual with 268/other mask,
  legacy with 270, missing/extra keys, and ensure `--extra-mask` cannot admit an invalid residual/legacy mask or weaken
  slot/volume/corpora checks. Pin that `value_rows.score`'s target (currently unclipped `margin/20`) differs from the
  screen's clipped target and disclose/handle consistently; test both residual and legacy same-rows scoring.

### C.7 Honest disclosures and scientific framing (blocking at report/plan level)

- Add to §1.2 and the screen disclosures: (a) the skip is inert when candidate afterstates share the current score
  difference; (b) `S_preserve_A2_trio_delta <=0.50` is a warm-start-derived hand-set bar, not validated for from-scratch
  members, and may reject this recipe for collateral change; lower the screen-GO prior accordingly; (c) residual-target
  clipping at ±60 and unclipped inference addition can exceed the ±3 clipped target on saturated rows; report the
  saturated vs unsaturated fit split; (d) no new information is added, so the owner's skepticism and low-moderate play
  prior stand; FILTER_REJECT/NULL are findings about this recipe, with named next attempts as in §5.

### C.8 Ops/path/command corrections (blocking/required)

- Manifest source strings are lowercase `C:/ares/spl/cycle8` and `C:/ares/spl/world_ps0`; change Stage-0 checks to the
  exact strings (or explicit case-insensitive comparison) so a case-sensitive startswith check does not falsely fail.
- Fix external-log pre-existence/overwrite behavior for the screen/train/liveness reruns (shell `>` overwrites
  `residual_screen_run.log`, `train_*_run.log`, `residual_liveness_run.log`); assert absent before each run or archive
  the VOID/partial log with the attempt so a second run cannot silently overwrite evidence. Include `plan_start.txt`
  and every external redirect log in the Stage-0 absence assertions.
- Explicitly include `ml/tests/test_stop_gate_source_guard.py` and all 36+ existing suites / targeted Java tests
  (including untouched `ValueBatchParityTest`, `CriticHandBlindnessTest`, stop/V-gap/profile tests) in the pre-use
  gate, with the honest frozen-dir exclusions recorded as in round 27.

---

## D. What the plan gets right

- Correct state/hash/count inventory, pack/heldout totals, names/scales/score columns, and round-27 result citations.
- Exact algebraic framing `M = (M-S)+S`, target `clip((M-S)/20,-3,3)`, pure-Java addition in
  `MlpValueModel.logit`/`batchLogits`, symmetric-search compatibility, no observation layout/flag change, no
  ND4J/DL4J/CUDA, no champion/NETWORK/served data or models as teacher/corpus (gate/ruler only), C:-only writes, no D:
  writes, no model/bundle deletion.
- Concrete lock of three training commands, canonical pack->out mapping, exact row/heldout counts
  (2 356 780/262 427/36 000; 1 191 273/132 443/18 000; 3 548 053/394 870/54 000), distinct corpus strings, mask 270 =
  268 hand + 2 score columns, `masked_gain=0`, from-scratch only (no init-from), no seed/recipe shopping.
- Held-out game-disjoint screen with torch-free new modules, 10 cue types x 400 rows/pack, locked seeds 48110/48120/48121,
  all 30 A2 cues required `ok` or VOID, VOID/FILTER_REJECT/GO precedence, atomic output, no report/log/meta on VOID,
  full A2 fire tables and delta report; bundle builder requires GO/refuses existing/only value trio changed; liveness,
  RANDOM sanity seeds 48130/48131, whole-cell pre-existence checks, 4 k swap cell seed 48133 with PASS/NULL/INCONCLUSIVE
  bars, confirm seed 48134 only after PASS, report-only NETWORK 48135 and forward-only champion 48136 anchors without
  `--swap`/`--gate-off`; all closures name next attempts; never an endpoint.

---

## E. Required changes before Stage 1+ implementation (numbered; blocking unless noted)

1. **Fix liveness validator and logs (C.1):** call `validate_profile(doc, check_liveness=False)` + explicit 20-game/
   seed 48100/threads 14/error/menu checks and exact profile-difference rule; resolve missing
   `decprofile_{parent,candidate}_run.log` absent targets by specifying writers or removing them; mock-subprocess tests
   for PASS/STOP/refusal/no-overwrite.
2. **Fix raw-score/reference path (C.2):** compute residual `score_diff` from source f16 arrays before drop; build
   `reference.json` from raw observation rows with actual 727/728 values aligned to sampled validation rows; require
   nonzero sampled score diff and Java reference check on exported residual models; synthetic tests for raw-vs-masked
   alignment and float promotion.
3. **Pin the refusal matrix (C.3):** rewrite exact required vs refused flags (`--drop-prefix cards:in_my_hand_` is
   required, not refused), add `--stats random` lock and all remaining default/behavior flags; refuse before
   `os.makedirs(args.out)`; pin canonical per-slot path/data/rows/games mapping, D:/escape/case/existing-out refusals and
   absent output on refusal.
4. **Correct and pin trainer schemas/statistics (C.4):** `history.json` is four epoch rows for `--epochs 4`, not one;
   pin exact row keys, best-epoch selection, full top-level `train_metrics.json` keys and values, exact 23-key config,
   `residual_score` object key placement, split/formulas/rounding for all means/sds/saturated fractions and R2 fields;
   validator truth tables for legacy/wrong-schema/NaN.
5. **Pin screen statistics/schema/derivative gate (C.5):** fix `V_*` id count tuple (11 or 12 consistently); define exact
   `S_fit_residual_pooled` target/prediction/units/R2; define `S_fit_members_pooled_*` pooled per-slot all-three rule;
   require per-member derivative ±1 within 1e-4 in addition to trio; pin nested report keys/order/verdicts/VOID
   artifacts; exact excluded hashes and per-slot candidate validation; boundary/truth-table tests for every condition.
6. **Harden Java/Python inference contract and loaders (C.6):** require residual model weights to have zero score-column
   first-layer weights (and mean/std contract) at Java load; reject mislabeled residual; finite checks in logit and
   batchLogits; ensure all Python loaders that can read residual either implement exact absolute scoring with metadata
   validation or refuse loudly (no raw silent scoring); update comparable/brick_gate residual mask/metadata rules with
   tests; keep legacy arithmetic bit-identical.
7. **Add liveness/screen and target scientific disclosures (C.7):** state skip-inertness on equal-score candidate menus,
   lower/qualify A2 screen prior (warm-start-derived 0.50 bar), report clipped-target saturated vs unsaturated fit split,
   and preserve honest same-data/owner-skepticism language.
8. **Fix ops/path details (C.8):** use actual lowercase manifest source strings (or explicit case-insensitive check);
   assert absent external logs before every run or archive rerun logs; include `plan_start.txt` and all redirect logs;
   explicitly run/record `test_stop_gate_source_guard.py` and the complete existing Java/Python suite list with honest
   frozen-dir exclusions.

## The one number

**The plan's own contract is exact by construction only if the score columns stay out of the network: the screen must
bar every candidate member at derivative `+1.000/-1.000 ±1e-4` margin pts, the trainer must prove raw 727/728 are read
before masking and exported `reference.json` carries nonzero-score raw inputs, and the Java residual loader must reject
any residual model whose first-layer weights still touch columns 727/728; otherwise the claimed +1 derivative is not
enforced by the artifacts the cell runs.**
